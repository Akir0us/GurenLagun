"""Independent Antigravity Desktop Buddy ('GurenLagun') for open-source standalone host.

Features:
- 8-bit / hi-bit Google x Antigravity character with articulated legs & boots (`168x168` NEAREST).
- Automatically docks beside `Antigravity.exe` when it opens/activates and sits (`sit` pose, dangling
  legs; `float` pose in FULL MAX) right beside Antigravity's chat input bar, remembering manual
  mouse-dragged offsets (`dock_anchor`, `dock_dx`, `dock_dy`) in `data/buddies/pos_antigravity.json`.
- Attached 8-bit `AntigravityQuickBar` (`WS_EX_NOACTIVATE`) toggled by `[⚡]` badge at his paws or
  LMB click on his Google `'G'` chest core: 1-click `/compact` (+ROM), `/boost` (+MAX), `/plan`,
  `/goal`, `/grill-me`, `/learn`, 0-token modes (`SOLO`, `ОТК`, `MAX`, `ECO`, `ROM`), and 8 skills.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, Optional, Tuple
from PIL import Image, ImageTk
try:
    import pystray
except ImportError:
    pystray = None  # type: ignore[assignment]

if __package__:
    from organs.autopilot.controller import (
        PRESET_MULTI_COMMANDS,
        execute_deck_action,
        get_deck_status,
    )
    from organs.host_link.host_adapter import BuddyBus, squad_slots
    from organs.host_link.host_adapter import (
        BuddyHouseClient,
        apply_control_hide,
        make_buddy_menu,
        scale_buddy_sprite,
    )
    from organs.ide_bridge.monitors import get_all_monitors
    from core import APP_ID as BUDDY_ID, APP_TITLE as BUDDY_TITLE, MUTEX_NAME
    from organs.ide_bridge.agy_window_bridge import (
        DEFAULT_DOCK_ANCHOR,
        DEFAULT_DOCK_DX,
        DEFAULT_DOCK_DY,
        compute_dock_position,
        compute_user_dock_offset,
        estimate_composer_avoid_rect,
        find_antigravity_window,
        is_antigravity_foreground,
        send_to_antigravity_input,
    )
    from organs.console.quick_bar import AntigravityQuickBar
    from organs.avatar.morph_art import MorphOverlay, compute_gobot_pos_from_bar, compute_in_place_bar_pos
    from organs.avatar.ride_controller import (
        TypingSpeedSensor,
        compute_input_ride_bounds,
        compute_typing_dock_and_garage,
        replace_running_instance,
    )
    from organs.avatar.skin_antigravity import DEFAULT_SKIN, SKINS, SPRITE_SIZE, antigravity_image
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from organs.autopilot.controller import (
        PRESET_MULTI_COMMANDS,
        execute_deck_action,
        get_deck_status,
    )
    from organs.host_link.host_adapter import BuddyBus, squad_slots
    from organs.host_link.host_adapter import (
        BuddyHouseClient,
        apply_control_hide,
        make_buddy_menu,
        scale_buddy_sprite,
    )
    from organs.ide_bridge.monitors import get_all_monitors
    from core import APP_ID as BUDDY_ID, APP_TITLE as BUDDY_TITLE, MUTEX_NAME
    from organs.ide_bridge.agy_window_bridge import (
        DEFAULT_DOCK_ANCHOR,
        DEFAULT_DOCK_DX,
        DEFAULT_DOCK_DY,
        compute_dock_position,
        compute_user_dock_offset,
        estimate_composer_avoid_rect,
        find_antigravity_window,
        is_antigravity_foreground,
        send_to_antigravity_input,
    )
    from organs.console.quick_bar import AntigravityQuickBar
    from organs.avatar.morph_art import MorphOverlay, compute_gobot_pos_from_bar, compute_in_place_bar_pos
    from organs.avatar.ride_controller import (
        TypingSpeedSensor,
        compute_input_ride_bounds,
        compute_typing_dock_and_garage,
        replace_running_instance,
    )
    from organs.avatar.skin_antigravity import (
        DEFAULT_SKIN,
        SKINS,
        SPRITE_SIZE,
        antigravity_image,
    )

TRANSPARENT = '#ff00ff'
WIN_W = SPRITE_SIZE
WIN_H = SPRITE_SIZE + 22
ROOT = Path(__file__).resolve().parents[1]
CONTROL_DATA_DIR = ROOT / 'data' / 'guren_lagun'
POS_FILE_DEFAULT = ROOT / 'data' / 'pos_guren_lagun.json'
QUIT_FLAG_DEFAULT = ROOT / 'data' / 'guren_lagun_quit.flag'


def _default_antigravity_slot(primary_monitor: Tuple[int, int, int, int]) -> Tuple[int, int]:
    slots = squad_slots(primary_monitor)
    if BUDDY_ID in slots:
        return slots[BUDDY_ID]
    left, top, right, bottom = primary_monitor
    return (max(left + 24, right - 260), max(top + 40, bottom - 260))


class AntigravityBuddyApp:
    def __init__(
        self,
        root: tk.Tk,
        data_dir: Path = CONTROL_DATA_DIR,
        pos_path: Path = POS_FILE_DEFAULT,
        demo: bool = False,
        bus_dir: Optional[Path] = None,
        follow_antigravity: bool = False,
        animations_enabled: bool = True,
        tooltips_enabled: bool = True,
        follow_ide_typing: bool = True,
    ) -> None:
        self.root = root
        self.demo = bool(demo)
        self.follow_antigravity = bool(follow_antigravity)
        self.animations_enabled = bool(animations_enabled)
        self.tooltips_enabled = bool(tooltips_enabled)
        self.follow_ide_typing = bool(follow_ide_typing)
        self._agy_missing_since: Optional[float] = None
        self._agy_exit_grace_sec = 15.0
        self.data = Path(data_dir)
        self.data.mkdir(parents=True, exist_ok=True)
        if not self.demo:
            try:
                (self.data / 'manual_close.ts').unlink(missing_ok=True)
            except OSError:
                pass
        self.pos_path = Path(pos_path)
        self.pos_path.parent.mkdir(parents=True, exist_ok=True)
        self.bus = BuddyBus(BUDDY_ID, bus_dir=bus_dir) if bus_dir is not None else BuddyBus(BUDDY_ID)
        self.actions: queue.Queue[Any] = queue.Queue()
        self.tray = None
        self.closed = False
        self.visible = True
        self.drag: Optional[Tuple[int, int, int, int, bool]] = None

        prefs = self._load_prefs()
        raw_skin = str(prefs.get('skin', DEFAULT_SKIN))
        self.skin = raw_skin if raw_skin in SKINS else DEFAULT_SKIN
        self.auto_dock = bool(prefs.get('auto_dock', True))
        self.auto_compact = bool(prefs.get('auto_compact', True))
        self.auto_relay = bool(prefs.get('auto_relay', False))
        self.dock_anchor = str(prefs.get('dock_anchor', DEFAULT_DOCK_ANCHOR))
        raw_dx = int(prefs.get('dock_dx', DEFAULT_DOCK_DX))
        raw_dy = int(prefs.get('dock_dy', DEFAULT_DOCK_DY))
        self.dock_dx = DEFAULT_DOCK_DX if raw_dx in (-228, -430) else raw_dx
        self.dock_dy = DEFAULT_DOCK_DY if raw_dy in (-228, -214) else raw_dy
        rel = prefs.get('custom_input_rel')
        self.custom_input_rel: Optional[Tuple[float, float]] = (
            (float(rel[0]), float(rel[1])) if isinstance(rel, (list, tuple)) and len(rel) == 2 else None
        )
        raw_bar = prefs.get('bar_pos')
        self.bar_pos: Optional[Tuple[int, int]] = (
            (int(raw_bar[0]), int(raw_bar[1]))
            if isinstance(raw_bar, (list, tuple)) and len(raw_bar) == 2
            and raw_bar[0] is not None and raw_bar[1] is not None
            else None
        )

        self.deck_status: Dict[str, Any] = {}
        self.last_agy_hwnd: int = 0
        self.last_agy_rect: Optional[Tuple[int, int, int, int]] = None
        self.is_docked = False
        self._agy_was_open = False
        self._agy_was_fg = False
        self._manual_house_hold = False

        self.menu_open = False
        self._submenus = []
        self.jump_step = 0
        self.jump_total = 12
        self.fleeing = False
        self.flee_dir = 1
        self.flee_target_x = 0
        self.flee_target_y = 0
        self.anim_tick = 0
        self.happy = False
        self.anim_job = None
        self.last_sig = None
        self._photo_cache: Dict[Any, Any] = {}
        self._force_status_ev = threading.Event()
        self.typing_sensor = TypingSpeedSensor(window_sec=1.4)
        self.ride_phase = 'none'
        self.ride_phase_step = 0
        self.ride_dir = 1
        self.flip_x = False
        self.gaze: int = 0
        self._next_glance_mono: float = time.monotonic() + 6.0
        self._joyride_waypoints: list[Tuple[int, int]] = []
        self._last_drag_x: Optional[int] = None
        self.ride_cps = 0.0
        self.ride_park_pos: Optional[Tuple[int, int]] = None
        self._ride_waypoints: list[Tuple[int, int]] = []
        self._ride_goal: str = 'arrive'
        self._next_cruise_mono: float = time.monotonic() + 2.2
        self.parked_at_input: bool = bool(prefs.get('quick_bar_open', False))
        self._bar_pinned_manual: bool = bool(prefs.get('quick_bar_open', False))
        self._bar_opened_mono: float = 0.0
        self._bar_auto_opened: bool = False
        self._bar_dismissed_while_typing: bool = False
        self._ride_restore_bar = False
        self.saucer_flight: Optional[Dict[str, Any]] = None
        self.saucer_scale: float = 1.0
        self._live_fg_probe: bool = (os.name == 'nt')
        self._last_interact_mono: float = time.monotonic()
        self._chibi_gag_until: float = 0.0
        self._start_mono: float = time.monotonic()
        self._last_seen_edge_ts: float = 0.0
        self._last_key_wall: float = 0.0
        self.pin_x: int = int(prefs.get('pin_x', prefs.get('pos_x', 0)))
        self.pin_y: int = int(prefs.get('pin_y', prefs.get('pos_y', 0)))
        self._has_pin: bool = ('pin_x' in prefs and 'pin_y' in prefs)
        self._transformed_to_bar: bool = False
        self._morph_in_progress: bool = False
        self.morph_overlay: Optional[MorphOverlay] = None
        self._cortex_router: Any = None
        self._auto_compact_deadline: Optional[float] = None
        self._auto_compact_armed_key: Optional[Tuple[str, int]] = None
        self._suppressed_compact_key: Optional[Tuple[str, int]] = None
        self._last_auto_compact_key: Optional[Tuple[str, int]] = None
        self._last_compact_mono: float = -999.0

        root.title(BUDDY_TITLE)
        root.overrideredirect(True)
        root.configure(bg=TRANSPARENT)
        try:
            root.attributes('-transparentcolor', TRANSPARENT)
        except tk.TclError:
            pass
        root.attributes('-topmost', True)
        root.protocol('WM_DELETE_WINDOW', self._on_wm_close)
        self._init_ui(prefs)

    def _on_wm_close(self) -> None:
        if QUIT_FLAG_DEFAULT.exists():
            self.close(confirm=False)
        else:
            self.request_close()

    def _init_ui(self, prefs: Dict[str, Any]) -> None:
        mons = get_all_monitors()
        primary = next((m for m in mons if m[0] <= 0 < m[2]), mons[0])
        def_x, def_y = _default_antigravity_slot(primary)
        self.pos_x = int(prefs.get('pos_x', def_x))
        self.pos_y = int(prefs.get('pos_y', def_y))
        self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')

        self.canvas = tk.Canvas(
            self.root, width=SPRITE_SIZE, height=SPRITE_SIZE, bg=TRANSPARENT, highlightthickness=0, cursor='hand2',
        )
        self.canvas.place(x=0, y=22)
        self.image_item = self.canvas.create_image(0, 0, anchor='nw')

        # Mini [⚡] pixel gadget button right at Buddy's paws
        self.bolt_btn = tk.Button(
            self.root, text='⚡', command=self.toggle_quick_bar,
            bd=1, relief='flat', cursor='hand2',
            bg='#10131c', fg='#FBBC05', activebackground='#4285F4', activeforeground='#ffffff',
            font=('Segoe UI', 8, 'bold'), padx=2, pady=0,
        )
        self.bolt_btn.place(x=WIN_W - 26, y=WIN_H - 28)

        self.controls = tk.Frame(self.root, bg='#10131c')
        for sym, cmd in [
            ('«', lambda: self.ride_nudge(-1)),
            ('⚡', self.toggle_quick_bar),
            ('»', lambda: self.ride_nudge(1)),
            ('×', self.request_close),
        ]:
            tk.Button(
                self.controls, text=sym, command=cmd, width=2, bd=0,
                bg='#10131c', fg='#8ab4f8', activebackground='#252e44', activeforeground='#ffffff',
                font=('Segoe UI', 8, 'bold'),
            ).pack(side='left')

        self.quick_bar = AntigravityQuickBar(
            self.root,
            on_slash=self._on_slash_cmd,
            on_mode=self._on_mode_cmd,
            on_skill=self._on_skill_cmd,
            on_close=self._on_quick_bar_closed,
            on_move=self._on_quick_bar_moved,
            custom_pos=self.bar_pos,
            on_auto_compact=self.toggle_auto_compact,
            auto_compact=self.auto_compact,
            on_gear=self._on_gear_cmd,
            on_banana=self._on_banana_cmd,
            on_autopilot=self._on_autopilot_cmd,
            on_auto_relay=self.toggle_auto_relay,
            auto_relay=self.auto_relay,
            on_horn=self._on_horn_cmd,
            on_fractal=self._on_fractal_cmd,
        )

        self.morph_overlay = MorphOverlay(self.root)
        self.root.bind('<Enter>', lambda _e: self.controls.place(x=max(2, (WIN_W - 88) // 2), y=0))
        self.root.bind('<Leave>', lambda _e: self.root.after(160, self._hide_controls))
        self.canvas.bind('<ButtonPress-1>', self.on_press_1)
        self.canvas.bind('<B1-Motion>', self.drag_move)
        self.canvas.bind('<ButtonRelease-1>', self.on_release_1)
        self.canvas.bind('<MouseWheel>', self._on_mouse_wheel)
        self.canvas.bind('<Button-3>', self.menu)

        self.popup = make_buddy_menu(self.root)
        self._build_menu()
        self._sync_agy_window(initial=True)
        self._render_now(pose=self._active_pose(), force=True)

        self.house = BuddyHouseClient(
            self.bus,
            on_enter_hide=self._enter_house_hide,
            on_leave_show=self.show,
            get_telemetry=self._agy_telemetry,
            get_pos=lambda: (self.pos_x, self.pos_y),
            set_pos=self._set_house_pos,
            sprite_w=WIN_W,
            sprite_h=WIN_H,
            start_in_house=False,
        )
        self._orig_house_enter = self.house.enter_house
        self.house.enter_house = self._saucer_enter_house  # type: ignore[method-assign]
        self.bus.publish(
            self.pos_x, self.pos_y, pose=self._active_pose(), state=self._house_state(),
            visible=True, force=True, inside_house=False, telemetry=self._agy_telemetry(),
        )

        if bool(prefs.get('quick_bar_open', False)):
            self._hide_gobot_window()
            self._expand_gobot_to_bar(mons, self._composer_avoid_rect(mons), animate=False)
            self.root.after(0, self._enforce_single_form_invariant)
            self.root.after(180, self._enforce_single_form_invariant)

        if not self.demo and pystray is not None:
            tray_img = self._current_img(pose='idle').resize((32, 32), Image.Resampling.NEAREST)
            tmenu = pystray.Menu(
                pystray.MenuItem('Показать GurenLagun', lambda: self.actions.put('show'), default=True),
                pystray.MenuItem('Пульт K.I.T.T. (⚡)', lambda: self.actions.put('toggle_bar')),
                pystray.MenuItem('Завершить GurenLagun', lambda: self.actions.put('close')),
            )
            self.tray = pystray.Icon('guren-lagun-buddy', tray_img, BUDDY_TITLE, tmenu)
            threading.Thread(target=self.run_tray, daemon=True).start()
            threading.Thread(target=self._status_loop, daemon=True).start()
        elif not self.demo:
            threading.Thread(target=self._status_loop, daemon=True).start()
        else:
            self._refresh_status_once()

        if not self.tooltips_enabled and hasattr(self, 'quick_bar') and hasattr(self.quick_bar, '_tooltip'):
            self.quick_bar._tooltip = None

        self.root.after(120, self.poll)
        self.root.after(220, self.tick)
        if self.animations_enabled:
            self.root.after(38, self._motion_loop)
            self.root.after(4200, self._schedule_blink)

    def _load_prefs(self) -> Dict[str, Any]:
        for path in (self.data / 'prefs.json', self.pos_path):
            try:
                if path.exists():
                    d = json.loads(path.read_text(encoding='utf-8'))
                    if isinstance(d, dict) and ('skin' in d or 'dock_dx' in d or 'auto_dock' in d):
                        return d
            except Exception:
                pass
        return {}

    def _save_prefs(self) -> None:
        payload = {
            'skin': self.skin,
            'auto_dock': bool(self.auto_dock),
            'auto_compact': bool(getattr(self, 'auto_compact', True)),
            'auto_relay': bool(getattr(self, 'auto_relay', False)),
            'dock_anchor': self.dock_anchor,
            'dock_dx': int(self.dock_dx),
            'dock_dy': int(self.dock_dy),
            'pos_x': int(self.pos_x),
            'pos_y': int(self.pos_y),
            'pin_x': int(getattr(self, 'pin_x', self.pos_x)),
            'pin_y': int(getattr(self, 'pin_y', self.pos_y)),
            'bar_pos': list(self.bar_pos) if getattr(self, 'bar_pos', None) is not None else None,
            'quick_bar_open': bool(
                self._bar_pinned_manual
                and (
                    (getattr(self, 'quick_bar', None) and self.quick_bar.visible)
                    or getattr(self, '_transformed_to_bar', False)
                )
            ),
            'custom_input_rel': list(self.custom_input_rel) if self.custom_input_rel else None,
        }
        try:
            (self.data / 'prefs.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception:
            pass

    def _hide_controls(self) -> None:
        try:
            wx, wy = self.root.winfo_pointerxy()
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            if not (rx <= wx <= rx + WIN_W and ry <= wy <= ry + WIN_H):
                self.controls.place_forget()
        except Exception:
            pass

    def _is_full_max(self) -> bool:
        mode = self.deck_status.get('mode') or {}
        return bool(mode.get('solo_lock')) and bool(mode.get('otk_max'))

    def _active_pose(self, now: Optional[float] = None, hour: Optional[int] = None) -> str:
        t = time.monotonic() if now is None else float(now)
        kb_idle = self.typing_sensor.idle_sec(now=t)
        if kb_idle < 10.0:
            return 'sit'
        if t < float(getattr(self, '_chibi_gag_until', 0.0)):
            return 'chibi'
        cur_hour = time.localtime().tm_hour if hour is None else int(hour)
        interact_idle = max(0.0, t - float(getattr(self, '_last_interact_mono', 0.0)))
        if 5 <= cur_hour < 12 and kb_idle >= 45.0 and interact_idle >= 45.0:
            return 'chibi'
        return 'idle'

    def _house_state(self) -> str:
        if self._is_full_max():
            return 'busy'
        return 'ok'

    def _agy_telemetry(self) -> Dict[str, Any]:
        mode = self.deck_status.get('mode') or {}
        sess = self.deck_status.get('session') or {}
        return {
            'skin': self.skin,
            'docked': bool(self.is_docked),
            'auto_dock': bool(self.auto_dock),
            'solo_lock': bool(mode.get('solo_lock')),
            'otk_max': bool(mode.get('otk_max')),
            'context_tokens': int(sess.get('context_tokens') or 0),
            'zone': str(sess.get('zone') or 'healthy'),
            'agy_open': bool(self.last_agy_hwnd != 0),
        }

    def _refresh_status_once(self) -> None:
        try:
            st = get_deck_status()
            self.actions.put(('status', st))
        except Exception:
            pass

    def _status_loop(self) -> None:
        while not self.closed:
            if self._force_status_ev.is_set():
                self._force_status_ev.clear()
            self._refresh_status_once()
            self._force_status_ev.wait(timeout=4.0)

    def _sync_agy_window(self, initial: bool = False) -> None:
        hwnd, rect, is_fg = find_antigravity_window(include_minimized=False)
        was_open = self._agy_was_open
        was_fg = self._agy_was_fg
        self._agy_was_open = bool(hwnd != 0)
        self._agy_was_fg = bool(is_fg)

        if hwnd != 0 and rect is not None:
            self._agy_missing_since = None
            self.last_agy_hwnd = hwnd
            self.last_agy_rect = rect
            if was_fg and not is_fg and getattr(self, '_transformed_to_bar', False) and not getattr(self, '_bar_pinned_manual', False):
                self._collapse_bar_to_gobot(go_to_pin=True)
            newly_activated = (not was_open) or (is_fg and not was_fg)
            if newly_activated:
                self._manual_house_hold = False
            house = getattr(self, 'house', None)
            if (
                self.auto_dock
                and not self._manual_house_hold
                and house is not None
                and house.inside_house
                and newly_activated
            ):
                house.leave_house()

            if (
                self.auto_dock
                and self.ride_phase == 'none'
                and self.saucer_flight is None
                and not self._is_in_bar_or_morph_form()
                and (initial or (self.visible and not self.drag and not self.fleeing))
            ):
                house_phase = getattr(house, 'enter_phase', None) if house else None
                if house_phase is None:
                    mons = get_all_monitors()
                    active_pos, garage_pos = self._input_and_garage_positions(rect, mons)
                    tx, ty = active_pos if getattr(self, 'parked_at_input', False) else garage_pos
                    self.is_docked = True
                    if (tx, ty) != (self.pos_x, self.pos_y):
                        self.pos_x, self.pos_y = tx, ty
                        self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
        else:
            if was_fg and getattr(self, '_transformed_to_bar', False) and not getattr(self, '_bar_pinned_manual', False):
                self._collapse_bar_to_gobot(go_to_pin=True)
            self.is_docked = False
            if getattr(self, 'follow_antigravity', False) and not getattr(self, 'demo', False) and not initial:
                any_hwnd, _r, _f = find_antigravity_window(include_minimized=True)
                if any_hwnd != 0:
                    self._agy_missing_since = None
                else:
                    now_m = time.monotonic()
                    missing_since = getattr(self, '_agy_missing_since', None)
                    if missing_since is None:
                        self._agy_missing_since = now_m
                    elif (now_m - float(missing_since)) >= float(getattr(self, '_agy_exit_grace_sec', 15.0)):
                        self.close(confirm=False)
                        return

    def _composer_avoid_rect(self, mons: Any) -> Optional[Tuple[int, int, int, int]]:
        rect = getattr(self, 'last_agy_rect', None)
        if rect is None:
            return None
        return estimate_composer_avoid_rect(
            int(getattr(self, 'last_agy_hwnd', 0) or 0),
            rect,
            custom_rel=getattr(self, 'custom_input_rel', None),
            monitors=mons,
        )

    def _overlay_exclude_rects(self) -> list[Tuple[int, int, int, int]]:
        out: list[Tuple[int, int, int, int]] = []
        try:
            if getattr(self, 'visible', False):
                out.append((int(self.pos_x), int(self.pos_y), int(self.pos_x) + WIN_W, int(self.pos_y) + WIN_H))
            qb = getattr(self, 'quick_bar', None)
            if qb is not None and getattr(qb, 'visible', False):
                qx = int(qb.winfo_rootx())
                qy = int(qb.winfo_rooty())
                qw = max(1, int(qb.winfo_width()))
                qh = max(1, int(qb.winfo_height()))
                out.append((qx, qy, qx + qw, qy + qh))
        except Exception:
            pass
        return out

    def _input_and_garage_positions(
        self, rect: Tuple[int, int, int, int], mons: Any,
    ) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        dx, dy = compute_dock_position(
            rect, self.dock_anchor, self.dock_dx, self.dock_dy, monitors=mons,
        )
        return compute_typing_dock_and_garage(dx, dy, rect, monitors=mons, sprite_w=WIN_W)

    def _is_pointer_near_ui(self) -> bool:
        try:
            wx, wy = self.root.winfo_pointerxy()
            if self.pos_x - 16 <= wx <= self.pos_x + WIN_W + 16 and self.pos_y - 16 <= wy <= self.pos_y + WIN_H + 16:
                return True
            if self.quick_bar.visible and hasattr(self.quick_bar, 'is_pointer_inside'):
                return bool(self.quick_bar.is_pointer_inside(wx, wy))
        except Exception:
            pass
        return False

    def _start_bike_route(self, waypoints: list[Tuple[int, int]], goal: str) -> bool:
        pts = [(int(x), int(y)) for (x, y) in waypoints if abs(int(x) - self.pos_x) > 12 or len(waypoints) > 1]
        if not pts or not self.visible or self.ride_phase != 'none':
            return False
        self.ride_park_pos = pts[0]
        self._ride_waypoints = pts[1:]
        self._ride_goal = goal
        self.ride_dir = 1 if pts[0][0] >= self.pos_x else -1
        self.flip_x = (self.ride_dir < 0)
        self.ride_phase = 'to_bike'
        self.ride_phase_step = 0
        return True

    def start_joyride_lap(self, now: Optional[float] = None) -> bool:
        """Ride a full two-way lap (one direction -> U-turn -> opposite direction back!)."""
        t = time.monotonic() if now is None else float(now)
        self._next_cruise_mono = t + 42.0
        mons = get_all_monitors()
        origin = (self.pos_x, self.pos_y)
        if self.last_agy_rect is not None:
            lx, rx = compute_input_ride_bounds(self.last_agy_hwnd, self.last_agy_rect, monitors=mons, sprite_w=WIN_W)
        else:
            mon = next((m for m in mons if m[0] <= self.pos_x + WIN_W // 2 < m[2]), mons[0])
            lx, rx = mon[0] + 24, max(mon[0] + 160, mon[2] - WIN_W - 24)
        mid = (lx + rx) // 2
        far_x = lx if self.pos_x >= mid else rx
        near_opp_x = rx if far_x == lx else lx
        goal = 'arrive' if getattr(self, 'parked_at_input', False) else 'cruise'
        return self._start_bike_route([(far_x, self.pos_y), (near_opp_x, self.pos_y), origin], goal=goal)

    def switch_dock_side(self) -> None:
        """Switch Gobot's home side between Left ('bl', rides ->) and Right ('br', rides <-)."""
        self.auto_dock = True
        if str(self.dock_anchor).lower() == 'br':
            self.dock_anchor = 'bl'
            self.dock_dx = 264
        else:
            self.dock_anchor = 'br'
            self.dock_dx = DEFAULT_DOCK_DX
        self._save_prefs()
        if self.last_agy_rect is not None:
            mons = get_all_monitors()
            active_pos, garage_pos = self._input_and_garage_positions(self.last_agy_rect, mons)
            dest = active_pos if self.quick_bar.visible else garage_pos
            goal = 'arrive' if self.quick_bar.visible else 'retreat'
            if not self._start_bike_route([dest], goal=goal):
                self._sync_agy_window(initial=True)

    def ride_nudge(self, direction: int, dist: int = 240) -> bool:
        """Drive motorcycle LEFT (`direction < 0`) or RIGHT (`direction > 0`) on demand."""
        d = -1 if int(direction) < 0 else 1
        self._last_interact_mono = time.monotonic()
        self._chibi_gag_until = 0.0
        mons = get_all_monitors()
        mon = next((m for m in mons if m[0] <= self.pos_x + WIN_W // 2 < m[2]), mons[0])
        tx = max(int(mon[0]) + 10, min(int(mon[2]) - WIN_W - 10, int(self.pos_x + d * int(dist))))
        if self.auto_dock and self.last_agy_rect is not None:
            self.dock_anchor, self.dock_dx, self.dock_dy = compute_user_dock_offset(
                tx, self.pos_y, self.last_agy_rect, monitors=mons, sprite_w=WIN_W,
            )
            self._save_prefs()
        goal = 'arrive' if getattr(self, 'parked_at_input', False) else 'cruise'
        return self._start_bike_route([(tx, self.pos_y)], goal=goal)

    def _on_mouse_wheel(self, ev: tk.Event) -> None:
        delta = int(getattr(ev, 'delta', 0) or 0)
        if delta != 0:
            self.ride_nudge(-1 if delta > 0 else 1, dist=180)

    def _start_retreat_to_garage(self) -> None:
        rect = self.last_agy_rect
        if self.visible and self.auto_dock and rect is not None and self.ride_phase == 'none':
            mons = get_all_monitors()
            _active_pos, garage_pos = self._input_and_garage_positions(rect, mons)
            if self._start_bike_route([garage_pos], goal='retreat'):
                return
        self.parked_at_input = False

    def _is_in_bar_or_morph_form(self) -> bool:
        qb = getattr(self, 'quick_bar', None)
        return bool(
            getattr(self, '_morph_in_progress', False)
            or getattr(self, '_transformed_to_bar', False)
            or (qb is not None and bool(getattr(qb, 'visible', False)))
        )

    def _hide_gobot_window(self) -> None:
        try:
            self.root.withdraw()
        except Exception:
            pass
        if os.name == 'nt':
            try:
                hwnd = int(self.root.winfo_id())
                parent = ctypes.windll.user32.GetParent(hwnd) or hwnd
                ctypes.windll.user32.ShowWindow(parent, 0)
            except Exception:
                pass

    def _enforce_single_form_invariant(self) -> None:
        """Hard invariant: Gobot root window is NEVER visible while morphed into K.I.T.T. console."""
        if getattr(self, 'closed', False):
            return
        if self._is_in_bar_or_morph_form():
            self._hide_gobot_window()

    def _on_quick_bar_moved(self, pos: Optional[Tuple[int, int]]) -> None:
        self.bar_pos = (int(pos[0]), int(pos[1])) if pos is not None else None
        if self.bar_pos is not None:
            mons = get_all_monitors()
            gx, gy = compute_gobot_pos_from_bar(self.bar_pos[0], self.bar_pos[1], monitors=mons)
            self.pos_x, self.pos_y = gx, gy
            self.pin_x, self.pin_y = gx, gy
            self._has_pin = True
        self._save_prefs()

    def _expand_gobot_to_bar(
        self, mons: Any, avoid: Optional[Tuple[int, int, int, int]], animate: bool = True,
    ) -> None:
        if getattr(self, '_morph_in_progress', False):
            self._enforce_single_form_invariant()
            return
        if not getattr(self, '_has_pin', False):
            self.pin_x, self.pin_y = int(self.pos_x), int(self.pos_y)
            self._has_pin = True
        target_bx, target_by = compute_in_place_bar_pos(self.pos_x, self.pos_y, monitors=mons)
        cpos = getattr(self.quick_bar, 'custom_pos', None)
        if cpos is not None:
            if abs(int(cpos[0]) - target_bx) <= 220 and abs(int(cpos[1]) - target_by) <= 220:
                target_bx, target_by = int(cpos[0]), int(cpos[1])
            else:
                self.quick_bar.custom_pos = None
                self.bar_pos = None
        self.quick_bar.update_status(getattr(self, 'deck_status', {}) or {})

        def _finish_expand() -> None:
            self._morph_in_progress = False
            if getattr(self, 'closed', False):
                return
            self._transformed_to_bar = True
            self.quick_bar.show(
                self.pos_x, self.pos_y, monitors=mons, avoid_rect=avoid,
                in_place=True, exact_pos=(target_bx, target_by),
            )
            self.quick_bar.update_status(getattr(self, 'deck_status', {}) or {})
            self._enforce_single_form_invariant()

        ov = getattr(self, 'morph_overlay', None)
        if animate and ov is not None and not getattr(self, 'closed', False):
            self._morph_in_progress = True
            self._transformed_to_bar = True
            panel_snap = self.quick_bar.render_panel_snapshot() if hasattr(self.quick_bar, 'render_panel_snapshot') else None
            gobot_snap = self._current_img(pose=self._active_pose()) if hasattr(self, '_current_img') else None
            ov.play(
                'expand',
                gobot_pos=(self.pos_x, self.pos_y),
                bar_pos=(target_bx, target_by),
                skin=getattr(self, 'skin', 'google_classic'),
                flip_x=bool(getattr(self, 'flip_x', False)),
                mode_state=self._house_state() if hasattr(self, '_house_state') else 'ok',
                panel_img=panel_snap,
                gobot_img=gobot_snap,
                frame_ms=74,
                on_start=self._hide_gobot_window,
                on_done=_finish_expand,
            )
        else:
            _finish_expand()

    def _collapse_bar_to_gobot(self, go_to_pin: bool = False, animate: bool = True) -> None:
        ov = getattr(self, 'morph_overlay', None)
        if getattr(self, '_morph_in_progress', False) and ov is not None:
            ov.cancel()
            self._morph_in_progress = False
        qb = getattr(self, 'quick_bar', None)
        was_bar_vis = bool(qb is not None and qb.visible)
        mons = get_all_monitors()
        raw_pos = qb.current_pos() if (was_bar_vis and hasattr(qb, 'current_pos')) else None
        if isinstance(raw_pos, (tuple, list)) and len(raw_pos) == 2:
            bx, by = int(raw_pos[0]), int(raw_pos[1])
            gx, gy = compute_gobot_pos_from_bar(bx, by, monitors=mons)
        else:
            gx, gy = int(self.pos_x), int(self.pos_y)
            bx, by = compute_in_place_bar_pos(gx, gy, monitors=mons)

        house = getattr(self, 'house', None)
        house_inside = bool(house and getattr(house, 'inside_house', False))
        house_locked = bool((self.bus.get_house_state() or {}).get('locked', False)) if hasattr(self, 'bus') and self.bus else False

        def _finish_collapse() -> None:
            self._morph_in_progress = False
            self._transformed_to_bar = False
            self.pos_x, self.pos_y = int(gx), int(gy)
            if self.visible and not house_inside:
                try:
                    self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
                    self.root.deiconify()
                    self.root.lift()
                    self.root.attributes('-topmost', True)
                except Exception:
                    pass
                if hasattr(self, 'canvas') and hasattr(self, 'typing_sensor'):
                    self._render_now(pose=self._active_pose(), force=True)
            if go_to_pin and not house_inside and not (house_locked and getattr(self, '_manual_house_hold', False)):
                if getattr(self, '_has_pin', False):
                    tx, ty = int(self.pin_x), int(self.pin_y)
                    if abs(tx - self.pos_x) > 12:
                        self._start_bike_route([(tx, ty)], goal='retreat')
                    else:
                        self.pos_x, self.pos_y = tx, ty
                        try:
                            self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
                        except Exception:
                            pass
                else:
                    self._start_retreat_to_garage()

        if animate and was_bar_vis and ov is not None and self.visible and not house_inside and not getattr(self, 'closed', False):
            self._morph_in_progress = True
            panel_snap = qb.render_panel_snapshot() if hasattr(qb, 'render_panel_snapshot') else None
            gobot_snap = self._current_img(pose=self._active_pose()) if hasattr(self, '_current_img') else None
            ov.play(
                'collapse',
                gobot_pos=(gx, gy),
                bar_pos=(bx, by),
                skin=getattr(self, 'skin', 'google_classic'),
                flip_x=bool(getattr(self, 'flip_x', False)),
                mode_state=self._house_state() if hasattr(self, '_house_state') else 'ok',
                panel_img=panel_snap,
                gobot_img=gobot_snap,
                frame_ms=74,
                on_start=qb.hide,
                on_done=_finish_collapse,
            )
        else:
            if was_bar_vis and qb is not None:
                qb.hide()
            _finish_collapse()

    def _on_quick_bar_closed(self) -> None:
        if getattr(self, '_auto_compact_deadline', None) is not None:
            self._auto_compact_deadline = None
            armed = getattr(self, '_auto_compact_armed_key', None)
            if armed is not None:
                self._suppressed_compact_key = armed
            self._auto_compact_armed_key = None
        self._bar_pinned_manual = False
        self._bar_auto_opened = False
        self._bar_dismissed_while_typing = (self.typing_sensor.idle_sec() < 5.0)
        self._collapse_bar_to_gobot(go_to_pin=True)
        self._save_prefs()

    def toggle_quick_bar(self) -> None:
        if getattr(self, '_morph_in_progress', False):
            return
        mons = get_all_monitors()
        avoid = self._composer_avoid_rect(mons)
        if not self.quick_bar.visible and not getattr(self, '_transformed_to_bar', False):
            self._bar_pinned_manual = True
            self._bar_opened_mono = time.monotonic()
            self._last_interact_mono = self._bar_opened_mono
            self._bar_auto_opened = False
            self._bar_dismissed_while_typing = False
            self.parked_at_input = True
            self._expand_gobot_to_bar(mons, avoid, animate=True)
        else:
            self._bar_pinned_manual = False
            self._bar_auto_opened = False
            self._bar_dismissed_while_typing = (self.typing_sensor.idle_sec() < 5.0)
            self._collapse_bar_to_gobot(go_to_pin=True, animate=True)
        self._save_prefs()

    def _on_slash_cmd(
        self, slash_text: str, pre_action: Optional[Dict[str, Any]], label: str, submit: bool = True,
    ) -> None:
        stxt = str(slash_text).strip()
        if stxt.startswith('/compact'):
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            self._last_compact_mono = time.monotonic()
            sess = (getattr(self, 'deck_status', None) or {}).get('session') or {}
            cid = str(sess.get('conversation_id') or '')
            full_cid = str(sess.get('full_conversation_id') or cid)
            sidx = int(sess.get('last_step_index') or 0)
            if cid:
                self._last_auto_compact_key = (cid, sidx)
            if stxt.startswith('/compact-rom'):
                self._pending_relay_from = full_cid
                self._pending_relay_until = time.monotonic() + 90.0
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.set_auto_compact_state(
                    bool(getattr(self, 'auto_compact', True)), urgent=False, countdown_sec=None,
                )
        verb = 'Отправляю' if submit else 'Вставляю'
        self.quick_bar.set_toast(f'>> {verb} {slash_text}...', '#FBBC05')
        mons = get_all_monitors()
        hwnd = self.last_agy_hwnd
        rel = self.custom_input_rel
        excl = self._overlay_exclude_rects()
        do_submit = bool(submit)

        def _worker() -> None:
            res = send_to_antigravity_input(
                slash_text, submit=do_submit, pre_action=pre_action,
                target_hwnd=hwnd, custom_input_rel=rel, monitors=mons, exclude_rects=excl,
            )
            self.actions.put(('dispatch_done', label, res))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_horn_cmd(self) -> None:
        """1-click Horn nudge: send brisk push prompt to keep the agent moving."""
        self._on_slash_cmd(
            'БИП-БИП! Продолжай задачу с текущего шага, проверь прогресс и доведи до результата.',
            None,
            'ГУДОК',
            submit=True,
        )

    def _on_fractal_cmd(self) -> None:
        """2-click Fractal Autopilot: enable relay + ensure agents unblocked (Gear <= 4) + /fractal."""
        if not self.auto_relay:
            self.auto_relay = True
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.set_auto_relay_state(True)
            self._save_prefs()
        mode = (getattr(self, 'deck_status', None) or {}).get('mode') or {}
        if bool(mode.get('solo_lock')) or int(getattr(self, '_selected_gear', 4)) >= 5:
            try:
                st = execute_deck_action({'action': 'set_gear', 'gear': 4, 'source': 'agy-fractal'})
                self.deck_status = st
                self._selected_gear = 4
                if getattr(self, 'quick_bar', None) is not None:
                    self.quick_bar.update_status(st)
            except Exception:
                pass
        self._on_slash_cmd('/fractal', None, 'ФРАКТАЛ', submit=True)

    def _on_mode_cmd(self, mode_key: str) -> None:
        try:
            if mode_key == 'compact_rom':
                st = execute_deck_action({'action': 'compact_rom', 'source': 'agy-buddy'})
                self.deck_status = st
                self.quick_bar.update_status(st)
                self.quick_bar.set_toast('✓ ROM-капсула сохранена (0 токенов)', '#34A853')
            else:
                st = execute_deck_action({'action': 'set_mode', 'preset': mode_key, 'source': 'agy-buddy'})
                self.deck_status = st
                self.quick_bar.update_status(st)
                mode_labels = {
                    'smart-otk': 'Умный ОТК (топ-агенты)',
                    'full-max': 'МАКС (Соло + ОТК)',
                    'solo-max': 'СОЛО (1 модель)',
                    'eco-agents': 'АВТО (топ-агенты)',
                }
                lbl = mode_labels.get(mode_key, mode_key.upper())
                self.quick_bar.set_toast(f'✓ {lbl}', '#4285F4')
            self._play_pose_seq('float' if self._is_full_max() else 'happy', 6, 95)
        except Exception as exc:
            self.quick_bar.set_toast(f'Ошибка: {exc}', '#EA4335')

    def _on_gear_cmd(self, gear: int) -> None:
        """Switch K.I.T.T. 5-speed transmission (0 tokens) + sync working Cortex via EventBus."""
        g = max(1, min(5, int(gear)))
        try:
            st = execute_deck_action({'action': 'set_gear', 'gear': g, 'source': 'agy-buddy'})
            self.deck_status = st
            self._selected_gear = g
            self._confirmed_cortex = None
            spec = st.get('gear_spec') or {}
            lbl = str(spec.get('label') or f'КПП {g}')
            col = str(spec.get('color') or '#38bdf8')
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.update_status(st)
                self.quick_bar.set_toast(f'КПП {g} · {lbl} (синхр. Cortex…)', col)
            if hasattr(self, '_play_pose_seq'):
                self._play_pose_seq('float' if g == 5 else 'happy', 5, 90)
            sync_fn = getattr(self, '_sync_gear_fn', None)
            if sync_fn is None:
                from organs.autopilot.controller import sync_gear_with_cortex
                sync_fn = sync_gear_with_cortex

            def _sync_worker() -> None:
                try:
                    res = sync_fn(g, source='agy-buddy', timeout_sec=1.5)
                except Exception as exc:
                    res = {'selected_gear': g, 'confirmed': False, 'timeout': True, 'confirmed_model': None, 'error': str(exc)}
                self.actions.put(('gear_sync_done', g, lbl, col, res))

            threading.Thread(target=_sync_worker, daemon=True).start()
        except Exception as exc:
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.set_toast(f'Ошибка КПП: {exc}', '#EA4335')

    def _on_banana_cmd(self) -> None:
        """Unlock Nano Banana on any gear (1..5) and paste prefix WITHOUT auto-Enter."""
        prefix = 'Запусти Nano Banana (image-generator): '
        try:
            st = execute_deck_action({'action': 'unlock_banana', 'source': 'agy-buddy'})
            self.deck_status = st
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.update_status(st)
                self.quick_bar.set_toast('🍌 Nano Banana готов', '#FBBC05')
        except Exception as exc:
            if getattr(self, 'quick_bar', None) is not None:
                self.quick_bar.set_toast(f'Ошибка Banana: {exc}', '#EA4335')
            return
        mons = get_all_monitors()
        hwnd = self.last_agy_hwnd
        rel = self.custom_input_rel
        excl = self._overlay_exclude_rects()

        def _worker() -> None:
            res = send_to_antigravity_input(
                prefix, submit=False, pre_action=None,
                target_hwnd=hwnd, custom_input_rel=rel, monitors=mons, exclude_rects=excl,
            )
            self.actions.put(('dispatch_done', 'TURBO BANANA', res))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_autopilot_cmd(self) -> None:
        """1-click Autopilot relay: save ROM capsule + trigger /compact-rom -> new clean chat."""
        self._on_slash_cmd(
            '/compact-rom',
            {'action': 'compact_rom', 'source': 'agy-autopilot'},
            'ПИЛОТ (ROM+Новый чат)',
        )

    def _on_skill_cmd(self, skill_key: str) -> None:
        spec = PRESET_MULTI_COMMANDS.get(skill_key)
        if not spec:
            return
        def_preset, def_label, def_prompt = spec
        pre = {'action': 'set_mode', 'preset': def_preset, 'source': 'agy-buddy'} if def_preset else None
        self._on_slash_cmd(def_prompt, pre, def_label)

    def _current_img(
        self, frame: int = 0, jump_phase: float = 0.0, blink: bool = False,
        pose: str = 'idle', happy: Optional[bool] = None, flip_x: Optional[bool] = None,
        gaze: Optional[int] = None,
    ) -> Image.Image:
        hp = self.happy if happy is None else bool(happy)
        fx = self.flip_x if flip_x is None else bool(flip_x)
        gz = int(getattr(self, 'gaze', 0) if gaze is None else gaze)
        img = antigravity_image(
            mode_state=self._house_state(), frame=frame, jump_phase=jump_phase,
            blink=blink, pose=pose, happy=hp, direction=(-1 if fx else 1), skin=self.skin,
            flip_x=fx, gaze=gz,
        )
        sc = min(
            float(getattr(getattr(self, 'house', None), 'enter_scale', 1.0)),
            float(self.saucer_scale),
        )
        if sc < 0.99:
            img = scale_buddy_sprite(img, sc)
        return img

    def _render_now(
        self, frame: Optional[int] = None, jump_phase: float = 0.0,
        blink: bool = False, pose: Optional[str] = None,
        happy: Optional[bool] = None, flip_x: Optional[bool] = None,
        gaze: Optional[int] = None, force: bool = False,
    ) -> None:
        if self.closed:
            return
        if not force and self._is_in_bar_or_morph_form():
            return
        f = (self.anim_tick if frame is None else int(frame)) % 16
        p = pose or self._active_pose()
        hp = self.happy if happy is None else bool(happy)
        fx = self.flip_x if flip_x is None else bool(flip_x)
        gz = int(getattr(self, 'gaze', 0) if gaze is None else gaze)
        sc = round(min(
            float(getattr(getattr(self, 'house', None), 'enter_scale', 1.0)),
            float(self.saucer_scale),
        ), 2)
        st = self._house_state()
        sig = (self.skin, st, f, round(jump_phase, 2), bool(blink), p, hp, self.flee_dir, fx, gz, sc)
        if not force and sig == self.last_sig:
            return
        self.last_sig = sig
        try:
            cache = getattr(self, '_photo_cache', None)
            tk_img = cache.get(sig) if isinstance(cache, dict) else None
            if tk_img is None:
                img = self._current_img(frame=f, jump_phase=jump_phase, blink=blink, pose=p, happy=hp, flip_x=fx, gaze=gz)
                tk_img = ImageTk.PhotoImage(img)
                if isinstance(cache, dict):
                    if len(cache) >= 64:
                        cache.clear()
                    cache[sig] = tk_img
            self._tk_img = tk_img
            self.canvas.itemconfigure(self.image_item, image=self._tk_img)
        except Exception:
            pass

    def on_press_1(self, ev: tk.Event) -> None:
        self._last_drag_x = int(ev.x_root)
        self.drag = (ev.x_root, ev.y_root, self.pos_x, self.pos_y, False)

    def drag_move(self, ev: tk.Event) -> None:
        if not self.drag:
            return
        sx, sy, ox, oy, moved = self.drag
        dx, dy = ev.x_root - sx, ev.y_root - sy
        if not moved and abs(dx) + abs(dy) > 5:
            moved = True
            self.fleeing = False
        if moved:
            if self._last_drag_x is not None:
                step_dx = int(ev.x_root) - self._last_drag_x
                if abs(step_dx) >= 4:
                    self.flip_x = (step_dx < 0)
            self._last_drag_x = int(ev.x_root)
            self.drag = (sx, sy, ox, oy, True)
            self.pos_x, self.pos_y = ox + dx, oy + dy
            self.root.geometry(f'+{self.pos_x}+{self.pos_y}')
            if self.quick_bar.visible:
                m_all = get_all_monitors()
                self.quick_bar.reposition(self.pos_x, self.pos_y, monitors=m_all, avoid_rect=self._composer_avoid_rect(m_all))
            self.bus.publish(self.pos_x, self.pos_y, pose='idle', state=self._house_state(), visible=True)
            peer, push_dir = self.bus.check_collision(self.pos_x, self.pos_y)
            if peer:
                self.bus.send_event(peer['id'], 'bonk', push_dir=-push_dir)
                self.react_bonk(push_dir=push_dir)

    def on_release_1(self, _ev: tk.Event) -> None:
        moved = self.drag[4] if self.drag else False
        self.drag = None
        if moved:
            house_hit = self.bus.is_point_in_house(self.pos_x + WIN_W // 2, self.pos_y + WIN_H // 2)
            if house_hit and getattr(self, 'house', None):
                self._manual_house_hold = True
                self._saucer_enter_house(house=house_hit, animate=True)
                return
            mons = get_all_monitors()
            if self.auto_dock and self.last_agy_rect is not None:
                self.dock_anchor, self.dock_dx, self.dock_dy = compute_user_dock_offset(
                    self.pos_x, self.pos_y, self.last_agy_rect, monitors=mons,
                )
                self.parked_at_input = True
            else:
                mon = next((m for m in mons if m[0] <= self.pos_x + WIN_W // 2 < m[2]), mons[0])
                self.pos_x, self.pos_y = self.bus.find_free_spot(
                    self.pos_x, self.pos_y, min_sep_x=112,
                    left_bound=mon[0] + 10, right_bound=mon[2] - WIN_W - 12,
                )
                self.root.geometry(f'+{self.pos_x}+{self.pos_y}')
            self.pin_x, self.pin_y = int(self.pos_x), int(self.pos_y)
            self._has_pin = True
            if self.quick_bar.visible:
                self.quick_bar.reposition(self.pos_x, self.pos_y, monitors=mons, avoid_rect=self._composer_avoid_rect(mons))
            self._save_prefs()
            self.bus.publish(
                self.pos_x, self.pos_y, pose=self._active_pose(), state=self._house_state(),
                visible=True, force=True, telemetry=self._agy_telemetry(),
            )
        else:
            # LMB click on chest 'G' emblem / body wakes from chibi gag & morphs into K.I.T.T. console!
            self._last_interact_mono = time.monotonic()
            self._chibi_gag_until = 0.0
            self.toggle_quick_bar()

    def trigger_chibi_gag(self, duration_sec: float = 30.0) -> None:
        self._chibi_gag_until = time.monotonic() + max(5.0, float(duration_sec))
        self._render_now(pose='chibi', force=True)

    def set_skin(self, sk: str) -> None:
        if sk in SKINS:
            self.skin = sk
            self._save_prefs()
            self._render_now(force=True)

    def toggle_auto_dock(self) -> None:
        self.auto_dock = not self.auto_dock
        if self.auto_dock:
            self._sync_agy_window(initial=True)
        else:
            self.is_docked = False
        self._save_prefs()
        self._render_now(force=True)

    def toggle_auto_compact(self) -> None:
        self.auto_compact = not bool(getattr(self, 'auto_compact', True))
        self._auto_compact_deadline = None
        self._auto_compact_armed_key = None
        if getattr(self, 'quick_bar', None) is not None:
            sess = (getattr(self, 'deck_status', None) or {}).get('session') or {}
            tok = int(sess.get('context_tokens') or 0)
            crit = int(sess.get('critical_tokens') or 290000)
            self.quick_bar.set_auto_compact_state(
                self.auto_compact, urgent=(tok >= crit), countdown_sec=None, tok_k=int(round(tok / 1000.0)),
            )
            self.quick_bar.set_toast(
                'Авто-сжатие: ВКЛ' if self.auto_compact else 'Авто-сжатие: ВЫКЛ',
                '#34A853' if self.auto_compact else '#8b98b8',
            )
        self._save_prefs()

    def toggle_auto_relay(self) -> None:
        self.auto_relay = not bool(getattr(self, 'auto_relay', False))
        self._auto_compact_deadline = None
        self._auto_compact_armed_key = None
        if getattr(self, 'quick_bar', None) is not None:
            self.quick_bar.set_auto_relay_state(self.auto_relay)
            self.quick_bar.set_toast(
                'АВТО-ЧАТ: ВКЛ (свет)' if self.auto_relay else 'АВТО-ЧАТ: ВЫКЛ',
                '#38bdf8' if self.auto_relay else '#8b98b8',
            )
        self._save_prefs()

    def _check_pending_relay_switch(self) -> None:
        """Desktop fallback: once a new conversation spawns after `/compact-rom`, switch Antigravity UI to it."""
        until = float(getattr(self, '_pending_relay_until', 0.0) or 0.0)
        if until <= 0.0:
            return
        now = time.monotonic()
        if now > until:
            self._pending_relay_until = 0.0
            self._pending_relay_from = ''
            return
        sess = (getattr(self, 'deck_status', None) or {}).get('session') or {}
        cur_full = str(sess.get('full_conversation_id') or '').strip()
        cur_short = str(sess.get('conversation_id') or '').strip()
        prev = str(getattr(self, '_pending_relay_from', '') or '').strip()
        target_id = cur_full or (cur_short if cur_short and cur_short != '—' else '')
        if not target_id or (prev and (target_id == prev or target_id.startswith(prev) or prev.startswith(target_id))):
            return
        self._pending_relay_until = 0.0
        self._pending_relay_from = ''
        hwnd = int(getattr(self, 'last_agy_hwnd', 0) or 0)

        def _nav_worker() -> None:
            try:
                from organs.ide_bridge.agy_uia_locator import navigate_to_conversation_uia

                res = navigate_to_conversation_uia(conv_id=target_id, hwnd=hwnd, timeout_sec=4.0)
            except Exception as exc:
                res = {'ok': False, 'switched_ui': False, 'error': str(exc)}
            self.actions.put(('relay_switched', res))

        threading.Thread(target=_nav_worker, daemon=True).start()

    def evaluate_auto_compact(self, now: Optional[float] = None) -> str:
        """Smart context watch & safe cancelable auto-/compact state machine."""
        t = time.monotonic() if now is None else float(now)
        sess = (getattr(self, 'deck_status', None) or {}).get('session') or {}
        tok = int(sess.get('context_tokens') or 0)
        warn_tok = int(sess.get('warn_tokens') or 220000)
        crit_tok = int(sess.get('critical_tokens') or 290000)
        tok_k = int(round(tok / 1000.0))
        enabled = bool(getattr(self, 'auto_compact', True))
        relay_on = bool(getattr(self, 'auto_relay', False))
        auto_active = enabled or relay_on
        qb = getattr(self, 'quick_bar', None)

        if tok < warn_tok:
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            self._suppressed_compact_key = None
            self._last_auto_compact_key = None
            if qb is not None:
                qb.set_auto_compact_state(enabled, urgent=False, countdown_sec=None, tok_k=tok_k)
            return 'healthy'

        if tok < crit_tok:
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            if qb is not None:
                qb.set_auto_compact_state(enabled, urgent=False, countdown_sec=None, tok_k=tok_k)
            return 'warn'

        conv_id = str(sess.get('conversation_id') or '')
        step_idx = int(sess.get('last_step_index') or 0)
        turn_key = (conv_id, step_idx)

        if (
            turn_key == getattr(self, '_last_auto_compact_key', None)
            or turn_key == getattr(self, '_suppressed_compact_key', None)
            or (t - float(getattr(self, '_last_compact_mono', -999.0)) < 90.0)
        ):
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            just_sent = (turn_key == getattr(self, '_last_auto_compact_key', None))
            if qb is not None:
                qb.set_auto_compact_state(enabled, urgent=(not just_sent), countdown_sec=None, tok_k=tok_k)
            return 'cooldown'

        if not auto_active:
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            if qb is not None:
                qb.set_auto_compact_state(False, urgent=True, countdown_sec=None, tok_k=tok_k)
            return 'urgent_wait'

        typing_idle = float(self.typing_sensor.idle_sec(now=t))
        last_mtime = float(sess.get('last_mtime') or 0.0)
        last_key_wall = float(getattr(self, '_last_key_wall', 0.0))
        draft_risk = (last_mtime <= 0.0) or (last_key_wall > last_mtime + 0.5)

        if getattr(self, '_auto_compact_deadline', None) is not None and (typing_idle < 1.0 or draft_risk):
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            self._suppressed_compact_key = turn_key
            if qb is not None:
                qb.set_auto_compact_state(True, urgent=True, countdown_sec=None, tok_k=tok_k)
                qb.set_toast('Авто-сжатие отменено на ход', '#8b98b8')
            return 'cancelled'

        fg_live = is_antigravity_foreground() if getattr(self, '_live_fg_probe', False) else bool(getattr(self, '_agy_was_fg', False))
        turn_idle = bool(sess.get('turn_idle'))
        idle_sec = float(sess.get('idle_sec') or 0.0)
        grace_ok = (t - float(getattr(self, '_start_mono', 0.0))) >= 8.0

        if not (grace_ok and fg_live and turn_idle and idle_sec >= 4.0 and typing_idle >= 5.0 and not draft_risk):
            self._auto_compact_deadline = None
            self._auto_compact_armed_key = None
            if qb is not None:
                qb.set_auto_compact_state(True, urgent=True, countdown_sec=None, tok_k=tok_k)
            return 'urgent_wait'

        deadline = getattr(self, '_auto_compact_deadline', None)
        if deadline is None:
            self._auto_compact_deadline = t + 5.0
            self._auto_compact_armed_key = turn_key
            if qb is not None:
                if not qb.visible:
                    mons = get_all_monitors()
                    if hasattr(self, '_expand_gobot_to_bar'):
                        self._expand_gobot_to_bar(mons, self._composer_avoid_rect(mons), animate=True)
                    else:
                        qb.show(self.pos_x, self.pos_y, monitors=mons, avoid_rect=self._composer_avoid_rect(mons), in_place=True)
                    self._bar_auto_opened = True
                qb.set_auto_compact_state(True, urgent=True, countdown_sec=5, tok_k=tok_k)
            if hasattr(self, '_play_pose_seq'):
                try:
                    self._play_pose_seq('alert', 4, 110)
                except Exception:
                    pass
            return 'armed'

        rem = deadline - t
        if rem > 0.0:
            sec = max(1, int(math.ceil(rem)))
            if qb is not None:
                qb.set_auto_compact_state(True, urgent=True, countdown_sec=sec, tok_k=tok_k)
            return 'armed'

        self._auto_compact_deadline = None
        self._auto_compact_armed_key = None
        if qb is not None:
            qb.set_auto_compact_state(enabled, urgent=False, countdown_sec=None, tok_k=tok_k)
        cmd = '/compact-rom' if relay_on else '/compact'
        lbl = 'Автопереход (новый чат)' if relay_on else 'Авто-сжатие'
        self._on_slash_cmd(
            cmd,
            {'action': 'compact_rom', 'source': 'agy-auto-relay' if relay_on else 'agy-auto-compact'},
            lbl,
        )
        self._last_compact_mono = t
        self._last_auto_compact_key = turn_key
        return 'dispatched'

    def reset_dock_offset(self) -> None:
        self.dock_anchor = DEFAULT_DOCK_ANCHOR
        self.dock_dx = DEFAULT_DOCK_DX
        self.dock_dy = DEFAULT_DOCK_DY
        self.auto_dock = True
        self.bar_pos = None
        if getattr(self, 'quick_bar', None) is not None:
            self.quick_bar.reset_position(notify=False)
        self._sync_agy_window(initial=True)
        self._save_prefs()

    def _build_menu(self) -> None:
        self.popup.delete(0, 'end')
        self._submenus.clear()
        sess = self.deck_status.get('session') or {}
        tok_k = int(round(int(sess.get('context_tokens') or 0) / 1000.0))
        dock_lbl = 'ВКЛ' if self.auto_dock else 'ВЫКЛ'
        self.popup.add_command(
            label=f'🚀 Антигравик · {tok_k}k контекст', state='disabled',
        )
        self.popup.add_separator()
        self.popup.add_command(
            label='⚡ Показать/скрыть быстрые кнопки', command=self.toggle_quick_bar,
        )
        ac_lbl = 'ВКЛ' if bool(getattr(self, 'auto_compact', True)) else 'ВЫКЛ'
        self.popup.add_command(
            label=f'🧹 Авто-сжатие (/compact): {ac_lbl}',
            command=self.toggle_auto_compact,
        )
        ar_lbl = 'ВКЛ' if bool(getattr(self, 'auto_relay', False)) else 'ВЫКЛ'
        self.popup.add_command(
            label=f'🚀 Автопереход в новый чат (/compact-rom): {ar_lbl}',
            command=self.toggle_auto_relay,
        )
        self.popup.add_command(
            label=f'🧲 Садиться у ввода Antigravity (авто): {dock_lbl}',
            command=self.toggle_auto_dock,
        )
        self.popup.add_command(
            label='↺ Сбросить позицию у поля ввода', command=self.reset_dock_offset,
        )
        self.popup.add_command(
            label='🏍️ Прокатиться туда-обратно (← / →)',
            command=self.start_joyride_lap,
        )
        side_lbl = 'НАЛЕВО (ездить →)' if str(self.dock_anchor).lower() == 'br' else 'НАПРАВО (ездить ←)'
        self.popup.add_command(
            label=f'⇄ Переехать {side_lbl}',
            command=self.switch_dock_side,
        )
        self.popup.add_command(
            label='🎮 Прикол: Тёмный Чиби-режим (авто через 45с без клавы)',
            command=self.trigger_chibi_gag,
        )
        skin_menu = make_buddy_menu(self.popup)
        self._submenus.append(skin_menu)
        for sk, title in SKINS.items():
            mark = '● ' if sk == self.skin else '   '
            skin_menu.add_command(label=f'{mark}{title}', command=lambda s=sk: self.set_skin(s))
        self.popup.add_cascade(label='🎨 Скин (3 скина)', menu=skin_menu)
        self.popup.add_separator()
        # standalone: host house disabled
        self.popup.add_command(
            label='Закрыть GurenLagun',
            command=lambda: self.house.send_all_to_house() if getattr(self, 'house', None) else None,
        )
        self.popup.add_separator()
        self.popup.add_command(label='✕ Закрыть', command=self.request_close)

    def _manual_enter_house(self) -> None:
        self._manual_house_hold = True
        if getattr(self, 'house', None):
            self.house.enter_house(animate=True)

    def menu(self, ev: tk.Event) -> None:
        self.menu_open = True
        self._build_menu()
        try:
            self.popup.update_idletasks()
            w = max(self.popup.winfo_reqwidth(), 260)
            h = max(self.popup.winfo_reqheight(), 240)
        except Exception:
            w, h = 265, 260
        mons = get_all_monitors()
        x, y = int(ev.x_root), int(ev.y_root)
        mon = next((m for m in mons if m[0] <= x < m[2] and m[1] <= y < m[3]), mons[0])
        if x + w > mon[2]:
            x = max(mon[0] + 4, mon[2] - w - 4)
        if y + h > mon[3] - 48:
            y = max(mon[1] + 4, mon[3] - 48 - h)
        try:
            self.popup.tk_popup(x, y)
        finally:
            self.menu_open = False
            try:
                self.popup.grab_release()
            except Exception:
                pass

    def react_bonk(self, push_dir: int = 1) -> None:
        self.fleeing = False
        mons = get_all_monitors()
        mon = next((m for m in mons if m[0] <= self.pos_x + WIN_W // 2 < m[2]), mons[0])
        cand_x = max(mon[0] + 10, min(mon[2] - WIN_W - 12, self.pos_x + int(push_dir) * 50))
        self.pos_x, self.pos_y = self.bus.find_free_spot(
            cand_x, self.pos_y, min_sep_x=112,
            left_bound=mon[0] + 10, right_bound=mon[2] - WIN_W - 12,
        )
        self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
        self.bus.publish(self.pos_x, self.pos_y, pose='bonk', state=self._house_state(), visible=True, force=True)
        self._play_pose_seq('bonk', 8, 95)
        self.start_jump()

    def _play_pose_seq(self, pose: str, steps: int, delay_ms: int) -> None:
        if self.anim_job:
            try:
                self.root.after_cancel(self.anim_job)
            except Exception:
                pass

        def _step(i: int) -> None:
            if self.closed or i >= steps:
                self.anim_job = None
                if hasattr(self, 'canvas') and hasattr(self, 'typing_sensor'):
                    self._render_now(pose=self._active_pose(), force=True)
                return
            self._render_now(frame=i, pose=pose, happy=(pose == 'happy'), force=True)
            self.anim_job = self.root.after(delay_ms, lambda: _step(i + 1))

        _step(0)

    def start_jump(self) -> None:
        if self.jump_step > 0 or self.closed:
            return
        self.jump_step = 1
        base_y = self.pos_y

        def _step() -> None:
            if self.closed or self.jump_step <= 0:
                return
            t = self.jump_step / float(self.jump_total)
            if t >= 1.0:
                self.jump_step = 0
                self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{base_y}')
                self._render_now(jump_phase=0.0, pose=self._active_pose())
                return
            arc = int(round(math.sin(t * math.pi) * 16))
            self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{max(0, base_y - arc)}')
            self._render_now(jump_phase=math.sin(t * math.pi), pose=self._active_pose())
            self.jump_step += 1
            self.root.after(28, _step)

        _step()

    def _set_house_pos(self, nx: int, ny: int) -> None:
        self.pos_x, self.pos_y = int(nx), int(ny)
        self.root.geometry(f'+{self.pos_x}+{self.pos_y}')
        if self.quick_bar.visible:
            self.quick_bar.reposition(self.pos_x, self.pos_y, monitors=get_all_monitors())

    def _enter_house_hide(self) -> None:
        if getattr(self, 'morph_overlay', None) is not None:
            self.morph_overlay.cancel()
        self._morph_in_progress = False
        self._transformed_to_bar = False
        self.quick_bar.hide()
        self.visible = False
        self.root.withdraw()

    def _saucer_enter_house(
        self,
        house: Optional[Dict[str, Any]] = None,
        animate: bool = True,
        now: Optional[float] = None,
        force: bool = False,
    ) -> bool:
        if house is None:
            house = self.bus.get_house_state()
        house_locked = bool(house and house.get('locked', False))
        if not force and not house_locked and not self.house.can_enter():
            return False
        if not house:
            return False
        if self.house.inside_house:
            return True
        if not animate:
            return bool(self._orig_house_enter(house=house, animate=False, now=now, force=force))
        if self.saucer_flight is not None:
            return True
        self.ride_phase = 'none'
        self.flip_x = False
        if getattr(self, 'morph_overlay', None) is not None:
            self.morph_overlay.cancel()
        self._morph_in_progress = False
        self._transformed_to_bar = False
        self.quick_bar.hide()
        hx = int(house.get('x', 0))
        hy = int(house.get('y', 0))
        tx = hx + 250 - WIN_W // 2
        ty = hy + 44 - (22 + SPRITE_SIZE // 2)
        t0 = time.monotonic() if now is None else float(now)
        self.saucer_flight = {
            'sx': float(self.pos_x), 'sy': float(self.pos_y),
            'tx': float(tx), 'ty': float(ty),
            't0': t0, 'dur': 0.56,
            'force': bool(force or house_locked),
        }
        self.saucer_scale = 1.0
        return True

    def show(self) -> None:
        if getattr(self, 'house', None) and self.house.force_outside() is False:
            return
        self._manual_house_hold = False
        self.saucer_flight = None
        self.saucer_scale = 1.0
        self.ride_phase = 'none'
        self.flip_x = False
        if getattr(self, 'house', None):
            self.house.force_outside()
        self.visible = True
        self._sync_agy_window(initial=True)
        if getattr(self, 'quick_bar', None) is not None and self.quick_bar.visible:
            # Never duplicate Gobot while transformed into board panel: collapse cleanly back to Gobot.
            self._collapse_bar_to_gobot(go_to_pin=False)
        else:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes('-topmost', True)
        self.bus.publish(
            self.pos_x, self.pos_y, pose=self._active_pose(), state=self._house_state(),
            visible=True, force=True, inside_house=False, telemetry=self._agy_telemetry(),
        )
        self._render_now(pose=self._active_pose(), force=True)
        self.start_jump()

    def hide(self) -> None:
        if getattr(self, 'morph_overlay', None) is not None:
            self.morph_overlay.cancel()
        self._morph_in_progress = False
        self._transformed_to_bar = False
        self.quick_bar.hide()
        self.visible = False
        if getattr(self, 'house', None):
            self.house.inside_house = False
        self.root.withdraw()
        self.bus.publish(
            self.pos_x, self.pos_y, visible=False, force=True,
            inside_house=False, telemetry=self._agy_telemetry(),
        )

    def request_close(self) -> None:
        self.close(confirm=True)

    def close(self, confirm: bool = False) -> None:
        if self.closed:
            return
        if confirm and not messagebox.askyesno(
            'Завершить Антигравика?',
            'Антигравик скроет быстрые 8-бит кнопки у строки чата Antigravity.\nЗавершить?',
            parent=self.root,
        ):
            return
        if confirm:
            try:
                (self.data / 'manual_close.ts').write_text(str(time.time()), encoding='utf-8')
            except OSError:
                pass
        self.closed = True
        self._force_status_ev.set()
        self._save_prefs()
        if getattr(self, 'morph_overlay', None) is not None:
            self.morph_overlay.destroy()
        self.quick_bar.destroy()
        self.bus.remove_presence()
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        self._tk_img = None
        if isinstance(getattr(self, '_photo_cache', None), dict):
            self._photo_cache.clear()
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    def run_tray(self) -> None:
        try:
            if self.tray:
                self.tray.run()
        except Exception:
            pass

    def _read_control(self) -> None:
        ctrl = self.data / 'control.json'
        if not ctrl.exists():
            return
        try:
            raw = ctrl.read_text(encoding='utf-8')
            ctrl.unlink(missing_ok=True)
            data = json.loads(raw)
            act = str(data.get('command') or data.get('action') or data.get('cmd') or '').lower()
            if act == 'summon':
                if not (self.house and self.house.inside_house and self.house.is_house_available()):
                    self.show()
            elif act == 'show':
                self.show()
            elif act == 'hide':
                apply_control_hide(
                    getattr(self, 'house', None),
                    on_hide_desktop=self.hide,
                    on_hide_docked=self._enter_house_hide,
                    bus=self.bus, x=self.pos_x, y=self.pos_y,
                    pose=self._active_pose(), state=self._house_state(),
                    telemetry=self._agy_telemetry(),
                )
            elif act == 'toggle_bar':
                self.toggle_quick_bar()
            elif act == 'enter_house':
                self._manual_enter_house()
            elif act == 'leave_house':
                self._manual_house_hold = False
                if self.house:
                    self.house.leave_house()
            elif act == 'quit':
                self.close(confirm=False)
        except Exception:
            pass

    def poll(self) -> None:
        if self.closed:
            return
        while True:
            try:
                act = self.actions.get_nowait()
            except queue.Empty:
                break
            if isinstance(act, tuple) and act[0] == 'status':
                self.deck_status = act[1]
                self.quick_bar.update_status(self.deck_status)
                if not self.demo:
                    self._check_pending_relay_switch()
                    self.evaluate_auto_compact()
            elif isinstance(act, tuple) and act[0] == 'relay_switched':
                _kind, nav_res = act
                if isinstance(nav_res, dict) and nav_res.get('switched_ui'):
                    if getattr(self, 'quick_bar', None) is not None:
                        self.quick_bar.set_toast('🚀 Перенос в новый чат!', '#38bdf8')
                    self._play_pose_seq('happy', 6, 90)
            elif isinstance(act, tuple) and act[0] == 'gear_sync_done':
                _kind, g_num, g_lbl, g_col, sync_res = act
                if g_num == getattr(self, '_selected_gear', g_num):
                    if isinstance(sync_res, dict) and sync_res.get('confirmed'):
                        self._confirmed_cortex = dict(sync_res)
                        preset = str(sync_res.get('confirmed_preset') or sync_res.get('preset') or '')
                        if getattr(self, 'quick_bar', None) is not None:
                            self.quick_bar.set_toast(f'✓ КПП {g_num} · {g_lbl} → {preset}', g_col)
                    else:
                        self._confirmed_cortex = None
                        if getattr(self, 'quick_bar', None) is not None:
                            self.quick_bar.set_toast(f'⚠ КПП {g_num} · нет подтвержд. Cortex', '#EA4335')
            elif isinstance(act, tuple) and act[0] == 'dispatch_done':
                _kind, label, res = act
                if res.get('ok'):
                    self.quick_bar.set_toast(f'[OK] Отправлено: {label}', '#34A853')
                    self._play_pose_seq('happy', 6, 90)
                else:
                    err = res.get('error') or 'окно Antigravity не найдено'
                    self.quick_bar.set_toast(f'[!] {err}', '#EA4335')
                    self._play_pose_seq('alert', 6, 95)
                self._force_status_ev.set()
            elif act == 'show':
                self.show()
            elif act == 'toggle_bar':
                if self._is_in_bar_or_morph_form():
                    self.toggle_quick_bar()
                else:
                    self.show()
                    self.toggle_quick_bar()
            elif act == 'enter_house':
                self._manual_enter_house()
            elif act == 'close':
                self.request_close()
                if self.closed:
                    return
        if QUIT_FLAG_DEFAULT.exists():
            self.close(confirm=False)
            return
        self._read_control()
        ev = self.bus.poll_event()
        if ev and ev.get('type') == 'bonk':
            self.react_bonk(push_dir=int(ev.get('push_dir', 1)))
        self.root.after(200, self.poll)

    def tick(self) -> None:
        if self.closed:
            return
        house = getattr(self, 'house', None)
        house_phase = None
        pose = 'idle'
        try:
            mono = time.monotonic()
            self.anim_tick = (self.anim_tick + 1) % 16
            if self.anim_tick % 4 == 0:
                self._sync_agy_window(initial=False)
            if not self.demo and self.deck_status:
                self.evaluate_auto_compact(now=mono)
            if house:
                house.step(state=self._house_state(), now=mono)
            house_phase = house.enter_phase if house else None
            if self._is_in_bar_or_morph_form():
                self._enforce_single_form_invariant()
            busy_motion = (self.ride_phase != 'none') or (self.saucer_flight is not None) or self._is_in_bar_or_morph_form()
            if self.visible and not (house and house.inside_house) and not busy_motion and (
                house_phase is not None or (not self.fleeing and not self.anim_job and not self.menu_open)
            ):
                if house_phase == 'walk':
                    self.flee_dir = getattr(house, '_enter_dir', self.flee_dir)
                    pose = 'walk'
                else:
                    pose = self._active_pose()
                self._render_now(pose=pose)
                if house_phase is None:
                    self.bus.publish(
                        self.pos_x, self.pos_y, pose=pose, state=self._house_state(),
                        visible=True, telemetry=self._agy_telemetry(),
                    )
        except Exception:
            pass
        if house_phase is not None:
            delay_ms = 36
        elif self._is_in_bar_or_morph_form() or (house and house.inside_house):
            delay_ms = 500
        elif pose == 'chibi':
            delay_ms = 420
        else:
            delay_ms = 260
        self.root.after(delay_ms, self.tick)

    def step_motion(self, now: Optional[float] = None) -> None:
        """Advance Saucer flight OR Motorcycle typing ride along Antigravity input."""
        t = time.monotonic() if now is None else float(now)
        sf = self.saucer_flight
        if sf is not None:
            el = max(0.0, t - float(sf['t0']))
            dur = max(0.2, float(sf['dur']))
            u = min(1.0, el / dur)
            s_flip = float(sf['tx']) < float(sf['sx'])
            if u < 0.27:
                self.saucer_scale = 1.0
                ny = int(round(sf['sy'] - 8.0 * (u / 0.27)))
                self._set_house_pos(int(round(sf['sx'])), ny)
                self._render_now(frame=int(u * 12), pose='transform_saucer', flip_x=s_flip, force=True)
            elif u < 1.0:
                v = (u - 0.27) / 0.73
                eased = v * v * (3.0 - 2.0 * v)
                nx = sf['sx'] + (sf['tx'] - sf['sx']) * eased
                ny = (sf['sy'] - 8.0) + (sf['ty'] - (sf['sy'] - 8.0)) * eased - math.sin(math.pi * v) * 26.0
                self.saucer_scale = max(0.38, 1.0 - 0.62 * max(0.0, (v - 0.45) / 0.55))
                self._set_house_pos(int(round(nx)), int(round(ny)))
                self._render_now(frame=int(el * 24), pose='saucer', flip_x=s_flip, force=True)
            else:
                tx, ty = int(round(sf['tx'])), int(round(sf['ty']))
                force_enter = bool(sf.get('force', False))
                self.saucer_flight = None
                self.saucer_scale = 1.0
                self.house._finish_enter(tx, ty, force=force_enter)
            return

        fg_live = is_antigravity_foreground() if getattr(self, '_live_fg_probe', False) else bool(self._agy_was_fg)
        if fg_live:
            self._agy_was_fg = True
        is_fg = bool(fg_live and not self.drag)
        cps = self.typing_sensor.sample(is_fg=is_fg, now=t)
        self.ride_cps = cps
        if self.typing_sensor.last_edge_ts > float(getattr(self, '_last_seen_edge_ts', 0.0)):
            self._last_seen_edge_ts = self.typing_sensor.last_edge_ts
            self._last_key_wall = time.time()
        idle_s = self.typing_sensor.idle_sec(now=t)
        rect = self.last_agy_rect

        if idle_s >= 4.5:
            self._bar_dismissed_while_typing = False

        if self.ride_phase == 'none':
            if is_fg and idle_s < 0.45:
                self._last_interact_mono = t
                self._chibi_gag_until = 0.0
                house = getattr(self, 'house', None)
                if (
                    self.auto_dock
                    and not getattr(self, '_manual_house_hold', False)
                    and house is not None
                    and house.inside_house
                ):
                    self.parked_at_input = False
                    house.leave_house()
                    self._sync_agy_window(initial=True)
                    rect = self.last_agy_rect

                if self.visible and not getattr(self, 'fleeing', False):
                    mons = get_all_monitors()
                    if rect is not None and self.auto_dock:
                        active_pos, _garage_pos = self._input_and_garage_positions(rect, mons)
                    else:
                        active_pos = (self.pos_x, self.pos_y)

                    if not getattr(self, 'parked_at_input', False):
                        if abs(active_pos[0] - self.pos_x) > 16:
                            self._ride_waypoints = []
                            self.ride_park_pos = active_pos
                            self._ride_goal = 'arrive'
                            self.ride_dir = 1 if active_pos[0] >= self.pos_x else -1
                            self.flip_x = (self.ride_dir < 0)
                            self.ride_phase = 'to_bike'
                            self.ride_phase_step = 0
                            return
                        self.parked_at_input = True

                    rest_flip = (str(getattr(self, 'dock_anchor', 'br')).lower() == 'bl')
                    self._render_now(pose='sit', flip_x=rest_flip)
                    if not self.quick_bar.visible and not getattr(self, '_bar_dismissed_while_typing', False):
                        self._expand_gobot_to_bar(mons, self._composer_avoid_rect(mons))
                        self._bar_auto_opened = True
                return

            if (
                self.visible
                and self.quick_bar.visible
                and getattr(self, '_bar_pinned_manual', False)
                and idle_s >= 180.0
                and (t - float(getattr(self, '_bar_opened_mono', 0.0))) >= 180.0
                and not self._is_pointer_near_ui()
            ):
                self._bar_pinned_manual = False
                self._bar_auto_opened = False
                self._collapse_bar_to_gobot(go_to_pin=True, animate=True)
                self._save_prefs()
                return

            if (
                self.visible
                and not getattr(self, 'fleeing', False)
                and not self.quick_bar.visible
                and not (getattr(self, 'house', None) and self.house.inside_house)
            ):
                if getattr(self, 'parked_at_input', False) and rect is not None and idle_s >= 18.0 and not self._is_pointer_near_ui():
                    self._start_retreat_to_garage()
                    return
                next_cr = float(getattr(self, '_next_cruise_mono', 0.0))
                if next_cr > 0.0 and t >= next_cr and idle_s >= 26.0 and not self._is_pointer_near_ui():
                    self.start_joyride_lap(now=t)
                    return
            return

        if self.ride_phase == 'to_bike':
            self._render_now(frame=self.ride_phase_step, pose='transform_bike', flip_x=self.flip_x, force=True)
            self.ride_phase_step += 1
            if self.ride_phase_step >= 3:
                self.ride_phase = 'arriving'
            return

        if self.ride_phase == 'arriving':
            if getattr(self, '_ride_goal', 'arrive') in ('retreat', 'cruise') and is_fg and idle_s < 0.45 and rect is not None:
                mons = get_all_monitors()
                active_pos, _garage_pos = self._input_and_garage_positions(rect, mons)
                self._ride_waypoints = []
                self.ride_park_pos = active_pos
                self._ride_goal = 'arrive'
            px, py = self.ride_park_pos or (self.pos_x, self.pos_y)
            dx = px - self.pos_x
            step = 12
            if abs(dx) <= step:
                self.pos_x, self.pos_y = px, py
                self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
                wps = list(getattr(self, '_ride_waypoints', []) or [])
                if wps:
                    nxt = wps.pop(0)
                    self._ride_waypoints = wps
                    self.ride_park_pos = nxt
                    self.ride_dir = 1 if nxt[0] >= self.pos_x else -1
                    self.flip_x = (self.ride_dir < 0)
                    self._render_now(frame=int(t * 24), pose='bike', flip_x=self.flip_x, force=True)
                else:
                    self.ride_phase = 'to_gobot'
                    self.ride_phase_step = 0
            else:
                self.ride_dir = 1 if dx > 0 else -1
                self.flip_x = (self.ride_dir < 0)
                self.pos_x += self.ride_dir * step
                self.pos_y = py
                self.root.geometry(f'{WIN_W}x{WIN_H}+{self.pos_x}+{self.pos_y}')
                pose = 'bike_turbo' if (getattr(self, '_ride_goal', 'arrive') == 'arrive' and cps >= 3.5) else 'bike'
                self._render_now(frame=int(t * 24), pose=pose, flip_x=self.flip_x, force=True)
            return

        if self.ride_phase == 'to_gobot':
            self._render_now(frame=2 - min(2, self.ride_phase_step), pose='transform_bike', flip_x=self.flip_x, force=True)
            self.ride_phase_step += 1
            if self.ride_phase_step >= 3:
                self.ride_phase = 'none'
                rest_flip = (str(getattr(self, 'dock_anchor', 'br')).lower() == 'bl')
                self.flip_x = rest_flip
                if getattr(self, '_ride_goal', 'arrive') == 'arrive':
                    self.parked_at_input = True
                    self._render_now(pose='sit', flip_x=rest_flip, force=True)
                    if self.visible and not self.quick_bar.visible and not getattr(self, '_bar_dismissed_while_typing', False):
                        mons = get_all_monitors()
                        self._expand_gobot_to_bar(mons, self._composer_avoid_rect(mons))
                        self._bar_auto_opened = True
                else:
                    if getattr(self, '_ride_goal', '') == 'retreat':
                        self.parked_at_input = False
                    self._render_now(pose=self._active_pose(), flip_x=rest_flip, force=True)

    def _motion_loop(self) -> None:
        if self.closed:
            return
        try:
            self.step_motion()
        except Exception:
            pass
        if self.ride_phase != 'none' or self.saucer_flight is not None or self.typing_sensor.idle_sec() < 2.0:
            delay_ms = 38
        elif getattr(self, '_agy_was_fg', False):
            delay_ms = 140
        else:
            delay_ms = 260
        self.root.after(delay_ms, self._motion_loop)

    def _schedule_blink(self) -> None:
        if self.closed:
            return
        if self.visible and self.ride_phase == 'none' and self.saucer_flight is None and not self.fleeing and not self.anim_job:
            p = self._active_pose()
            self._render_now(blink=True, pose=p)
            self.root.after(150, lambda: self._render_now(blink=False, pose=p) if not self.closed else None)
        self.root.after(random.randint(3200, 6500), self._schedule_blink)


def _acquire_mutex():
    if os.name != 'nt':
        return True
    try:
        h = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
        return None if ctypes.windll.kernel32.GetLastError() == 183 else h
    except Exception:
        return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--demo', action='store_true')
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--follow-antigravity', action='store_true')
    args = ap.parse_args()
    if args.replace and not args.demo:
        replace_running_instance(ROOT, BUDDY_TITLE, MUTEX_NAME)
    if not args.demo and not _acquire_mutex():
        return
    root = tk.Tk()
    app = AntigravityBuddyApp(root, demo=args.demo, follow_antigravity=args.follow_antigravity)
    try:
        root.mainloop()
    finally:
        app.close(confirm=False)


if __name__ == '__main__':
    main()
