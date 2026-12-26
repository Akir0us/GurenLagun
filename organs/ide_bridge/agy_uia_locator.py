"""Native Windows UI Automation (UIA) locator for Antigravity IDE chat composer & buttons.

Locates the live `Message input` field and its surrounding composer/action buttons anywhere
in `Antigravity.exe` regardless of layout (centered new chat, right/left sidebar, split pane,
narrow 1366x768 window, multi-monitor negative coordinates, light/dark theme, or widgets
overlapping the composer).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

WM_GETOBJECT = 0x003D
OBJID_CLIENT = -4
SMTO_ABORTIFHUNG = 0x0002
GA_ROOT = 2
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008

_CLSID_CUIAUTOMATION = '{ff48dba4-60ef-4201-aa87-54103eef594e}'
_UIA_CACHE_LOCK = threading.Lock()
_UIA_GEOM_CACHE: Dict[Tuple[int, Tuple[int, int, int, int]], Tuple[float, Optional[Dict[str, Any]]]] = {}
_THREAD_LOCAL = threading.local()

_INPUT_NAME_HINTS = (
    'message input', 'ask anything', 'chat input', 'prompt', 'follow-up', 'composer', 'введите сообщение',
)
_COMPOSER_BTN_PATTERNS: Dict[str, Tuple[str, ...]] = {
    'send': ('send message', 'send', 'submit', 'отправить'),
    'stop': ('stop generating', 'stop', 'cancel', 'остановить'),
    'add_context': ('add context', 'attach', 'добавить контекст'),
    'model': ('select model', 'model', 'модель'),
    'permissions': ('permissions', 'preset', 'turbo', 'planning', 'fast'),
    'voice_memo': ('record voice', 'voice memo', 'микрофон'),
    'voice_mode': ('start voice', 'voice mode'),
}


def _rect_valid(r: Optional[Tuple[int, int, int, int]], min_w: int = 8, min_h: int = 8) -> bool:
    if not r or len(r) != 4:
        return False
    return (int(r[2]) - int(r[0])) >= min_w and (int(r[3]) - int(r[1])) >= min_h


def _point_in_rect(x: int, y: int, r: Tuple[int, int, int, int], pad: int = 0) -> bool:
    return (int(r[0]) - pad) <= int(x) <= (int(r[2]) + pad) and (int(r[1]) - pad) <= int(y) <= (int(r[3]) + pad)


def _union_rects(rects: Sequence[Tuple[int, int, int, int]]) -> Optional[Tuple[int, int, int, int]]:
    valid = [r for r in rects if _rect_valid(r, 1, 1)]
    if not valid:
        return None
    return (
        min(int(r[0]) for r in valid),
        min(int(r[1]) for r in valid),
        max(int(r[2]) for r in valid),
        max(int(r[3]) for r in valid),
    )


def _get_uia_client() -> Tuple[Any, Any]:
    """Return per-thread `(uia, uia_mod)` via `comtypes` + `UIAutomationCore.dll`."""
    if os.name != 'nt':
        return (None, None)
    cached = getattr(_THREAD_LOCAL, 'uia_pair', None)
    if cached is not None:
        return cached
    try:
        import comtypes
        import comtypes.client

        try:
            comtypes.CoInitialize()
        except Exception:
            pass
        uia_mod = comtypes.client.GetModule('UIAutomationCore.dll')
        uia = comtypes.client.CreateObject(_CLSID_CUIAUTOMATION, interface=uia_mod.IUIAutomation)
        pair = (uia, uia_mod)
        _THREAD_LOCAL.uia_pair = pair
        return pair
    except Exception:
        return (None, None)


def wake_chromium_accessibility(hwnd: int) -> None:
    """Send non-blocking `WM_GETOBJECT(OBJID_CLIENT)` to wake Chromium/Electron AXTree."""
    if os.name != 'nt' or not hwnd:
        return
    u32 = ctypes.windll.user32
    res = ctypes.c_size_t(0)
    try:
        u32.SendMessageTimeoutW(int(hwnd), WM_GETOBJECT, 0, OBJID_CLIENT, SMTO_ABORTIFHUNG, 300, ctypes.byref(res))
    except Exception:
        pass
    children: List[int] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(ch: int, _lp: int) -> bool:
        buf = ctypes.create_unicode_buffer(64)
        u32.GetClassNameW(ch, buf, 64)
        if 'Chrome_RenderWidgetHostHWND' in buf.value or 'Chrome' in buf.value:
            children.append(int(ch))
        return True

    try:
        u32.EnumChildWindows(int(hwnd), _cb, 0)
        for ch in children[:6]:
            u32.SendMessageTimeoutW(ch, WM_GETOBJECT, 0, OBJID_CLIENT, SMTO_ABORTIFHUNG, 250, ctypes.byref(res))
    except Exception:
        pass


def is_point_hitting_hwnd(x: int, y: int, target_hwnd: int) -> bool:
    """True when Win32 `WindowFromPoint(x, y)` resolves to `target_hwnd` (not an overlay widget)."""
    if os.name != 'nt' or not target_hwnd:
        return True
    try:
        u32 = ctypes.windll.user32
        wfp = int(u32.WindowFromPoint(wt.POINT(int(x), int(y))) or 0)
        if not wfp:
            return False
        root = int(u32.GetAncestor(wfp, GA_ROOT) or wfp)
        return root == int(target_hwnd) or wfp == int(target_hwnd)
    except Exception:
        return True


def collect_topmost_overlay_rects(
    exclude_hwnd: int = 0,
    target_rect: Optional[Tuple[int, int, int, int]] = None,
) -> List[Tuple[int, int, int, int]]:
    """Collect visible `WS_EX_TOPMOST` overlay rects (buddies, K.I.T.T., dock) overlapping `target_rect`."""
    if os.name != 'nt':
        return []
    u32 = ctypes.windll.user32
    get_long = getattr(u32, 'GetWindowLongPtrW', u32.GetWindowLongW)
    ex_hwnd = int(exclude_hwnd or 0)
    out: List[Tuple[int, int, int, int]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(hwnd: int, _lp: int) -> bool:
        ih = int(hwnd)
        if ih == ex_hwnd or not u32.IsWindowVisible(ih) or u32.IsIconic(ih):
            return True
        exstyle = int(get_long(ih, GWL_EXSTYLE) or 0)
        if not (exstyle & WS_EX_TOPMOST):
            return True
        rc = wt.RECT()
        if not u32.GetWindowRect(ih, ctypes.byref(rc)):
            return True
        r = (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom))
        w, h = r[2] - r[0], r[3] - r[1]
        if w < 16 or h < 16 or (w >= 1200 and h >= 700):
            return True
        if target_rect and _rect_valid(target_rect, 1, 1):
            if r[2] <= target_rect[0] or r[0] >= target_rect[2] or r[3] <= target_rect[1] or r[1] >= target_rect[3]:
                return True
        out.append(r)
        return True

    try:
        u32.EnumWindows(_cb, 0)
    except Exception:
        pass
    return out


def pick_safe_click_point(
    input_rect: Tuple[int, int, int, int],
    target_hwnd: int = 0,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    point_checker: Optional[Callable[[int, int], bool]] = None,
) -> Tuple[int, int, bool]:
    """Choose an unoccluded `(x, y, occluded)` point strictly inside `input_rect`."""
    x1, y1, x2, y2 = (int(input_rect[0]), int(input_rect[1]), int(input_rect[2]), int(input_rect[3]))
    w = max(1, x2 - x1)
    h = max(1, y2 - y1)
    pad_x = min(22, max(6, w // 10))
    pad_y = min(10, max(4, h // 5))
    inner_x1, inner_x2 = x1 + pad_x, max(x1 + pad_x, x2 - pad_x)
    inner_y1, inner_y2 = y1 + pad_y, max(y1 + pad_y, y2 - pad_y)

    x_fracs = (0.28, 0.50, 0.16, 0.72, 0.38, 0.62, 0.85, 0.08, 0.92)
    y_fracs = (0.45, 0.65, 0.28)
    excl = [tuple(int(v) for v in r) for r in (exclude_rects or ()) if _rect_valid(r, 1, 1)]
    chk = point_checker or ((lambda px, py: is_point_hitting_hwnd(px, py, target_hwnd)) if target_hwnd else None)

    for yf in y_fracs:
        py = int(inner_y1 + (inner_y2 - inner_y1) * yf)
        for xf in x_fracs:
            px = int(inner_x1 + (inner_x2 - inner_x1) * xf)
            if any(_point_in_rect(px, py, er, pad=2) for er in excl):
                continue
            if chk is not None and not chk(px, py):
                continue
            return (px, py, False)

    # All grid points occluded: return safe interior point and signal `occluded=True`
    fx = int(inner_x1 + (inner_x2 - inner_x1) * 0.28)
    fy = int(inner_y1 + (inner_y2 - inner_y1) * 0.45)
    return (fx, fy, True)


def score_composer_candidate(
    name: str,
    rect: Tuple[int, int, int, int],
    win_rect: Optional[Tuple[int, int, int, int]] = None,
    focusable: bool = True,
    offscreen: bool = False,
    has_text_or_value: bool = False,
    sibling_button_names: Sequence[str] = (),
) -> float:
    """Deterministic score for ranking UIA input candidates; returns <0 to reject."""
    if offscreen or not _rect_valid(rect, min_w=100, min_h=16):
        return -1.0
    x1, y1, x2, y2 = (int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]))
    w, h = x2 - x1, y2 - y1
    if h > 460:
        return -1.0
    low = (name or '').strip().lower()
    if win_rect and _rect_valid(win_rect, 100, 100):
        wl, wt_, wr, wb = (int(win_rect[0]), int(win_rect[1]), int(win_rect[2]), int(win_rect[3]))
        if x2 <= wl or x1 >= wr or y2 <= wt_ or y1 >= wb:
            return -1.0
        # Reject tiny titlebar search/dropdown controls unless explicitly named as message input
        if (y1 - wt_) < 44 and h <= 36 and 'message' not in low and 'ask' not in low and 'chat' not in low:
            return -1.0

    score = 0.0
    if low == 'message input':
        score += 1200.0
    elif any(h_str in low for h_str in _INPUT_NAME_HINTS):
        score += 600.0
    elif any(bad in low for bad in ('search', 'filter', 'find', 'поиск', 'фильтр')):
        score -= 350.0

    if focusable:
        score += 200.0
    if has_text_or_value:
        score += 120.0
    score += min(w, 900) * 0.25
    if 24 <= h <= 220:
        score += 60.0

    sib_low = ' | '.join(str(s or '').lower() for s in sibling_button_names)
    if sib_low:
        matched_groups = sum(
            1 for pats in _COMPOSER_BTN_PATTERNS.values() if any(p in sib_low for p in pats)
        )
        score += matched_groups * 90.0
    return score


def classify_composer_buttons(buttons: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Map discovered composer button dicts by semantic role (`send`, `model`, `permissions`, etc.)."""
    out: Dict[str, Dict[str, Any]] = {}
    for btn in buttons:
        nm = str(btn.get('name') or '').strip().lower()
        if not nm:
            continue
        for role, pats in _COMPOSER_BTN_PATTERNS.items():
            if role in out:
                continue
            if any(p in nm for p in pats):
                out[role] = dict(btn)
                break
    return out


def _el_rect(el: Any) -> Optional[Tuple[int, int, int, int]]:
    try:
        rc = el.CurrentBoundingRectangle
        r = (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom))
        return r if _rect_valid(r, 1, 1) else None
    except Exception:
        return None


def _collect_nearby_buttons(
    uia: Any, uia_mod: Any, el: Any, input_rect: Tuple[int, int, int, int],
) -> List[Dict[str, Any]]:
    """Collect buttons inside the parent container within the composer band around `input_rect`."""
    out: List[Dict[str, Any]] = []
    try:
        parent = uia.ControlViewWalker.GetParentElement(el)
        if not parent:
            return out
        c_btn = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_ButtonControlTypeId)
        barr = parent.FindAll(uia_mod.TreeScope_Descendants, c_btn)
        ix1, iy1, ix2, iy2 = input_rect
        for j in range(barr.Length):
            be = barr.GetElement(j)
            brc = _el_rect(be)
            if not brc:
                continue
            # Within horizontal span (+-48px) and vertical composer band (-36..+110px)
            if brc[2] < ix1 - 48 or brc[0] > ix2 + 48:
                continue
            if brc[1] < iy1 - 36 or brc[3] > iy2 + 110:
                continue
            out.append({
                'name': str(be.CurrentName or ''),
                'automation_id': str(be.CurrentAutomationId or ''),
                'enabled': bool(be.CurrentIsEnabled),
                'rect': brc,
                '_el': be,
            })
    except Exception:
        pass
    return out


def _strip_private_btn(btn: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in btn.items() if k != '_el'}


def _find_composer_element_comtypes(
    hwnd: int,
    win_rect: Optional[Tuple[int, int, int, int]] = None,
    include_buttons: bool = True,
    wake_retry: bool = True,
) -> Tuple[Any, Optional[Dict[str, Any]]]:
    """Query `IUIAutomation` directly for the live chat composer inside `hwnd`."""
    uia, uia_mod = _get_uia_client()
    if uia is None or uia_mod is None or not hwnd:
        return (None, None)
    t0 = time.perf_counter()

    def _run_pass() -> Tuple[Any, Optional[Dict[str, Any]]]:
        root = uia.ElementFromHandle(int(hwnd))
        if not root:
            return (None, None)
        c_cb = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_ComboBoxControlTypeId)
        c_ed = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_EditControlTypeId)
        arr = root.FindAll(uia_mod.TreeScope_Descendants, uia.CreateOrCondition(c_cb, c_ed))

        best_el = None
        best_score = -1.0
        best_meta: Optional[Dict[str, Any]] = None
        for i in range(arr.Length if arr else 0):
            el = arr.GetElement(i)
            rc = _el_rect(el)
            if not rc:
                continue
            nm = str(el.CurrentName or '')
            offscreen = bool(el.CurrentIsOffscreen)
            focusable = bool(el.CurrentIsKeyboardFocusable)
            has_pat = False
            try:
                has_pat = bool(
                    el.GetCurrentPattern(uia_mod.UIA_ValuePatternId)
                    or el.GetCurrentPattern(uia_mod.UIA_TextPatternId)
                )
            except Exception:
                pass
            prelim = score_composer_candidate(nm, rc, win_rect, focusable=focusable, offscreen=offscreen, has_text_or_value=has_pat)
            if prelim < 0:
                continue
            btns = _collect_nearby_buttons(uia, uia_mod, el, rc) if include_buttons else []
            sc = score_composer_candidate(
                nm, rc, win_rect,
                focusable=focusable,
                offscreen=offscreen,
                has_text_or_value=has_pat,
                sibling_button_names=[b['name'] for b in btns],
            )
            if sc > best_score:
                best_score = sc
                best_el = el
                best_meta = {
                    'input_rect': rc,
                    'input_name': nm,
                    'has_focus': bool(el.CurrentHasKeyboardFocus),
                    'score': round(sc, 1),
                    '_buttons': btns,
                }
        return (best_el, best_meta)

    try:
        el, meta = _run_pass()
        if el is None and wake_retry:
            wake_chromium_accessibility(int(hwnd))
            try:
                root = uia.ElementFromHandle(int(hwnd))
                if root:
                    root.FindFirst(uia_mod.TreeScope_Descendants, uia.CreateTrueCondition())
            except Exception:
                pass
            time.sleep(0.22)
            el, meta = _run_pass()
    except Exception:
        return (None, None)

    if el is None or meta is None:
        return (None, None)

    raw_btns = meta.pop('_buttons', [])
    pub_btns = [_strip_private_btn(b) for b in raw_btns]
    input_rect = meta['input_rect']
    pill_rects = [input_rect] + [b['rect'] for b in pub_btns]
    pill_rect = _union_rects(pill_rects) or input_rect
    # Pad pill slightly to cover rounded composer border
    pill_rect = (pill_rect[0] - 6, pill_rect[1] - 6, pill_rect[2] + 6, pill_rect[3] + 6)

    meta.update({
        'ok': True,
        'source': 'uia',
        'hwnd': int(hwnd),
        'pill_rect': pill_rect,
        'buttons': classify_composer_buttons(pub_btns),
        'all_composer_buttons': pub_btns,
        'elapsed_ms': round((time.perf_counter() - t0) * 1000.0, 1),
    })
    return (el, meta)


def _elements_same(uia: Any, a: Any, b: Any) -> bool:
    if a is None or b is None:
        return False
    try:
        return bool(uia.CompareElements(a, b))
    except Exception:
        return False


def _is_focus_inside_composer(uia: Any, target_el: Any, input_rect: Tuple[int, int, int, int]) -> bool:
    try:
        if bool(target_el.CurrentHasKeyboardFocus):
            return True
    except Exception:
        pass
    try:
        fe = uia.GetFocusedElement()
        if fe is None:
            return False
        if _elements_same(uia, fe, target_el):
            return True
        if (str(fe.CurrentName or '').strip().lower() == 'message input'):
            return True
        frc = _el_rect(fe)
        if frc and _point_in_rect((frc[0] + frc[2]) // 2, (frc[1] + frc[3]) // 2, input_rect, pad=4):
            return True
    except Exception:
        pass
    return False


def _powershell_uia_query(
    hwnd: int,
    win_rect: Optional[Tuple[int, int, int, int]] = None,
    do_focus: bool = False,
    wake_retry: bool = True,
) -> Optional[Dict[str, Any]]:
    """Zero-dependency Windows `.NET UIAutomationClient` fallback when `comtypes` is absent (e.g. worker node)."""
    if os.name != 'nt' or not hwnd:
        return None
    t0 = time.perf_counter()
    ps_code = (
        "Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;"
        f"$root=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{int(hwnd)});"
        "if(-not $root){exit 0};"
        "$c1=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::ComboBox);"
        "$c2=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Edit);"
        "$cond=New-Object System.Windows.Automation.OrCondition($c1,$c2);"
        "$arr=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$cond);"
        + (
            "if($arr.Count -eq 0){"
            "$null=$root.FindFirst([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition);"
            "Start-Sleep -Milliseconds 220;"
            "$arr=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$cond);};"
            if wake_retry else ""
        )
        + "$best=$null;$bestSc=-1;"
        "foreach($e in $arr){"
        "$r=$e.Current.BoundingRectangle;if($r.IsEmpty -or $r.Width -lt 100 -or $r.Height -lt 16 -or $r.Height -gt 460){continue};"
        "$nm=[string]$e.Current.Name;$low=$nm.ToLower();$sc=0;"
        "if($low -eq 'message input'){$sc+=1200}elseif($low -match 'message|ask anything|prompt|chat input|composer'){$sc+=600};"
        "if($e.Current.IsKeyboardFocusable){$sc+=200};$sc+=[Math]::Min($r.Width,900)*0.25;"
        "if($sc -gt $bestSc){$bestSc=$sc;$best=$e}};"
        "if(-not $best){exit 0};"
        "$foc=$false;"
        + (
            "try{$best.SetFocus();Start-Sleep -Milliseconds 25;$foc=[bool]$best.Current.HasKeyboardFocus}catch{};"
            if do_focus else "$foc=[bool]$best.Current.HasKeyboardFocus;"
        )
        + "$r=$best.Current.BoundingRectangle;$btns=@();"
        "$par=[System.Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($best);"
        "if($par){"
        "$bc=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Button);"
        "foreach($b in $par.FindAll([System.Windows.Automation.TreeScope]::Descendants,$bc)){"
        "$br=$b.Current.BoundingRectangle;if($br.IsEmpty){continue};"
        "if($br.Right -lt ($r.Left-48) -or $br.Left -gt ($r.Right+48)){continue};"
        "if($br.Top -lt ($r.Top-36) -or $br.Bottom -gt ($r.Bottom+110)){continue};"
        "$btns+=@{name=[string]$b.Current.Name;enabled=[bool]$b.Current.IsEnabled;rect=@([int]$br.Left,[int]$br.Top,[int]$br.Right,[int]$br.Bottom)}}};"
        "@{name=[string]$best.Current.Name;focused=$foc;score=[Math]::Round($bestSc,1);"
        "input_rect=@([int]$r.Left,[int]$r.Top,[int]$r.Right,[int]$r.Bottom);buttons=$btns}|ConvertTo-Json -Depth 5 -Compress"
    )
    try:
        cf = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        proc = subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-Command', ps_code],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3.5, creationflags=cf,
        )
        raw = (proc.stdout or '').strip()
        if not raw or not raw.startswith('{'):
            return None
        data = json.loads(raw)
        ir = tuple(int(v) for v in data['input_rect'])
        if not _rect_valid(ir, 100, 16):
            return None
        raw_btns = data.get('buttons') or []
        if isinstance(raw_btns, dict):
            raw_btns = [raw_btns]
        pub_btns = [
            {'name': str(b.get('name') or ''), 'enabled': bool(b.get('enabled', True)), 'rect': tuple(int(v) for v in b['rect'])}
            for b in raw_btns if isinstance(b, dict) and _rect_valid(b.get('rect'), 4, 4)
        ]
        pill_rect = _union_rects([ir] + [b['rect'] for b in pub_btns]) or ir
        pill_rect = (pill_rect[0] - 6, pill_rect[1] - 6, pill_rect[2] + 6, pill_rect[3] + 6)
        return {
            'ok': True,
            'source': 'uia_ps',
            'hwnd': int(hwnd),
            'input_rect': ir,
            'pill_rect': pill_rect,
            'input_name': str(data.get('name') or ''),
            'has_focus': bool(data.get('focused')),
            'focused_via_uia': bool(data.get('focused')),
            'score': float(data.get('score') or 0.0),
            'buttons': classify_composer_buttons(pub_btns),
            'all_composer_buttons': pub_btns,
            'elapsed_ms': round((time.perf_counter() - t0) * 1000.0, 1),
        }
    except Exception:
        return None


def clear_uia_cache() -> None:
    with _UIA_CACHE_LOCK:
        _UIA_GEOM_CACHE.clear()


def locate_composer_uia(
    hwnd: int,
    rect: Optional[Tuple[int, int, int, int]] = None,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    include_buttons: bool = True,
    use_cache: bool = True,
    cache_ttl: float = 1.5,
    wake_retry: bool = True,
) -> Optional[Dict[str, Any]]:
    """Return live UIA geometry (`input_rect`, `pill_rect`, `click_point`, `buttons`) for `hwnd`."""
    if os.name != 'nt' or not hwnd:
        return None
    ihwnd = int(hwnd)
    rkey = tuple(int(v) for v in rect) if rect and len(rect) == 4 else (0, 0, 0, 0)
    ckey = (ihwnd, rkey)
    now = time.monotonic()

    meta: Optional[Dict[str, Any]] = None
    if use_cache:
        with _UIA_CACHE_LOCK:
            cached = _UIA_GEOM_CACHE.get(ckey)
            if cached is not None and now < cached[0]:
                meta = dict(cached[1]) if cached[1] is not None else None
                if cached[1] is None:
                    return None

    if meta is None:
        uia_ok = _get_uia_client()[0] is not None
        if uia_ok:
            _el, meta = _find_composer_element_comtypes(
                ihwnd, win_rect=rect, include_buttons=include_buttons, wake_retry=wake_retry,
            )
        else:
            meta = _powershell_uia_query(ihwnd, win_rect=rect, do_focus=False, wake_retry=wake_retry)
        with _UIA_CACHE_LOCK:
            if len(_UIA_GEOM_CACHE) >= 32:
                _UIA_GEOM_CACHE.clear()
            _UIA_GEOM_CACHE[ckey] = (now + (float(cache_ttl) if meta else 0.4), dict(meta) if meta else None)

    if meta is None:
        return None

    cx, cy, occluded = pick_safe_click_point(
        meta['input_rect'], target_hwnd=ihwnd, exclude_rects=exclude_rects,
    )
    out = dict(meta)
    out['click_point'] = (cx, cy)
    out['occluded'] = occluded
    return out


def focus_composer_uia(
    hwnd: int,
    rect: Optional[Tuple[int, int, int, int]] = None,
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    wake_retry: bool = True,
) -> Optional[Dict[str, Any]]:
    """Locate composer via UIA, call native `SetFocus()`, verify focus, and return geometry + click point."""
    if os.name != 'nt' or not hwnd:
        return None
    ihwnd = int(hwnd)
    uia, _uia_mod = _get_uia_client()
    if uia is None:
        meta = _powershell_uia_query(ihwnd, win_rect=rect, do_focus=True, wake_retry=wake_retry)
        if meta is None:
            return None
        cx, cy, occluded = pick_safe_click_point(
            meta['input_rect'], target_hwnd=ihwnd, exclude_rects=exclude_rects,
        )
        meta['click_point'] = (cx, cy)
        meta['occluded'] = occluded
        rkey = tuple(int(v) for v in rect) if rect and len(rect) == 4 else (0, 0, 0, 0)
        with _UIA_CACHE_LOCK:
            _UIA_GEOM_CACHE[(ihwnd, rkey)] = (time.monotonic() + 1.5, dict(meta))
        return meta
    el, meta = _find_composer_element_comtypes(ihwnd, win_rect=rect, include_buttons=True, wake_retry=wake_retry)
    if el is None or meta is None:
        return None

    focused_via_uia = False
    try:
        el.SetFocus()
        time.sleep(0.025)
        focused_via_uia = _is_focus_inside_composer(uia, el, meta['input_rect'])
    except Exception:
        focused_via_uia = False

    cx, cy, occluded = pick_safe_click_point(
        meta['input_rect'], target_hwnd=ihwnd, exclude_rects=exclude_rects,
    )
    meta['click_point'] = (cx, cy)
    meta['occluded'] = occluded
    meta['focused_via_uia'] = focused_via_uia
    # Refresh cache with latest live geometry
    rkey = tuple(int(v) for v in rect) if rect and len(rect) == 4 else (0, 0, 0, 0)
    with _UIA_CACHE_LOCK:
        _UIA_GEOM_CACHE[(ihwnd, rkey)] = (time.monotonic() + 1.5, dict(meta))
    return meta


def find_uia_button(
    hwnd: int,
    name_patterns: Sequence[str],
    scope: str = 'composer',
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
) -> Optional[Dict[str, Any]]:
    """Locate a button in `Antigravity.exe` by substring pattern(s), independent of screen position."""
    if os.name != 'nt' or not hwnd or not name_patterns:
        return None
    pats = [str(p).strip().lower() for p in name_patterns if str(p).strip()]
    if not pats:
        return None
    uia, uia_mod = _get_uia_client()
    if uia is None or uia_mod is None:
        return None

    ihwnd = int(hwnd)
    candidates: List[Dict[str, Any]] = []
    if scope == 'composer':
        el, meta = _find_composer_element_comtypes(ihwnd, include_buttons=True, wake_retry=True)
        if el is not None and meta is not None:
            candidates = _collect_nearby_buttons(uia, uia_mod, el, meta['input_rect'])
    if not candidates:
        try:
            root = uia.ElementFromHandle(ihwnd)
            c_btn = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_ButtonControlTypeId)
            barr = root.FindAll(uia_mod.TreeScope_Descendants, c_btn)
            for j in range(barr.Length if barr else 0):
                be = barr.GetElement(j)
                brc = _el_rect(be)
                if not brc or bool(be.CurrentIsOffscreen):
                    continue
                candidates.append({
                    'name': str(be.CurrentName or ''),
                    'automation_id': str(be.CurrentAutomationId or ''),
                    'enabled': bool(be.CurrentIsEnabled),
                    'rect': brc,
                    '_el': be,
                })
        except Exception:
            return None

    for pat in pats:
        for b in candidates:
            nm = str(b.get('name') or '').lower()
            if pat in nm and b.get('enabled', True):
                cx, cy, occ = pick_safe_click_point(b['rect'], target_hwnd=ihwnd, exclude_rects=exclude_rects)
                res = _strip_private_btn(b)
                res['click_point'] = (cx, cy)
                res['occluded'] = occ
                return res
    return None


def invoke_uia_button(
    hwnd: int,
    name_patterns: Sequence[str],
    scope: str = 'composer',
    exclude_rects: Optional[Sequence[Tuple[int, int, int, int]]] = None,
    allow_click_fallback: bool = True,
    click_runner: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    """Activate any Antigravity UI button via UIA Invoke/ExpandCollapse or unoccluded click fallback."""
    if os.name != 'nt' or not hwnd:
        return {'ok': False, 'error': 'unsupported_or_invalid_hwnd'}
    pats = [str(p).strip().lower() for p in name_patterns if str(p).strip()]
    uia, uia_mod = _get_uia_client()
    if uia is None or uia_mod is None or not pats:
        return {'ok': False, 'error': 'uia_unavailable'}

    ihwnd = int(hwnd)
    el_found = None
    btn_rect: Optional[Tuple[int, int, int, int]] = None
    btn_name = ''
    try:
        search_root = None
        if scope == 'composer':
            comp_el, _m = _find_composer_element_comtypes(ihwnd, include_buttons=False, wake_retry=True)
            if comp_el is not None:
                search_root = uia.ControlViewWalker.GetParentElement(comp_el)
        if search_root is None:
            search_root = uia.ElementFromHandle(ihwnd)
        c_btn = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_ButtonControlTypeId)
        barr = search_root.FindAll(uia_mod.TreeScope_Descendants, c_btn)
        for pat in pats:
            for j in range(barr.Length if barr else 0):
                be = barr.GetElement(j)
                nm = str(be.CurrentName or '')
                if pat in nm.lower() and bool(be.CurrentIsEnabled) and not bool(be.CurrentIsOffscreen):
                    rc = _el_rect(be)
                    if rc:
                        el_found, btn_rect, btn_name = be, rc, nm
                        break
            if el_found is not None:
                break
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}

    if el_found is None or btn_rect is None:
        return {'ok': False, 'error': 'button_not_found'}

    # 1. Try native UIA InvokePattern (works even when widgets overlap the button!)
    try:
        inv = el_found.GetCurrentPattern(uia_mod.UIA_InvokePatternId)
        if inv:
            inv.QueryInterface(uia_mod.IUIAutomationInvokePattern).Invoke()
            return {'ok': True, 'method': 'uia_invoke', 'name': btn_name, 'rect': btn_rect}
    except Exception:
        pass
    # 2. Try native UIA ExpandCollapsePattern (for dropdowns like Select model / Permissions / Add Context)
    try:
        exp = el_found.GetCurrentPattern(uia_mod.UIA_ExpandCollapsePatternId)
        if exp:
            exp.QueryInterface(uia_mod.IUIAutomationExpandCollapsePattern).Expand()
            return {'ok': True, 'method': 'uia_expand', 'name': btn_name, 'rect': btn_rect}
    except Exception:
        pass
    # 3. Unoccluded coordinate click fallback
    if allow_click_fallback:
        cx, cy, occ = pick_safe_click_point(btn_rect, target_hwnd=ihwnd, exclude_rects=exclude_rects)
        if not occ and click_runner is not None:
            click_runner(cx, cy)
            return {'ok': True, 'method': 'uia_click', 'name': btn_name, 'rect': btn_rect, 'click_point': (cx, cy)}
        return {'ok': False, 'error': 'occluded_or_no_click_runner', 'name': btn_name, 'rect': btn_rect, 'click_point': (cx, cy)}
    return {'ok': False, 'error': 'no_pattern_and_click_disabled', 'name': btn_name, 'rect': btn_rect}


def _iter_antigravity_hwnds(preferred_hwnd: int = 0) -> List[int]:
    """Return candidate top-level `Antigravity.exe` window handles, preferred first."""
    if os.name != 'nt':
        return []
    out: List[int] = []
    u32 = ctypes.windll.user32
    if preferred_hwnd and u32.IsWindow(int(preferred_hwnd)):
        out.append(int(preferred_hwnd))
    try:
        from organs.ide_bridge.agy_window_bridge import enumerate_candidate_windows

        for w in enumerate_candidate_windows():
            if str(w.get('exe_name') or '').lower() == 'antigravity.exe':
                ih = int(w.get('hwnd') or 0)
                if ih and ih not in out:
                    out.append(ih)
    except Exception:
        pass
    return out


def _get_uia_value(el: Any, uia_mod: Any) -> str:
    try:
        vp = el.GetCurrentPattern(uia_mod.UIA_ValuePatternId)
        if vp:
            return str(vp.QueryInterface(uia_mod.IUIAutomationValuePattern).CurrentValue or '')
    except Exception:
        pass
    return ''


def _invoke_uia_element(el: Any, uia_mod: Any) -> bool:
    try:
        inv = el.GetCurrentPattern(uia_mod.UIA_InvokePatternId)
        if inv:
            inv.QueryInterface(uia_mod.IUIAutomationInvokePattern).Invoke()
            return True
    except Exception:
        pass
    return False


def _expand_uia_element(el: Any, uia_mod: Any) -> bool:
    """Expand a collapsible sidebar group (`ExpandCollapsePattern`) without moving the mouse."""
    try:
        exp = el.GetCurrentPattern(uia_mod.UIA_ExpandCollapsePatternId)
        if exp:
            ep = exp.QueryInterface(uia_mod.IUIAutomationExpandCollapsePattern)
            try:
                # 0=Collapsed, 1=Expanded, 2=PartiallyExpanded, 3=LeafNode
                if int(ep.CurrentExpandCollapseState) != 1:
                    ep.Expand()
                    return True
            except Exception:
                ep.Expand()
                return True
    except Exception:
        pass
    if _invoke_uia_element(el, uia_mod):
        return True
    try:
        leg = el.GetCurrentPattern(uia_mod.UIA_LegacyIAccessiblePatternId)
        if leg:
            leg.QueryInterface(uia_mod.IUIAutomationLegacyIAccessiblePattern).DoDefaultAction()
            return True
    except Exception:
        pass
    return False


def navigate_to_conversation_uia(
    conv_id: str,
    project_id: str = '',
    title: str = '',
    hwnd: int = 0,
    timeout_sec: float = 4.5,
    poll_sec: float = 0.32,
) -> Dict[str, Any]:
    """Switch the active Antigravity Hub UI view into `conv_id` via native UIA Hyperlink Invoke.

    Automatically expands a collapsed sidebar or collapsed project group (`?project=<project_id>`)
    when needed, without moving the user's mouse cursor or stealing keyboard input.
    """
    cid = str(conv_id or '').strip()
    pid = str(project_id or '').strip()
    ttl = str(title or '').strip()
    if not cid and not ttl:
        return {'ok': False, 'switched_ui': False, 'error': 'empty_conversation_id'}
    if os.name != 'nt':
        return {'ok': False, 'switched_ui': False, 'error': 'unsupported_os'}

    uia, uia_mod = _get_uia_client()
    if uia is None or uia_mod is None:
        return {'ok': False, 'switched_ui': False, 'error': 'uia_unavailable'}

    hwnds = _iter_antigravity_hwnds(preferred_hwnd=hwnd)
    if not hwnds:
        return {'ok': False, 'switched_ui': False, 'error': 'antigravity_window_not_found'}

    deadline = time.monotonic() + max(0.2, float(timeout_sec))
    expanded_sidebar: set[int] = set()
    expanded_projects: set[Tuple[int, str]] = set()
    attempt = 0

    while True:
        attempt += 1
        for ihwnd in hwnds:
            wake_chromium_accessibility(ihwnd)
            try:
                root = uia.ElementFromHandle(int(ihwnd))
                c_link = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, 50005)  # Hyperlink
                larr = root.FindAll(uia_mod.TreeScope_Descendants, c_link)
            except Exception:
                continue

            lcnt = larr.Length if larr else 0
            project_plus_rect: Optional[Tuple[int, int, int, int]] = None
            saw_sidebar_links = False

            for i in range(lcnt):
                try:
                    el = larr.GetElement(i)
                    nm = str(el.CurrentName or '').strip()
                    href = _get_uia_value(el, uia_mod)
                except Exception:
                    continue
                if (
                    nm in ('New Conversation', 'Новый разговор')
                    or '/customizations' in href
                    or '?project=' in href
                ):
                    saw_sidebar_links = True
                if (
                    pid
                    and f'project={pid}' in href
                    and (
                        'New Conversation' in nm
                        or 'Новый разговор' in nm
                    )
                ):
                    project_plus_rect = _el_rect(el)

                matched = False
                if cid and (f'/c/{cid}' in href or f'conversation://{cid}' in href):
                    matched = True
                elif ttl and len(ttl) >= 8 and nm == ttl and ('/c/' in href or not href):
                    matched = True

                if matched:
                    if _invoke_uia_element(el, uia_mod):
                        return {
                            'ok': True,
                            'switched_ui': True,
                            'method': 'uia_hyperlink_invoke',
                            'hwnd': ihwnd,
                            'conversation_id': cid,
                            'name': nm,
                            'href': href,
                            'attempts': attempt,
                        }

            # If sidebar itself is collapsed, try toggling it once.
            if not saw_sidebar_links and ihwnd not in expanded_sidebar:
                expanded_sidebar.add(ihwnd)
                invoke_uia_button(
                    ihwnd,
                    (
                        'toggle sidebar',
                        'open sidebar',
                        'show sidebar',
                        'sidebar',
                        'показать или скрыть боковую панель',
                        'боковую панель',
                    ),
                    scope='window',
                    allow_click_fallback=False,
                )

            # If project row is visible in sidebar (`?project=<pid>`) but collapsed, expand that project row once.
            if pid and project_plus_rect and (ihwnd, pid) not in expanded_projects:
                expanded_projects.add((ihwnd, pid))
                pl_cy = (project_plus_rect[1] + project_plus_rect[3]) // 2
                try:
                    c_btn = uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, uia_mod.UIA_ButtonControlTypeId)
                    barr = root.FindAll(uia_mod.TreeScope_Descendants, c_btn)
                    for j in range(barr.Length if barr else 0):
                        be = barr.GetElement(j)
                        brc = _el_rect(be)
                        if not brc:
                            continue
                        b_cy = (brc[1] + brc[3]) // 2
                        if abs(b_cy - pl_cy) <= 18 and brc[0] < (project_plus_rect[0] - 40):
                            _expand_uia_element(be, uia_mod)
                            break
                except Exception:
                    pass

        if time.monotonic() >= deadline:
            break
        time.sleep(max(0.1, float(poll_sec)))

    return {
        'ok': False,
        'switched_ui': False,
        'error': 'conversation_link_not_found_in_sidebar',
        'conversation_id': cid,
        'attempts': attempt,
    }


def _cli_main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description='Antigravity UIA Locator & Conversation Switcher')
    ap.add_argument('--navigate-conv', default='', help='Target conversation UUID to open in Antigravity UI')
    ap.add_argument('--project-id', default='', help='Optional project UUID to auto-expand in sidebar')
    ap.add_argument('--title', default='', help='Optional conversation title fallback')
    ap.add_argument('--hwnd', type=int, default=0)
    ap.add_argument('--timeout', type=float, default=5.0)
    ap.add_argument('--delay', type=float, default=0.0, help='Optional initial delay before UIA switch')
    ns = ap.parse_args()
    if ns.delay > 0:
        time.sleep(min(10.0, float(ns.delay)))
    if ns.navigate_conv or ns.title:
        res = navigate_to_conversation_uia(
            conv_id=ns.navigate_conv,
            project_id=ns.project_id,
            title=ns.title,
            hwnd=ns.hwnd,
            timeout_sec=ns.timeout,
        )
        print(json.dumps(res, ensure_ascii=False))
        return 0 if res.get('ok') else 1
    return 0


if __name__ == '__main__':
    raise SystemExit(_cli_main())
