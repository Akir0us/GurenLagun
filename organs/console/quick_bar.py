"""K.I.T.T. OBSIDIAN MASTER (199x208 px) Quick Bar Console for Antigravity Gobot Buddy.

Uses `WS_EX_NOACTIVATE` (`0x08000000`) so clicking any control NEVER steals keyboard focus
from `Antigravity.exe`. Renders a 4-zone retro obsidian console (visor telemetry, 5-speed
gated T-handle gearbox, aviation БУСТ + TURBO BANANA bay, route rockers + memory toggles
including 1-click ПИЛОТ auto-relay) with collapsible 8-role skills drawer (`<= 336 px`).
"""
from __future__ import annotations

import inspect
import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Tuple
from PIL import Image, ImageTk

from organs.ide_bridge.agy_window_bridge import apply_noactivate_exstyle
from organs.console.kitt_master_art import (
    GEAR_BY_NUM,
    KITT_H,
    KITT_HITBOXES,
    KITT_OX,
    KITT_OY,
    KITT_W,
    gear_from_y,
    gear_handle_rect,
    hit_test_kitt,
    render_kitt_master_panel,
)
from organs.console.quick_bar_art import render_arcade_keycap
from organs.console.quick_bar_tooltip import ArcadeCalloutTooltip

BG_OUTER = '#0b0d10'
BG_RIM = '#262b33'
BG_BODY = '#0b0d10'
BG_HEADER = '#12161d'
FG_TEXT = '#f2f6ff'
FG_DIM = '#8b98b8'
TRANS_KEY = '#ff00ff'
TRANS_RGBA = (255, 0, 255, 255)

HEX_BLUE = '#4285F4'
HEX_RED = '#EA4335'
HEX_YELLOW = '#FBBC05'
HEX_GREEN = '#34A853'
HEX_CYAN = '#38bdf8'
HEX_PINK = '#f43f5e'

# (title, subtitle, buddy_role, slash_cmd, accent, pre_action)
SLASH_SPECS: List[Tuple[str, str, str, str, str, Optional[Dict[str, Any]]]] = [
    ('Сжать', '', 'compact', '/compact', HEX_GREEN, {'action': 'compact_rom', 'source': 'agy-buddy'}),
    ('Турбо', '', 'boost', '/boost', HEX_PINK, {'action': 'set_mode', 'preset': 'smart-otk', 'source': 'agy-buddy'}),
    ('План', '', 'plan', '/plan', HEX_BLUE, None),
    ('До конца', '', 'goal', '/goal', HEX_YELLOW, None),
    ('Вопросы', '', 'grill', '/grill-me', HEX_RED, None),
    ('Фрактал', '', 'learn', '/fractal', HEX_CYAN, None),
]
SLASH_BUTTONS = [(t, s, a, p) for (t, _sub, _r, s, a, p) in SLASH_SPECS]

MODE_SPECS: List[Tuple[str, str, str, str]] = [
    ('Соло', 'solo', 'solo-max', HEX_YELLOW),
    ('ОТК', 'otk', 'smart-otk', HEX_BLUE),
    ('Макс', 'full', 'full-max', HEX_RED),
    ('Авто', 'eco', 'eco-agents', HEX_GREEN),
    ('Сейв', 'rom', 'compact_rom', HEX_CYAN),
]
MODE_BUTTONS = [(t, k, a) for (t, _r, k, a) in MODE_SPECS]

SKILL_SPECS: List[Tuple[str, str, str, str]] = [
    ('Инженер', 'engineering', 'skill_engineering', HEX_YELLOW),
    ('Аналитика', 'analytics', 'skill_analytics', HEX_GREEN),
    ('Dev/IDE', 'dev', 'skill_dev', HEX_BLUE),
    ('Юрист', 'legal', 'skill_legal', HEX_RED),
    ('Финансы', 'finance', 'skill_finance', HEX_GREEN),
    ('Дизайн', 'design', 'skill_design', '#f472b6'),
    ('Щитки', 'hardware', 'skill_hardware', HEX_YELLOW),
    ('Штурм', 'brainstorm', 'skill_brainstorm', HEX_CYAN),
]
SKILL_BUTTONS = [(t, k, a) for (t, _r, k, a) in SKILL_SPECS]

_GEAR_TO_PRESET = {1: 'eco-agents', 2: 'eco-agents', 3: 'eco-agents', 4: 'smart-otk', 5: 'full-max'}
_MODE_HITBOX = {
    'solo-max': 'gear_5',
    'full-max': 'gear_5',
    'smart-otk': 'gear_4',
    'eco-agents': 'gear_2',
    'compact_rom': '/compact',
}
_GEAR_TUNNEL = (12 + KITT_OX, 64 + KITT_OY, 86 + KITT_OX, 174 + KITT_OY)
_ROUTE_LABELS: Dict[str, str] = {'/plan': 'ПЛАН', '/grill-me': 'ВОПРОСЫ', '/goal': 'ГОЛ!'}
# Hazard blink curve (~1.05s cycle = 14 x 75ms, slightly slower than Japanese ~0.7s with smooth incandescent fade)
_HAZARD_CURVE: Tuple[float, ...] = (
    0.38, 0.86, 1.0, 1.0, 0.96, 0.78, 0.56, 0.36, 0.20, 0.10, 0.0, 0.0, 0.0, 0.0,
)
_HAZARD_STEP_MS = 75


class _ArcadeKeycap(tk.Label):
    """Tactile PIL-rendered 3D pixel keycap used inside the collapsible 8-role skills drawer."""

    def __init__(
        self, parent: tk.Widget, width: int, height: int, title: str, subtitle: str,
        role: str, accent: str, command: Callable[[], None], icon_scale: int = 1,
    ) -> None:
        super().__init__(parent, bd=0, highlightthickness=0, bg=BG_BODY, cursor='hand2')
        self._key_w, self._key_h = int(width), int(height)
        self._title, self._subtitle, self._role = title, subtitle, role
        self._accent, self._cmd, self._scale = accent, command, int(icon_scale)
        self._state, self._active = 'normal', False
        self._photo: Optional[ImageTk.PhotoImage] = None
        self._refresh()
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<ButtonPress-1>', self._on_press)
        self.bind('<ButtonRelease-1>', self._on_release)

    def _refresh(self) -> None:
        pil_img = render_arcade_keycap(
            self._key_w, self._key_h, self._title, self._subtitle,
            self._role, self._accent, self._state, self._active, self._scale,
        )
        self._photo = ImageTk.PhotoImage(pil_img)
        self.configure(image=self._photo)

    def set_active(self, active: bool) -> None:
        val = bool(active)
        if val != self._active:
            self._active = val
            self._refresh()

    def set_title(self, title: str, active: Optional[bool] = None) -> None:
        self.set_style(title=title, active=active)

    def set_style(
        self, title: Optional[str] = None, accent: Optional[str] = None, active: Optional[bool] = None,
    ) -> None:
        changed = False
        if title is not None and title != self._title:
            self._title = title
            changed = True
        if accent is not None and accent != self._accent:
            self._accent = accent
            changed = True
        if active is not None and bool(active) != self._active:
            self._active = bool(active)
            changed = True
        if changed:
            self._refresh()

    def _on_enter(self, _e: tk.Event) -> None:
        if self._state != 'pressed':
            self._state = 'hover'
            self._refresh()

    def _on_leave(self, _e: tk.Event) -> None:
        self._state = 'normal'
        self._refresh()

    def _on_press(self, _e: tk.Event) -> None:
        self._state = 'pressed'
        self._refresh()

    def _on_release(self, ev: tk.Event) -> None:
        inside = (0 <= ev.x <= self._key_w and 0 <= ev.y <= self._key_h)
        self._state = 'hover' if inside else 'normal'
        self._refresh()
        if inside:
            self._cmd()


class _KittHitboxProxy:
    """Geometry/state proxy exposing a canvas hitbox as a widget-like object for tooltips & tests."""

    def __init__(self, canvas: tk.Canvas, bbox: Tuple[int, int, int, int], title: str = '', on_change: Optional[Callable[[], None]] = None) -> None:
        self._canvas = canvas
        self._bbox = tuple(int(v) for v in bbox)
        self._title = str(title)
        self._accent = ''
        self._active = False
        self._on_change = on_change

    def winfo_rootx(self) -> int:
        return int(self._canvas.winfo_rootx()) + self._bbox[0]

    def winfo_rooty(self) -> int:
        return int(self._canvas.winfo_rooty()) + self._bbox[1]

    def winfo_width(self) -> int:
        return max(1, self._bbox[2] - self._bbox[0])

    def winfo_height(self) -> int:
        return max(1, self._bbox[3] - self._bbox[1])

    def set_active(self, active: bool) -> None:
        val = bool(active)
        if val != self._active:
            self._active = val
            if self._on_change:
                self._on_change()

    def set_title(self, title: str, active: Optional[bool] = None) -> None:
        self.set_style(title=title, active=active)

    def set_style(
        self, title: Optional[str] = None, accent: Optional[str] = None, active: Optional[bool] = None,
    ) -> None:
        changed = False
        if title is not None and title != self._title:
            self._title = title
            changed = True
        if accent is not None and accent != self._accent:
            self._accent = accent
            changed = True
        if active is not None and bool(active) != self._active:
            self._active = bool(active)
            changed = True
        if changed and self._on_change:
            self._on_change()


def _apply_colorkey(pil_img: Image.Image) -> Image.Image:
    """Replace transparent pixels (alpha < 128) with exact magenta colorkey for crisp 8-bit corners."""
    rgba = pil_img.convert('RGBA')
    px = rgba.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            if px[x, y][3] < 128:
                px[x, y] = TRANS_RGBA
            elif px[x, y][3] != 255:
                r, g, b, _ = px[x, y]
                px[x, y] = (r, g, b, 255)
    return rgba


class AntigravityQuickBar:
    """Frameless K.I.T.T. OBSIDIAN MASTER v4 (215x218 px) console for Antigravity Gobot Buddy."""

    def __init__(
        self,
        root: tk.Misc,
        on_slash: Callable[[str, Optional[Dict[str, Any]], str], None],
        on_mode: Callable[[str], None],
        on_skill: Callable[[str], None],
        on_close: Optional[Callable[[], None]] = None,
        on_move: Optional[Callable[[Optional[Tuple[int, int]]], None]] = None,
        custom_pos: Optional[Tuple[int, int]] = None,
        on_auto_compact: Optional[Callable[[], None]] = None,
        auto_compact: bool = True,
        on_gear: Optional[Callable[[int], None]] = None,
        on_banana: Optional[Callable[[], None]] = None,
        on_autopilot: Optional[Callable[[], None]] = None,
        on_auto_relay: Optional[Callable[[], None]] = None,
        auto_relay: bool = False,
        on_horn: Optional[Callable[[], None]] = None,
        on_fractal: Optional[Callable[[], None]] = None,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_open_menu: Optional[Callable[[], None]] = None,
        close_label: str = 'Закрыть Гуррен-Лаганн',
    ) -> None:
        self.root = root
        self.on_open_settings = on_open_settings
        self.on_open_menu = on_open_menu
        self.close_label = close_label
        self.on_slash = on_slash
        self.on_mode = on_mode
        self.on_skill = on_skill
        self.on_close = on_close
        self.on_move = on_move
        self.on_auto_compact = on_auto_compact
        self.on_gear = on_gear
        self.on_banana = on_banana
        self.on_autopilot = on_autopilot
        self.on_auto_relay = on_auto_relay
        self.on_horn = on_horn
        self.on_fractal = on_fractal

        self._auto_compact_enabled = bool(auto_compact)
        self._auto_relay_enabled = bool(auto_relay)
        self._compact_urgent = False
        self._compact_countdown: Optional[int] = None
        self._active_gear = 4
        self._gear_anim_pos: float = 4.0
        self._gear_anim_job: Optional[str] = None
        self._gear_unlocked: bool = False
        self._gear_unlock_job: Optional[str] = None
        self._gear_drag_moved: bool = False
        self._gear_drag_start_y: int = 0
        self._tok_k = 0
        self._red_k = 145
        self._zone = 'healthy'
        self._headlight_on = False
        self._turn_blink = ''
        self._turn_job: Optional[str] = None
        self._turn_ticks = 0
        self._turn_target = ''
        self._hazard_idx = 0
        self._hazard_level = 0.0
        self._hazard_job: Optional[str] = None
        self._boost_active = False
        self._boost_state: int = 0
        self._boost_job: Optional[str] = None
        self._horn_active: bool = False
        self._horn_job: Optional[str] = None
        self._route_armed: Optional[str] = None
        self._route_fired: Optional[str] = None
        self._route_job: Optional[str] = None
        self._fractal_armed: bool = False
        self._fractal_active: bool = False
        self._fractal_job: Optional[str] = None
        self._toast_text = ''
        self._toast_hex = FG_DIM
        self._hover_key: Optional[str] = None
        self._press_key: Optional[str] = None
        self._shifter_dragging = False
        self._last_tooltip_key: Optional[str] = None

        self.visible = False
        self.skills_open = False
        self.custom_pos: Optional[Tuple[int, int]] = (
            (int(custom_pos[0]), int(custom_pos[1])) if custom_pos is not None else None
        )
        self._pos_x: int = self.custom_pos[0] if self.custom_pos else 0
        self._pos_y: int = self.custom_pos[1] if self.custom_pos else 0
        self._drag_state: Optional[Tuple[int, int, int, int, bool]] = None
        self._expanded_shift_dy: int = 0
        self._last_buddy_box: Tuple[int, int, int, int] = (0, 0, 112, 134)
        self._last_monitors: Optional[List[Tuple[int, int, int, int]]] = None
        self._last_avoid_rect: Optional[Tuple[int, int, int, int]] = None
        self._slash_btns: Dict[str, _KittHitboxProxy] = {}
        self._mode_btns: Dict[str, _KittHitboxProxy] = {}
        self._proxies: Dict[str, _KittHitboxProxy] = {}
        self._console_photo: Optional[ImageTk.PhotoImage] = None
        self._last_console_sig: Optional[Tuple[Any, ...]] = None
        self._console_dirty: bool = True

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=TRANS_KEY)
        try:
            self.win.attributes('-transparentcolor', TRANS_KEY)
        except tk.TclError:
            self.win.configure(bg=BG_OUTER)
        self.win.attributes('-topmost', True)
        self.tooltip = ArcadeCalloutTooltip(root, auto_hide_ms=3500)

        self._build_ui()
        apply_noactivate_exstyle(self.win)

    def _build_ui(self) -> None:
        self.canvas = tk.Canvas(
            self.win, width=KITT_W, height=KITT_H, bg=TRANS_KEY,
            bd=0, highlightthickness=0, cursor='fleur',
        )
        self.canvas.pack()
        self.hdr = self.canvas
        self._canvas_img_id = self.canvas.create_image(0, 0, anchor='nw')

        # Build widget-like proxies for all hitboxes (tooltips & test compatibility)
        for key, bbox in KITT_HITBOXES.items():
            px = _KittHitboxProxy(self.canvas, bbox)
            self._proxies[key] = px
        for title, _sub, _role, slash_txt, _acc, _pre in SLASH_SPECS:
            bbox = KITT_HITBOXES.get(slash_txt, (98, 160, 126, 190))
            px = _KittHitboxProxy(self.canvas, bbox, title=title)
            self._slash_btns[slash_txt] = px
            self._proxies[slash_txt] = px
        for title, _role, mkey, _acc in MODE_SPECS:
            bbox = KITT_HITBOXES.get(_MODE_HITBOX.get(mkey, 'gear_4'), (12, 86, 86, 107))
            self._mode_btns[mkey] = _KittHitboxProxy(self.canvas, bbox, title=title)

        self.auto_compact_key = self._proxies['auto_compact']
        self.reset_key = self._proxies['reset']
        self.reset_key.set_active(self.custom_pos is not None)
        self.skills_toggle_btn = self._proxies['skills_toggle']

        # Collapsible 8-role skills drawer (2 cols x 4 rows, height ~108 px -> total <= 316 px)
        self.skills_frame = tk.Frame(
            self.win, bg=BG_BODY, padx=3, pady=3,
            highlightbackground=BG_RIM, highlightthickness=1,
        )
        for idx, (title, role, skey, accent) in enumerate(SKILL_SPECS):
            r, c = divmod(idx, 2)
            key = _ArcadeKeycap(
                self.skills_frame, 93, 24, title, '', role, accent,
                lambda k=skey: self.on_skill(k), icon_scale=1,
            )
            key.grid(row=r, column=c, padx=1, pady=1)
            self._attach_tooltip(key, skey)

        self.hdr_menu = tk.Menu(
            self.win, tearoff=False, bg=BG_HEADER, fg=FG_TEXT,
            activebackground=HEX_BLUE, activeforeground='#ffffff',
            relief='flat', bd=1, font=('Segoe UI', 9),
        )
        self.canvas.bind('<Motion>', self._on_canvas_motion)
        self.canvas.bind('<Leave>', self._on_canvas_leave)
        self.canvas.bind('<ButtonPress-1>', self._on_canvas_press)
        self.canvas.bind('<B1-Motion>', self._on_canvas_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_canvas_release)
        self.canvas.bind('<MouseWheel>', self._on_canvas_wheel)
        self.canvas.bind('<Button-3>', self._show_hdr_menu)

        self._render_console(force=True)

    def _attach_tooltip(self, widget: tk.Widget, tip_key: str) -> None:
        widget.bind(
            '<Enter>',
            lambda _e, w=widget, k=tip_key: self.tooltip.show_for_widget(k, w, self.win, self._last_monitors),
            add='+',
        )
        widget.bind('<Leave>', lambda _e: self.tooltip.schedule_hide(), add='+')
        widget.bind('<ButtonPress-1>', lambda _e: self.tooltip.hide_now(), add='+')

    def render_panel_snapshot(self) -> Image.Image:
        """Render current K.I.T.T. console state as an RGBA PIL image for morph frames."""
        return render_kitt_master_panel(
            active_gear=self._active_gear,
            tok_k=self._tok_k,
            red_k=self._red_k,
            zone=self._zone,
            auto_compact=self._auto_compact_enabled,
            compact_urgent=self._compact_urgent,
            countdown_sec=self._compact_countdown,
            headlight_on=self._headlight_on,
            turn_blink=self._turn_blink,
            boost_active=self._boost_active,
            skills_open=self.skills_open,
            pinned=(self.custom_pos is not None),
            toast_text=self._toast_text,
            toast_hex=self._toast_hex,
            hover_key=self._hover_key,
            press_key=self._press_key,
            hazard_level=self._hazard_level,
            auto_relay=self._auto_relay_enabled,
            gear_pos=self._gear_anim_pos,
            boost_state=self._boost_state,
            horn_active=self._horn_active,
            route_armed=self._route_armed,
            route_fired=self._route_fired,
            fractal_armed=self._fractal_armed,
            fractal_active=self._fractal_active,
            gear_unlocked=self._gear_unlocked,
        )

    def current_pos(self) -> Tuple[int, int]:
        """Return current screen (x, y) of the K.I.T.T. console window."""
        try:
            if self.visible:
                return (int(self.win.winfo_rootx()), int(self.win.winfo_rooty()))
        except Exception:
            pass
        return (int(getattr(self, '_pos_x', 0)), int(getattr(self, '_pos_y', 0)))

    def _render_console(self, force: bool = False) -> None:
        pinned = (self.custom_pos is not None)
        sig = (
            self._active_gear,
            self._tok_k,
            self._red_k,
            self._zone,
            self._auto_compact_enabled,
            self._compact_urgent,
            self._compact_countdown,
            self._headlight_on,
            self._turn_blink,
            self._boost_active,
            self.skills_open,
            pinned,
            self._toast_text,
            self._toast_hex,
            self._hover_key,
            self._press_key,
            round(float(self._hazard_level), 3),
            self._auto_relay_enabled,
            round(float(self._gear_anim_pos), 3),
            self._boost_state,
            self._horn_active,
            self._route_armed,
            self._route_fired,
            self._fractal_armed,
            self._fractal_active,
            self._gear_unlocked,
        )
        if not force:
            if sig == self._last_console_sig and not self._console_dirty:
                return
            if not self.visible:
                self._console_dirty = True
                return
        self._last_console_sig = sig
        self._console_dirty = False
        dash_lit = bool(self._headlight_on or self._auto_relay_enabled)
        if hasattr(self, 'skills_frame'):
            try:
                self.skills_frame.configure(
                    bg='#142233' if dash_lit else BG_BODY,
                    highlightbackground='#5ee0ff' if self._auto_relay_enabled else ('#4ec4f0' if dash_lit else BG_RIM),
                )
            except Exception:
                pass
        img = self.render_panel_snapshot()
        self._console_photo = ImageTk.PhotoImage(_apply_colorkey(img))
        self.canvas.itemconfigure(self._canvas_img_id, image=self._console_photo)

    def _stop_hazard_timer(self) -> None:
        if self._hazard_job is not None:
            try:
                self.win.after_cancel(self._hazard_job)
            except Exception:
                pass
            self._hazard_job = None
        self._hazard_level = 0.0

    def _sync_hazard_timer(self) -> None:
        if self.visible and self._auto_compact_enabled:
            if self._hazard_job is None:
                self._hazard_idx = 0
                self._step_hazard()
        else:
            was_lit = (self._hazard_level > 0.0)
            self._stop_hazard_timer()
            if was_lit:
                self._render_console()

    def _step_hazard(self) -> None:
        if not (self.visible and self._auto_compact_enabled):
            self._stop_hazard_timer()
            self._render_console()
            return
        self._hazard_level = _HAZARD_CURVE[self._hazard_idx % len(_HAZARD_CURVE)]
        self._hazard_idx = (self._hazard_idx + 1) % len(_HAZARD_CURVE)
        self._render_console()
        try:
            self._hazard_job = self.win.after(_HAZARD_STEP_MS, self._step_hazard)
        except Exception:
            self._hazard_job = None

    def flash_turn(self, side: str = 'turn_left', pulses: int = 4) -> None:
        """Blink decorative 80s turn signal arrow (◄/►) without moving the window."""
        target = 'turn_right' if 'right' in str(side).lower() else 'turn_left'
        if self._turn_job is not None:
            try:
                self.win.after_cancel(self._turn_job)
            except Exception:
                pass
            self._turn_job = None
        self._turn_target = target
        self._turn_ticks = max(2, int(pulses) * 2)
        self._step_turn_blink()

    def _step_turn_blink(self) -> None:
        if self._turn_ticks <= 0:
            self._turn_blink = ''
            self._turn_job = None
            self._render_console()
            return
        self._turn_blink = self._turn_target if (self._turn_ticks % 2 == 0) else ''
        self._turn_ticks -= 1
        self._render_console()
        try:
            self._turn_job = self.win.after(190, self._step_turn_blink)
        except Exception:
            self._turn_job = None

    @staticmethod
    def _in_tunnel(x: int, y: int) -> bool:
        return _GEAR_TUNNEL[0] <= x <= _GEAR_TUNNEL[2] and _GEAR_TUNNEL[1] <= y <= _GEAR_TUNNEL[3]

    def _stop_gear_anim(self) -> None:
        if self._gear_anim_job is not None:
            try:
                self.win.after_cancel(self._gear_anim_job)
            except Exception:
                pass
            self._gear_anim_job = None

    def _animate_gear_to(self, target: int) -> None:
        t_pos = float(max(1, min(5, int(target))))
        if not self.visible or abs(self._gear_anim_pos - t_pos) < 0.04:
            self._stop_gear_anim()
            self._gear_anim_pos = t_pos
            self._render_console()
            return
        if self._gear_anim_job is None:
            self._step_gear_anim()

    def _step_gear_anim(self) -> None:
        self._gear_anim_job = None
        target = float(self._active_gear)
        diff = target - self._gear_anim_pos
        if not self.visible or abs(diff) <= 0.08:
            self._gear_anim_pos = target
            self._render_console()
            return
        step = diff * 0.38
        if abs(step) < 0.12:
            step = 0.12 if diff > 0 else -0.12
        self._gear_anim_pos += step
        self._render_console()
        try:
            self._gear_anim_job = self.win.after(24, self._step_gear_anim)
        except Exception:
            self._gear_anim_pos = target

    def _set_gear_local(self, gear: int, notify: bool = True) -> None:
        g = max(1, min(5, int(gear)))
        if g == self._active_gear and not notify:
            return
        changed = (g != self._active_gear)
        self._active_gear = g
        self._boost_active = (self._boost_state >= 2)
        self._animate_gear_to(g)
        if notify and changed:
            if self.on_gear is not None:
                self.on_gear(g)
            else:
                self.on_mode(_GEAR_TO_PRESET.get(g, 'smart-otk'))
            if self.on_gear is None:
                g_lbl = GEAR_BY_NUM.get(g, GEAR_BY_NUM[4])[2]
                g_hex = GEAR_BY_NUM.get(g, GEAR_BY_NUM[4])[3]
                self.set_toast(f'КПП {g} · {g_lbl}', g_hex)

    def _on_canvas_motion(self, ev: tk.Event) -> None:
        if self._drag_state is not None or self._shifter_dragging:
            return
        hit = hit_test_kitt(int(ev.x), int(ev.y))
        interactive = hit is not None and hit != 'visor_gauge'
        new_cur = 'hand2' if interactive else 'fleur'
        try:
            if str(self.canvas.cget('cursor')) != new_cur:
                self.canvas.configure(cursor=new_cur)
        except Exception:
            pass
        new_hover = hit if interactive else None
        if new_hover != self._hover_key:
            self._hover_key = new_hover
            self._render_console()
        tip_key = hit if hit is not None else None
        if tip_key != self._last_tooltip_key:
            self._last_tooltip_key = tip_key
            if tip_key is not None and tip_key in self._proxies:
                self.tooltip.show_for_widget(tip_key, self._proxies[tip_key], self.win, self._last_monitors)
            else:
                self.tooltip.schedule_hide()

    def _on_canvas_leave(self, _ev: tk.Event) -> None:
        self._last_tooltip_key = None
        if self._hover_key is not None or self._press_key is not None:
            self._hover_key = None
            self._press_key = None
            self._render_console()
        try:
            self.canvas.configure(cursor='fleur')
        except Exception:
            pass
        self.tooltip.schedule_hide()

    def _in_gear_handle(self, x: int, y: int) -> bool:
        hx1, hy1, hx2, hy2 = gear_handle_rect(self._gear_anim_pos)
        return (hx1 - 3) <= x <= (hx2 + 3) and (hy1 - 3) <= y <= (hy2 + 3)

    def _cancel_job(self, attr: str) -> None:
        job = getattr(self, attr, None)
        if job is not None:
            try:
                self.win.after_cancel(job)
            except Exception:
                pass
            setattr(self, attr, None)

    def _set_gear_unlocked(self, unlocked: bool, timeout_ms: int = 4000) -> None:
        self._cancel_job('_gear_unlock_job')
        self._gear_unlocked = bool(unlocked)
        if self._gear_unlocked:
            try:
                self._gear_unlock_job = self.win.after(int(timeout_ms), self._auto_lock_gear)
            except Exception:
                self._gear_unlock_job = None
        self._render_console()

    def _auto_lock_gear(self) -> None:
        self._gear_unlock_job = None
        if self._gear_unlocked:
            self._gear_unlocked = False
            self._render_console()

    def _call_slash(
        self, text: str, pre: Optional[Dict[str, Any]], title: str, submit: bool = True,
    ) -> None:
        if submit:
            self.on_slash(text, pre, title)
            return
        try:
            sig = inspect.signature(self.on_slash)
            if 'submit' in sig.parameters or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            ):
                self.on_slash(text, pre, title, submit=False)
                return
        except Exception:
            pass
        self.on_slash(text, pre, title)

    def _on_canvas_press(self, ev: tk.Event) -> None:
        self.tooltip.hide_now()
        self._last_tooltip_key = None
        x, y = int(ev.x), int(ev.y)
        hit = hit_test_kitt(x, y)
        if self._in_tunnel(x, y):
            if self._in_gear_handle(x, y):
                self._set_gear_unlocked(True)
                self._shifter_dragging = True
                self._gear_drag_moved = False
                self._gear_drag_start_y = y
                self._press_key = f'gear_{self._active_gear}'
                self._render_console()
                return
            if self._gear_unlocked:
                self._set_gear_local(gear_from_y(y), notify=True)
                self._set_gear_unlocked(False)
                return
            self.set_toast('Сначала клик/тяни рычаг КПП', HEX_YELLOW)
            return
        if hit is not None and hit != 'visor_gauge':
            self._press_key = hit
            self._render_console()
            return
        self._on_drag_start(ev)

    def _on_canvas_drag(self, ev: tk.Event) -> None:
        if self._shifter_dragging:
            if not self._gear_drag_moved and abs(int(ev.y) - self._gear_drag_start_y) >= 6:
                self._gear_drag_moved = True
            if self._gear_drag_moved:
                g = gear_from_y(int(ev.y))
                self._press_key = f'gear_{g}'
                self._set_gear_local(g, notify=True)
            return
        if self._drag_state is not None:
            self._on_drag_motion(ev)

    def _on_canvas_release(self, ev: tk.Event) -> None:
        if self._shifter_dragging:
            moved = self._gear_drag_moved
            self._shifter_dragging = False
            self._gear_drag_moved = False
            self._press_key = None
            if moved:
                self._set_gear_unlocked(False)
            else:
                self._set_gear_unlocked(True, timeout_ms=4000)
                self.set_toast('КПП открыт: выбери 1..5', HEX_YELLOW)
            return
        if self._drag_state is not None:
            self._on_drag_end(ev)
            return
        pressed = self._press_key
        self._press_key = None
        hit = hit_test_kitt(int(ev.x), int(ev.y))
        self._hover_key = hit if (hit is not None and hit != 'visor_gauge') else None
        self._render_console()
        if pressed is not None and hit == pressed:
            self._dispatch_hit(pressed)

    def _on_canvas_wheel(self, _ev: tk.Event) -> None:
        return

    def _reset_boost_state(self) -> None:
        self._boost_job = None
        self._boost_state = 0
        self._boost_active = False
        self._render_console()

    def _handle_boost_click(self, pre: Optional[Dict[str, Any]]) -> None:
        self._cancel_job('_boost_job')
        if self._boost_state == 0:
            self._boost_state = 1
            self._boost_active = False
            self.set_toast('Крышка открыта: жми БУСТ ещё раз', HEX_YELLOW)
            try:
                self._boost_job = self.win.after(5000, self._reset_boost_state)
            except Exception:
                self._boost_job = None
            self._render_console()
            return
        self._boost_state = 2
        self._boost_active = True
        self._render_console()
        try:
            self._boost_job = self.win.after(700, self._reset_boost_state)
        except Exception:
            self._boost_job = None
        self._call_slash('/boost', pre, 'ТУРБО', submit=True)

    def _reset_horn_state(self) -> None:
        self._horn_job = None
        self._horn_active = False
        self._render_console()

    def _handle_horn_click(self) -> None:
        self._cancel_job('_horn_job')
        self._horn_active = True
        self._render_console()
        try:
            self._horn_job = self.win.after(480, self._reset_horn_state)
        except Exception:
            self._horn_job = None
        if self.on_horn is not None:
            self.on_horn()
        else:
            self._call_slash(
                'БИП-БИП! Продолжай задачу с текущего шага, проверь прогресс и доведи до результата.',
                None,
                'ГУДОК',
                submit=True,
            )

    def _reset_route_state(self) -> None:
        self._route_job = None
        self._route_armed = None
        self._route_fired = None
        self._render_console()

    def _handle_route_click(self, key: str, pre: Optional[Dict[str, Any]], title: str) -> None:
        lbl = _ROUTE_LABELS.get(key, title)
        self._cancel_job('_route_job')
        if self._route_armed != key:
            self._route_fired = None
            self._route_armed = key
            self.set_toast(f'{lbl}: взведено, жми ещё раз', HEX_CYAN)
            try:
                self._route_job = self.win.after(6000, self._reset_route_state)
            except Exception:
                self._route_job = None
            self._render_console()
            return
        self._route_armed = None
        self._route_fired = key
        self._render_console()
        try:
            self._route_job = self.win.after(750, self._reset_route_state)
        except Exception:
            self._route_job = None
        self._call_slash(key, pre, lbl, submit=True)

    def _reset_fractal_state(self) -> None:
        self._fractal_job = None
        self._fractal_armed = False
        self._fractal_active = False
        self._render_console()

    def _handle_fractal_click(self, pre: Optional[Dict[str, Any]]) -> None:
        self._cancel_job('_fractal_job')
        if not self._fractal_armed:
            self._fractal_active = False
            self._fractal_armed = True
            self.set_toast('ФРАКТ.: взведено, жми ещё раз', HEX_YELLOW)
            try:
                self._fractal_job = self.win.after(5500, self._reset_fractal_state)
            except Exception:
                self._fractal_job = None
            self._render_console()
            return
        self._fractal_armed = False
        self._fractal_active = True
        self._render_console()
        try:
            self._fractal_job = self.win.after(1200, self._reset_fractal_state)
        except Exception:
            self._fractal_job = None
        if self.on_fractal is not None:
            self.on_fractal()
        else:
            self._call_slash('/fractal', pre, 'ФРАКТАЛ', submit=True)

    def _dispatch_hit(self, key: str) -> None:
        if key.startswith('gear_'):
            if not self._gear_unlocked:
                self.set_toast('Сначала клик/тяни рычаг КПП', HEX_YELLOW)
                return
            try:
                self._set_gear_local(int(key.split('_', 1)[1]), notify=True)
            except Exception:
                pass
            self._set_gear_unlocked(False)
            return
        if key == 'turbo_banana':
            if self.on_banana is not None:
                self.on_banana()
            else:
                self._call_slash(
                    'Запусти Nano Banana (image-generator): ',
                    {'action': 'unlock_banana', 'source': 'agy-buddy'},
                    'TURBO BANANA',
                    submit=False,
                )
            return
        if key == 'horn':
            self._handle_horn_click()
            return
        if key == 'autopilot':
            self._handle_auto_relay_toggle()
            return
        if key in ('turn_left', 'turn_right'):
            self.flash_turn(key, pulses=4)
            lbl = '◄' if key == 'turn_left' else '►'
            self.set_toast(f'Поворотник {lbl}', HEX_GREEN)
            return
        if key == 'headlight':
            self._headlight_on = not self._headlight_on
            self.set_toast('Подсветка: ВКЛ' if self._headlight_on else 'Подсветка: ВЫКЛ', HEX_CYAN if self._headlight_on else FG_DIM)
            self._render_console()
            return
        if key == 'auto_compact':
            self._handle_auto_compact_toggle()
            return
        if key == 'skills_toggle':
            self.toggle_skills()
            return
        if key == 'reset':
            self.reset_position()
            return
        if key == 'close':
            self._handle_close()
            return
        for title, _sub, _role, slash_txt, _acc, pre in SLASH_SPECS:
            if key == slash_txt:
                if slash_txt == '/boost':
                    self._handle_boost_click(pre)
                elif slash_txt in ('/plan', '/grill-me', '/goal'):
                    self._handle_route_click(slash_txt, pre, title)
                elif slash_txt == '/fractal':
                    self._handle_fractal_click(pre)
                else:
                    self._call_slash(slash_txt, pre, title, submit=True)
                return

    def _on_drag_start(self, ev: tk.Event) -> None:
        self.tooltip.hide_now()
        self._drag_state = (int(ev.x_root), int(ev.y_root), int(self._pos_x), int(self._pos_y), False)

    def _on_drag_motion(self, ev: tk.Event) -> None:
        if not self._drag_state:
            return
        sx, sy, ox, oy, moved = self._drag_state
        dx, dy = int(ev.x_root) - sx, int(ev.y_root) - sy
        if not moved and abs(dx) + abs(dy) > 3:
            moved = True
        if moved:
            w, h = self._req_size()
            nx, ny = self._clamp_to_monitors(ox + dx, oy + dy, w, h, self._last_monitors)
            self._drag_state = (sx, sy, ox, oy, True)
            self._pos_x, self._pos_y = nx, ny
            self.custom_pos = (nx, ny)
            self._expanded_shift_dy = 0
            self.win.geometry(f'+{nx}+{ny}')

    def _on_drag_end(self, _ev: Optional[tk.Event] = None) -> None:
        if not self._drag_state:
            return
        moved = self._drag_state[4]
        self._drag_state = None
        if moved and self.custom_pos is not None:
            self.reset_key.set_active(True)
            self.set_toast('Позиция закреплена', HEX_CYAN)
            apply_noactivate_exstyle(self.win)
            if self.on_move:
                self.on_move(self.custom_pos)

    def reset_position(self, notify: bool = True) -> Tuple[int, int]:
        self.custom_pos = None
        self._expanded_shift_dy = 0
        self.reset_key.set_active(False)
        bx, by, bw, bh = self._last_buddy_box
        pos = self.reposition(bx, by, monitors=self._last_monitors, buddy_w=bw, buddy_h=bh)
        self.set_toast('Авто-позиция сброшена', HEX_CYAN)
        if notify and self.on_move:
            self.on_move(None)
        return pos

    def _handle_auto_compact_toggle(self) -> None:
        if self.on_auto_compact:
            self.on_auto_compact()
        else:
            self.set_auto_compact_state(not self._auto_compact_enabled, urgent=self._compact_urgent)

    def _handle_auto_relay_toggle(self) -> None:
        if self.on_auto_relay:
            self.on_auto_relay()
        else:
            self.set_auto_relay_state(not self._auto_relay_enabled)

    def set_auto_relay_state(self, enabled: bool) -> None:
        self._auto_relay_enabled = bool(enabled)
        if 'autopilot' in self._proxies:
            self._proxies['autopilot'].set_active(self._auto_relay_enabled)
        self._render_console()

    def set_auto_compact_state(
        self, enabled: bool, urgent: bool = False,
        countdown_sec: Optional[int] = None, tok_k: int = 0,
    ) -> None:
        self._auto_compact_enabled = bool(enabled)
        self._compact_urgent = bool(urgent)
        self._compact_countdown = int(countdown_sec) if countdown_sec is not None else None
        if int(tok_k) > 0:
            self._tok_k = int(tok_k)

        self.auto_compact_key.set_active(self._auto_compact_enabled)
        compact_btn = self._slash_btns.get('/compact')
        if compact_btn is not None:
            if self._compact_countdown is not None:
                compact_btn.set_style(title=f'Сжать {self._compact_countdown}с', accent=HEX_RED, active=True)
            elif self._compact_urgent:
                compact_btn.set_style(title='Сжать !', accent=HEX_YELLOW, active=True)
            else:
                compact_btn.set_style(title='Сжать', accent=HEX_GREEN, active=False)

        if self._compact_countdown is not None:
            self._toast_text = f'Сжатие через {self._compact_countdown}с!'
            self._toast_hex = HEX_YELLOW
        elif self._compact_urgent:
            tag = f' ({int(self._tok_k)}k)' if int(self._tok_k) > 0 else ''
            self._toast_text = f'Пора сжать{tag}'
            self._toast_hex = HEX_YELLOW
        self._render_console()
        self._sync_hazard_timer()

    def _show_hdr_menu(self, ev: tk.Event) -> None:
        self.hdr_menu.delete(0, 'end')
        ac_lbl = 'Авто-сжатие (аварийка): ВКЛ' if self._auto_compact_enabled else 'Авто-сжатие (аварийка): ВЫКЛ'
        self.hdr_menu.add_command(label=ac_lbl, command=self._handle_auto_compact_toggle)
        ar_lbl = 'Автопереход в новый чат (свет): ВКЛ' if self._auto_relay_enabled else 'Автопереход в новый чат (свет): ВЫКЛ'
        self.hdr_menu.add_command(label=ar_lbl, command=self._handle_auto_relay_toggle)
        self.hdr_menu.add_command(
            label='ПИЛОТ: уйти в новый чат сейчас',
            command=(self.on_autopilot if self.on_autopilot else lambda: self.on_slash('/compact-rom', {'action': 'compact_rom', 'source': 'agy-autopilot'}, 'ПИЛОТ')),
        )
        self.hdr_menu.add_command(label='Подсветка приборки', command=lambda: self._dispatch_hit('headlight'))
        self.hdr_menu.add_command(label='Сбросить позицию', command=self.reset_position)
        self.hdr_menu.add_command(label='Свернуть/развернуть роли', command=self.toggle_skills)
        if self.on_open_settings is not None:
            self.hdr_menu.add_separator()
            self.hdr_menu.add_command(label='⚙ Настройки и обновления…', command=self.on_open_settings)
        if self.on_open_menu is not None:
            self.hdr_menu.add_command(label='☰ Меню запуска', command=self.on_open_menu)
        self.hdr_menu.add_separator()
        self.hdr_menu.add_command(label=f'✕ {self.close_label}', command=self._handle_close)
        try:
            self.hdr_menu.tk_popup(int(ev.x_root), int(ev.y_root))
        finally:
            try:
                self.hdr_menu.grab_release()
            except Exception:
                pass
            apply_noactivate_exstyle(self.win)

    def _handle_close(self) -> None:
        self.hide()
        if self.on_close:
            self.on_close()

    def _req_size(self) -> Tuple[int, int]:
        self.win.update_idletasks()
        w = max(KITT_W, int(self.win.winfo_reqwidth()))
        h = max(KITT_H, int(self.win.winfo_reqheight()))
        return (w, h)

    @staticmethod
    def _pick_monitor(
        cx: int, cy: int, monitors: Optional[List[Tuple[int, int, int, int]]],
    ) -> Tuple[int, int, int, int]:
        if not monitors:
            return (0, 0, 1920, 1080)
        for m in monitors:
            if m[0] <= cx < m[2] and m[1] <= cy < m[3]:
                return m

        def _dist2(m: Tuple[int, int, int, int]) -> int:
            dx = 0 if m[0] <= cx <= m[2] else min(abs(cx - m[0]), abs(cx - m[2]))
            dy = 0 if m[1] <= cy <= m[3] else min(abs(cy - m[1]), abs(cy - m[3]))
            return dx * dx + dy * dy

        return min(monitors, key=_dist2)

    def _clamp_to_monitors(
        self, x: int, y: int, w: int, h: int, monitors: Optional[List[Tuple[int, int, int, int]]],
    ) -> Tuple[int, int]:
        mon = self._pick_monitor(int(x) + w // 2, int(y) + h // 2, monitors)
        px = max(mon[0] + 4, min(mon[2] - w - 4, int(x)))
        py = max(mon[1] + 4, min(mon[3] - h - 12, int(y)))
        return (px, py)

    def toggle_skills(self) -> None:
        _ow, old_h = self._req_size()
        self.skills_open = not self.skills_open
        if self.skills_open:
            self.skills_frame.pack(fill='x', pady=(2, 0))
        else:
            self.skills_frame.pack_forget()
        self._render_console()
        new_w, new_h = self._req_size()
        bx, by, bw, bh = self._last_buddy_box
        if self.custom_pos is None:
            self.reposition(bx, by, monitors=self._last_monitors, buddy_w=bw, buddy_h=bh, avoid_rect=self._last_avoid_rect)
        else:
            cx_p, cy_p = self.custom_pos
            mon = self._pick_monitor(cx_p + new_w // 2, cy_p + old_h // 2, self._last_monitors)
            if self.skills_open:
                old_bot = cy_p + old_h
                if old_bot <= by + 16:
                    ny = max(mon[1] + 8, min(by - 6, old_bot) - new_h)
                    self._expanded_shift_dy = cy_p - ny
                elif cy_p + new_h > mon[3] - 12:
                    ny = max(mon[1] + 8, mon[3] - new_h - 12)
                    self._expanded_shift_dy = cy_p - ny
                else:
                    ny = cy_p
                    self._expanded_shift_dy = 0
            else:
                ny = max(mon[1] + 8, min(mon[3] - new_h - 12, cy_p + self._expanded_shift_dy))
                self._expanded_shift_dy = 0
            nx, ny = self._clamp_to_monitors(cx_p, ny, new_w, new_h, self._last_monitors)
            self.custom_pos = (nx, ny)
            self._pos_x, self._pos_y = nx, ny
            self.win.geometry(f'+{nx}+{ny}')

    def set_toast(self, msg: str, color: str = FG_TEXT) -> None:
        self._toast_text = str(msg)[:24]
        self._toast_hex = str(color or FG_TEXT)
        self._render_console()

    def update_status(self, status: Dict[str, Any]) -> None:
        mode = status.get('mode') or {}
        sess = status.get('session') or {}
        solo = bool(mode.get('solo_lock'))
        otk = bool(mode.get('otk_max'))
        raw_gear = mode.get('gear')
        self._tok_k = int(round(int(sess.get('context_tokens') or 0) / 1000.0))
        red_raw = int(sess.get('red_tokens') or sess.get('critical_tokens') or 350000)
        self._red_k = max(20, int(round(red_raw / 1000.0)))
        self._zone = str(sess.get('zone') or 'healthy')

        if isinstance(raw_gear, int) and 1 <= raw_gear <= 5:
            self._active_gear = raw_gear
        elif solo and otk:
            self._active_gear = 5
        elif solo:
            self._active_gear = 5
        elif otk:
            self._active_gear = 4
        else:
            self._active_gear = 2
        self._boost_active = (self._boost_state >= 2)
        if self._gear_anim_job is None:
            self._gear_anim_pos = float(self._active_gear)

        active_key = (
            'full-max' if (solo and otk)
            else 'solo-max' if solo
            else 'smart-otk' if otk
            else 'eco-agents'
        )
        for k, proxy in self._mode_btns.items():
            if k == 'compact_rom':
                continue
            proxy._active = (k == active_key)
        self._render_console()

    def is_pointer_inside(self, wx: int, wy: int, pad: int = 18) -> bool:
        if not self.visible:
            return False
        try:
            rx = int(self.win.winfo_rootx())
            ry = int(self.win.winfo_rooty())
            rw = max(KITT_W, int(self.win.winfo_width()))
            rh = max(KITT_H, int(self.win.winfo_height()))
            return (rx - pad <= int(wx) <= rx + rw + pad) and (ry - pad <= int(wy) <= ry + rh + pad)
        except Exception:
            return False

    @staticmethod
    def _overlap_area(
        a: Tuple[int, int, int, int], b: Optional[Tuple[int, int, int, int]],
    ) -> int:
        if b is None:
            return 0
        ix = max(0, min(int(a[2]), int(b[2])) - max(int(a[0]), int(b[0])))
        iy = max(0, min(int(a[3]), int(b[3])) - max(int(a[1]), int(b[1])))
        return ix * iy

    def reposition(
        self, buddy_x: int, buddy_y: int,
        monitors: Optional[List[Tuple[int, int, int, int]]] = None,
        buddy_w: int = 112, buddy_h: int = 134,
        avoid_rect: Optional[Tuple[int, int, int, int]] = None,
    ) -> Tuple[int, int]:
        self._last_buddy_box = (int(buddy_x), int(buddy_y), int(buddy_w), int(buddy_h))
        if monitors is not None:
            self._last_monitors = list(monitors)
        if avoid_rect is not None:
            self._last_avoid_rect = tuple(int(v) for v in avoid_rect)  # type: ignore[assignment]
        mons = self._last_monitors
        avoid = self._last_avoid_rect
        w, h = self._req_size()
        if self.custom_pos is not None:
            px, py = self._clamp_to_monitors(self.custom_pos[0], self.custom_pos[1], w, h, mons)
            if avoid is None or self._overlap_area((px, py, px + w, py + h), avoid) == 0:
                self._pos_x, self._pos_y = px, py
                self.win.geometry(f'+{int(px)}+{int(py)}')
                return (int(px), int(py))

        bx, by, bw, bh = int(buddy_x), int(buddy_y), int(buddy_w), int(buddy_h)
        cx, cy = bx + bw // 2, by + bh // 2
        mon = self._pick_monitor(cx, cy, mons)
        comp_cx = ((avoid[0] + avoid[2]) // 2) if avoid is not None else ((mon[0] + mon[2]) // 2)
        away_dir = 1 if cx >= comp_cx else -1
        side_y = max(mon[1] + 6, min(mon[3] - h - 10, by + bh - h - 4))
        above_y = max(mon[1] + 6, by - h - 6)

        opp_x = (bx + bw + 4) if away_dir > 0 else (bx - w - 6)
        outer_x = (mon[2] - w - 4) if away_dir > 0 else (mon[0] + 4)
        cands: List[Tuple[int, int, bool]] = [(opp_x, side_y, True), (opp_x, side_y, False), (outer_x, above_y, True)]
        if avoid is not None:
            cands.extend([
                (avoid[2] + 8, side_y, True), (avoid[0] - w - 8, side_y, True),
                (avoid[2] + 8, above_y, False), (avoid[0] - w - 8, above_y, False),
            ])
        buddy_rect = (bx + 4, by + 16, bx + bw - 4, by + bh - 4)
        best_pos: Optional[Tuple[int, int]] = None
        best_pen: Optional[int] = None
        all_mons = mons or [mon]
        for tx, ty, same_mon_only in cands:
            t_mon = mon if same_mon_only else self._pick_monitor(tx + w // 2, ty + h // 2, all_mons)
            if same_mon_only and not (mon[0] + 2 <= tx and tx + w <= mon[2] - 2):
                continue
            if not same_mon_only and not (t_mon[0] + 2 <= tx and tx + w <= t_mon[2] - 2):
                continue
            cy_clamped = max(t_mon[1] + 6, min(t_mon[3] - h - 10, ty))
            box = (tx, cy_clamped, tx + w, cy_clamped + h)
            pen = self._overlap_area(box, avoid) * 100 + self._overlap_area(box, buddy_rect)
            if pen == 0:
                best_pos = (tx, cy_clamped)
                break
            if best_pen is None or pen < best_pen:
                best_pen = pen
                best_pos = (tx, cy_clamped)

        px, py = best_pos if best_pos is not None else self._clamp_to_monitors(outer_x, above_y, w, h, mons)
        self._pos_x, self._pos_y = int(px), int(py)
        self.win.geometry(f'+{int(px)}+{int(py)}')
        return (int(px), int(py))

    def show(
        self, buddy_x: int, buddy_y: int,
        monitors: Optional[List[Tuple[int, int, int, int]]] = None,
        avoid_rect: Optional[Tuple[int, int, int, int]] = None,
        in_place: bool = False,
        exact_pos: Optional[Tuple[int, int]] = None,
    ) -> None:
        self.visible = True
        if self._console_dirty:
            self._render_console()
        if exact_pos is not None:
            self._last_buddy_box = (int(buddy_x), int(buddy_y), 112, 134)
            if monitors is not None:
                self._last_monitors = list(monitors)
            if avoid_rect is not None:
                self._last_avoid_rect = tuple(int(v) for v in avoid_rect)  # type: ignore[assignment]
            w, h = self._req_size()
            px, py = self._clamp_to_monitors(int(exact_pos[0]), int(exact_pos[1]), w, h, self._last_monitors)
            self._pos_x, self._pos_y = int(px), int(py)
            self.win.geometry(f'+{int(px)}+{int(py)}')
        elif in_place:
            self._last_buddy_box = (int(buddy_x), int(buddy_y), 112, 134)
            if monitors is not None:
                self._last_monitors = list(monitors)
            if avoid_rect is not None:
                self._last_avoid_rect = tuple(int(v) for v in avoid_rect)  # type: ignore[assignment]
            w, h = self._req_size()
            if self.custom_pos is not None:
                px, py = self._clamp_to_monitors(self.custom_pos[0], self.custom_pos[1], w, h, self._last_monitors)
            else:
                px, py = self._clamp_to_monitors(
                    int(buddy_x) - (w - 112) // 2, int(buddy_y) + 134 - h, w, h, self._last_monitors,
                )
            self._pos_x, self._pos_y = int(px), int(py)
            self.win.geometry(f'+{int(px)}+{int(py)}')
        else:
            self.reposition(buddy_x, buddy_y, monitors=monitors, avoid_rect=avoid_rect)
        self.win.deiconify()
        self.win.lift()
        self.win.attributes('-topmost', True)
        apply_noactivate_exstyle(self.win)
        if self._auto_compact_enabled:
            self._sync_hazard_timer()
        else:
            self.flash_turn('turn_left', pulses=2)

    def hide(self) -> None:
        self.visible = False
        self._stop_hazard_timer()
        self._stop_gear_anim()
        for attr in ('_gear_unlock_job', '_boost_job', '_horn_job', '_route_job', '_fractal_job'):
            self._cancel_job(attr)
        self._gear_unlocked = False
        self._boost_state = 0
        self._boost_active = False
        self._horn_active = False
        self._route_armed = None
        self._route_fired = None
        self._fractal_armed = False
        self._gear_anim_pos = float(self._active_gear)
        self.tooltip.hide_now()
        self.win.withdraw()

    def toggle(
        self, buddy_x: int, buddy_y: int,
        monitors: Optional[List[Tuple[int, int, int, int]]] = None,
        avoid_rect: Optional[Tuple[int, int, int, int]] = None,
        in_place: bool = False,
    ) -> bool:
        if self.visible:
            self.hide()
        else:
            self.show(buddy_x, buddy_y, monitors=monitors, avoid_rect=avoid_rect, in_place=in_place)
        return self.visible

    def destroy(self) -> None:
        self.visible = False
        self._stop_hazard_timer()
        self._stop_gear_anim()
        for attr in ('_turn_job', '_gear_unlock_job', '_boost_job', '_horn_job', '_route_job', '_fractal_job'):
            self._cancel_job(attr)
        self.tooltip.destroy()
        try:
            self.win.destroy()
        except Exception:
            pass
