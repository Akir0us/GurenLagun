"""16-bit Pixel-Art mechanical transformation: SD Mecha-Gobot <-> K.I.T.T. Obsidian Master.

Generates crisp binary-alpha {0, 255} frames (zero colorkey bleed, NEAREST scaling)
and manages a non-activating Toplevel MorphOverlay so Gobot seamlessly folds into
the K.I.T.T. console (and back) in-place with zero duplicate windows.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional, Tuple

from PIL import Image, ImageDraw, ImageTk

try:
    from organs.ide_bridge.agy_window_bridge import apply_noactivate_exstyle
    from organs.console.kitt_master_art import KITT_H, KITT_OX, KITT_OY, KITT_W, render_kitt_master_panel
    from organs.avatar.skin_antigravity import SPRITE_SIZE, antigravity_image
except ImportError:
    from organs.ide_bridge.agy_window_bridge import apply_noactivate_exstyle
    from organs.console.kitt_master_art import KITT_H, KITT_OX, KITT_OY, KITT_W, render_kitt_master_panel
    from organs.avatar.skin_antigravity import SPRITE_SIZE, antigravity_image

TRANSPARENT_HEX = '#ff00ff'
MORPH_PAD = 8
MORPH_W = KITT_W + MORPH_PAD * 2   # 231
MORPH_H = KITT_H + MORPH_PAD * 2   # 234
MORPH_FRAMES = 10                  # 0..9

# Palette aligned with K.I.T.T. Obsidian Master + Google Gobot accents
_OUTLINE = (7, 10, 16, 255)
_OBSIDIAN = (18, 23, 34, 255)
_OBSIDIAN_HI = (36, 46, 66, 255)
_BEVEL = (66, 84, 114, 255)
_ARMOR_HI = (224, 232, 244, 255)
_ARMOR_MID = (158, 174, 198, 255)
_ARMOR_SHAD = (92, 108, 134, 255)
_CHROME = (164, 186, 214, 255)
_CYAN = (56, 189, 248, 255)
_CYAN_CORE = (210, 246, 255, 255)
_G_COLS = (
    (66, 133, 244, 255),
    (234, 67, 53, 255),
    (251, 188, 5, 255),
    (52, 168, 83, 255),
)


def _enforce_binary_alpha_no_colorkey(img: Image.Image) -> Image.Image:
    """Guarantee strict binary alpha {0, 255} and zero (255, 0, 255) opaque pixels."""
    rgba = img.convert('RGBA')
    px = rgba.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            else:
                if r == 255 and g == 0 and b == 255:
                    g = 1
                px[x, y] = (r, g, b, 255)
    return rgba


def _to_colorkey_rgb(img: Image.Image) -> Image.Image:
    """Flatten RGBA binary-alpha image onto #ff00ff colorkey background for Tk."""
    rgba = _enforce_binary_alpha_no_colorkey(img)
    bg = Image.new('RGB', rgba.size, (255, 0, 255))
    bg.paste(rgba.convert('RGB'), (0, 0), rgba.split()[3])
    return bg


def _draw_sparkle(draw: ImageDraw.ImageDraw, cx: int, cy: int, col: Tuple[int, int, int, int], size: int = 2) -> None:
    """Draw a crisp 16-bit pixel cross sparkle."""
    if size <= 1:
        draw.rectangle([cx - 1, cy, cx + 1, cy], fill=col)
        draw.rectangle([cx, cy - 1, cx, cy + 1], fill=col)
    else:
        draw.rectangle([cx - size, cy, cx + size, cy], fill=col)
        draw.rectangle([cx, cy - size, cx, cy + size], fill=col)
        draw.rectangle([cx - 1, cy - 1, cx + 1, cy + 1], fill=_CYAN_CORE)
    draw.point((cx, cy), fill=_CYAN_CORE)


def _draw_chassis_box(
    draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, seam_glow: bool = False,
) -> None:
    """Draw beveled 16-bit K.I.T.T. obsidian armored chassis plate with corner bolts."""
    draw.rectangle([x1, y1, x2, y2], fill=_OBSIDIAN, outline=_OUTLINE)
    if x2 - x1 >= 6 and y2 - y1 >= 6:
        draw.rectangle([x1 + 1, y1 + 1, x2 - 1, y2 - 1], outline=_BEVEL)
        draw.line([(x1 + 2, y1 + 2), (x2 - 2, y1 + 2)], fill=_OBSIDIAN_HI)
        # Corner armor rivets
        for rx, ry in ((x1 + 3, y1 + 3), (x2 - 4, y1 + 3), (x1 + 3, y2 - 4), (x2 - 4, y2 - 4)):
            draw.rectangle([rx, ry, rx + 1, ry + 1], fill=_CHROME)
        if seam_glow:
            mx = (x1 + x2) // 2
            draw.line([(mx, y1 + 3), (mx, y2 - 3)], fill=_CYAN)
            draw.line([(x1 + 3, y1 + 1), (x2 - 3, y1 + 1)], fill=_CYAN)


def _blit_masked_band(
    dst: Image.Image, src: Image.Image, dx: int, dy: int, y_min: int, y_max: int,
) -> None:
    """Paste horizontal slice [y_min, y_max) of RGBA sprite onto dst using NEAREST binary alpha."""
    sw, sh = src.size
    ya = max(0, int(y_min))
    yb = min(sh, int(y_max))
    if yb <= ya:
        return
    crop = src.crop((0, ya, sw, yb))
    dst.paste(crop, (int(dx), int(dy) + ya), crop)


def render_morph_frame(
    step: int,
    *,
    skin: str = 'google_classic',
    flip_x: bool = False,
    mode_state: str = 'ok',
    panel_img: Optional[Image.Image] = None,
    gobot_img: Optional[Image.Image] = None,
) -> Image.Image:
    """Render step 0..9 of mechanical morph: 0=SD Gobot, 9=K.I.T.T. Obsidian Master."""
    s = max(0, min(MORPH_FRAMES - 1, int(step)))
    canvas = Image.new('RGBA', (MORPH_W, MORPH_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    if gobot_img is None:
        gobot_img = antigravity_image(
            mode_state=mode_state, frame=s, pose='idle', skin=skin, flip_x=flip_x,
        ).convert('RGBA')
    else:
        gobot_img = gobot_img.convert('RGBA')

    if panel_img is None:
        panel_img = render_kitt_master_panel().convert('RGBA')
    else:
        panel_img = panel_img.convert('RGBA')

    # Anchor inside MORPH_W x MORPH_H: panel occupies (8, 8) .. (207, 216)
    # Gobot 112x112 stands bottom-aligned with panel bottom: gx = (215-112)//2 = 51, gy = 216 - 112 = 104
    gx = (MORPH_W - SPRITE_SIZE) // 2
    gy = MORPH_PAD + KITT_H - SPRITE_SIZE
    cx = MORPH_W // 2
    by_bot = MORPH_PAD + KITT_H

    if s == 0:
        # Frame 0: Live Gobot + chest reactor ignition sparks
        canvas.paste(gobot_img, (gx, gy), gobot_img)
        _draw_sparkle(draw, cx, gy + 58, _CYAN, size=2)
        _draw_sparkle(draw, gx + 18, gy + 36, _G_COLS[0], size=1)
        _draw_sparkle(draw, gx + SPRITE_SIZE - 19, gy + 36, _G_COLS[2], size=1)
        return _enforce_binary_alpha_no_colorkey(canvas)

    if s == 1:
        # Frame 1: Gobot crouches, legs tuck inward, shoulder armor unlocks outward
        _blit_masked_band(canvas, gobot_img, gx, gy + 12, 68, 112)
        _blit_masked_band(canvas, gobot_img, gx - 6, gy + 6, 36, 76)
        _blit_masked_band(canvas, gobot_img, gx + 6, gy + 6, 36, 76)
        _blit_masked_band(canvas, gobot_img, gx, gy + 8, 0, 46)
        # Mechanical hinge plates peeking out from shoulders & knees
        for sx1, sx2 in ((cx - 46, cx - 32), (cx + 32, cx + 46)):
            draw.rectangle([sx1, gy + 44, sx2, gy + 94], fill=_ARMOR_MID, outline=_OUTLINE)
            draw.line([(sx1 + 2, gy + 46), (sx1 + 2, gy + 92)], fill=_ARMOR_HI)
            draw.rectangle([sx1 + 4, gy + 52, sx2 - 4, gy + 86], fill=_OBSIDIAN, outline=_BEVEL)
        for i, col in enumerate(_G_COLS):
            lx = cx - 15 + i * 8
            draw.rectangle([lx, gy + 62, lx + 5, gy + 68], fill=col)
        draw.rectangle([cx - 20, gy + 34, cx + 20, gy + 40], fill=_CYAN)
        draw.rectangle([cx - 12, gy + 36, cx + 12, gy + 38], fill=_CYAN_CORE)
        _draw_sparkle(draw, cx - 48, gy + 66, _G_COLS[0], size=2)
        _draw_sparkle(draw, cx + 48, gy + 66, _G_COLS[1], size=2)
        return _enforce_binary_alpha_no_colorkey(canvas)

    if s in (2, 3):
        # Frames 2..3: Torso splits into armored transformer chassis; helmet rises into K.I.T.T. Visor!
        k = s - 2  # 0, 1
        half_w = (54, 72)[k]
        box_h = (122, 156)[k]
        x1, x2 = cx - half_w, cx + half_w - 1
        y1, y2 = by_bot - box_h, by_bot - 1
        # Retracting Gobot boots peeking at bottom on frame 2 only
        if s == 2:
            _blit_masked_band(canvas, gobot_img, gx, gy + 14, 84, 110)
        _draw_chassis_box(draw, x1, y1, x2, y2, seam_glow=True)

        # Unfolding silver/white Gobot armor wing-doors on left & right flanks!
        wing_w = (16, 14)[k]
        for wx1, wx2, hi_x in ((x1 - wing_w + 4, x1 + 8, x1 - wing_w + 6), (x2 - 8, x2 + wing_w - 4, x2 + wing_w - 6)):
            draw.rectangle([wx1, y1 + 26, wx2, y2 - 14], fill=_ARMOR_MID, outline=_OUTLINE)
            draw.line([(hi_x, y1 + 28), (hi_x, y2 - 16)], fill=_ARMOR_HI)
            draw.rectangle([wx1 + 3, y1 + 36, wx2 - 3, y2 - 24], fill=_ARMOR_SHAD, outline=_OBSIDIAN)

        # Top Visor unfolding from Gobot helmet
        vy1, vy2 = y1 + 4, y1 + 26 + k * 6
        draw.rectangle([x1 + 6, vy1, x2 - 6, vy2], fill=_OUTLINE, outline=_CYAN)
        # Mini K.I.T.T. bars igniting inside visor
        for bi in range(4 + k * 3):
            bx_i = x1 + 16 + bi * 8
            bh_i = 6 + (bi % 4) * 2
            if bx_i + 5 < x2 - 12:
                bcol = _CYAN if bi < 4 else _G_COLS[3]
                draw.rectangle([bx_i, vy2 - 4 - bh_i, bx_i + 4, vy2 - 4], fill=bcol)
        # Helmet crest docking into visor
        _blit_masked_band(canvas, gobot_img, gx, y1 - (10 if s == 2 else 15), 4, 38 if s == 2 else 28)

        # Inner core: real panel glimpse emerging through expanding center slit
        slit_w = (36, 86)[k]
        slit_h = (64, 102)[k]
        sx0 = (KITT_W - slit_w) // 2
        sy0 = (KITT_H - slit_h) // 2 + 12
        core_crop = panel_img.crop((sx0, sy0, sx0 + slit_w, sy0 + slit_h))
        dx0 = cx - slit_w // 2
        dy0 = y1 + 36 + k * 4
        canvas.paste(core_crop, (dx0, dy0), core_crop)
        draw.rectangle([dx0, dy0, dx0 + slit_w - 1, dy0 + slit_h - 1], outline=_CYAN)
        # 4 Google energy pins riding outward along armor seams
        for i, col in enumerate(_G_COLS):
            py_i = dy0 + 10 + i * 14
            if py_i + 4 < dy0 + slit_h - 4:
                draw.rectangle([dx0 - 4, py_i, dx0 - 1, py_i + 4], fill=col)
                draw.rectangle([dx0 + slit_w, py_i, dx0 + slit_w + 3, py_i + 4], fill=col)
        for i, (sx, sy) in enumerate(((x1 - wing_w + 2, y1 + 24), (x2 + wing_w - 2, y1 + 24), (x1, y2 - 6), (x2, y2 - 6))):
            _draw_sparkle(draw, sx, sy, _G_COLS[(i + s) % 4], size=2)
        return _enforce_binary_alpha_no_colorkey(canvas)

    # Frames 4..9: Real K.I.T.T. console expands cleanly as armored Gobot shutters retract sideways!
    t_idx = s - 4  # 0..5
    box_w = (174, 192, 206, KITT_W, KITT_W, KITT_W)[t_idx]
    box_h = (182, 196, 208, 214, KITT_H, KITT_H)[t_idx]
    x1 = cx - box_w // 2 if box_w < KITT_W else MORPH_PAD
    x2 = x1 + box_w - 1
    y1 = by_bot - box_h
    y2 = by_bot - 1
    ix1 = MORPH_PAD + KITT_OX
    iy1 = MORPH_PAD + KITT_OY
    ix2 = MORPH_PAD + KITT_W - KITT_OX - 1
    iy2 = MORPH_PAD + KITT_H - 3

    # Paste scaled-or-cropped real K.I.T.T. panel inside the expanding chassis interior
    in_w = max(40, box_w - 8)
    in_h = max(40, box_h - 8)
    if s >= 7:
        canvas.paste(panel_img, (MORPH_PAD, MORPH_PAD), panel_img)
    else:
        _draw_chassis_box(draw, x1, y1, x2, y2, seam_glow=(s <= 5))
        scaled = panel_img.resize((in_w, in_h), Image.Resampling.NEAREST)
        canvas.paste(scaled, (x1 + 4, y1 + 4), scaled)

    # Sliding armored Gobot shutter doors opening symmetrically left & right (s=4, 5, 6)
    shutter_w = (36, 22, 10, 0, 0, 0)[t_idx]
    if shutter_w > 0:
        for sx1, sx2, seam_x in ((x1 + 3, x1 + 3 + shutter_w, x1 + 3 + shutter_w), (x2 - 3 - shutter_w, x2 - 3, x2 - 3 - shutter_w)):
            draw.rectangle([sx1, y1 + 34, sx2, y2 - 10], fill=_ARMOR_MID, outline=_OUTLINE)
            if sx2 - sx1 >= 8:
                draw.rectangle([sx1 + 2, y1 + 38, sx2 - 2, y2 - 14], fill=_ARMOR_SHAD, outline=_ARMOR_HI)
            draw.line([(seam_x, y1 + 34), (seam_x, y2 - 10)], fill=_CYAN)
        # Mechanical latch fins retracting on outer rim
        fin_h = max(12, 42 - t_idx * 12)
        draw.rectangle([x1 - 4, by_bot - box_h // 2 - fin_h // 2, x1, by_bot - box_h // 2 + fin_h // 2], fill=_ARMOR_HI, outline=_OUTLINE)
        draw.rectangle([x2, by_bot - box_h // 2 - fin_h // 2, x2 + 4, by_bot - box_h // 2 + fin_h // 2], fill=_ARMOR_HI, outline=_OUTLINE)

    # Lock-in scanner pulse & sparks
    if s in (4, 5, 6):
        draw.rectangle([x1, y1, x2, y2], outline=_CYAN if s == 5 else _BEVEL)
        for i, (sx, sy) in enumerate(((x1 - 2, y1 + 4), (x2 + 2, y1 + 4), (x1 - 2, y2 - 4), (x2 + 2, y2 - 4))):
            _draw_sparkle(draw, sx, sy, _G_COLS[(i + s) % 4], size=(2 if s <= 5 else 1))
    elif s == 7:
        draw.rectangle([ix1, iy1, ix2, iy2], outline=_CYAN)
        for i, (sx, sy) in enumerate(((ix1 - 2, iy1 + 4), (ix2 + 2, iy1 + 4), (ix1 - 2, iy2 - 4), (ix2 + 2, iy2 - 4))):
            _draw_sparkle(draw, sx, sy, _G_COLS[(i + s) % 4], size=1)
    elif s == 8:
        draw.rectangle([ix1, iy1, ix2, iy2], outline=_CYAN)
        draw.line([(ix1 + 14, iy1 + 18), (ix2 - 14, iy1 + 18)], fill=_CYAN_CORE)
        _draw_sparkle(draw, ix1 - 2, iy1 + 12, _CYAN, size=1)
        _draw_sparkle(draw, ix2 + 2, iy1 + 12, _G_COLS[2], size=1)
    else:
        draw.line([(ix1 + 30, iy1 + 2), (ix2 - 30, iy1 + 2)], fill=_CYAN)

    return _enforce_binary_alpha_no_colorkey(canvas)


def compute_in_place_bar_pos(
    gobot_x: int,
    gobot_y: int,
    monitors: Optional[list] = None,
    *,
    bar_w: int = KITT_W,
    bar_h: int = KITT_H,
    buddy_w: int = 112,
    buddy_h: int = 134,
) -> Tuple[int, int]:
    """Compute bottom-centered K.I.T.T. console position right on top of Gobot's body."""
    px = int(gobot_x) - (int(bar_w) - int(buddy_w)) // 2
    py = int(gobot_y) + int(buddy_h) - int(bar_h)
    if monitors:
        cx, cy = int(gobot_x) + buddy_w // 2, int(gobot_y) + buddy_h // 2
        mon = next(
            (m for m in monitors if m[0] <= cx < m[2] and m[1] <= cy < m[3]),
            monitors[0],
        )
        px = max(int(mon[0]) + 4, min(int(mon[2]) - int(bar_w) - 4, px))
        py = max(int(mon[1]) + 4, min(int(mon[3]) - int(bar_h) - 8, py))
    return (int(px), int(py))


def compute_gobot_pos_from_bar(
    bar_x: int,
    bar_y: int,
    monitors: Optional[list] = None,
    *,
    bar_w: int = KITT_W,
    bar_h: int = KITT_H,
    buddy_w: int = 112,
    buddy_h: int = 134,
) -> Tuple[int, int]:
    """Compute Gobot's exact bottom-centered position when K.I.T.T. folds back into Gobot."""
    gx = int(bar_x) + (int(bar_w) - int(buddy_w)) // 2
    gy = int(bar_y) + int(bar_h) - int(buddy_h)
    if monitors:
        cx, cy = int(bar_x) + bar_w // 2, int(bar_y) + bar_h // 2
        mon = next(
            (m for m in monitors if m[0] <= cx < m[2] and m[1] <= cy < m[3]),
            monitors[0],
        )
        gx = max(int(mon[0]) + 4, min(int(mon[2]) - int(buddy_w) - 4, gx))
        gy = max(int(mon[1]) + 4, min(int(mon[3]) - int(buddy_h) - 8, gy))
    return (int(gx), int(gy))


class MorphOverlay:
    """Non-activating transparent Tk Toplevel playing Gobot <-> K.I.T.T. morph frames."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.active: bool = False
        self.direction: str = 'expand'
        self._job: Optional[str] = None
        self._photo: Optional[ImageTk.PhotoImage] = None
        self._frames: list[Tuple[int, int, Image.Image]] = []
        self._step_idx: int = 0
        self._frame_ms: int = 74
        self._on_done: Optional[Callable[[], None]] = None

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=TRANSPARENT_HEX)
        try:
            self.win.attributes('-transparentcolor', TRANSPARENT_HEX)
        except tk.TclError:
            pass
        self.win.attributes('-topmost', True)
        self.canvas = tk.Canvas(
            self.win, width=MORPH_W, height=MORPH_H, bg=TRANSPARENT_HEX, highlightthickness=0, bd=0,
        )
        self.canvas.pack(fill='both', expand=True)
        self._img_id = self.canvas.create_image(0, 0, anchor='nw')

    def cancel(self) -> None:
        if self._job is not None:
            try:
                self.win.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        self.active = False
        self._frames = []
        self._on_done = None
        try:
            self.win.withdraw()
        except Exception:
            pass

    def play(
        self,
        direction: str,
        *,
        gobot_pos: Tuple[int, int],
        bar_pos: Tuple[int, int],
        skin: str = 'google_classic',
        flip_x: bool = False,
        mode_state: str = 'ok',
        panel_img: Optional[Image.Image] = None,
        gobot_img: Optional[Image.Image] = None,
        frame_ms: int = 74,
        on_start: Optional[Callable[[], None]] = None,
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        """Start multi-frame expand ('expand': 0->9) or collapse ('collapse': 9->0) morph."""
        self.cancel()
        self.active = True
        self.direction = 'expand' if direction == 'expand' else 'collapse'
        self._frame_ms = max(16, int(frame_ms))
        self._on_done = on_done

        gx, gy = int(gobot_pos[0]), int(gobot_pos[1])
        bx, by = int(bar_pos[0]), int(bar_pos[1])
        ox_gobot = gx - (MORPH_W - SPRITE_SIZE) // 2
        oy_gobot = (gy + 22) - (MORPH_PAD + KITT_H - SPRITE_SIZE)
        ox_bar = bx - MORPH_PAD
        oy_bar = by - MORPH_PAD

        steps = list(range(MORPH_FRAMES)) if self.direction == 'expand' else list(range(MORPH_FRAMES - 1, -1, -1))
        self._frames = []
        for s in steps:
            u = float(s) / float(MORPH_FRAMES - 1)
            eased = u * u * (3.0 - 2.0 * u)
            ox = int(round(ox_gobot + (ox_bar - ox_gobot) * eased))
            oy = int(round(oy_gobot + (oy_bar - oy_gobot) * eased))
            frame_rgb = _to_colorkey_rgb(
                render_morph_frame(
                    s, skin=skin, flip_x=flip_x, mode_state=mode_state,
                    panel_img=panel_img, gobot_img=gobot_img,
                )
            )
            self._frames.append((ox, oy, frame_rgb))

        self._step_idx = 0
        self._show_frame(0)
        self.win.deiconify()
        self.win.lift()
        self.win.attributes('-topmost', True)
        apply_noactivate_exstyle(self.win)
        if on_start is not None:
            on_start()
        self._job = self.win.after(self._frame_ms, self._advance)

    def _show_frame(self, idx: int) -> None:
        ox, oy, rgb = self._frames[idx]
        self._photo = ImageTk.PhotoImage(rgb)
        self.canvas.itemconfigure(self._img_id, image=self._photo)
        self.win.geometry(f'{MORPH_W}x{MORPH_H}+{ox}+{oy}')

    def _advance(self) -> None:
        self._job = None
        if not self.active:
            return
        self._step_idx += 1
        if self._step_idx >= len(self._frames):
            cb = self._on_done
            self.active = False
            self._frames = []
            self._on_done = None
            if cb is not None:
                cb()
            try:
                self.win.withdraw()
            except Exception:
                pass
            return
        self._show_frame(self._step_idx)
        self._job = self.win.after(self._frame_ms, self._advance)

    def destroy(self) -> None:
        self.cancel()
        try:
            self.win.destroy()
        except Exception:
            pass
