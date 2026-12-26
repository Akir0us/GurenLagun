"""Hi-Bit 8-bit 3D Mechanical Arcade Keycap & Fuel-Gauge Renderer for Antigravity QuickBar.

Renders tactile notched pixel-art keycaps (Normal / Hover / Pressed / Active-Lit) with integer-scaled
Host mini-buddy sprites (`24x24` 1x and `48x48` 2x NEAREST), CRT scanlines, and glowing LEDs.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Tuple
from PIL import Image, ImageDraw, ImageFont

from organs.avatar.buddy_sprites import render_buddy_image

OUTLINE = (7, 9, 15, 255)
WELL_BG = (10, 13, 22, 255)


def _hex_rgb(h: str) -> Tuple[int, int, int]:
    s = h.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _mix(a: Tuple[int, int, int], b: Tuple[int, int, int], t: float) -> Tuple[int, int, int, int]:
    u = max(0.0, min(1.0, float(t)))
    return (
        int(round(a[0] + (b[0] - a[0]) * u)),
        int(round(a[1] + (b[1] - a[1]) * u)),
        int(round(a[2] + (b[2] - a[2]) * u)),
        255,
    )


@lru_cache(maxsize=24)
def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ('consolab.ttf', 'consola.ttf', 'seguisb.ttf') if bold else ('consola.ttf', 'segoeui.ttf')
    for nm in names:
        try:
            return ImageFont.truetype(nm, int(size))
        except Exception:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=24)
def _load_ui_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ('seguisb.ttf', 'segoeui.ttf', 'consolab.ttf') if bold else ('segoeui.ttf', 'consola.ttf')
    for nm in names:
        try:
            return ImageFont.truetype(nm, int(size))
        except Exception:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=128)
def _cropped_buddy(role: str, frame: int = 0, scale: int = 1) -> Image.Image:
    """Return 1:1 NEAREST buddy sprite trimmed of empty outer margin for tight keycaps."""
    sp = render_buddy_image(role, frame=frame, scale=max(1, int(scale)))
    bb = sp.getbbox()
    return sp.crop(bb) if bb else sp


def _notched_rect(
    dr: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, fill: Tuple[int, int, int, int],
) -> None:
    """Draw crisp 8-bit chamfered rectangle (2px notched pixel corners)."""
    if x2 - x1 < 6 or y2 - y1 < 6:
        dr.rectangle((x1, y1, x2, y2), fill=fill)
        return
    dr.rectangle((x1 + 2, y1, x2 - 2, y2), fill=fill)
    dr.rectangle((x1, y1 + 2, x2, y2 - 2), fill=fill)
    dr.rectangle((x1 + 1, y1 + 1, x2 - 1, y2 - 1), fill=fill)


@lru_cache(maxsize=256)
def render_arcade_keycap(
    width: int,
    height: int,
    title: str,
    subtitle: str,
    role: str,
    accent_hex: str,
    state: str = 'normal',
    active: bool = False,
    icon_scale: int = 1,
) -> Image.Image:
    """Render a crisp 3D hi-bit mechanical keycap (`normal` | `hover` | `pressed`)."""
    w, h = int(width), int(height)
    acc = _hex_rgb(accent_hex)
    is_hover = (state == 'hover')
    is_press = (state == 'pressed')

    img = Image.new('RGBA', (w, h), WELL_BG)
    dr = ImageDraw.Draw(img)

    # Outer dark socket trench
    _notched_rect(dr, 0, 0, w - 1, h - 1, OUTLINE)
    skirt_col = _mix(acc, (12, 15, 24), 0.38 if active else (0.52 if is_hover else 0.72))
    _notched_rect(dr, 1, 2, w - 2, h - 2, skirt_col)

    # Physical keycap stem travel: tight travel for slim keys (h <= 32), deep travel for tall arcade keys
    slim = (h <= 32)
    if slim:
        dy = 2 if is_press else (0 if is_hover else 1)
        face_bot = h - 2 if is_press else (h - 4 if is_hover else h - 3)
    else:
        dy = 3 if is_press else (0 if is_hover else 1)
        face_bot = h - 2 if is_press else (h - 6 if is_hover else h - 4)
    rim_col = _mix(acc, (255, 255, 255), 0.25 if (active or is_hover) else 0.0) if (active or is_hover) else _mix(acc, (26, 33, 52), 0.45)
    _notched_rect(dr, 1, 1 + dy, w - 2, face_bot, rim_col)

    base_dark = (22, 28, 44) if not is_hover else (30, 38, 60)
    face_col = _mix(acc, base_dark, 0.60 if active else (0.76 if is_hover else 0.88))
    _notched_rect(dr, 2, 2 + dy, w - 3, face_bot - 1, face_col)

    # Subtle horizontal arcade scanlines + top specular pixel bevel
    scan_col = _mix(acc, base_dark, 0.54 if active else (0.70 if is_hover else 0.84))
    for sy in range(5 + dy, face_bot - 2, 3):
        dr.line((4, sy, w - 5, sy), fill=scan_col)
    hi_col = _mix(acc, (255, 255, 255), 0.58 if (active or is_hover) else 0.25)
    dr.line((4, 3 + dy, w - 5, 3 + dy), fill=hi_col)

    # Compact iconless square button (e.g. 18x18 [×]/[⟲] or 22x18 [А] auto-compact toggle)
    if w <= 40 and not role and not subtitle:
        fg_c = (255, 255, 255, 255) if (active or is_hover) else (232, 240, 255, 255)
        if title in ('⟲', '↺'):
            art = (
                '..#.......',
                '.#######..',
                '########..',
                '.##....##.',
                '.......##.',
                '.##....##.',
                '.#######..',
                '..#####...',
            ) if h <= 20 else (
                '...#........',
                '..########..',
                '.#########..',
                '..##.....##.',
                '...#.....##.',
                '.........##.',
                '.##......##.',
                '.###....###.',
                '..########..',
                '...######...',
            )
            aw, ah = len(art[0]), len(art)
            ox = max(2, (w - aw) // 2)
            oy = (2 + dy) + max(0, ((face_bot - 2 - dy) - ah) // 2)
            for ry, row in enumerate(art):
                for rx, ch in enumerate(row):
                    if ch == '#':
                        dr.point((ox + rx, oy + ry + 1), fill=OUTLINE)
            for ry, row in enumerate(art):
                for rx, ch in enumerate(row):
                    if ch == '#':
                        dr.point((ox + rx, oy + ry), fill=fg_c)
            return img
        f_c = _load_ui_font(10 if h <= 20 else 12, bold=True)
        bb = dr.textbbox((0, 0), title, font=f_c)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        cx_t = max(2, (w - tw) // 2 - bb[0])
        cy_t = (2 + dy) + max(0, ((face_bot - 2 - dy) - th) // 2 - bb[1])
        dr.text((cx_t, cy_t + 1), title, fill=OUTLINE, font=f_c)
        dr.text((cx_t, cy_t), title, fill=fg_c, font=f_c)
        if active and w >= 20:
            dr.rectangle((w - 5, 3 + dy, w - 3, 5 + dy), fill=_mix(acc, (255, 255, 255), 0.45))
        return img

    # Slim horizontal mode pill (e.g. 36x21 Соло/ОТК/Макс/Авто/Сейв — clean text + LED, no icon clutter)
    if w <= 56 and h <= 26:
        lx1, ly1 = w - 6, 3 + dy
        dr.rectangle((lx1 - 1, ly1 - 1, lx1 + 2, ly1 + 2), fill=OUTLINE)
        led_c = _mix(acc, (255, 255, 255), 0.4) if (active or is_hover) else _mix(acc, (18, 22, 34), 0.72)
        dr.rectangle((lx1, ly1, lx1 + 1, ly1 + 1), fill=led_c)
        f_tag = _load_ui_font(9, bold=True)
        bb = dr.textbbox((0, 0), title, font=f_tag)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx_c = max(2, (w - tw) // 2 - bb[0])
        ty_c = (2 + dy) + max(0, ((face_bot - 2 - dy) - th) // 2 - bb[1])
        fg_t = (255, 255, 255, 255) if (active or is_hover) else (228, 236, 252, 255)
        dr.text((tx_c, ty_c + 1), title, fill=OUTLINE, font=f_tag)
        dr.text((tx_c, ty_c), title, fill=fg_t, font=f_tag)
        return img

    # Legacy vertical power-mode keycap (e.g. 42x46)
    if w <= 56 and role:
        frame_idx = 1 if (active or is_hover) else 0
        sp = render_buddy_image(role, frame=frame_idx, scale=1)
        sx = max(2, (w - sp.width) // 2)
        sy = 3 + dy
        img.alpha_composite(sp, (sx, sy))
        lx1, ly1 = w - 8, 4 + dy
        dr.rectangle((lx1 - 1, ly1 - 1, lx1 + 3, ly1 + 3), fill=OUTLINE)
        led_c = _mix(acc, (255, 255, 255), 0.35) if (active or is_hover) else _mix(acc, (18, 22, 34), 0.72)
        dr.rectangle((lx1, ly1, lx1 + 2, ly1 + 2), fill=led_c)
        f_tag = _load_font(9, bold=True)
        bb = dr.textbbox((0, 0), title, font=f_tag)
        tw = bb[2] - bb[0]
        tx_c = max(2, (w - tw) // 2 - bb[0])
        ty_c = max(sy + sp.height - 1, face_bot - 12)
        fg_t = (255, 255, 255, 255) if (active or is_hover) else (232, 238, 255, 255)
        dr.text((tx_c, ty_c + 1), title, fill=OUTLINE, font=f_tag)
        dr.text((tx_c, ty_c), title, fill=fg_t, font=f_tag)
        return img

    # Left vertical neon accent bar
    bar_col = (acc[0], acc[1], acc[2], 255) if (active or is_hover) else _mix(acc, (24, 30, 48), 0.32)
    dr.rectangle((3 if slim else 4, (4 if slim else 6) + dy, 4 if w <= 125 else 6, face_bot - (3 if slim else 4)), fill=bar_col)

    # Top-right 8-bit square LED indicator
    led_sz = 2 if slim else (3 if w <= 125 else 4)
    lx1, ly1 = (w - (7 if slim else 10) if w <= 125 else w - 12), ((4 if slim else 5) + dy if w <= 125 else 6 + dy)
    dr.rectangle((lx1 - 1, ly1 - 1, lx1 + led_sz + 1, ly1 + led_sz + 1), fill=OUTLINE)
    if active or is_hover:
        led_fill = _mix(acc, (255, 255, 255), 0.35 if active else 0.1)
        dr.rectangle((lx1, ly1, lx1 + led_sz, ly1 + led_sz), fill=led_fill)
        if led_sz >= 3:
            dr.point((lx1 + 1, ly1 + 1), fill=(255, 255, 255, 255))
    else:
        dr.rectangle((lx1, ly1, lx1 + led_sz, ly1 + led_sz), fill=_mix(acc, (18, 22, 34), 0.72))

    # Integer-scaled Host Hi-Bit Mini-Buddy sprite (cropped 1:1 on slim keycaps so zero overlap/clip!)
    tx = 8 if slim else 10
    if role:
        frame_idx = 1 if (active or is_hover) else 0
        sp = _cropped_buddy(role, frame=frame_idx, scale=icon_scale) if slim else render_buddy_image(role, frame=frame_idx, scale=max(1, int(icon_scale)))
        face_h = max(14, (face_bot - 1) - (2 + dy))
        sx = 6 if w <= 125 else (8 if int(icon_scale) >= 2 else 9)
        sy = (2 + dy) + max(-1, (face_h - sp.height) // 2)
        if slim and sp.height > face_h + 1:
            top_cut = (sp.height - face_h) // 2
            sp = sp.crop((0, top_cut, sp.width, top_cut + face_h))
            sy = 2 + dy
        img.alpha_composite(sp, (sx, sy))
        tx = sx + sp.width + (3 if w <= 125 else (5 if int(icon_scale) >= 2 else 6))

    # Crisp pixel-aligned title & optional subtitle
    fg_main = (255, 255, 255, 255) if (active or is_hover) else (236, 242, 255, 255)
    if subtitle:
        compact_card = (w <= 125)
        f_title = _load_ui_font(11 if compact_card else 13, bold=True)
        f_sub = _load_ui_font(9 if compact_card else 10, bold=True)
        sub_col = _mix(acc, (226, 234, 255), 0.62 if (active or is_hover) else 0.48)
        ty_top = (6 if compact_card else 7) + dy
        ty_sub = (22 if compact_card else 26) + dy
        dr.text((tx, ty_top + 1), title, fill=OUTLINE, font=f_title)
        dr.text((tx, ty_top), title, fill=fg_main, font=f_title)
        dr.text((tx, ty_sub), subtitle, fill=sub_col, font=f_sub)
    else:
        f_sz = 10 if (slim or w <= 125) else (11 if w < 90 else 12)
        f_title = _load_ui_font(f_sz, bold=True)
        bb = dr.textbbox((0, 0), title, font=f_title)
        th = bb[3] - bb[1]
        ty = (2 + dy) + max(0, ((face_bot - 2 - dy) - th) // 2 - bb[1])
        dr.text((tx, ty + 1), title, fill=OUTLINE, font=f_title)
        dr.text((tx, ty), title, fill=fg_main, font=f_title)

    return img


@lru_cache(maxsize=64)
def render_fuel_gauge(
    width: int, height: int, tok_k: int, tag: str, zone: str,
) -> Image.Image:
    """Render 8-bit segmented context fuel-bar + mode readout for QuickBar header."""
    w, h = int(width), int(height)
    img = Image.new('RGBA', (w, h), (20, 26, 42, 255))
    dr = ImageDraw.Draw(img)
    _notched_rect(dr, 0, 0, w - 1, h - 1, OUTLINE)
    _notched_rect(dr, 1, 1, w - 2, h - 2, (13, 17, 28, 255))

    z_rgb = (234, 67, 53) if zone in ('red', 'critical') else ((251, 188, 5) if zone == 'warn' else (52, 168, 83))
    n_seg = 5 if w < 110 else (6 if w < 126 else 8)
    step_x = 5 if w < 110 else (6 if w < 126 else 7)
    bar_w = 2 if w < 110 else 3
    lit = max(1, min(n_seg, int(round((min(140, max(0, int(tok_k))) / 140.0) * n_seg))))
    pad_y = 4 if h <= 19 else 5
    for i in range(n_seg):
        bx = 4 + i * step_x
        hi_warn = max(2, n_seg - 3)
        hi_crit = max(3, n_seg - 2)
        seg_rgb = (234, 67, 53) if i >= hi_crit else ((251, 188, 5) if i >= hi_warn else (52, 168, 83))
        col = (seg_rgb[0], seg_rgb[1], seg_rgb[2], 255) if i < lit else (28, 35, 54, 255)
        dr.rectangle((bx, pad_y, bx + bar_w, h - pad_y - 1), fill=col)
        if i < lit:
            dr.point((bx, pad_y), fill=(255, 255, 255, 255))

    txt = f'{int(tok_k)}k·{tag}'
    f_lbl = _load_ui_font(9 if h <= 19 else 10, bold=True)
    bb = dr.textbbox((0, 0), txt, font=f_lbl)
    th = bb[3] - bb[1]
    ty = max(1, (h - th) // 2 - bb[1])
    dr.text((7 + n_seg * step_x, ty), txt, fill=(z_rgb[0], z_rgb[1], z_rgb[2], 255), font=f_lbl)
    return img


_KITT_EXPORTS = ('KITT_H', 'KITT_HITBOXES', 'KITT_W', 'gear_from_y', 'hit_test_kitt', 'render_kitt_master_panel')


def __getattr__(name: str):
    if name in _KITT_EXPORTS:
        from . import kitt_master_art as _km
        return getattr(_km, name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
