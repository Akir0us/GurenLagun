"""K.I.T.T. v4 pixel-art icons, cached D3 Julia fractal, B2 horn, P1 pilot & R1 Gobot DNA."""
from __future__ import annotations

from functools import lru_cache
import math
from typing import Dict, Tuple
from PIL import Image, ImageDraw

RGBA = Tuple[int, int, int, int]

HYP_H1_TESSERACT: Tuple[str, ...] = (
    '.............',
    '.WWWWWWWWWWW.',
    '.WW.......WW.',
    '.W.d.....d.W.',
    '.W..ddddd..W.',
    '.W..d...d..W.',
    '.W..d.C.d..W.',
    '.W..d...d..W.',
    '.W..ddddd..W.',
    '.W.d.....d.W.',
    '.WW.......WW.',
    '.WWWWWWWWWWW.',
    '.............',
)

PILOT_DELTA: Tuple[str, ...] = (
    '......W......',
    '.....WWW.....',
    '....WWcWW....',
    '...WWcccWW...',
    '..WWccWccWW..',
    '.WWccWWWccWW.',
    'WWccWW.WWccWW',
    'WccW.....WccW',
    '.WW..ccc..WW.',
    '....c...c....',
)

HORN_SMALL_11: Tuple[str, ...] = (
    '.......o...',
    '......oYo.w',
    '..ooooYYo..',
    '.oYYYYYYow.',
    '.oYWWWWYo.w',
    '.oYYYYYYow.',
    '..ooooYYo..',
    '......oYo.w',
    '.......o...',
)


def _draw_art(dr: ImageDraw.ImageDraw, art: Tuple[str, ...], ox: int, oy: int, pal: Dict[str, RGBA]) -> None:
    for r, row in enumerate(art):
        for c, ch in enumerate(row):
            col = pal.get(ch)
            if col is not None:
                dr.point((ox + c, oy + r), fill=col)


def _pal_sample(t: float, stops: Tuple[Tuple[int, int, int], ...]) -> RGBA:
    t = max(0.0, min(1.0, t))
    n = len(stops) - 1
    pos = t * n
    i = min(n - 1, int(pos))
    f = pos - i
    a, b = stops[i], stops[i + 1]
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f), 255)


@lru_cache(maxsize=6)
def get_fractal_d3_icon(armed: bool = False, active: bool = False) -> Image.Image:
    """Cached 25x25 D3 Night Cobalt + Bronze Julia fractal button (strict binary alpha {0,255})."""
    size = 25
    stops = ((4, 5, 10), (18, 28, 76), (34, 106, 158), (164, 92, 24), (222, 162, 56))
    ring_c: RGBA = (96, 242, 255, 255) if active else ((251, 191, 36, 255) if armed else (46, 152, 198, 255))
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    px = im.load()
    mid = (size - 1) / 2.0
    c = complex(-0.8, 0.156)
    for y in range(size):
        for x in range(size):
            dx, dy = x - mid, y - mid
            d = math.hypot(dx, dy)
            if d > 12.1:
                continue
            if d >= 10.6:
                px[x, y] = ring_c
                continue
            acc = 0.0
            for sy in (-0.3, 0.0, 0.3):
                for sx in (-0.3, 0.0, 0.3):
                    z = complex((dx + sx) / (mid * 0.62), (dy + sy) / (mid * 0.62))
                    it = 0
                    while (z.real * z.real + z.imag * z.imag) <= 4.0 and it < 56:
                        z = z * z + c
                        it += 1
                    acc += (it / 56.0) ** 0.62
            v = max(0.0, min(1.0, (acc / 9.0 - 0.16) / 0.84)) ** 1.65
            px[x, y] = _pal_sample(v, stops)
    return im


def draw_square_boost_toggle(dr: ImageDraw.ImageDraw, bx: int, by: int, state: int, hover: bool = False) -> None:
    """Square-base aviation toggle: 0=closed red cover, 1=open cover+lever DOWN, 2=lever UP ON."""
    rim = (96, 112, 134, 255) if hover else (66, 76, 92, 255)
    dr.rectangle((bx - 8, by - 8, bx + 8, by + 8), fill=(36, 42, 52, 255), outline=(10, 12, 16, 255))
    dr.rectangle((bx - 7, by - 7, bx + 7, by + 7), fill=(24, 29, 37, 255), outline=rim)
    for sx, sy in ((bx - 6, by - 6), (bx + 6, by - 6), (bx - 6, by + 6), (bx + 6, by + 6)):
        dr.point((sx, sy), fill=(122, 134, 152, 255))
    if state <= 0:
        dr.rectangle((bx - 5, by - 12, bx + 5, by - 9), fill=(134, 146, 164, 255), outline=(22, 26, 34, 255))
        c_red = (214, 42, 48, 255) if hover else (186, 30, 36, 255)
        dr.rectangle((bx - 7, by - 10, bx + 7, by + 9), fill=c_red, outline=(84, 12, 16, 255))
        dr.line((bx - 5, by - 9, bx + 5, by - 9), fill=(248, 134, 134, 255))
        dr.line((bx - 5, by - 1, bx + 5, by - 1), fill=(142, 20, 24, 255))
        dr.rectangle((bx - 4, by + 5, bx + 4, by + 7), fill=(116, 16, 20, 255))
        return
    dr.rectangle((bx - 7, by - 19, bx + 7, by - 11), fill=(224, 44, 48, 255), outline=(96, 14, 18, 255))
    dr.line((bx - 5, by - 18, bx + 5, by - 18), fill=(255, 168, 168, 255))
    dr.rectangle((bx - 5, by - 11, bx + 5, by - 9), fill=(154, 166, 184, 255))
    dr.polygon(
        [(bx - 4, by - 2), (bx - 2, by - 4), (bx + 2, by - 4), (bx + 4, by - 2),
         (bx + 4, by + 2), (bx + 2, by + 4), (bx - 2, by + 4), (bx - 4, by + 2)],
        fill=(146, 160, 178, 255), outline=(14, 18, 24, 255),
    )
    dr.ellipse((bx - 2, by - 2, bx + 2, by + 2), fill=(18, 22, 29, 255))
    if state == 1:
        dr.rectangle((bx - 2, by, bx + 2, by + 7), fill=(198, 210, 226, 255), outline=(18, 22, 30, 255))
        dr.line((bx - 1, by + 1, bx - 1, by + 6), fill=(248, 252, 255, 255))
        dr.rectangle((bx - 2, by + 6, bx + 2, by + 8), fill=(176, 46, 52, 255))
    else:
        dr.rectangle((bx - 2, by - 8, bx + 2, by), fill=(214, 226, 240, 255), outline=(18, 22, 30, 255))
        dr.line((bx - 1, by - 7, bx - 1, by - 1), fill=(255, 255, 255, 255))
        dr.rectangle((bx - 3, by - 9, bx + 3, by - 6), fill=(255, 92, 62, 255), outline=(255, 214, 128, 255))
        dr.line((bx - 1, by - 8, bx + 1, by - 8), fill=(255, 248, 210, 255))


def draw_horn_b2(dr: ImageDraw.ImageDraw, cx: int, cy: int, active: bool = False, hover: bool = False) -> None:
    """B2 steering-wheel horn: muted/dim when idle, bright orange-gold when active/pressed."""
    if active:
        rim, spk, hub_f, hub_o = (172, 186, 204, 255), (94, 106, 124, 255), (196, 98, 18, 255), (255, 212, 82, 255)
        pal = {'o': (30, 18, 6, 255), 'Y': (255, 240, 128, 255), 'W': (255, 252, 220, 255), 'w': (255, 232, 92, 255)}
    elif hover:
        rim, spk, hub_f, hub_o = (146, 160, 178, 255), (80, 92, 108, 255), (132, 74, 24, 255), (206, 158, 72, 255)
        pal = {'o': (26, 16, 6, 255), 'Y': (218, 178, 74, 255), 'W': (236, 224, 184, 255), 'w': (194, 118, 42, 255)}
    else:
        rim, spk, hub_f, hub_o = (114, 126, 144, 255), (64, 74, 88, 255), (82, 50, 22, 255), (144, 108, 54, 255)
        pal = {'o': (22, 16, 8, 255), 'Y': (164, 136, 68, 255), 'W': (192, 182, 150, 255), 'w': (138, 84, 38, 255)}
    dr.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=(24, 28, 36, 255), outline=rim)
    dr.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(12, 15, 20, 255), outline=(60, 70, 86, 255))
    dr.rectangle((cx - 9, cy - 1, cx + 9, cy + 1), fill=spk)
    dr.rectangle((cx - 1, cy, cx + 1, cy + 9), fill=spk)
    dr.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=hub_f, outline=hub_o)
    _draw_art(dr, HORN_SMALL_11, cx - 5, cy - 4, pal)


def draw_pilot_p1(dr: ImageDraw.ImageDraw, cx: int, cy: int, active: bool = False, hover: bool = False, pressed: bool = False) -> None:
    """P1 round Delta-course autopilot button."""
    dy = 1 if pressed else 0
    rim = (76, 232, 255, 255) if active else ((104, 152, 178, 255) if hover else (72, 112, 134, 255))
    inner = (16, 48, 66, 255) if active else ((18, 26, 38, 255) if hover else (14, 18, 26, 255))
    dr.ellipse((cx - 11, cy - 11 + dy, cx + 11, cy + 11 + dy), fill=(26, 36, 48, 255), outline=rim)
    dr.ellipse((cx - 9, cy - 9 + dy, cx + 9, cy + 9 + dy), fill=inner)
    pal = {
        'W': (236, 254, 255, 255) if active else ((180, 214, 232, 255) if hover else (138, 178, 198, 255)),
        'c': (56, 224, 255, 255) if active else ((76, 148, 184, 255) if hover else (58, 116, 146, 255)),
    }
    _draw_art(dr, PILOT_DELTA, cx - 6, cy - 5 + dy, pal)


def draw_gobot_dna_r1(dr: ImageDraw.ImageDraw, x0: int, y0: int, inner_w: int) -> None:
    """R1 subtle Gobot mecha DNA: top chamfer V-fin horns, centered cyan sensor & 2px side clips."""
    out, hi, lt, mid = (14, 18, 28, 255), (248, 252, 255, 255), (218, 229, 242, 255), (174, 191, 212, 255)
    cy, cy_c = (74, 218, 252, 255), (226, 252, 255, 255)
    x1 = x0 + inner_w - 1
    for pts_out, pts_in, hi_seg in (
        ([(x0 + 6, y0 + 2), (x0 - 5, y0 - 6), (x0 - 7, y0 - 4), (x0 - 1, y0 + 6), (x0 + 3, y0 + 7)],
         [(x0 + 5, y0 + 3), (x0 - 4, y0 - 4), (x0 - 5, y0 - 3), (x0, y0 + 5)],
         (x0 + 4, y0 + 2, x0 - 4, y0 - 4)),
        ([(x1 - 6, y0 + 2), (x1 + 5, y0 - 6), (x1 + 7, y0 - 4), (x1 + 1, y0 + 6), (x1 - 3, y0 + 7)],
         [(x1 - 5, y0 + 3), (x1 + 4, y0 - 4), (x1 + 5, y0 - 3), (x1, y0 + 5)],
         (x1 - 4, y0 + 2, x1 + 4, y0 - 4)),
    ):
        dr.polygon(pts_out, fill=out)
        dr.polygon(pts_in, fill=lt)
        dr.line(hi_seg, fill=hi)
    cx = x0 + inner_w // 2
    dr.polygon([(cx - 12, y0), (cx - 9, y0 - 3), (cx + 9, y0 - 3), (cx + 12, y0), (cx + 10, y0 + 2), (cx - 10, y0 + 2)], fill=lt, outline=out)
    dr.line((cx - 8, y0 - 2, cx + 8, y0 - 2), fill=hi)
    dr.rectangle((cx - 3, y0 - 1, cx + 3, y0 + 1), fill=cy, outline=out)
    dr.line((cx - 1, y0, cx + 1, y0), fill=cy_c)
    for sx in (x0, x1 - 1):
        dr.rectangle((sx, y0 + 68, sx + 1, y0 + 96), fill=mid)
        dr.line((sx, y0 + 70, sx, y0 + 82), fill=hi)
