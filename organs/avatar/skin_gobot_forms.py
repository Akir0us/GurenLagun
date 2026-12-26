"""16-bit SNES Sportbike & Flying Saucer forms for Variant 2 SD Mecha-Gobot (56x56 native IdxGrid).

Uses pure indexed palette grids (0..20) from `sd_gobot_sprites_data.py` so every rendered pixel
has strict binary alpha {0, 255} and guaranteed zero (255, 0, 255) pixels across all 3 skins.
"""
from __future__ import annotations

from typing import Callable, List, Optional
from PIL import Image

from organs.avatar.sd_gobot_sprites_data import (
    DEFAULT_SKIN,
    IDX_ARMOR_DEEP,
    IDX_ARMOR_HI,
    IDX_ARMOR_LIGHT,
    IDX_ARMOR_MID,
    IDX_ARMOR_SHAD,
    IDX_CYAN_CORE,
    IDX_CYAN_DEEP,
    IDX_CYAN_GLOW,
    IDX_DOME_DARK,
    IDX_DOME_HI,
    IDX_DOME_MID,
    IDX_G_BLUE,
    IDX_G_GREEN,
    IDX_G_RED,
    IDX_G_YELLOW,
    IDX_MASK_DARK,
    IDX_OUTLINE,
    IDX_TIRE_DARK,
    IDX_TIRE_MID,
    IDX_TRANSPARENT,
    IDX_VENT_AMBER,
    NATIVE_SIZE,
    SKIN_INDEXED_PALETTES,
    SPRITE_SIZE,
    decode_base_grid,
)

G_IDXS = (IDX_G_BLUE, IDX_G_RED, IDX_G_YELLOW, IDX_G_GREEN)


class IdxGrid:
    """56x56 indexed pixel canvas backed strictly by `SKIN_INDEXED_PALETTES`."""

    __slots__ = ('w', 'h', 'g')

    def __init__(self, w: int = NATIVE_SIZE, h: int = NATIVE_SIZE) -> None:
        self.w = int(w)
        self.h = int(h)
        self.g: List[List[int]] = [[IDX_TRANSPARENT] * self.w for _ in range(self.h)]

    def px(self, x: int, y: int, idx: int) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = int(idx)

    def hline(self, x1: int, x2: int, y: int, idx: int) -> None:
        if 0 <= y < self.h:
            xa, xb = (x1, x2) if x1 <= x2 else (x2, x1)
            row = self.g[y]
            for x in range(max(0, xa), min(self.w - 1, xb) + 1):
                row[x] = int(idx)

    def vline(self, x: int, y1: int, y2: int, idx: int) -> None:
        if 0 <= x < self.w:
            ya, yb = (y1, y2) if y1 <= y2 else (y2, y1)
            for y in range(max(0, ya), min(self.h - 1, yb) + 1):
                self.g[y][x] = int(idx)

    def rect(self, x1: int, y1: int, x2: int, y2: int, idx: int, outline: Optional[int] = None) -> None:
        xa, xb = (x1, x2) if x1 <= x2 else (x2, x1)
        ya, yb = (y1, y2) if y1 <= y2 else (y2, y1)
        for y in range(ya, yb + 1):
            self.hline(xa, xb, y, idx)
        if outline is not None:
            self.hline(xa, xb, ya, outline)
            self.hline(xa, xb, yb, outline)
            self.vline(xa, ya, yb, outline)
            self.vline(xb, ya, yb, outline)

    def disk(self, cx: int, cy: int, r: int, idx: int, outline: Optional[int] = None) -> None:
        r2 = r * r
        ro2 = (r - 1) * (r - 1) if r > 1 else 0
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                d2 = dx * dx + dy * dy
                if d2 <= r2:
                    c = outline if (outline is not None and d2 > ro2) else idx
                    self.px(cx + dx, cy + dy, c)

    def blit(
        self,
        src: tuple,
        dx: int = 0,
        dy: int = 0,
        mask_fn: Optional[Callable[[int, int, int], bool]] = None,
    ) -> None:
        for y, row in enumerate(src):
            ty = y + dy
            if not (0 <= ty < self.h):
                continue
            dst_row = self.g[ty]
            for x, val in enumerate(row):
                if val and (mask_fn is None or mask_fn(x, y, val)):
                    tx = x + dx
                    if 0 <= tx < self.w:
                        dst_row[tx] = val

    def sparkle(self, cx: int, cy: int, col_idx: int, core_idx: int = IDX_CYAN_CORE) -> None:
        self.hline(cx - 1, cx + 1, cy, col_idx)
        self.vline(cx, cy - 1, cy + 1, col_idx)
        self.px(cx, cy, core_idx)

    def to_image(self, skin: str = DEFAULT_SKIN, flip_x: bool = False) -> Image.Image:
        pal = SKIN_INDEXED_PALETTES.get(skin, SKIN_INDEXED_PALETTES[DEFAULT_SKIN])
        raw = bytearray(self.w * self.h * 4)
        pos = 0
        for row in self.g:
            for idx in row:
                r, g_c, b, a = pal[idx]
                raw[pos] = r
                raw[pos + 1] = g_c
                raw[pos + 2] = b
                raw[pos + 3] = a
                pos += 4
        img = Image.frombytes('RGBA', (self.w, self.h), bytes(raw))
        if flip_x:
            img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        return img.resize((SPRITE_SIZE, SPRITE_SIZE), Image.Resampling.NEAREST)

def _wheel_spokes(ig: IdxGrid, cx: int, cy: int, phase: int, hub_idx: int) -> None:
    if phase % 2 == 0:
        ig.hline(cx - 2, cx + 2, cy, IDX_ARMOR_HI)
        ig.vline(cx, cy - 2, cy + 2, IDX_CYAN_GLOW)
    else:
        for d in (-2, -1, 1, 2):
            ig.px(cx + d, cy + d, IDX_ARMOR_HI)
            ig.px(cx + d, cy - d, IDX_CYAN_GLOW)
    ig.px(cx, cy, hub_idx)


def draw_bike_grid(ig: IdxGrid, frame: int = 0, turbo: bool = False) -> None:
    """Variant 2 white 16-bit Google sportbike facing RIGHT (flip_x=False)."""
    bike = decode_base_grid('bike')
    dx = 2 if turbo else 0
    vib = (-1 if (frame % 2 == 1) else 0) if turbo else (-1 if (frame % 8 == 4) else 0)
    ig.blit(bike, dx=dx, dy=vib)

    ph = (frame * 2 if turbo else frame) % 4
    _wheel_spokes(ig, 11 + dx, 42 + vib, ph, IDX_G_RED)
    _wheel_spokes(ig, 44 + dx, 43 + vib, (ph + 1) % 4, IDX_G_BLUE)

    # Nose headlamp & forward headlight beam
    hx, hy = 47 + dx, 34 + vib
    ig.px(hx, hy, IDX_G_YELLOW)
    ig.px(hx - 1, hy, IDX_CYAN_CORE)
    beam_end = 55 if turbo else 53
    ig.hline(hx + 2, beam_end, hy, IDX_G_YELLOW)
    ig.hline(hx + 2, beam_end - 1, hy + 1, IDX_CYAN_CORE)
    if turbo:
        ig.hline(hx + 3, 55, hy - 1, IDX_CYAN_GLOW)

    # Exhaust ion jet vs 4-color Google turbo afterburner + tire sparks
    if turbo:
        tip = frame % 3
        ig.hline(max(0, 1 + tip), 7, 25 + vib, IDX_G_BLUE)
        ig.hline(max(0, tip), 8, 26 + vib, IDX_G_RED)
        ig.hline(max(0, tip), 8, 27 + vib, IDX_G_YELLOW)
        ig.hline(max(0, 1 + tip), 7, 28 + vib, IDX_G_GREEN)
        ig.hline(3, 8, 26 + vib, IDX_CYAN_CORE)
        ig.hline(max(0, 2 - tip), 5, 36 + vib, IDX_G_BLUE)
        ig.hline(3, 6, 37 + vib, IDX_CYAN_CORE)
        for i, (sx, sy) in enumerate(((4, 50), (7, 52), (37, 51), (40, 53))):
            ig.hline(sx - (frame % 2), sx + 1, sy, G_IDXS[(i + frame) % 4])
    else:
        ig.hline(2 + (frame % 2), 5, 26 + vib, IDX_CYAN_GLOW)
        ig.px(5, 26 + vib, IDX_CYAN_CORE)


def draw_transform_bike_grid(ig: IdxGrid, frame: int = 0) -> None:
    """3-stage (frame=0,1,2) smooth mechanical fold from SD-Gobot into Variant 2 sportbike."""
    stg = int(frame) % 3
    robot = decode_base_grid('robot')
    if stg == 0:
        ig.disk(18, 45, 5, IDX_TIRE_DARK, outline=IDX_OUTLINE)
        ig.disk(38, 45, 5, IDX_TIRE_DARK, outline=IDX_OUTLINE)
        _wheel_spokes(ig, 18, 45, frame, IDX_G_RED)
        _wheel_spokes(ig, 38, 45, frame + 1, IDX_G_BLUE)
        ig.blit(robot, dx=1, dy=6, mask_fn=lambda _x, y, _v: 20 <= y <= 36)
        ig.blit(robot, dx=3, dy=8, mask_fn=lambda _x, y, _v: y <= 19)
    elif stg == 1:
        ig.disk(14, 44, 6, IDX_TIRE_DARK, outline=IDX_OUTLINE)
        ig.disk(42, 44, 6, IDX_TIRE_DARK, outline=IDX_OUTLINE)
        _wheel_spokes(ig, 14, 44, frame, IDX_G_RED)
        _wheel_spokes(ig, 42, 44, frame + 1, IDX_G_BLUE)
        ig.rect(16, 37, 40, 44, IDX_TIRE_MID, outline=IDX_OUTLINE)
        ig.rect(13, 29, 44, 38, IDX_ARMOR_LIGHT, outline=IDX_OUTLINE)
        ig.hline(15, 42, 30, IDX_ARMOR_HI)
        for i, col in enumerate(G_IDXS):
            ig.rect(23 + i * 3, 33, 25 + i * 3, 36, col)
        ig.blit(robot, dx=10, dy=9, mask_fn=lambda _x, y, _v: 8 <= y <= 19)
    else:
        ig.blit(decode_base_grid('bike'), dx=-1, dy=1)
        _wheel_spokes(ig, 10, 43, frame, IDX_G_YELLOW)
        _wheel_spokes(ig, 43, 44, frame + 1, IDX_CYAN_CORE)
    for i, (sx, sy) in enumerate(((10, 23), (46, 21), (28, 17), (48, 36))):
        ig.sparkle(sx, sy, G_IDXS[(i + frame) % 4])


def draw_saucer_grid(ig: IdxGrid, frame: int = 0, alert: bool = False) -> None:
    """Variant 2 chrome flying saucer with 4 chasing Google lights, antigrav ring & dome eyes."""
    saucer = decode_base_grid('saucer')
    bob = -1 if (frame % 8 < 4) else 0
    ring_dy = 1 if (frame % 4 < 2) else 0
    ig.blit(saucer, dx=0, dy=bob, mask_fn=lambda _x, y, _v: y <= 37)
    ig.blit(saucer, dx=0, dy=ring_dy, mask_fn=lambda _x, y, _v: y >= 38)

    # Running 4 Google rim lamps (4 zones across y=22..32)
    rot = int(frame) % 4
    lamp_set = {IDX_G_BLUE, IDX_G_RED, IDX_G_YELLOW, IDX_G_GREEN, IDX_VENT_AMBER}
    for y in range(max(0, 22 + bob), min(NATIVE_SIZE, 33 + bob)):
        for x in range(6, 50):
            if ig.g[y][x] in lamp_set:
                zone = 0 if x <= 15 else (1 if x <= 27 else (2 if x <= 38 else 3))
                ig.g[y][x] = (IDX_G_RED if (frame + zone) % 2 == 0 else IDX_G_YELLOW) if alert else G_IDXS[(zone + rot) % 4]

    # Small SD-Gobot visor & glowing eyes peeking under the glass dome
    vy = 16 + bob
    ig.rect(23, vy, 32, vy + 3, IDX_MASK_DARK, outline=IDX_DOME_DARK)
    ec = IDX_G_RED if alert else IDX_CYAN_GLOW
    if frame % 14 == 13:
        ig.hline(24, 26, vy + 2, ec)
        ig.hline(29, 31, vy + 2, ec)
    else:
        ig.rect(24, vy + 1, 25, vy + 2, ec)
        ig.rect(30, vy + 1, 31, vy + 2, ec)
        ig.px(24, vy + 1, IDX_CYAN_CORE)
        ig.px(30, vy + 1, IDX_CYAN_CORE)
    ig.hline(21, 26, 12 + bob, IDX_DOME_HI)

    # Pulsing cyan antigrav ring glow underneath
    rc = IDX_G_RED if alert else (IDX_CYAN_CORE if (frame % 4 < 2) else IDX_CYAN_GLOW)
    for y in range(38 + ring_dy, min(NATIVE_SIZE, 48 + ring_dy)):
        for x in range(16, 40):
            if ig.g[y][x] in (IDX_DOME_HI, IDX_CYAN_GLOW, IDX_CYAN_DEEP, IDX_G_BLUE):
                ig.g[y][x] = rc if ((x + y + frame) % 3 == 0) else IDX_CYAN_GLOW


def draw_transform_saucer_grid(ig: IdxGrid, frame: int = 0) -> None:
    """Mid-transformation morph tucking SD-Gobot into Variant 2 flying saucer."""
    stg = int(frame) % 3
    hw = 15 + stg * 4
    ig.rect(28 - hw, 25, 28 + hw, 33, IDX_ARMOR_MID, outline=IDX_OUTLINE)
    ig.hline(29 - hw, 27 + hw, 26, IDX_ARMOR_HI)
    for i, col in enumerate(G_IDXS):
        lx = 28 - hw + 3 + i * ((hw * 2 - 6) // 3)
        ig.rect(lx, 28, lx + 2, 30, col)
    ig.blit(decode_base_grid('robot'), dx=0, dy=6 + stg, mask_fn=lambda _x, y, _v: y <= 19)
    ig.hline(20 - stg * 2, 36 + stg * 2, 40 + stg, IDX_CYAN_GLOW)
    ig.hline(23 - stg, 33 + stg, 41 + stg, IDX_CYAN_CORE)
    ig.sparkle(11, 26, G_IDXS[frame % 4])
    ig.sparkle(44, 26, G_IDXS[(frame + 2) % 4])
