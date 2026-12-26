"""Typing-speed sensor (CPS only, zero text capture), ride bounds & --replace helper."""
from __future__ import annotations

from collections import deque
import ctypes
import ctypes.wintypes as wt
import json
import os
from pathlib import Path
import time
from typing import Callable, Deque, Dict, List, Optional, Tuple

from organs.ide_bridge.agy_window_bridge import _clamp_rect_to_monitors

WM_CLOSE = 0x0010
SYNCHRONIZE = 0x00100000
TYPING_VKS: Tuple[int, ...] = (0x20, *range(0x30, 0x5B), *range(0xBA, 0xE0))


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', wt.UINT), ('dwTime', wt.DWORD)]


_U32_GET_ASYNC_KEY_STATE = ctypes.windll.user32.GetAsyncKeyState if os.name == 'nt' else None
_U32_GET_LAST_INPUT_INFO = ctypes.windll.user32.GetLastInputInfo if os.name == 'nt' else None


def _get_last_input_tick() -> Optional[int]:
    if _U32_GET_LAST_INPUT_INFO is None:
        return None
    lii = _LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
    if _U32_GET_LAST_INPUT_INFO(ctypes.byref(lii)):
        return int(lii.dwTime)
    return None


def _win_key_down(vk: int) -> bool:
    if _U32_GET_ASYNC_KEY_STATE is None:
        return False
    return bool(_U32_GET_ASYNC_KEY_STATE(int(vk)) & 0x8000)


class TypingSpeedSensor:
    """Measures typing tempo (CPS over sliding 1.4s window) ONLY while Antigravity is foreground.

    Privacy invariant: NEVER records key codes, characters, strings, or keystroke sequence —
    only monotonic float timestamps of rising edges to compute CPS.
    """

    def __init__(
        self,
        window_sec: float = 1.4,
        key_down_fn: Optional[Callable[[int], bool]] = None,
    ) -> None:
        self.window_sec = max(0.4, float(window_sec))
        self._use_win_idle_guard = (key_down_fn is None and os.name == 'nt')
        self._key_down = key_down_fn or _win_key_down
        self._prev_down: Dict[int, bool] = {}
        self._last_input_tick: Optional[int] = None
        self._edges: Deque[float] = deque()
        self.last_edge_ts: float = 0.0

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_sec
        while self._edges and self._edges[0] < cutoff:
            self._edges.popleft()

    def sample(self, is_fg: bool, now: Optional[float] = None) -> float:
        t = time.monotonic() if now is None else float(now)
        if not is_fg:
            self._prev_down.clear()
            self._last_input_tick = None
            self._prune(t)
            return self.cps(t)
        if self._use_win_idle_guard:
            cur_tick = _get_last_input_tick()
            if (
                cur_tick is not None
                and cur_tick == self._last_input_tick
                and not any(self._prev_down.values())
            ):
                self._prune(t)
                return len(self._edges) / self.window_sec
            self._last_input_tick = cur_tick
        for vk in TYPING_VKS:
            down = bool(self._key_down(vk))
            was = self._prev_down.get(vk, False)
            if down and not was:
                self._edges.append(t)
                self.last_edge_ts = t
            self._prev_down[vk] = down
        self._prune(t)
        return len(self._edges) / self.window_sec

    def cps(self, now: Optional[float] = None) -> float:
        t = time.monotonic() if now is None else float(now)
        self._prune(t)
        return len(self._edges) / self.window_sec

    def idle_sec(self, now: Optional[float] = None) -> float:
        if self.last_edge_ts <= 0.0:
            return 999.0
        t = time.monotonic() if now is None else float(now)
        return max(0.0, t - self.last_edge_ts)


def compute_input_ride_bounds(
    hwnd: int,
    rect: Tuple[int, int, int, int],
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    sprite_w: int = 112,
) -> Tuple[int, int]:
    """Return `(left_x, right_x)` track bounds along Antigravity's bottom chat input strip."""
    cl, _ct, cr, _cb, mon = _clamp_rect_to_monitors(rect, monitors)
    title = ''
    if os.name == 'nt' and hwnd:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(int(hwnd), buf, 256)
        title = buf.value
    w = max(400, cr - cl)
    if ' - antigravity' in title.lower() and w >= 820:
        left_x = max(cl + 24, cr - max(460, int(w * 0.44)))
    else:
        left_x = cl + 28
    right_x = cr - int(sprite_w) - 20
    min_mon = int(mon[0]) + 8
    max_mon = max(min_mon + 40, int(mon[2]) - int(sprite_w) - 8)
    left_x = max(min_mon, min(max_mon - 40, int(left_x)))
    right_x = max(left_x + 48, min(max_mon, int(right_x)))
    return (left_x, right_x)


def compute_typing_dock_and_garage(
    dock_x: int,
    dock_y: int,
    rect: Tuple[int, int, int, int],
    monitors: Optional[List[Tuple[int, int, int, int]]] = None,
    sprite_w: int = 112,
    min_approach_px: int = 238,
) -> Tuple[Tuple[int, int], Tuple[int, int]]:
    """Return `((active_x, dock_y), (garage_x, dock_y))` for one-shot ride-up on typing.

    - `garage_x`: quiet outer corner edge out of the user's way while not typing.
    - `active_x`: parked sitting spot beside the chat input where Gobot stops & opens buttons
      (guaranteed at least `min_approach_px` inward from `garage_x` so the ride-up is crisp,
      while staying completely stationary once arrived).
    """
    cl, _ct, cr, _cb, mon = _clamp_rect_to_monitors(rect, monitors)
    min_mon = int(mon[0]) + 8
    max_mon = max(min_mon + 40, int(mon[2]) - int(sprite_w) - 8)
    win_cx = (cl + cr) // 2
    buddy_cx = int(dock_x) + int(sprite_w) // 2

    if buddy_cx >= win_cx:
        garage_x = max(min_mon, min(max_mon, cr - int(sprite_w) - 10))
        active_x = max(min_mon, min(int(dock_x), garage_x - int(min_approach_px)))
    else:
        garage_x = max(min_mon, min(max_mon, cl + 10))
        active_x = min(max_mon, max(int(dock_x), garage_x + int(min_approach_px)))
    return ((int(active_x), int(dock_y)), (int(garage_x), int(dock_y)))


def replace_running_instance(
    root_dir: Path,
    buddy_title: str,
    mutex_name: str,
    wait_sec: float = 1.6,
) -> None:
    """Gracefully stop any existing Antigravity Buddy instance before acquiring mutex."""
    quit_flag = root_dir / 'data' / 'buddies' / 'antigravity_quit.flag'
    ctrl_file = root_dir / 'data' / 'antigravity_monitor' / 'control.json'
    try:
        quit_flag.parent.mkdir(parents=True, exist_ok=True)
        quit_flag.write_text(str(time.time()), encoding='utf-8')
        ctrl_file.parent.mkdir(parents=True, exist_ok=True)
        ctrl_file.write_text(json.dumps({'command': 'quit'}), encoding='utf-8')
    except OSError:
        pass

    if os.name == 'nt':
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        my_pid = os.getpid()
        deadline = time.monotonic() + max(0.4, float(wait_sec))
        sent_wm_close = False
        t0 = time.monotonic()
        while time.monotonic() < deadline:
            hm = k32.OpenMutexW(SYNCHRONIZE, False, mutex_name)
            if not hm:
                break
            k32.CloseHandle(hm)
            if not sent_wm_close and (time.monotonic() - t0) >= 0.42:
                sent_wm_close = True

                @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
                def _cb(hwnd: int, _lp: int) -> bool:
                    pid = wt.DWORD(0)
                    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if int(pid.value) == my_pid:
                        return True
                    tbuf = ctypes.create_unicode_buffer(256)
                    u32.GetWindowTextW(hwnd, tbuf, 256)
                    cbuf = ctypes.create_unicode_buffer(128)
                    u32.GetClassNameW(hwnd, cbuf, 128)
                    ttl = tbuf.value or ''
                    cls = cbuf.value or ''
                    if ttl == buddy_title or ('Антигравик' in ttl and cls.startswith('Tk')):
                        u32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    return True

                u32.EnumWindows(_cb, 0)
            time.sleep(0.07)

    try:
        quit_flag.unlink(missing_ok=True)
        ctrl_file.unlink(missing_ok=True)
    except OSError:
        pass
