"""Win32 monitor geometry helper (extracted standalone from open-source host)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from typing import List, Tuple


def get_all_monitors() -> List[Tuple[int, int, int, int]]:
    """Return sorted list of (left, top, right, bottom) monitor rects."""
    monitors: List[Tuple[int, int, int, int]] = []
    if os.name == 'nt':
        try:
            def callback(_hmon, _hdc, lprc, _data):
                r = lprc.contents
                monitors.append((int(r.left), int(r.top), int(r.right), int(r.bottom)))
                return True

            proc = ctypes.WINFUNCTYPE(
                ctypes.c_bool, wintypes.HMONITOR, wintypes.HDC,
                ctypes.POINTER(wintypes.RECT), wintypes.LPARAM,
            )
            ctypes.windll.user32.EnumDisplayMonitors(None, None, proc(callback), 0)
        except Exception:
            pass
    if not monitors:
        monitors.append((0, 0, 1920, 1080))
    monitors.sort(key=lambda m: m[0])
    return monitors


def pick_monitor(
    monitors: List[Tuple[int, int, int, int]],
    mode: str = 'primary',
    ide_rect: Tuple[int, int, int, int] | None = None,
) -> Tuple[int, int, int, int]:
    """Select target monitor: 'primary' (contains 0,0), 'ide' (contains Antigravity center), or 'left'."""
    if not monitors:
        return (0, 0, 1920, 1080)
    if mode == 'left':
        return monitors[0]
    if mode == 'ide' and ide_rect is not None:
        cx = (ide_rect[0] + ide_rect[2]) // 2
        cy = (ide_rect[1] + ide_rect[3]) // 2
        for m in monitors:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m
    for m in monitors:
        if m[0] <= 0 < m[2] and m[1] <= 0 < m[3]:
            return m
    return monitors[0]
