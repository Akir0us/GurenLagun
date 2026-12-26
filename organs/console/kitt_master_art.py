"""K.I.T.T. OBSIDIAN MASTER (199x208 px) 4-Zone Retro Console Renderer & Hitboxes.

Strict binary alpha {0, 255}, pixel-crisp 80s/90s industrial obsidian housing (#0B0D10 / #262B33),
4 isolated tactile control bays:
  1. Top Visor: 80s rising telemetry bar graph + turn arrows + headlight + chrome AUTO toggle
  2. Left Tunnel: brushed-metal 5-speed gated T-handle gearbox (1 ДЕШЁВЫЙ .. 5 МАКС)
  3. Top-Right Special Bay: red flip-up aviation cover БУСТ + golden backlit lens TURBO BANANA
  4. Bottom-Right Control Bay: 3 stealth K.I.T.T. rockers (МАРШРУТ) + 2 chrome LED toggles (ПАМЯТЬ)
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple
from PIL import Image, ImageDraw

from organs.console.kitt_v4_icons import (
    HYP_H1_TESSERACT,
    draw_gobot_dna_r1,
    draw_horn_b2,
    draw_pilot_p1,
    draw_square_boost_toggle,
    get_fractal_d3_icon,
)
from organs.console.quick_bar_art import _hex_rgb, _load_font, _load_ui_font, _mix

_INNER_W = 199
_INNER_H = 208
KITT_OX = 8
KITT_OY = 8
KITT_W = _INNER_W + KITT_OX * 2
KITT_H = _INNER_H + KITT_OY + 2

# (gear_num, gear_id, ru_label, hex_color, led_cy)
KITT_GEARS: Tuple[Tuple[int, str, str, str, int], ...] = (
    (5, 'max', 'МАКС', '#2B7FFF', 74),
    (4, 'hybrid', 'ГИБРИД', '#FBBC05', 96),
    (3, 'eco_plus', 'ЭКО+', '#A855F7', 118),
    (2, 'norm', 'НОРМ', '#38BDF8', 140),
    (1, 'cheap', 'ДЕШЁВЫЙ', '#34A853', 162),
)
GEAR_BY_NUM: Dict[int, Tuple[int, str, str, str, int]] = {g[0]: g for g in KITT_GEARS}

_INNER_HITBOXES: Dict[str, Tuple[int, int, int, int]] = {
    'turn_left': (12, 12, 31, 27),
    'headlight': (12, 29, 31, 48),
    'visor_gauge': (33, 12, 157, 51),
    'turn_right': (164, 12, 185, 27),
    'auto_compact': (160, 28, 188, 52),
    'gear_5': (12, 64, 86, 85),
    'gear_4': (12, 86, 86, 107),
    'gear_3': (12, 108, 86, 129),
    'gear_2': (12, 130, 86, 151),
    'gear_1': (12, 152, 86, 174),
    '/boost': (96, 60, 126, 106),
    'horn': (127, 60, 157, 106),
    'turbo_banana': (158, 60, 189, 106),
    '/plan': (98, 121, 126, 153),
    '/grill-me': (129, 121, 156, 153),
    '/goal': (159, 121, 188, 153),
    '/compact': (97, 156, 125, 190),
    'autopilot': (128, 156, 156, 190),
    '/fractal': (159, 156, 188, 190),
    'skills_toggle': (125, 194, 145, 205),
    'reset': (147, 194, 166, 205),
    'close': (168, 194, 188, 205),
}
KITT_HITBOXES: Dict[str, Tuple[int, int, int, int]] = {
    k: (x1 + KITT_OX, y1 + KITT_OY, x2 + KITT_OX, y2 + KITT_OY)
    for k, (x1, y1, x2, y2) in _INNER_HITBOXES.items()
}

# Interactive order (exclude visor_gauge so empty visor stays draggable)
CLICKABLE_KEYS: Tuple[str, ...] = tuple(k for k in KITT_HITBOXES if k != 'visor_gauge')


def hit_test_kitt(x: int, y: int) -> Optional[str]:
    """Return interactive hitbox key at local (x, y) inside KITT_W x KITT_H console, or None."""
    for key in CLICKABLE_KEYS:
        x1, y1, x2, y2 = KITT_HITBOXES[key]
        if x1 <= x <= x2 and y1 <= y <= y2:
            return key
    x1, y1, x2, y2 = KITT_HITBOXES['visor_gauge']
    if x1 <= x <= x2 and y1 <= y <= y2:
        return 'visor_gauge'
    return None


def gear_from_y(y: int) -> int:
    """Map outer local Y coordinate inside left tunnel to nearest transmission gear (1..5)."""
    y_in = int(y) - KITT_OY
    best_g, best_d = 4, 9999
    for g_num, _gid, _lbl, _col, cy in KITT_GEARS:
        d = abs(y_in - cy)
        if d < best_d:
            best_d = d
            best_g = g_num
    return best_g


def gear_handle_rect(gear_pos: float) -> Tuple[int, int, int, int]:
    """Return outer-canvas bounding box of the leather T-handle for shift-lock click/drag."""
    g_f = max(1.0, min(5.0, float(gear_pos)))
    tilt = (g_f - 3.0) / 2.0
    grip_y = int(round(118.0 - tilt * 44.0))
    return (KITT_OX + 49, KITT_OY + grip_y - 11, KITT_OX + 85, KITT_OY + grip_y + 11)


def _chamfer(dr: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, c: int, fill: Tuple[int, int, int, int]) -> None:
    pts = [
        (x1 + c, y1), (x2 - c, y1), (x2, y1 + c), (x2, y2 - c),
        (x2 - c, y2), (x1 + c, y2), (x1, y2 - c), (x1, y1 + c),
    ]
    dr.polygon(pts, fill=fill)


def _draw_screw(dr: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    dr.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(26, 31, 39, 255), outline=(9, 11, 15, 255))
    dr.point((cx - 1, cy - 1), fill=(76, 86, 102, 255))
    dr.line((cx - 1, cy, cx + 1, cy), fill=(11, 13, 18, 255))


def _draw_pixel_art(dr: ImageDraw.ImageDraw, art: Tuple[str, ...], ox: int, oy: int, pal: Dict[str, Tuple[int, int, int, int]]) -> None:
    for ry, row in enumerate(art):
        for rx, ch in enumerate(row):
            col = pal.get(ch)
            if col is not None:
                dr.point((ox + rx, oy + ry), fill=col)


def _center_text(dr: ImageDraw.ImageDraw, cx: int, y: int, txt: str, font, fill: Tuple[int, int, int, int]) -> None:
    bb = dr.textbbox((0, 0), txt, font=font)
    tw = bb[2] - bb[0]
    tx = int(cx - tw // 2 - bb[0])
    dr.text((tx, y + 1), txt, fill=(6, 8, 12, 255), font=font)
    dr.text((tx, y), txt, fill=fill, font=font)


_ARROW_L = (
    '.....#.....',
    '....##.....',
    '...###.....',
    '..#########',
    '.##########',
    '###########',
    '.##########',
    '..#########',
    '...###.....',
    '....##.....',
    '.....#.....',
)
_ARROW_R = tuple(row[::-1] for row in _ARROW_L)
_HEADLIGHT = (
    '.....####..',
    '###.##..##.',
    '....#....#.',
    '###.#....#.',
    '....#....#.',
    '###.##..##.',
    '.....####..',
)
_BANANA_HD = (
    '................oo....',
    '...............okko...',
    '...............okko...',
    '..............ookmo...',
    '..............ombbmo..',
    '.............ombhbbo..',
    '............ombhbbmo..',
    '...........ombhbbmso..',
    '..........ombhbbmsso..',
    '.........ombhbbmssso..',
    '.......oombhbbmssso...',
    '.....oommbhbbmssso....',
    '...oommbhhbbmssso.....',
    '..okmmbhbbbmssso......',
    '.okkmmbbbbmssso.......',
    '..oommmmmsssso........',
    '....oosssssso.........',
    '......oooooo..........',
)
_FRACTAL_TRI = (
    '.......W.......',
    '......WWW......',
    '.....WWdWW.....',
    '....WWWWWWW....',
    '...WWdddddWW...',
    '..WWWWdddWWWW..',
    '.WWdWWdddWWdWW.',
    'WWWWWWWdWWWWWWW',
    'WWdddWW.WWdddWW',
    'WWdWdWW.WWdWdWW',
    'WWWWWWW.WWWWWWW',
)

# Luxury Nappa leather palette for G2 T-handle shifter
_L_OUT   = (11, 10, 11, 255)
_L_DEEP  = (20, 18, 18, 255)
_L_BASE  = (35, 31, 29, 255)
_L_MID   = (54, 48, 44, 255)
_L_SHEEN = (82, 73, 66, 255)
_L_SPEC  = (114, 102, 92, 255)
_L_STITCH = (196, 152, 96, 255)


def _draw_chrome_toggle(
    dr: ImageDraw.ImageDraw, cx: int, cy: int, active: bool, led_rgb: Tuple[int, int, int],
    hover: bool = False, pressed: bool = False, mini: bool = False,
) -> None:
    r = 5 if mini else 7
    dr.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=(7, 9, 13, 255))
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(68, 76, 88, 255), outline=(140, 152, 168, 255))
    dr.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), fill=(22, 26, 33, 255))
    # Metallic stalk pointing up if active/hovered else slightly down
    tip_dy = -(r + (1 if pressed else 2)) if active else (r - 2 if not hover else -(r - 1))
    dr.line((cx - 1, cy, cx - 1, cy + tip_dy), fill=(110, 120, 136, 255))
    dr.line((cx, cy, cx, cy + tip_dy), fill=(210, 220, 234, 255))
    dr.line((cx + 1, cy, cx + 1, cy + tip_dy), fill=(135, 146, 162, 255))
    # Glowing LED tip
    lit = active or hover
    tip_c = _mix(led_rgb, (255, 255, 255), 0.35 if lit else 0.0) if lit else _mix(led_rgb, (28, 34, 44), 0.65)
    tr = 2 if mini else 3
    dr.ellipse((cx - tr, cy + tip_dy - tr, cx + tr, cy + tip_dy + tr), fill=tip_c, outline=(16, 20, 28, 255))
    if lit:
        dr.point((cx - 1, cy + tip_dy - 1), fill=(255, 255, 255, 255))


def _draw_visor(
    dr: ImageDraw.ImageDraw,
    tok_k: int,
    red_k: int,
    zone: str,
    auto_compact: bool,
    countdown_sec: Optional[int],
    headlight_on: bool,
    turn_blink: str,
    hover_key: Optional[str],
    press_key: Optional[str],
    hazard_level: float = 0.0,
) -> None:
    x1, y1, x2, y2 = 8, 8, 190, 54
    b_col = (78, 196, 236, 255) if headlight_on else (42, 48, 58, 255)
    _chamfer(dr, x1, y1, x2, y2, 4, b_col)
    _chamfer(dr, x1 + 1, y1 + 1, x2 - 1, y2 - 1, 3, (28, 42, 58, 255) if headlight_on else (18, 22, 29, 255))
    _chamfer(dr, x1 + 2, y1 + 2, x2 - 2, y2 - 2, 2, (13, 21, 32, 255) if headlight_on else (9, 12, 17, 255))
    dr.line((x1 + 6, y1 + 3, x2 - 6, y1 + 3), fill=(62, 142, 186, 255) if headlight_on else (24, 30, 40, 255))

    # Left/Right Turn Signals ◄ / ► (11x11 H3 JDM incandescent filament fade when Auto-Compact is ON)
    hz = max(0.0, min(1.0, float(hazard_level)))
    for k, art, ox in (('turn_left', _ARROW_L, 14), ('turn_right', _ARROW_R, 171)):
        forced = (turn_blink == k) or (hover_key == k) or (press_key == k)
        eff = 1.0 if forced else hz
        base_off = (68, 86, 30) if headlight_on else (54, 68, 22)
        mid_col = (138, 184, 34)
        peak_col = (198, 255, 86)
        if eff <= 0.5:
            c_main = _mix(base_off, mid_col, eff * 2.0)
        else:
            c_main = _mix(mid_col, peak_col, (eff - 0.5) * 2.0)
        if eff >= 0.40:
            halo_c = _mix((24, 34, 12), (124, 178, 30), (eff - 0.40) / 0.60)
            for dx, dy_h in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                _draw_pixel_art(dr, art, ox + dx, 14 + dy_h, {'#': halo_c})
        _draw_pixel_art(dr, art, ox, 14, {'#': c_main})
        if eff >= 0.55:
            core_t = min(1.0, (eff - 0.55) / 0.45)
            c_hi = _mix(peak_col, (244, 255, 204), core_t)
            dr.rectangle((ox + 4, 18, ox + 6, 20), fill=c_hi)

    # Headlight СВЕТ icon
    hl_lit = headlight_on or (hover_key == 'headlight')
    hl_col = (120, 232, 255, 255) if hl_lit else (42, 86, 130, 255)
    _draw_pixel_art(dr, _HEADLIGHT, 15, 34, {'#': hl_col})
    if headlight_on:
        dr.rectangle((22, 36, 24, 38), fill=(240, 252, 255, 255))

    # 80s Progressive Rising 15-bar Telemetry Scale (x=38..152, base y=44)
    n_bars = 15
    cap = max(20, int(red_k or 145))
    frac = max(0.0, min(1.0, float(tok_k) / float(cap)))
    lit_n = max(1, int(round(frac * n_bars))) if tok_k > 0 else 1
    for i in range(n_bars):
        bx = 38 + i * 7 + (i // 5)
        bh = 6 + int(round((i / float(n_bars - 1)) * 20))
        by_top = 44 - bh
        if i <= 3:
            rgb = (56, 189, 248)
        elif i <= 7:
            rgb = (52, 211, 153)
        elif i <= 10:
            rgb = (251, 188, 5)
        else:
            rgb = (239, 68, 68)
        is_lit = (i < lit_n)
        col = _mix(rgb, (255, 255, 255), 0.14 if headlight_on else 0.0) if is_lit else (22, 27, 36, 255)
        dr.rectangle((bx, by_top, bx + 4, 44), fill=col)
        if is_lit:
            dr.line((bx, by_top, bx + 4, by_top), fill=_mix(rgb, (255, 255, 255), 0.45))

    # Fine ruler ticks + telemetry readout placed ABOVE the low left bars (v4 approved!)
    tick_col = (112, 198, 236, 255) if headlight_on else (72, 86, 108, 255)
    for tx in range(38, 154, 4):
        th = 1 if ((tx - 38) % 12 == 0) else 0
        dr.line((tx, 46, tx, 46 + th), fill=tick_col)
    f_tiny = _load_font(8, bold=True)
    z_col = (248, 113, 113, 255) if zone in ('red', 'critical') else ((253, 224, 71, 255) if zone == 'warn' else (148, 197, 255, 255))
    t_lbl = f'СЖАТ {countdown_sec}с!' if countdown_sec is not None else f'{int(tok_k)}k / {cap}k'
    dr.text((40, 14), t_lbl, fill=z_col, font=f_tiny)

    # Right Mini Chrome Toggle АВТО (auto-compact)
    ac_rgb = (239, 68, 68) if countdown_sec is not None else ((52, 211, 153) if auto_compact else (100, 116, 139))
    _draw_chrome_toggle(
        dr, 174, 36, auto_compact, ac_rgb,
        hover=(hover_key == 'auto_compact'), pressed=(press_key == 'auto_compact'), mini=True,
    )
    _center_text(dr, 174, 45, 'АВТО', _load_ui_font(7, bold=True), (186, 230, 200, 255) if auto_compact else (112, 124, 144, 255))


def _draw_leather_t_grip(
    dr: ImageDraw.ImageDraw, gx: int, gy: int, tilt: float, g_rgb: Tuple[int, int, int],
    unlocked: bool = False,
) -> None:
    """Luxury sculpted Nappa leather T-handle with gold contrast stitching & chrome thumb release."""
    hw = 13 + (1 if tilt < -0.35 else 0)
    hh = 5 + (1 if abs(tilt) < 0.30 else 0)
    hx1, hy1, hx2, hy2 = gx - hw, gy - hh, gx + hw, gy + hh
    sh_dy = 2 if tilt > 0 else 3
    dr.rectangle((hx1 + 2, hy1 + sh_dy, hx2 - 1, hy2 + sh_dy), fill=(8, 9, 12, 255))
    out_c = (251, 191, 36, 255) if unlocked else _L_OUT
    _chamfer(dr, hx1 - 1, hy1 - 1, hx2 + 1, hy2 + 1, 3, out_c)
    _chamfer(dr, hx1, hy1, hx2, hy2, 2, _L_BASE)
    dr.rectangle((hx1 + 1, hy1 + 1, hx1 + 3, hy2 - 1), fill=(154, 164, 180, 255))
    dr.line((hx1 + 1, hy1 + 1, hx1 + 2, hy1 + 1), fill=(238, 244, 255, 255))
    dr.rectangle((hx2 - 3, hy1 + 1, hx2 - 1, hy2 - 1), fill=(154, 164, 180, 255))
    dr.line((hx2 - 2, hy1 + 1, hx2 - 1, hy1 + 1), fill=(238, 244, 255, 255))
    lx1, lx2 = hx1 + 4, hx2 - 4
    dr.rectangle((lx1, hy1, lx2, hy2), fill=_L_BASE)
    for y in range(hy1 + 1, hy2):
        for x in range(lx1 + 1, lx2):
            if (x * 5 + y * 3) % 6 == 0:
                dr.point((x, y), fill=_L_MID)
    if tilt > 0.25:
        dr.line((lx1 + 1, hy1 + 1, lx2 - 1, hy1 + 1), fill=_L_SPEC)
        dr.line((lx1, hy1 + 2, lx2, hy1 + 2), fill=_L_SHEEN)
        dr.line((lx1, hy2 - 1, lx2, hy2 - 1), fill=_L_DEEP)
        stitch_y, led_y = hy1 + 3, hy2 - 3
    elif tilt < -0.25:
        dr.line((lx1, hy1 + 1, lx2, hy1 + 1), fill=_L_DEEP)
        dr.line((lx1, hy2 - 2, lx2, hy2 - 2), fill=_L_SHEEN)
        dr.line((lx1 + 1, hy2 - 1, lx2 - 1, hy2 - 1), fill=_L_SPEC)
        stitch_y, led_y = hy2 - 3, hy1 + 3
    else:
        dr.line((lx1 + 1, hy1 + 1, lx2 - 1, hy1 + 1), fill=_L_SHEEN)
        dr.line((lx1 + 1, hy1 + 2, lx2 - 1, hy1 + 2), fill=_L_MID)
        dr.line((lx1 + 1, hy2 - 1, lx2 - 1, hy2 - 1), fill=_L_DEEP)
        stitch_y, led_y = hy1 + 2, (hy1 + hy2) // 2
    for sx in range(lx1 + 1, lx2, 3):
        dr.point((sx, stitch_y), fill=_L_STITCH)
        if sx + 1 < lx2:
            dr.point((sx + 1, stitch_y), fill=_L_OUT)
    if unlocked:
        dr.rectangle((hx1 - 1, gy - 2, hx1, gy + 2), fill=(251, 191, 36, 255), outline=(14, 16, 22, 255))
        dr.point((hx1, gy - 1), fill=(255, 252, 210, 255))
    else:
        dr.rectangle((hx1 - 2, gy - 2, hx1, gy + 2), fill=(186, 198, 214, 255), outline=(14, 16, 22, 255))
        dr.point((hx1 - 1, gy - 1), fill=(250, 252, 255, 255))
    dr.line((gx - 4, led_y, gx + 4, led_y), fill=(g_rgb[0], g_rgb[1], g_rgb[2], 255))
    dr.line((gx - 2, led_y, gx + 2, led_y), fill=_mix(g_rgb, (255, 255, 255), 0.42))


def _draw_gearbox(
    dr: ImageDraw.ImageDraw,
    active_gear: int,
    headlight_on: bool,
    hover_key: Optional[str],
    press_key: Optional[str],
    gear_pos: Optional[float] = None,
    gear_unlocked: bool = False,
) -> None:
    x1, y1, x2, y2 = 8, 58, 89, 191
    _chamfer(dr, x1, y1, x2, y2, 3, (74, 186, 232, 255) if headlight_on else (36, 41, 50, 255))
    _chamfer(dr, x1 + 1, y1 + 1, x2 - 1, y2 - 1, 2, (26, 38, 52, 255) if headlight_on else (16, 19, 25, 255))
    # Brushed gunmetal faceplate
    px1, py1, px2, py2 = x1 + 3, y1 + 3, x2 - 3, y2 - 3
    dr.rectangle((px1, py1, px2, py2), fill=(58, 70, 86, 255) if headlight_on else (48, 54, 64, 255))
    for sy in range(py1, py2 + 1, 2):
        shade = 56 if ((sy // 2) % 2 == 0) else 44
        if headlight_on:
            dr.line((px1 + 1, sy, px2 - 1, sy), fill=(shade + 12, shade + 24, shade + 38, 255))
        else:
            dr.line((px1 + 1, sy, px2 - 1, sy), fill=(shade, shade + 5, shade + 12, 255))
    dr.rectangle((px1, py1, px2, py2), outline=(104, 188, 224, 255) if headlight_on else (72, 80, 94, 255))
    for scx, scy in ((px1 + 3, py1 + 3), (px2 - 3, py1 + 3), (px1 + 3, py2 - 3), (px2 - 3, py2 - 3)):
        _draw_screw(dr, scx, scy)

    # G2: Straight-track ribbed tambour blind (1982 Firebird K.I.T.T. / Tiptronic, x=52..82, y=67..173)
    g_pos = max(1.0, min(5.0, float(active_gear if gear_pos is None else gear_pos)))
    near_g = max(1, min(5, int(round(g_pos))))
    tilt = (g_pos - 3.0) / 2.0  # +1 forward (5) .. 0 upright (3) .. -1 toward driver (1)
    grip_y = int(round(118 - tilt * 44))
    collar_y = int(round(118 - tilt * 35))
    sx1, sy1, sx2, sy2, cx = 52, 67, 82, 173, 67
    bezel_ol = (96, 176, 214, 255) if headlight_on else (96, 106, 122, 255)
    dr.rectangle((sx1 - 1, sy1 - 1, sx2 + 1, sy2 + 1), fill=(22, 26, 34, 255), outline=bezel_ol)
    dr.rectangle((sx1, sy1, sx2, sy2), fill=(36, 42, 52, 255))
    ch1, ch2 = cx - 7, cx + 7
    dr.rectangle((ch1 - 1, sy1 + 2, ch2 + 1, sy2 - 2), fill=(10, 12, 16, 255), outline=(74, 84, 98, 255))
    # Continuous ribbed tambour slats scrolling synchronously with collar_y
    for ry in range(sy1 + 3, sy2 - 2):
        ph = (ry - collar_y) % 4
        c_rib = ((14, 16, 21, 255) if ph == 0 else (44, 48, 56, 255) if ph == 1
                 else (30, 33, 40, 255) if ph == 2 else (20, 23, 29, 255))
        dr.line((ch1, ry, ch2, ry), fill=c_rib)
        dr.point((ch1, ry), fill=(12, 14, 18, 255))
        dr.point((ch2, ry), fill=(12, 14, 18, 255))
    for _g, _gid, _lbl, _hex, cy in KITT_GEARS:
        dr.line((sx1 + 2, cy, ch1 - 3, cy), fill=(122, 134, 152, 255))
    # Sliding collar molded into tambour shutter
    dr.rectangle((ch1 + 1, collar_y - 5, ch2 - 1, collar_y + 5), fill=(38, 42, 50, 255), outline=(14, 16, 22, 255))
    dr.line((ch1 + 2, collar_y - 4, ch2 - 2, collar_y - 4), fill=(92, 102, 118, 255))
    dr.ellipse((cx - 4, collar_y - 3, cx + 4, collar_y + 3), fill=(16, 19, 25, 255), outline=(168, 178, 194, 255))

    # Circuit grouping bracket lines between LEDs and track (4-5, 3, 1-2)
    dr.line((42, 74, 48, 74, 48, 96, 42, 96), fill=(96, 165, 250, 255))
    dr.line((42, 118, 48, 118), fill=(192, 132, 252, 255))
    dr.line((42, 140, 48, 140, 48, 162, 42, 162), fill=(74, 222, 128, 255))

    # 5 Illuminated Gear Dome LEDs (5 top -> 1 bottom)
    f_num = _load_font(10, bold=True)
    for g_num, _gid, _lbl, g_hex, cy in KITT_GEARS:
        rgb = _hex_rgb(g_hex)
        is_act = (active_gear == g_num)
        is_hov = (hover_key == f'gear_{g_num}')
        is_prs = (press_key == f'gear_{g_num}')
        lit = is_act or is_hov or is_prs
        # Numeral
        n_col = (255, 255, 255, 255) if lit else _mix(rgb, (160, 174, 196), 0.55)
        dr.text((16, cy - 6), str(g_num), fill=(8, 10, 14, 255), font=f_num)
        dr.text((15, cy - 7), str(g_num), fill=n_col, font=f_num)
        # Bezel + jewel dome
        lx = 33
        dr.ellipse((lx - 6, cy - 6, lx + 6, cy + 6), fill=(18, 21, 28, 255), outline=(92, 102, 118, 255))
        dome_c = _mix(rgb, (255, 255, 255), 0.18 if is_act else 0.08) if lit else _mix(rgb, (16, 20, 28), 0.72)
        dr.ellipse((lx - 4, cy - 4, lx + 4, cy + 4), fill=dome_c)
        if lit:
            dr.ellipse((lx - 2, cy - 2, lx + 1, cy + 1), fill=_mix(rgb, (255, 255, 255), 0.62))
            dr.point((lx - 2, cy - 2), fill=(255, 255, 255, 255))
        else:
            dr.point((lx - 2, cy - 2), fill=_mix(rgb, (255, 255, 255), 0.28))

    # Angled chrome shaft (visible on tilt, hidden under vertical grip at gear 3) + stitched leather T-handle
    _gn, _gid, g_lbl, g_hex, _t_cy = GEAR_BY_NUM.get(near_g, GEAR_BY_NUM[4])
    g_rgb = _hex_rgb(g_hex)
    if abs(tilt) > 0.18:
        steps = max(1, abs(grip_y - collar_y))
        for si in range(steps + 1):
            sy = int(round(collar_y + (grip_y - collar_y) * (si / float(steps))))
            dr.line((cx - 2, sy, cx + 2, sy), fill=(52, 60, 72, 255))
            dr.line((cx - 1, sy, cx + 1, sy), fill=(178, 190, 206, 255))
            dr.point((cx - 1, sy), fill=(246, 250, 255, 255))
    _draw_leather_t_grip(dr, cx, grip_y, tilt, g_rgb, unlocked=gear_unlocked)

    # Active gear Russian readout pill at bottom of tunnel
    dr.rectangle((14, 176, 83, 186), fill=(11, 14, 20, 255), outline=_mix(g_rgb, (44, 52, 66), 0.45))
    _center_text(dr, 48, 177, f'{near_g} {g_lbl}', _load_ui_font(8, bold=True), _mix(g_rgb, (255, 255, 255), 0.35))


def _draw_special_bay(
    dr: ImageDraw.ImageDraw,
    boost_active: bool,
    headlight_on: bool,
    hover_key: Optional[str],
    press_key: Optional[str],
    boost_state: Optional[int] = None,
    horn_active: bool = False,
) -> None:
    x1, y1, x2, y2 = 94, 58, 190, 108
    _chamfer(dr, x1, y1, x2, y2, 3, (78, 196, 236, 255) if headlight_on else (40, 46, 56, 255))
    _chamfer(dr, x1 + 1, y1 + 1, x2 - 1, y2 - 1, 2, (24, 34, 48, 255) if headlight_on else (16, 20, 27, 255))
    for scx, scy in ((x1 + 4, y1 + 4), (x2 - 4, y1 + 4), (x1 + 4, y2 - 4), (x2 - 4, y2 - 4)):
        _draw_screw(dr, scx, scy)

    # Col 1 (cx=111): Square-base red flip-up aviation cover БУСТ (0=closed, 1=armed, 2=ON)
    bx = 111
    b_hov = (hover_key == '/boost')
    b_st = int(boost_state) if boost_state is not None else (2 if boost_active else 0)
    draw_square_boost_toggle(dr, bx, 82, b_st, hover=b_hov)
    b_tc = ((255, 226, 226, 255) if b_st >= 2
            else ((255, 196, 136, 255) if b_st == 1
                  else ((206, 228, 246, 255) if (b_hov or headlight_on) else (164, 174, 192, 255))))
    _center_text(dr, bx, 96, 'БУСТ', _load_ui_font(7, bold=True), b_tc)

    # Col 2 (cx=142): B2 Steering-wheel Horn ГУДОК (dim idle, bright orange-gold when active/pressed)
    hx, hy = 142, 80
    h_hov = (hover_key == 'horn')
    h_prs = (press_key == 'horn')
    h_act = bool(horn_active or h_prs)
    draw_horn_b2(dr, hx, hy + (1 if h_prs else 0), active=h_act, hover=h_hov)
    h_tc = ((255, 224, 136, 255) if h_act
            else ((212, 188, 138, 255) if h_hov
                  else ((182, 210, 228, 255) if headlight_on else (146, 154, 168, 255))))
    _center_text(dr, hx, 96, 'ГУДОК', _load_ui_font(7, bold=True), h_tc)

    # Col 3 (cx=173): Classic whole yellow Hi-Bit Banana WITHOUT background circle
    gx, gy = 173, 80
    g_hov = (hover_key == 'turbo_banana')
    g_prs = (press_key == 'turbo_banana')
    dy = 1 if g_prs else 0
    bright = g_hov or headlight_on
    b_pal = {
        'o': (52, 34, 8, 255) if bright else (26, 18, 6, 255),
        'k': (122, 74, 24, 255) if bright else (94, 56, 18, 255),
        's': (224, 152, 16, 255) if bright else (196, 126, 12, 255),
        'm': (250, 204, 24, 255) if bright else (238, 186, 18, 255),
        'b': (254, 240, 102, 255) if bright else (253, 224, 71, 255),
        'h': (255, 255, 242, 255),
    }
    if g_hov or headlight_on:
        sp_c = (254, 240, 138, 255) if g_hov else (190, 232, 255, 255)
        for sx, sy in ((gx - 11, gy - 8), (gx + 11, gy + 5), (gx - 9, gy + 9)):
            dr.point((sx, sy), fill=sp_c)
    _draw_pixel_art(dr, _BANANA_HD, gx - 10, gy - 9 + dy, b_pal)
    _center_text(dr, gx, 96, 'БАНАН', _load_ui_font(7, bold=True), (255, 248, 168, 255) if bright else (228, 190, 92, 255))


def _draw_route_memory(
    base_img: Image.Image,
    dr: ImageDraw.ImageDraw,
    compact_urgent: bool,
    countdown_sec: Optional[int],
    headlight_on: bool,
    hover_key: Optional[str],
    press_key: Optional[str],
    auto_relay: bool = False,
    route_armed: Optional[str] = None,
    route_fired: Optional[str] = None,
    fractal_armed: bool = False,
    fractal_active: bool = False,
) -> None:
    x1, y1, x2, y2 = 94, 112, 190, 191
    _chamfer(dr, x1, y1, x2, y2, 3, (78, 196, 236, 255) if headlight_on else (40, 46, 56, 255))
    _chamfer(dr, x1 + 1, y1 + 1, x2 - 1, y2 - 1, 2, (23, 33, 47, 255) if headlight_on else (15, 19, 25, 255))
    for scx, scy in ((x1 + 4, y1 + 4), (x2 - 4, y1 + 4)):
        _draw_screw(dr, scx, scy)

    # Row 2 Header: МАРШРУТ
    f_hdr = _load_ui_font(7, bold=True)
    div_c = (78, 152, 196, 255) if headlight_on else (46, 54, 68, 255)
    hdr_c = (188, 234, 255, 255) if headlight_on else (132, 146, 168, 255)
    dr.line((102, 117, 121, 117), fill=div_c)
    dr.line((163, 117, 182, 117), fill=div_c)
    _center_text(dr, 142, 113, 'МАРШРУТ', f_hdr, hdr_c)

    # 3 Stealth Matte-Black Rockers (ПЛАН | ? | ГОЛ!) with 2-click dual slit LEDs
    rockers = (
        ('/plan', 'ПЛАН', (59, 130, 246), 111),
        ('/grill-me', '?', (245, 158, 11), 142),
        ('/goal', 'ГОЛ!', (239, 68, 68), 173),
    )
    f_lbl = _load_ui_font(7, bold=True)
    for key, lbl, rgb, rcx in rockers:
        hov = (hover_key == key)
        prs = (press_key == key)
        is_armed = (route_armed == key)
        is_fired = (route_fired == key)
        rx1, ry1, rx2, ry2 = rcx - 12, 122, rcx + 12, 144
        dr.rectangle((rx1 - 1, ry1 - 1, rx2 + 1, ry2 + 1), fill=(7, 9, 13, 255))
        dr.rectangle((rx1, ry1, rx2, ry2), fill=(36, 42, 52, 255) if (hov or is_armed or is_fired) else (28, 33, 41, 255))
        top_c = (24, 28, 36, 255) if prs else (40, 46, 58, 255)
        bot_c = (42, 48, 60, 255) if prs else (18, 22, 29, 255)
        dr.rectangle((rx1 + 2, ry1 + 2, rx2 - 2, ry1 + 11), fill=top_c)
        dr.rectangle((rx1 + 2, ry1 + 12, rx2 - 2, ry2 - 2), fill=bot_c)
        dr.line((rx1 + 2, ry1 + 11, rx2 - 2, ry1 + 11), fill=(10, 12, 16, 255))
        off_slit = (46, 54, 68, 255) if hov else (34, 40, 52, 255)
        top_on = is_armed or is_fired
        bot_on = is_fired
        dr.rectangle((rx1 + 5, ry1 + 5, rx2 - 5, ry1 + 6), fill=_mix(rgb, (255, 255, 255), 0.28) if top_on else off_slit)
        if top_on:
            dr.line((rx1 + 7, ry1 + 5, rx2 - 7, ry1 + 5), fill=_mix(rgb, (255, 255, 255), 0.65))
        dr.rectangle((rx1 + 5, ry2 - 6, rx2 - 5, ry2 - 5), fill=_mix(rgb, (255, 255, 255), 0.28) if bot_on else off_slit)
        if bot_on:
            dr.line((rx1 + 7, ry2 - 6, rx2 - 7, ry2 - 6), fill=_mix(rgb, (255, 255, 255), 0.65))
        lbl_c = (_mix(rgb, (255, 255, 255), 0.55) if (top_on or bot_on)
                 else ((236, 242, 255, 255) if (hov or headlight_on) else (164, 174, 192, 255)))
        _center_text(dr, rcx, 145, lbl, f_lbl, lbl_c)

    # Clean divider at y=154 (no ПАМЯТЬ header or vertical wall)
    dr.line((100, 154, 184, 154), fill=div_c)

    # Row 3 Col 1 (cx=111): СЖАТЬ (H1 Tesseract — red glowing ring ONLY on press/urgent, steel ring idle)
    c_hov = (hover_key == '/compact')
    c_prs = (press_key == '/compact')
    c_red = bool(c_prs or compact_urgent or countdown_sec is not None)
    cx, cy = 111, 169
    dy = 1 if c_prs else 0
    if c_red:
        dr.ellipse((cx - 12, cy - 12 + dy, cx + 12, cy + 12 + dy), fill=(168, 20, 28, 255), outline=(255, 118, 118, 255))
        dr.ellipse((cx - 10, cy - 10 + dy, cx + 10, cy + 10 + dy), fill=(248, 56, 64, 255))
        dr.ellipse((cx - 9, cy - 9 + dy, cx + 9, cy + 9 + dy), fill=(14, 10, 14, 255))
        h_pal = {'W': (255, 128, 128, 255), 'd': (255, 236, 236, 255), 'C': (255, 255, 255, 255)}
        c_tc = (255, 214, 214, 255)
    else:
        rim_c = (124, 140, 164, 255) if c_hov else ((86, 134, 168, 255) if headlight_on else (78, 88, 106, 255))
        dr.ellipse((cx - 12, cy - 12 + dy, cx + 12, cy + 12 + dy), fill=(36, 42, 54, 255), outline=rim_c)
        dr.ellipse((cx - 10, cy - 10 + dy, cx + 10, cy + 10 + dy), fill=(52, 60, 74, 255))
        dr.ellipse((cx - 9, cy - 9 + dy, cx + 9, cy + 9 + dy), fill=(12, 15, 20, 255))
        h_pal = {
            'W': (188, 204, 224, 255) if (c_hov or headlight_on) else (156, 168, 188, 255),
            'd': (228, 238, 252, 255) if (c_hov or headlight_on) else (206, 218, 236, 255),
            'C': (252, 254, 255, 255),
        }
        c_tc = (214, 226, 244, 255) if (c_hov or headlight_on) else (166, 178, 196, 255)
    _draw_pixel_art(dr, HYP_H1_TESSERACT, cx - 6, cy - 6 + dy, h_pal)
    c_lbl = f'СЖ{countdown_sec}с' if countdown_sec is not None else ('СЖАТ!' if compact_urgent else 'СЖАТЬ')
    _center_text(dr, cx, 183, c_lbl, f_lbl, c_tc)

    # Row 3 Col 2 (cx=142): ПИЛОТ (P1 Delta-course round autopilot button)
    p_hov = (hover_key == 'autopilot')
    draw_pilot_p1(dr, 142, 169, active=auto_relay, hover=p_hov, pressed=(press_key == 'autopilot'))
    _center_text(dr, 142, 183, 'ПИЛОТ', f_lbl, (156, 248, 255, 255) if (auto_relay or p_hov) else (152, 168, 188, 255))

    # Row 3 Col 3 (cx=173): ФРАКТ. (D3 Night Cobalt + Bronze Julia spiral — 2-click fractal autopilot)
    f_hov = (hover_key == '/fractal')
    f_prs = (press_key == '/fractal')
    dy_f = 1 if f_prs else 0
    frac_im = get_fractal_d3_icon(armed=bool(fractal_armed), active=bool(fractal_active or f_prs))
    base_img.paste(frac_im, (173 - 12, 169 - 12 + dy_f), frac_im)
    f_tc = ((156, 248, 255, 255) if fractal_active
            else ((253, 224, 128, 255) if fractal_armed
                  else ((196, 236, 255, 255) if (f_hov or headlight_on) else (146, 188, 212, 255))))
    _center_text(dr, 173, 183, 'ФРАКТ.', f_lbl, f_tc)


def render_kitt_master_panel(
    active_gear: int = 4,
    tok_k: int = 0,
    red_k: int = 145,
    zone: str = 'healthy',
    auto_compact: bool = True,
    compact_urgent: bool = False,
    countdown_sec: Optional[int] = None,
    headlight_on: bool = False,
    turn_blink: str = '',
    boost_active: bool = False,
    skills_open: bool = False,
    pinned: bool = False,
    toast_text: str = '',
    toast_hex: str = '#8b98b8',
    hover_key: Optional[str] = None,
    press_key: Optional[str] = None,
    hazard_level: float = 0.0,
    auto_relay: bool = False,
    gear_pos: Optional[float] = None,
    boost_state: Optional[int] = None,
    horn_active: bool = False,
    route_armed: Optional[str] = None,
    route_fired: Optional[str] = None,
    fractal_armed: bool = False,
    fractal_active: bool = False,
    gear_unlocked: bool = False,
) -> Image.Image:
    """Render full 215x218 K.I.T.T. v4 console (199x208 chassis + R1 Gobot DNA, binary alpha {0,255})."""
    base = Image.new('RGBA', (_INNER_W, _INNER_H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(base)
    dash_lit = bool(headlight_on or auto_relay)

    # Outer chamfered obsidian chassis — glows along entire perimeter & panel when dash_lit
    outer_rim = (94, 224, 255, 255) if auto_relay else ((76, 178, 224, 255) if dash_lit else (38, 43, 51, 255))
    mid_rim = (42, 118, 158, 255) if dash_lit else (42, 48, 58, 255)
    body_fill = (20, 31, 44, 255) if dash_lit else (11, 13, 16, 255)
    _chamfer(dr, 0, 0, _INNER_W - 1, _INNER_H - 1, 5, outer_rim)
    _chamfer(dr, 1, 1, _INNER_W - 2, _INNER_H - 2, 4, mid_rim)
    _chamfer(dr, 2, 2, _INNER_W - 3, _INNER_H - 3, 4, body_fill)
    if dash_lit:
        dr.line((8, 3, _INNER_W - 9, 3), fill=(52, 146, 192, 255))
        dr.line((8, _INNER_H - 4, _INNER_W - 9, _INNER_H - 4), fill=(48, 134, 178, 255))
    for scx, scy in ((6, 4), (_INNER_W - 7, 4), (6, _INNER_H - 5), (_INNER_W - 7, _INNER_H - 5)):
        _draw_screw(dr, scx, scy)

    _draw_visor(
        dr, tok_k, red_k, zone, auto_compact, countdown_sec,
        dash_lit, turn_blink, hover_key, press_key, hazard_level=hazard_level,
    )
    _draw_gearbox(
        dr, max(1, min(5, int(active_gear))), dash_lit, hover_key, press_key,
        gear_pos=gear_pos, gear_unlocked=gear_unlocked,
    )
    _draw_special_bay(
        dr, boost_active, dash_lit, hover_key, press_key,
        boost_state=boost_state, horn_active=horn_active,
    )
    _draw_route_memory(
        base, dr, compact_urgent, countdown_sec, dash_lit, hover_key, press_key,
        auto_relay=auto_relay, route_armed=route_armed, route_fired=route_fired,
        fractal_armed=fractal_armed, fractal_active=fractal_active,
    )

    # Bottom status readout + 3 micro bezel keys: [Р] (skills), [⟲] (reset), [×] (close)
    if dash_lit:
        dr.rectangle((9, 193, 122, 205), fill=(16, 28, 42, 255), outline=(54, 132, 172, 255))
    f_st = _load_ui_font(8, bold=True)
    status_str = (toast_text or f'КПП {active_gear} · {GEAR_BY_NUM.get(active_gear, GEAR_BY_NUM[4])[2]}')[:20]
    st_rgb = _hex_rgb(toast_hex) if toast_hex.startswith('#') and len(toast_hex) == 7 else ((176, 232, 255) if dash_lit else (148, 163, 184))
    dr.text((12, 195), status_str, fill=(st_rgb[0], st_rgb[1], st_rgb[2], 255), font=f_st)

    micros = (
        ('skills_toggle', 'Р−' if skills_open else 'Р+', (66, 133, 244), skills_open),
        ('reset', '⟲', (56, 189, 248), pinned),
        ('close', '×', (234, 67, 53), False),
    )
    for k, ch, rgb, act in micros:
        x1, y1, x2, y2 = _INNER_HITBOXES[k]
        hov = (hover_key == k)
        prs = (press_key == k)
        bg = _mix(rgb, (20, 24, 32), 0.55 if (act or hov) else 0.85)
        bd = _mix(rgb, (255, 255, 255), 0.25) if (act or hov or prs) else (46, 54, 66, 255)
        dr.rectangle((x1, y1, x2, y2), fill=bg, outline=bd)
        if k == 'reset':
            r_art = (
                '..#..##..',
                '.######..',
                '###...##.',
                '.#.....##',
                '##.....#.',
                '.##...##.',
                '..#####..',
            )
            _draw_pixel_art(dr, r_art, (x1 + x2 - 9) // 2, y1 + 2 + (1 if prs else 0), {'#': (240, 246, 255, 255)})
        else:
            _center_text(dr, (x1 + x2) // 2, y1 + (1 if prs else 0), ch, _load_ui_font(8, bold=True), (240, 246, 255, 255))

    img = Image.new('RGBA', (KITT_W, KITT_H), (0, 0, 0, 0))
    img.paste(base, (KITT_OX, KITT_OY), base)
    draw_gobot_dna_r1(ImageDraw.Draw(img), KITT_OX, KITT_OY, _INNER_W)
    return img
