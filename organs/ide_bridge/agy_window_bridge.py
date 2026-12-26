"""Win32 window tracker & chat-composer input bridge for Antigravity IDE (`Antigravity.exe`).

Responsibilities:
1. Locate the main visible `Antigravity.exe` (`Chrome_WidgetWin_1`) window via Win32 `EnumWindows`
   + `QueryFullProcessImageNameW` (since Antigravity Agent Manager sets window title to the active
   chat name without the word 'Antigravity').
2. Compute the Buddy's sitting dock coordinates near the bottom chat input of `Antigravity.exe`,
   preserving user-dragged custom offsets (`dock_anchor`, `dock_dx`, `dock_dy`) clamped to monitor bounds.
3. Focus `Antigravity.exe` and inject slash-commands (`/compact`, `/boost`, `/plan`, `/goal`,
   `/grill-me`, `/learn`) or skill directives straight into the chat input box + `Enter`, executing
   optional `organs.autopilot.controller.execute_deck_action` pre-actions first.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    from organs.ide_bridge.agy_uia_locator import (
        collect_topmost_overlay_rects,
        find_uia_button,
        focus_composer_uia,
        invoke_uia_button,
        locate_composer_uia,
    )
except Exception:
    collect_topmost_overlay_rects = None  # type: ignore[assignment]
    find_uia_button = None  # type: ignore[assignment]
    focus_composer_uia = None  # type: ignore[assignment]
    invoke_uia_button = None  # type: ignore[assignment]
    locate_composer_uia = None  # type: ignore[assignment]


def _merged_exclude_rects(
    hwnd: int,
    rect: Optional[Tuple[int, int, int, int]],
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]],
) -> List[Tuple[int, int, int, int]]:
    out = [tuple(int(v) for v in r) for r in (exclude_rects or ()) if r and len(r) == 4]
    if collect_topmost_overlay_rects is not None and os.name == 'nt' and hwnd:
        try:
            for r in collect_topmost_overlay_rects(exclude_hwnd=int(hwnd), target_rect=rect):
                if r not in out:
                    out.append(r)
        except Exception:
            pass
    return out

from organs.ide_bridge.win_input import (
    ALL_MODIFIER_VKS,
    INPUT,
    INPUT_KEYBOARD,
    MOUSEINPUT,
    VK_LCONTROL,
    _INPUT_UNION,
    _get_clipboard_text,
    _send_inputs,
    _set_clipboard_text,
    _uni_item,
    _vk_item,
    is_key_down,
)

INPUT_MOUSE = 0
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

VK_RETURN = 0x0D
VK_V = 0x56
SW_RESTORE = 9
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

DEFAULT_DOCK_ANCHOR = 'br'
DEFAULT_DOCK_DX = -376
DEFAULT_DOCK_DY = -152

_EXCLUDED_PROCS = {
    'python.exe', 'pythonw.exe', 'powershell.exe', 'pwsh.exe',
    'cmd.exe', 'explorer.exe', 'conhost.exe', 'windowsterminal.exe',
}


_PID_EXE_CACHE: Dict[int, Tuple[float, str]] = {}


def _query_process_exe(pid: int) -> str:
    if os.name != 'nt' or pid <= 0:
        return ''
    ipid = int(pid)
    now = time.monotonic()
    cached = _PID_EXE_CACHE.get(ipid)
    if cached is not None:
        exp, path = cached
        if now < exp:
            return path
    k32 = ctypes.windll.kernel32
    h_proc = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, ipid)
    exe_path = ''
    if h_proc:
        try:
            buf = ctypes.create_unicode_buffer(512)
            sz = wt.DWORD(512)
            ok = k32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(sz))
            exe_path = buf.value if ok else ''
        finally:
            k32.CloseHandle(h_proc)
    if len(_PID_EXE_CACHE) >= 128:
        _PID_EXE_CACHE.clear()
    _PID_EXE_CACHE[ipid] = (now + (15.0 if exe_path else 2.0), exe_path)
    return exe_path


def is_antigravity_foreground() -> bool:
    """Fast 38ms-safe check: True when the active foreground window belongs to `Antigravity.exe`."""
    if os.name != 'nt':
        return False
    u32 = ctypes.windll.user32
    fg_hwnd = int(u32.GetForegroundWindow() or 0)
    if fg_hwnd <= 0:
        return False
    pid = wt.DWORD(0)
    u32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(pid))
    if int(pid.value) <= 0:
        return False
    exe_path = _query_process_exe(int(pid.value))
    return os.path.basename(exe_path).lower() == 'antigravity.exe' if exe_path else False


def enumerate_candidate_windows() -> List[Dict[str, Any]]:
    """Return metadata dicts for visible top-level windows (>= 400x300 or minimized)."""
    if os.name != 'nt':
        return []
    u32 = ctypes.windll.user32
    fg_hwnd = int(u32.GetForegroundWindow() or 0)
    fg_pid_dw = wt.DWORD(0)
    if fg_hwnd > 0:
        u32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(fg_pid_dw))
    fg_pid = int(fg_pid_dw.value)
    items: List[Dict[str, Any]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(hwnd: int, _lparam: int) -> bool:
        if not u32.IsWindowVisible(hwnd):
            return True
        iconic = bool(u32.IsIconic(hwnd))
        rc = wt.RECT()
        if not u32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return True
        w = int(rc.right - rc.left)
        h = int(rc.bottom - rc.top)
        if not iconic and (w < 400 or h < 300):
            return True
        cls_buf = ctypes.create_unicode_buffer(128)
        u32.GetClassNameW(hwnd, cls_buf, 128)
        ttl_buf = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(hwnd, ttl_buf, 256)
        pid = wt.DWORD(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe_path = _query_process_exe(int(pid.value))
        exe_name = os.path.basename(exe_path).lower() if exe_path else ''
        is_fg = (int(hwnd) == fg_hwnd) or (fg_pid > 0 and int(pid.value) == fg_pid and exe_name == 'antigravity.exe')
        items.append({
            'hwnd': int(hwnd),
            'class_name': cls_buf.value,
            'title': ttl_buf.value,
            'exe_name': exe_name,
            'exe_path': exe_path,
            'rect': (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)),
            'area': max(0, w) * max(0, h),
            'is_iconic': iconic,
            'is_foreground': is_fg,
        })
        return True

    u32.EnumWindows(_cb, 0)
    return items


def select_best_antigravity_window(
    candidates: List[Dict[str, Any]],
    include_minimized: bool = False,
) -> Tuple[int, Optional[Tuple[int, int, int, int]], bool]:
    """Pick the main `Antigravity.exe` window from `candidates` -> `(hwnd, rect, is_foreground)`."""
    tier1: List[Dict[str, Any]] = []
    tier2: List[Dict[str, Any]] = []
    for c in candidates:
        if c.get('is_iconic') and not include_minimized:
            continue
        cls = str(c.get('class_name') or '')
        exe = str(c.get('exe_name') or '').lower()
        title = str(c.get('title') or '')
        t_low = title.lower()
        if exe == 'antigravity.exe' and cls == 'Chrome_WidgetWin_1':
            tier1.append(c)
        elif exe == 'antigravity.exe':
            tier1.append(c)
        elif (
            'antigravity' in t_low
            and exe not in _EXCLUDED_PROCS
            and not cls.startswith('Tk')
        ):
            tier2.append(c)

    pool = tier1 if tier1 else tier2
    if not pool:
        return (0, None, False)
    best = max(
        pool,
        key=lambda item: (
            1 if item.get('class_name') == 'Chrome_WidgetWin_1' else 0,
            1 if item.get('is_foreground') else 0,
            int(item.get('area') or 0),
        ),
    )
    return (int(best['hwnd']), tuple(best['rect']), bool(best.get('is_foreground')))


def find_antigravity_window(
    include_minimized: bool = False,
    enumerator: Optional[Callable[[], List[Dict[str, Any]]]] = None,
) -> Tuple[int, Optional[Tuple[int, int, int, int]], bool]:
    """Find main visible `Antigravity.exe` window -> `(hwnd, rect, is_foreground)`."""
    cands = (enumerator or enumerate_candidate_windows)()
    return select_best_antigravity_window(cands, include_minimized=include_minimized)


def _clamp_rect_to_monitors(
    rect: Tuple[int, int, int, int],
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
) -> Tuple[int, int, int, int, Tuple[int, int, int, int]]:
    left, top, right, bottom = (int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]))
    cx = (left + right) // 2
    cy = (top + bottom) // 2
    if not monitors:
        return left, top, right, bottom, (left, top, right, bottom)
    mon = next(
        (m for m in monitors if m[0] <= cx < m[2] and m[1] <= cy < m[3]),
        next((m for m in monitors if m[0] <= cx < m[2]), monitors[0]),
    )
    cl = max(left, int(mon[0]))
    ct = max(top, int(mon[1]))
    cr = min(right, int(mon[2]))
    cb = min(bottom, int(mon[3]))
    if cr <= cl:
        cl, cr = int(mon[0]), int(mon[2])
    if cb <= ct:
        ct, cb = int(mon[1]), int(mon[3])
    return cl, ct, cr, cb, mon


def compute_dock_position(
    rect: Tuple[int, int, int, int],
    dock_anchor: str = DEFAULT_DOCK_ANCHOR,
    dock_dx: int = DEFAULT_DOCK_DX,
    dock_dy: int = DEFAULT_DOCK_DY,
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    sprite_w: int = 112,
    sprite_h: int = 134,
) -> Tuple[int, int]:
    """Compute Buddy `(pos_x, pos_y)` docked near the bottom chat input of `Antigravity.exe`."""
    cl, ct, cr, cb, mon = _clamp_rect_to_monitors(rect, monitors)
    anchor_x = cl if str(dock_anchor).lower() == 'bl' else cr
    raw_x = int(anchor_x + int(dock_dx))
    raw_y = int(cb + int(dock_dy))
    min_x = int(mon[0]) + 4
    max_x = max(min_x, int(mon[2]) - int(sprite_w) - 4)
    min_y = int(mon[1]) + 4
    max_y = max(min_y, int(mon[3]) - int(sprite_h) - 4)
    return (max(min_x, min(max_x, raw_x)), max(min_y, min(max_y, raw_y)))


def compute_user_dock_offset(
    pos_x: int,
    pos_y: int,
    rect: Tuple[int, int, int, int],
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    sprite_w: int = 112,
) -> Tuple[str, int, int]:
    """Record `(dock_anchor, dock_dx, dock_dy)` after user manually drags Buddy relative to Antigravity."""
    cl, _ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
    buddy_cx = int(pos_x) + int(sprite_w) // 2
    win_cx = (cl + cr) // 2
    if buddy_cx < win_cx:
        return ('bl', int(pos_x - cl), int(pos_y - cb))
    return ('br', int(pos_x - cr), int(pos_y - cb))


def detect_composer_pill_in_rgb(
    rgb: Any,
    exclude_rects: Optional[List[Tuple[int, int, int, int]]] = None,
) -> Optional[Tuple[int, int, int, int]]:
    """Locate Antigravity chat composer pill `(x1, y1, x2, y2)` inside a bottom-strip RGB numpy array."""
    import numpy as np

    if rgb is None or getattr(rgb, 'ndim', 0) != 3:
        return None
    h, w, _ = rgb.shape
    if h < 64 or w < 250:
        return None
    lum = (rgb[:, :, 0].astype(np.int16) + rgb[:, :, 1].astype(np.int16) + rgb[:, :, 2].astype(np.int16)) // 3
    if exclude_rects:
        lum = lum.copy()
        for ex1, ey1, ex2, ey2 in exclude_rects:
            cx1, cy1, cx2, cy2 = max(0, ex1), max(0, ey1), min(w, ex2), min(h, ey2)
            if cx2 > cx1 and cy2 > cy1:
                lum[cy1:cy2, cx1:cx2] = 7

    dy = np.abs(lum[2:, :] - lum[:-2, :])
    edge_h = (dy >= 8) & (dy <= 95)
    horiz_segs: List[Tuple[int, int, int, float]] = []
    kern = np.ones(9, dtype=np.int16)
    for y in range(4, h - 6):
        sm = np.convolve(edge_h[y - 1].astype(np.int16), kern, mode='same') >= 6
        xs = np.where(sm)[0]
        if len(xs) < 220:
            continue
        for seg in np.split(xs, np.where(np.diff(xs) > 10)[0] + 1):
            if len(seg) >= 220:
                x1, x2 = int(seg[0]), int(seg[-1])
                if (x2 - x1) <= int(w * 0.96):
                    horiz_segs.append((y, x1, x2, float(dy[y - 1, x1:x2].mean())))

    dx = np.abs(lum[:, 2:] - lum[:, :-2])
    best_box: Optional[Tuple[int, int, int, int]] = None
    best_score = -1.0
    for i, (y1, l1, r1, s1) in enumerate(horiz_segs):
        w1 = r1 - l1
        for y2, l2, r2, s2 in horiz_segs[i + 1:]:
            ph = y2 - y1
            if ph < 62:
                continue
            if ph > 245:
                break
            if (min(r1, r2) - max(l1, l2)) < max(210, int(max(w1, r2 - l2) * 0.78)):
                continue
            if abs(l1 - l2) > 42 or abs(r1 - r2) > 42:
                continue
            bx1, bx2 = max(0, min(l1, l2) - 14), min(w - 1, max(r1, r2) + 14)
            bw = bx2 - bx1
            if bw < 250 or bw > int(w * 0.96):
                continue
            ym1, ym2 = y1 + ph // 4, y2 - ph // 4
            if ym2 <= ym1:
                continue
            v_l = float(dx[ym1:ym2, max(0, bx1 - 4):min(w - 2, bx1 + 20)].max(axis=1).mean())
            v_r = float(dx[ym1:ym2, max(0, bx2 - 20):min(w - 2, bx2 + 4)].max(axis=1).mean())
            if v_l < 6.0 or v_r < 6.0:
                continue
            in_med = float(np.median(lum[y1 + 6:y2 - 6, bx1 + 20:bx2 - 20]))
            out_med = float(np.median(lum[max(0, y1 - 10):max(1, y1 - 3), bx1 + 20:bx2 - 20]))
            contrast = abs(in_med - out_med)
            if contrast < 6.0:
                continue
            score = (y2 * 2.2) + min(bw, 860) * 0.45 + (v_l + v_r) * 1.5 + contrast * 2.0 + (s1 + s2)
            if score > best_score:
                best_score = score
                best_box = (bx1, y1, bx2, y2)
    return best_box


def locate_live_composer_pill(
    hwnd: int,
    rect: Tuple[int, int, int, int],
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
) -> Optional[Tuple[int, int, int, int]]:
    """Locate visible composer pill `(x1, y1, x2, y2)` via smart full-window CV or bottom-strip scan."""
    if os.name != 'nt' or not hwnd or not ctypes.windll.user32.IsWindow(int(hwnd)):
        return None
    if ctypes.windll.user32.IsIconic(int(hwnd)):
        return None
    all_excl = _merged_exclude_rects(hwnd, rect, exclude_rects)
    try:
        from organs.ide_bridge.composer_cv_fallback import locate_composer_visual_full
        cv_res = locate_composer_visual_full(hwnd, rect, monitors=monitors, exclude_rects=all_excl or None)
        if cv_res and cv_res.get('pill_rect'):
            return tuple(int(v) for v in cv_res['pill_rect'])  # type: ignore[return-value]
    except Exception:
        pass
    try:
        import numpy as np
        from PIL import ImageGrab

        cl, ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
        if (cr - cl) < 280 or (cb - ct) < 180:
            return None
        strip_top = max(ct, cb - 310)
        img = ImageGrab.grab(bbox=(cl, strip_top, cr, cb), all_screens=True)
        local_excl: List[Tuple[int, int, int, int]] = []
        for ex1, ey1, ex2, ey2 in all_excl:
            local_excl.append((int(ex1) - cl, int(ey1) - strip_top, int(ex2) - cl, int(ey2) - strip_top))
        box = detect_composer_pill_in_rgb(np.array(img.convert('RGB')), exclude_rects=local_excl or None)
        if box is None:
            return None
        return (cl + box[0], strip_top + box[1], cl + box[2], strip_top + box[3])
    except Exception:
        return None


def estimate_composer_click_point(
    hwnd: int,
    rect: Tuple[int, int, int, int],
    custom_rel: Optional[Tuple[float, float]] = None,
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    live_scan: bool = True,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    uia_scan: bool = True,
) -> Tuple[int, int]:
    """Locate safe text-entry coordinate inside Antigravity's chat input box (above buttons)."""
    cl, ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
    w = max(400, cr - cl)
    h = max(300, cb - ct)
    if custom_rel is not None:
        rx = max(0.03, min(0.97, float(custom_rel[0])))
        ry = max(0.05, min(0.98, float(custom_rel[1])))
        return (int(cl + w * rx), int(ct + h * ry))

    all_excl = _merged_exclude_rects(hwnd, rect, exclude_rects)
    if uia_scan and locate_composer_uia is not None and os.name == 'nt' and hwnd:
        try:
            geom = locate_composer_uia(
                int(hwnd), rect=rect, exclude_rects=all_excl or None, include_buttons=True, use_cache=False,
            )
            if geom and geom.get('click_point'):
                pt = geom['click_point']
                return (int(pt[0]), int(pt[1]))
        except Exception:
            pass

    if live_scan:
        try:
            from organs.ide_bridge.composer_cv_fallback import locate_composer_visual_full
            cv_res = locate_composer_visual_full(hwnd, rect, monitors=monitors, exclude_rects=all_excl or None)
            if cv_res and cv_res.get('click_point'):
                pt = cv_res['click_point']
                return (int(pt[0]), int(pt[1]))
        except Exception:
            pass
        pill = locate_live_composer_pill(hwnd, rect, monitors=monitors, exclude_rects=all_excl or None)
        if pill is not None:
            px1, py1, px2, py2 = pill
            tx = px1 + min(130, max(36, int((px2 - px1) * 0.22)))
            ty = (py1 + 10 + max(py1 + 22, py2 - 42)) // 2
            return (int(tx), int(ty))

    title = ''
    if os.name == 'nt' and hwnd:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(int(hwnd), buf, 256)
        title = buf.value
    try:
        from organs.ide_bridge.composer_cv_fallback import estimate_geometric_fallback
        return estimate_geometric_fallback(rect, title=title, monitors=monitors)
    except Exception:
        pass
    if 'visual studio code' in title.lower():
        return (int(cr - min(250, w // 4)), int(cb - 102))
    return (int(cl + w * 0.44), int(cb - 100))


def estimate_composer_avoid_rect(
    hwnd: int,
    rect: Tuple[int, int, int, int],
    custom_rel: Optional[Tuple[float, float]] = None,
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
) -> Tuple[int, int, int, int]:
    """Return `(x1, y1, x2, y2)` forbidden screen rect of the active chat composer & text column."""
    cl, ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
    w = max(400, cr - cl)
    if custom_rel is not None:
        cx, cy = estimate_composer_click_point(hwnd, rect, custom_rel=custom_rel, monitors=monitors, uia_scan=False)
        return (max(cl, cx - 340), max(ct, cy - 220), min(cr, cx + 340), cb)
    if locate_composer_uia is not None and os.name == 'nt' and hwnd:
        try:
            geom = locate_composer_uia(
                int(hwnd), rect=rect, include_buttons=True, use_cache=True, cache_ttl=1.5, wake_retry=False,
            )
            if geom and geom.get('pill_rect'):
                px1, py1, px2, py2 = geom['pill_rect']
                return (max(cl, int(px1) - 14), max(ct, int(py1) - 18), min(cr, int(px2) + 14), min(cb, int(py2) + 14))
        except Exception:
            pass
    title = ''
    if os.name == 'nt' and hwnd:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(int(hwnd), buf, 256)
        title = buf.value
    if 'visual studio code' in title.lower():
        return (max(cl, cr - max(460, int(w * 0.29))), max(ct, cb - 340), cr, cb)
    return (int(cl + w * 0.20), max(ct, cb - 340), int(cl + w * 0.75), cb)


def apply_noactivate_exstyle(tk_win: Any) -> bool:
    """Apply `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST` to a Tkinter Toplevel window."""
    if os.name != 'nt' or tk_win is None:
        return False
    try:
        tk_win.update_idletasks()
        u32 = ctypes.windll.user32
        hwnd = int(tk_win.winfo_id())
        root_hwnd = int(u32.GetParent(hwnd) or hwnd)
        get_long = getattr(u32, 'GetWindowLongPtrW', u32.GetWindowLongW)
        set_long = getattr(u32, 'SetWindowLongPtrW', u32.SetWindowLongW)
        cur = int(get_long(root_hwnd, GWL_EXSTYLE))
        target = cur | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
        set_long(root_hwnd, GWL_EXSTYLE, target)
        return True
    except Exception:
        return False


def focus_antigravity_window(hwnd: int) -> Tuple[bool, bool]:
    """Ensure `hwnd` is foreground -> `(focused_ok, was_already_foreground)`."""
    if os.name != 'nt' or not hwnd:
        return (False, False)
    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    if not u32.IsWindow(int(hwnd)):
        return (False, False)
    fg = int(u32.GetForegroundWindow() or 0)
    if fg == int(hwnd):
        return (True, True)
    if u32.IsIconic(int(hwnd)):
        u32.ShowWindow(int(hwnd), SW_RESTORE)
        time.sleep(0.06)

    fg_tid = int(u32.GetWindowThreadProcessId(fg, None)) if fg else 0
    cur_tid = int(k32.GetCurrentThreadId())
    attached = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached = bool(u32.AttachThreadInput(fg_tid, cur_tid, True))
        u32.BringWindowToTop(int(hwnd))
        u32.SetForegroundWindow(int(hwnd))
    finally:
        if attached:
            u32.AttachThreadInput(fg_tid, cur_tid, False)

    for _ in range(4):
        if int(u32.GetForegroundWindow() or 0) == int(hwnd):
            return (True, False)
        time.sleep(0.02)
    return (int(u32.GetForegroundWindow() or 0) == int(hwnd), False)


def _click_point_and_restore(x: int, y: int) -> None:
    if os.name != 'nt':
        return
    u32 = ctypes.windll.user32
    orig = wt.POINT()
    has_orig = bool(u32.GetCursorPos(ctypes.byref(orig)))
    u32.SetCursorPos(int(x), int(y))
    time.sleep(0.015)
    down = INPUT(INPUT_MOUSE, _INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, 0)))
    up = INPUT(INPUT_MOUSE, _INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, 0)))
    _send_inputs([down, up])
    time.sleep(0.025)
    if has_orig:
        u32.SetCursorPos(int(orig.x), int(orig.y))
    time.sleep(0.03)


def _type_slash_command_and_submit(cmd_text: str, submit: bool = True) -> None:
    """Type pure `/slash` command via Unicode keystrokes (zero clipboard clobber, reliable `/` menu trigger)."""
    rel_mods = [_vk_item(m, up=True) for m in ALL_MODIFIER_VKS if is_key_down(m)]
    if rel_mods:
        _send_inputs(rel_mods)
        time.sleep(0.015)
    # 1. Send leading '/' first so Lexical/ProseMirror mounts the `/ for actions` autocomplete popup
    _send_inputs([_uni_item(ord('/'), up=False), _uni_item(ord('/'), up=True)])
    time.sleep(0.045)
    # 2. Type remaining command characters (`compact`, `boost`, `plan`, `goal`, `grill-me`, `learn`, etc.)
    rest = cmd_text[1:]
    if rest:
        events = []
        for ch in rest:
            code = ord(ch)
            events.append(_uni_item(code, up=False))
            events.append(_uni_item(code, up=True))
        _send_inputs(events)
    time.sleep(0.145)
    if submit:
        # First Enter accepts highlighted `/command` action in popup; second Enter submits cleanly
        _send_inputs([_vk_item(VK_RETURN, up=False), _vk_item(VK_RETURN, up=True)])
        time.sleep(0.115)
        _send_inputs([_vk_item(VK_RETURN, up=False), _vk_item(VK_RETURN, up=True)])
    time.sleep(0.065)


def _paste_ctrl_v_and_enter(text: str, submit: bool = True, double_enter: bool = False) -> None:
    if text.startswith('/') and ' ' not in text and '\n' not in text and len(text) <= 36:
        _type_slash_command_and_submit(text, submit=submit)
        return
    prev_clip = _get_clipboard_text()
    try:
        _set_clipboard_text(text)
        time.sleep(0.025)
        rel_mods = [_vk_item(m, up=True) for m in ALL_MODIFIER_VKS if is_key_down(m)]
        _send_inputs(rel_mods + [
            _vk_item(VK_LCONTROL, up=False),
            _vk_item(VK_V, up=False),
            _vk_item(VK_V, up=True),
            _vk_item(VK_LCONTROL, up=True),
        ])
        time.sleep(0.085)
        if submit:
            _send_inputs([_vk_item(VK_RETURN, up=False), _vk_item(VK_RETURN, up=True)])
            if double_enter:
                time.sleep(0.115)
                _send_inputs([_vk_item(VK_RETURN, up=False), _vk_item(VK_RETURN, up=True)])
        time.sleep(0.075)
    finally:
        if prev_clip is not None:
            _set_clipboard_text(prev_clip)


def send_to_antigravity_input(
    text: str,
    submit: bool = True,
    pre_action: Optional[Dict[str, Any]] = None,
    target_hwnd: int = 0,
    click_input: str = 'auto',
    custom_input_rel: Optional[Tuple[float, float]] = None,
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    uia_focus: bool = True,
    deck_executor: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
    paste_runner: Optional[Callable[[str, bool, bool], None]] = None,
    focus_runner: Optional[Callable[[int], Tuple[bool, bool]]] = None,
    click_runner: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    """Execute optional `pre_action`, focus `Antigravity.exe`, UIA-focus/click composer, paste & submit."""
    pre_result: Optional[Dict[str, Any]] = None
    if pre_action:
        exec_fn = deck_executor
        if exec_fn is None:
            from organs.autopilot.controller import execute_deck_action
            exec_fn = execute_deck_action
        pre_result = exec_fn(pre_action)

    raw_text = str(text or '')
    clean_text = raw_text.strip()
    if not clean_text:
        return {'ok': True, 'sent': False, 'pre_result': pre_result}
    send_text = clean_text if submit else raw_text.lstrip()

    hwnd = int(target_hwnd or 0)
    rect: Optional[Tuple[int, int, int, int]] = None
    if os.name == 'nt' and hwnd and ctypes.windll.user32.IsWindow(hwnd):
        rc = wt.RECT()
        if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc)):
            rect = (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom))
        else:
            hwnd = 0

    if not hwnd or rect is None:
        hwnd, rect, _ = find_antigravity_window(include_minimized=True)
    if not hwnd or rect is None:
        return {'ok': False, 'sent': False, 'error': 'antigravity_window_not_found', 'pre_result': pre_result}

    foc_fn = focus_runner or focus_antigravity_window
    focused, was_fg = foc_fn(hwnd)

    mode = str(click_input or 'auto').lower()
    should_click = (mode in ('always', 'auto')) or (custom_input_rel is not None)

    clicked_pt: Optional[Tuple[int, int]] = None
    aim_source = 'none'
    uia_focused = False
    if should_click:
        all_excl = _merged_exclude_rects(hwnd, rect, exclude_rects)
        uia_geom: Optional[Dict[str, Any]] = None
        if uia_focus and custom_input_rel is None and focus_composer_uia is not None and os.name == 'nt':
            try:
                uia_geom = focus_composer_uia(hwnd, rect=rect, exclude_rects=all_excl or None)
            except Exception:
                uia_geom = None
        if uia_geom and uia_geom.get('click_point'):
            aim_source = str(uia_geom.get('source') or 'uia')
            uia_focused = bool(uia_geom.get('focused_via_uia'))
            cx, cy = int(uia_geom['click_point'][0]), int(uia_geom['click_point'][1])
            occluded = bool(uia_geom.get('occluded'))
            if (not occluded) or (not uia_focused):
                clicked_pt = (cx, cy)
                (click_runner or _click_point_and_restore)(cx, cy)
        else:
            aim_source = 'custom' if custom_input_rel is not None else 'cv_or_fallback'
            cx, cy = estimate_composer_click_point(
                hwnd, rect, custom_rel=custom_input_rel, monitors=monitors, exclude_rects=all_excl or None, uia_scan=False,
            )
            clicked_pt = (cx, cy)
            (click_runner or _click_point_and_restore)(cx, cy)

    double_enter = bool(submit and clean_text.startswith('/') and ' ' not in clean_text)
    (paste_runner or _paste_ctrl_v_and_enter)(send_text, bool(submit), double_enter)
    return {
        'ok': True,
        'sent': True,
        'hwnd': hwnd,
        'focused': focused,
        'uia_focused': uia_focused,
        'aim_source': aim_source,
        'clicked_point': clicked_pt,
        'text': send_text,
        'submit': bool(submit),
        'pre_result': pre_result,
    }
