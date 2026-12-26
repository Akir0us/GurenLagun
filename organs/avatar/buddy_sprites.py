"""Hi-Bit 8-bit Pixel-Art Mini-Buddy Sprite Generator for Host Antigravity Deck.

Renders 23 iconic pixel-art / Cyber-Neon mini-buddies (2 frames each: f0, f1)
on a crisp integer PxCanvas(24, 24) -> NEAREST upscale with strict binary alpha {0, 255}.
"""
from __future__ import annotations

import base64
from functools import lru_cache
import io
import json
from pathlib import Path
import sys
from typing import Callable, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from organs.avatar.px_canvas import PxCanvas  # noqa: E402
from organs.avatar.palettes import (  # noqa: E402
    AMBER, BLACK, BRASS_HI, BRASS_MID, BRASS_SH, COP_DK, COP_HI, COP_MID, COP_SH,
    CYAN, HEX_HI, HEX_MID, IVORY_HI, IVORY_MID, IVORY_SH, LIME, MAGENTA,
    MINT_DK, MINT_HI, MINT_MID, MINT_SH, NEO_BG, NEO_BODY, NEO_SH, OUT,
    PHONE_HI, PHONE_MID, PHONE_SH, RED_ALERT, RED_SH, ROOF_HI, ROOF_MID, ROOF_SH,
    ROOM_DARK, ROOM_WARM, SCR_BG, ST_DK, ST_HI, ST_MID, ST_SH,
    VERD_HI, VERD_MID, VERD_SH, WHITE, WOOD_DK, WOOD_HI, WOOD_MID, WOOD_SH,
)

BLUSH = (244, 126, 138, 255)
SKIN_HI = (255, 224, 188, 255)
SKIN_MID = (238, 192, 148, 255)
SKIN_SH = (196, 142, 102, 255)
GOLD_GLOW = (255, 242, 156, 255)


def rbox(c: PxCanvas, x1: int, y1: int, x2: int, y2: int, fill, hi=None, sh=None, r: int = 2):
    """Crisp outlined rounded box with top-left bevel highlight and bottom-right shadow."""
    c.round_rect(x1, y1, x2, y2, r, fill, outline=OUT)
    if hi is not None and x2 - x1 >= 4:
        c.hline(x1 + 2, x2 - 2, y1 + 1, hi)
    if sh is not None and x2 - x1 >= 4:
        c.hline(x1 + 2, x2 - 2, y2 - 1, sh)


def eyes(c: PxCanvas, lx: int, rx: int, y: int, blink: bool = False, iris=OUT, glint=WHITE, cheek: bool = True):
    """Signature expressive pixel buddy eyes with 1px white specular sparkle & rosy cheeks."""
    if blink:
        c.hline(lx, lx + 1, y + 1, iris)
        c.hline(rx, rx + 1, y + 1, iris)
    else:
        c.rect(lx, y, lx + 1, y + 2, iris)
        c.rect(rx, y, rx + 1, y + 2, iris)
        c.px(lx, y, glint)
        c.px(rx, y, glint)
    if cheek:
        c.px(lx - 1, y + 2, BLUSH)
        c.px(rx + 2, y + 2, BLUSH)


def spark4(c: PxCanvas, x: int, y: int, core=WHITE, ray=AMBER):
    c.px(x, y, core)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        c.px(x + dx, y + dy, ray)


def _draw_solo(c: PxCanvas, f: int):
    # Turbo-Snail Voltik: neon 3-track shell (CYAN/LIME/MAGENTA) + stalk eyes + electric spark
    dy = -1 if f else 0
    c.ellipse(10, 12 + dy, 6, 6, NEO_BODY, outline=OUT)
    c.ring(10, 12 + dy, 4.1, 4.9, CYAN)
    c.ring(10, 12 + dy, 2.6, 3.4, LIME)
    c.disk(10, 12 + dy, 1.5, MAGENTA)
    c.px(10, 12 + dy, WHITE)
    rbox(c, 3, 17 + dy, 20, 21 + dy, MINT_MID, MINT_HI, MINT_SH, r=2)
    rbox(c, 15, 11 + dy, 21, 18 + dy, MINT_MID, MINT_HI, MINT_SH, r=2)
    # Eye stalks
    for sx in (16, 20):
        c.vline(sx, 6 + dy, 11 + dy, OUT)
        c.rect(sx - 1, 4 + dy, sx + 1, 6 + dy, OUT)
        c.rect(sx, 5 + dy, sx + 1, 6 + dy, WHITE)
        c.px(sx + 1, 5 + dy, OUT)
    if f == 0:
        spark4(c, 3, 6, WHITE, AMBER)
    else:
        spark4(c, 4, 4, WHITE, CYAN)
        c.hline(1, 2, 19, CYAN)


def _draw_otk(c: PxCanvas, f: int):
    # Watchman Karl: emerald Gringotts cap + gold badge, moustache, lantern & brass shield
    dy = 0 if f == 0 else -1
    rbox(c, 5, 14, 17, 22, VERD_MID, VERD_HI, VERD_SH, r=2)
    rbox(c, 6, 7 + dy, 16, 15 + dy, SKIN_MID, SKIN_HI, SKIN_SH, r=2)
    # Peaked emerald cap + gold cockade
    rbox(c, 5, 2 + dy, 17, 7 + dy, VERD_MID, VERD_HI, VERD_SH, r=2)
    c.hline(5, 18, 7 + dy, OUT)
    c.hline(6, 17, 6 + dy, BRASS_MID)
    c.rect(10, 3 + dy, 12, 5 + dy, BRASS_HI)
    eyes(c, 8, 13, 9 + dy, cheek=False)
    c.hline(8, 14, 13 + dy, WOOD_SH)  # moustache
    # Glowing lantern (left) & brass shield (right)
    ly = 13 + (0 if f == 0 else -1)
    rbox(c, 1, ly, 6, ly + 6, ROOM_WARM if f == 0 else GOLD_GLOW, WHITE, AMBER, r=1)
    c.hline(2, 5, ly - 1, OUT)
    rbox(c, 16, 14, 22, 21, BRASS_MID, BRASS_HI, BRASS_SH, r=2)
    c.vline(19, 16, 19, WHITE)


def _draw_full(c: PxCanvas, f: int):
    # Copper Boiler Barometrych: copper dome, brass pressure gauge, roaring fire & steam puffs
    dy = -1 if f else 0
    # Steam puffs on top
    if f == 0:
        c.ellipse(7, 3, 2, 1, WHITE, outline=OUT)
        c.ellipse(16, 2, 2, 1, WHITE, outline=OUT)
    else:
        c.ellipse(6, 2, 2, 2, WHITE, outline=OUT)
        c.ellipse(17, 3, 2, 1, IVORY_HI, outline=OUT)
    c.rect(10, 2 + dy, 13, 6 + dy, OUT)
    c.rect(11, 3 + dy, 12, 5 + dy, BRASS_MID)
    rbox(c, 5, 5 + dy, 18, 20 + dy, COP_MID, COP_HI, COP_SH, r=3)
    eyes(c, 7, 14, 9 + dy, cheek=True)
    # Brass gauge on belly
    c.ellipse(11, 14 + dy, 2, 2, IVORY_HI, outline=OUT)
    c.px(11 + (1 if f else 0), 14 + dy - (0 if f else 1), RED_ALERT)
    # Firebox flames at base
    for fx, fh in ((6, 21), (9, 20 - f), (12, 21), (15, 20 - (1 - f)), (17, 21)):
        c.rect(fx, fh, fx + 1, 22, RED_ALERT)
        c.px(fx, fh + 1, AMBER)
    c.hline(5, 18, 23, OUT)


def _draw_eco(c: PxCanvas, f: int):
    # Mint BMO: retro mint body, smiling screen face, D-pad & colorful buttons, blinking antenna
    dy = -1 if f else 0
    c.vline(12, 2 + dy, 5 + dy, OUT)
    c.rect(11, 1 + dy, 13, 3 + dy, OUT)
    c.px(12, 2 + dy, LIME if f else CYAN)
    rbox(c, 4, 5 + dy, 19, 22 + dy, MINT_MID, MINT_HI, MINT_SH, r=2)
    rbox(c, 6, 7 + dy, 17, 15 + dy, SCR_BG, WHITE, MINT_HI, r=1)
    eyes(c, 8, 14, 9 + dy, blink=(f == 1), cheek=True)
    c.hline(10, 13, 13 + dy, OUT)  # cute smile
    # D-pad + arcade buttons
    c.hline(7, 9, 18 + dy, BRASS_HI)
    c.vline(8, 17 + dy, 19 + dy, BRASS_HI)
    c.px(14, 18 + dy, RED_ALERT)
    c.px(16, 17 + dy, CYAN)
    c.px(15, 19 + dy, LIME)


def _draw_rom(c: PxCanvas, f: int):
    # 1910s Belle Epoque Typewriter with golden ROM paper sheet sliding up
    py = 2 if f == 0 else 1
    rbox(c, 6, py, 17, 12, BRASS_HI, GOLD_GLOW, BRASS_MID, r=1)
    c.hline(8, 15, py + 3, BRASS_SH)
    c.hline(8, 13, py + 5, BRASS_SH)
    c.rect(4, 10, 19, 12, OUT)
    c.hline(5, 18, 11, ST_HI)
    rbox(c, 3, 12, 20, 22, VERD_MID, VERD_HI, VERD_SH, r=2)
    eyes(c, 7, 15, 14, cheek=False)
    for kx in range(6, 18, 2):
        c.px(kx, 19 + ((kx // 2 + f) % 2), IVORY_HI)


def _draw_doc(c: PxCanvas, f: int):
    # Golden Scroll-Passport with brass rollers, cute eyes & crimson wax seal
    dy = -1 if f else 0
    rbox(c, 5, 4 + dy, 18, 20 + dy, IVORY_HI, WHITE, IVORY_MID, r=1)
    rbox(c, 3, 3 + dy, 20, 6 + dy, BRASS_MID, BRASS_HI, BRASS_SH, r=1)
    rbox(c, 3, 18 + dy, 20, 21 + dy, BRASS_MID, BRASS_HI, BRASS_SH, r=1)
    eyes(c, 8, 14, 9 + dy, cheek=True)
    c.hline(8, 15, 14 + dy, IVORY_SH)
    # Crimson wax seal + ribbon
    c.ellipse(16, 17 + dy, 3, 3, RED_ALERT, outline=OUT)
    c.px(15, 16 + dy, HEX_HI)
    c.vline(16 + f, 20 + dy, 22 + dy, RED_ALERT)


def _draw_compact(c: PxCanvas, f: int):
    # Archiver Press Buddy: brass screw press squeezing glowing ROM stack
    sy = 5 + f * 2
    c.hline(7, 16, 2, OUT)
    c.hline(8 + f, 15 - f, 3, BRASS_HI)
    c.vline(11, 2, sy, OUT)
    c.vline(12, 2, sy, BRASS_MID)
    rbox(c, 5, sy, 18, sy + 4, BRASS_MID, BRASS_HI, BRASS_SH, r=1)
    rbox(c, 6, sy + 4, 17, 16, IVORY_HI, WHITE, IVORY_MID, r=1)
    rbox(c, 4, 15, 19, 22, VERD_MID, VERD_HI, VERD_SH, r=2)
    eyes(c, 8, 14, 17, cheek=True)


def _draw_boost(c: PxCanvas, f: int):
    # 80s Cyber-Rocket with porthole eyes & cyan-magenta exhaust flame
    dy = -1 if f else 0
    # Left & right magenta fins
    rbox(c, 3, 13 + dy, 8, 19 + dy, MAGENTA, HEX_HI, HEX_MID, r=1)
    rbox(c, 15, 13 + dy, 20, 19 + dy, MAGENTA, HEX_HI, HEX_MID, r=1)
    # Rocket hull + nose cone
    rbox(c, 7, 4 + dy, 16, 18 + dy, WHITE, WHITE, ST_HI, r=3)
    rbox(c, 8, 2 + dy, 15, 6 + dy, CYAN, WHITE, MINT_SH, r=2)
    rbox(c, 8, 8 + dy, 15, 14 + dy, NEO_BODY, NEO_BG, NEO_SH, r=2)
    eyes(c, 9, 13, 10 + dy, iris=CYAN, glint=WHITE, cheek=False)
    # Thruster flame
    fh = 22 if f == 0 else 23
    c.oval(9, 18 + dy, 14, fh, MAGENTA)
    c.oval(10, 18 + dy, 13, fh - 1, CYAN)
    c.vline(11, 18 + dy, fh - 2, WHITE)


def _draw_plan(c: PxCanvas, f: int):
    # Carved Clock Tick-Tack with crimson gable roof & mini blueprint scroll
    dy = -1 if f else 0
    # Carved crimson roof peak
    for ry, hw in enumerate((1, 3, 5, 7, 8)):
        c.hline(11 - hw - 1, 11 + hw + 1, 2 + ry + dy, OUT)
        c.hline(11 - hw, 11 + hw, 2 + ry + dy, ROOF_HI if ry < 2 else ROOF_MID)
    rbox(c, 4, 7 + dy, 18, 21 + dy, WOOD_MID, WOOD_HI, WOOD_SH, r=2)
    c.ellipse(11, 13 + dy, 4, 4, IVORY_HI, outline=OUT)
    c.vline(11, 10 + dy, 13 + dy, OUT)
    c.hline(11, 13 if f == 0 else 14, 13 + dy + (0 if f == 0 else 1), RED_ALERT)
    eyes(c, 8, 13, 17 + dy, cheek=False)
    # Mini cyan blueprint rolled on right
    rbox(c, 16, 13, 22, 22, CYAN, WHITE, MINT_SH, r=1)
    c.hline(18, 20, 16, NEO_BODY)
    c.hline(18, 20, 19, NEO_BODY)


def _draw_goal(c: PxCanvas, f: int):
    # Stargazer Brass Telescope on tripod + twinkling 4-point golden star
    # Warm wooden/brass tripod legs (visible on dark UI cards)
    c.line(10, 14, 5, 22, WOOD_HI, thick=2)
    c.line(11, 14, 16, 22, WOOD_MID, thick=2)
    c.vline(11, 15, 22, BRASS_MID)
    # Brass telescope body tilted upward right
    rbox(c, 2, 10, 14, 16, BRASS_MID, BRASS_HI, BRASS_SH, r=2)
    rbox(c, 11, 7, 19, 13, BRASS_HI, GOLD_GLOW, BRASS_MID, r=2)
    c.rect(17, 8, 18, 12, CYAN)
    eyes(c, 4, 8, 12, cheek=False)
    # Twinkling star top-right
    sx, sy = 20, (3 if f == 0 else 2)
    spark4(c, sx, sy, WHITE, AMBER)
    if f == 1:
        c.px(sx - 2, sy, GOLD_GLOW)
        c.px(sx + 2, sy, GOLD_GLOW)
        c.px(sx, sy - 2, GOLD_GLOW)
        c.px(sx, sy + 2, GOLD_GLOW)


def _draw_grill(c: PxCanvas, f: int):
    # Cast-iron/copper Brazier Pot with sly glowing eyes & flickering flames
    for fx, top in ((7, 4 + f), (11, 2 + (1 - f)), (15, 4 + (1 - f))):
        c.oval(fx - 2, top, fx + 2, 10, RED_ALERT)
        c.oval(fx - 1, top + 2, fx + 1, 10, AMBER)
        c.px(fx, top + 3, WHITE)
    rbox(c, 4, 9, 19, 20, ST_SH, ST_HI, ST_DK, r=3)
    c.hline(5, 18, 10, COP_HI)
    # Sly mischievous glowing amber eyes
    c.hline(7, 9, 13, OUT)
    c.hline(14, 16, 13, OUT)
    c.rect(8, 14, 9, 15, GOLD_GLOW)
    c.rect(14, 14, 15, 15, GOLD_GLOW)
    c.px(8 + f, 14, WHITE)
    c.px(14 + f, 14, WHITE)
    c.hline(10, 13, 17, COP_HI)
    c.rect(6, 20, 8, 22, COP_SH)
    c.rect(15, 20, 17, 22, COP_SH)


def _draw_learn(c: PxCanvas, f: int):
    # Vintage Reel-to-Reel Tape Deck 'Romantik-306' with rotating reels
    rbox(c, 2, 6, 21, 22, WOOD_MID, WOOD_HI, WOOD_SH, r=2)
    rbox(c, 4, 14, 19, 20, ST_HI, WHITE, ST_MID, r=1)
    eyes(c, 7, 15, 16, cheek=True)
    # Two spinning tape reels on top
    for cx in (7, 16):
        c.ellipse(cx, 8, 4, 4, ST_DK, outline=OUT)
        c.disk(cx, 8, 2.2, WOOD_DK)
        if f == 0:
            c.hline(cx - 2, cx + 2, 8, ST_HI)
            c.vline(cx, 6, 10, ST_HI)
        else:
            c.line(cx - 2, 6, cx + 2, 10, ST_HI)
            c.line(cx - 2, 10, cx + 2, 6, ST_HI)
        c.px(cx, 8, RED_ALERT)


def _draw_engineering(c: PxCanvas, f: int):
    # Foreman Buddy in ribbed yellow-orange hard hat + spirit level
    dy = -1 if f else 0
    rbox(c, 5, 15, 18, 22, COP_MID, COP_HI, COP_SH, r=2)
    c.vline(8, 16, 21, LIME)  # hi-vis vest stripes
    c.vline(15, 16, 21, LIME)
    rbox(c, 5, 8 + dy, 18, 16 + dy, SKIN_MID, SKIN_HI, SKIN_SH, r=2)
    eyes(c, 8, 14, 10 + dy, cheek=True)
    # Hard hat
    rbox(c, 4, 2 + dy, 19, 8 + dy, AMBER, GOLD_GLOW, COP_MID, r=3)
    c.hline(3, 20, 8 + dy, OUT)
    c.hline(4, 19, 7 + dy, COP_HI)
    c.rect(10, 3 + dy, 13, 6 + dy, GOLD_GLOW)


def _draw_analytics(c: PxCanvas, f: int):
    # Cyber-Neuron Buddy in glowing neon visor + sparking neural nodes
    dy = -1 if f else 0
    for ax, col in ((6, CYAN), (12, MAGENTA), (17, LIME)):
        c.vline(ax, 3 + dy, 7 + dy, MINT_SH)
        c.rect(ax - 1, 1 + dy, ax + 1, 3 + dy, OUT)
        c.px(ax, 2 + dy, WHITE if ((ax + f) % 2 == 0) else col)
    rbox(c, 4, 7 + dy, 19, 21 + dy, NEO_BODY, CYAN, NEO_SH, r=3)
    rbox(c, 3, 10 + dy, 20, 15 + dy, CYAN if f == 0 else MAGENTA, WHITE, NEO_SH, r=1)
    c.rect(7, 11 + dy, 9, 13 + dy, WHITE)
    c.rect(14, 11 + dy, 16, 13 + dy, WHITE)
    c.hline(9, 14, 18 + dy, MINT_HI)


def _draw_dev(c: PxCanvas, f: int):
    # Coder-BMO Dark Terminal with `>_` prompt & cute pixel eyes
    dy = -1 if f else 0
    rbox(c, 3, 3 + dy, 20, 21 + dy, MINT_DK, MINT_SH, OUT, r=2)
    rbox(c, 5, 5 + dy, 18, 16 + dy, NEO_BG, NEO_SH, BLACK, r=1)
    # `>` chevron + blinking `_` cursor
    c.px(7, 7 + dy, LIME)
    c.px(8, 8 + dy, LIME)
    c.px(9, 9 + dy, LIME)
    c.px(8, 10 + dy, LIME)
    c.px(7, 11 + dy, LIME)
    if f == 0:
        c.hline(11, 14, 11 + dy, LIME)
    else:
        c.rect(11, 8 + dy, 14, 11 + dy, CYAN)
    eyes(c, 8, 14, 13 + dy, iris=MINT_HI, glint=WHITE, cheek=False)
    c.hline(7, 16, 19 + dy, MINT_MID)


def _draw_legal(c: PxCanvas, f: int):
    # Lawyer Buddy with tailored collar & golden scales of justice
    rbox(c, 4, 14, 15, 22, NEO_BG, NEO_BODY, BLACK, r=2)
    c.px(9, 16, WHITE)
    c.px(10, 16, WHITE)
    c.vline(9, 17, 20, RED_ALERT)  # tie
    rbox(c, 5, 5, 14, 14, SKIN_MID, SKIN_HI, SKIN_SH, r=2)
    rbox(c, 5, 3, 14, 7, WOOD_DK, WOOD_SH, OUT, r=2)
    eyes(c, 7, 11, 9, cheek=False)
    # Golden balance scales on right
    c.vline(19, 4, 21, BRASS_HI)
    c.hline(16, 22, 21, BRASS_MID)
    tilt = 0 if f == 0 else 1
    c.hline(15, 22, 6, BRASS_HI)
    c.rect(15, 9 + tilt, 17, 11 + tilt, BRASS_HI)
    c.rect(21, 9 - tilt, 23, 11 - tilt, BRASS_HI)


def _draw_finance(c: PxCanvas, f: int):
    # Gringotts Emerald-Gold Safe Banker with rotating brass vault wheel
    rbox(c, 3, 3, 20, 21, BRASS_MID, BRASS_HI, BRASS_SH, r=2)
    rbox(c, 5, 5, 18, 19, VERD_MID, VERD_HI, VERD_SH, r=1)
    eyes(c, 7, 15, 7, cheek=False)
    # Combination vault wheel
    c.ellipse(11, 14, 4, 4, BRASS_HI, outline=OUT)
    if f == 0:
        c.hline(8, 14, 14, BRASS_SH)
        c.vline(11, 11, 17, BRASS_SH)
    else:
        c.line(9, 12, 13, 16, BRASS_SH)
        c.line(9, 16, 13, 12, BRASS_SH)
    c.px(11, 14, WHITE)


def _draw_design(c: PxCanvas, f: int):
    # Artist Buddy in jaunty crimson beret + wooden paint palette
    dy = -1 if f else 0
    rbox(c, 5, 15, 16, 22, NEO_BODY, MINT_SH, NEO_BG, r=2)
    rbox(c, 5, 7 + dy, 16, 15 + dy, SKIN_MID, SKIN_HI, SKIN_SH, r=2)
    # Jaunty crimson beret tilted left
    rbox(c, 3, 3 + dy, 17, 8 + dy, ROOF_MID, ROOF_HI, ROOF_SH, r=2)
    c.px(10, 2 + dy, ROOF_HI)
    eyes(c, 7, 12, 10 + dy, cheek=True)
    # Paint palette on bottom-right
    c.ellipse(18, 17, 4, 4, WOOD_HI, outline=OUT)
    c.px(17, 15, CYAN)
    c.px(20, 16, MAGENTA)
    c.px(18, 19, LIME if f == 0 else AMBER)


def _draw_hardware(c: PxCanvas, f: int):
    # Electro-Buddy with wound copper coil & snapping lightning bolt
    rbox(c, 6, 2, 15, 9, COP_MID, COP_HI, COP_SH, r=1)
    for cy in (4, 6, 8):
        c.hline(7, 14, cy, BRASS_HI)
    rbox(c, 4, 9, 17, 22, ST_HI, WHITE, ST_MID, r=2)
    rbox(c, 6, 11, 15, 17, NEO_BG, NEO_BODY, BLACK, r=1)
    eyes(c, 8, 12, 13, iris=CYAN, glint=WHITE, cheek=False)
    # Snapping lightning bolt on right
    bx = 19 + (0 if f == 0 else 1)
    c.line(bx + 1, 4, bx - 1, 9, AMBER, thick=2)
    c.line(bx - 1, 9, bx + 2, 9, WHITE)
    c.line(bx + 1, 9, bx - 1, 15, CYAN if f else AMBER, thick=2)


def _draw_brainstorm(c: PxCanvas, f: int):
    # Glowing Lightbulb Buddy with golden spiral filament & flying sparks
    dy = -1 if f else 0
    c.ellipse(11, 10 + dy, 7, 7, GOLD_GLOW if f else ROOM_WARM, outline=OUT)
    c.disk(11, 9 + dy, 4.5, WHITE if f else GOLD_GLOW)
    # Golden filament coil + eyes
    c.hline(9, 13, 13 + dy, COP_MID)
    c.vline(10, 11 + dy, 15 + dy, AMBER)
    c.vline(12, 11 + dy, 15 + dy, AMBER)
    eyes(c, 8, 13, 8 + dy, cheek=True)
    # Brass screw base
    rbox(c, 8, 16 + dy, 15, 22 + dy, BRASS_MID, BRASS_HI, BRASS_SH, r=1)
    c.hline(9, 14, 19 + dy, BRASS_SH)
    if f == 1:
        spark4(c, 3, 4, WHITE, AMBER)
        spark4(c, 20, 4, WHITE, CYAN)


def _draw_blind(c: PxCanvas, f: int):
    # Black Cat Butch with crisp slate-rim highlights, vivid emerald eyes & magnifying glass
    dy = -1 if f else 0
    for ex in (5, 13):
        c.rect(ex, 2 + dy, ex + 4, 7 + dy, OUT)
        c.rect(ex + 1, 3 + dy, ex + 3, 6 + dy, ST_SH)
        c.px(ex + 2, 4 + dy, HEX_HI)
    rbox(c, 4, 6 + dy, 18, 21 + dy, ST_DK, ST_MID, BLACK, r=3)
    # Whiskers
    c.hline(2, 4, 13 + dy, ST_HI)
    # Vivid green cat eyes
    c.rect(7, 10 + dy, 9, 12 + dy, LIME)
    c.rect(13, 10 + dy, 15, 12 + dy, LIME)
    c.px(8, 11 + dy, OUT)
    c.px(14, 11 + dy, OUT)
    c.px(7, 10 + dy, WHITE)
    c.px(13, 10 + dy, WHITE)
    c.px(11, 13 + dy, HEX_HI)
    # Magnifying glass inspecting right
    gx, gy = 17, 15 + (0 if f == 0 else -1)
    c.line(gx + 2, gy + 2, 22, 22, BRASS_MID, thick=2)
    c.ellipse(gx, gy, 4, 4, BRASS_HI, outline=OUT)
    c.disk(gx, gy, 2.2, CYAN)
    c.px(gx - 1, gy - 1, WHITE)


def _draw_shturman(c: PxCanvas, f: int):
    # Brass Nautical Compass Buddy with eyes & swinging magnetic needle
    c.rect(10, 1, 13, 4, OUT)
    c.rect(11, 2, 12, 3, BRASS_HI)
    c.ellipse(11, 13, 9, 9, BRASS_MID, outline=OUT)
    c.ring(11, 13, 6.8, 7.8, BRASS_HI)
    c.disk(11, 13, 6.4, IVORY_HI)
    eyes(c, 7, 14, 10, cheek=False)
    # Red-white compass needle swinging slightly
    nx = 14 if f == 0 else 15
    ny = 8 if f == 0 else 10
    c.line(11, 14, nx, ny, RED_ALERT, thick=2)
    c.line(11, 14, 8, 17, ST_SH, thick=2)
    c.px(11, 14, BRASS_HI)


def _draw_mailbox(c: PxCanvas, f: int):
    # 1950s Emerald Rotary Phone with ringing handset & red mail flag
    hy = 3 if f == 0 else 1
    # Ringing emerald handset on top
    rbox(c, 3, hy, 18, hy + 4, PHONE_MID, PHONE_HI, PHONE_SH, r=2)
    rbox(c, 2, hy + 1, 6, hy + 6, PHONE_SH, PHONE_HI, OUT, r=1)
    rbox(c, 15, hy + 1, 19, hy + 6, PHONE_SH, PHONE_HI, OUT, r=1)
    # Trapezoid rotary phone body
    rbox(c, 4, 9, 18, 22, PHONE_MID, PHONE_HI, PHONE_SH, r=3)
    c.ellipse(11, 16, 4, 4, IVORY_HI, outline=OUT)
    eyes(c, 9, 12, 15, cheek=False)
    # Red mail flag popping up on right
    fy = 7 if f == 0 else 5
    c.vline(20, fy, 18, OUT)
    rbox(c, 19, fy, 23, fy + 5, RED_ALERT, HEX_HI, RED_SH, r=1)


BUDDY_SPECS: Tuple[Tuple[str, str, Callable[[PxCanvas, int], None]], ...] = (
    ("solo", "SOLO Вольтик", _draw_solo),
    ("otk", "ОТК Сторож Карл", _draw_otk),
    ("full", "FULL Барометрыч", _draw_full),
    ("eco", "ECO Мятный BMO", _draw_eco),
    ("rom", "ROM Машинка 1910", _draw_rom),
    ("doc", "DOC Паспорт", _draw_doc),
    ("compact", "/compact Пресс", _draw_compact),
    ("boost", "/boost Ракета", _draw_boost),
    ("plan", "/plan Часики", _draw_plan),
    ("goal", "/goal Телескоп", _draw_goal),
    ("grill", "/grill Жаровня", _draw_grill),
    ("learn", "/learn Режим обучения", _draw_learn),
    ("engineering", "Инженер-прораб", _draw_engineering),
    ("analytics", "Аналитика Визор", _draw_analytics),
    ("dev", "Dev Кодер-BMO", _draw_dev),
    ("legal", "Юрист Весы", _draw_legal),
    ("finance", "Финансы Сейф", _draw_finance),
    ("design", "Дизайн Берет", _draw_design),
    ("hardware", "Щитки Катушка", _draw_hardware),
    ("brainstorm", "Штурм Лампочка", _draw_brainstorm),
    ("blind", "Blind Кот Буч", _draw_blind),
    ("shturman", "Штурман Компас", _draw_shturman),
    ("mailbox", "Ящик Дискофон", _draw_mailbox),
)
BUDDY_DRAWERS: Dict[str, Callable[[PxCanvas, int], None]] = {k: fn for k, _, fn in BUDDY_SPECS}
BUDDY_LABELS: Dict[str, str] = {k: lbl for k, lbl, _ in BUDDY_SPECS}


def render_buddy_image(role: str, frame: int = 0, scale: int = 2) -> Image.Image:
    """Render 24x24 pixel buddy and upscale by integer NEAREST with strict {0, 255} alpha."""
    if role not in BUDDY_DRAWERS:
        raise KeyError(f"Unknown buddy role: {role}")
    c = PxCanvas(24, 24)
    BUDDY_DRAWERS[role](c, int(frame) & 1)
    # Enforce strict binary alpha 0/255
    pix = c.pix
    for y in range(24):
        for x in range(24):
            r, g, b, a = pix[x, y]
            pix[x, y] = (r, g, b, 255) if a >= 128 else (0, 0, 0, 0)
    img = c.img
    if scale > 1:
        img = img.resize((24 * int(scale), 24 * int(scale)), Image.Resampling.NEAREST)
    return img


def render_buddy_data_uri(role: str, frame: int = 0, scale: int = 2) -> str:
    img = render_buddy_image(role, frame=frame, scale=scale)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


@lru_cache(maxsize=4)
def get_all_buddy_data_uris(scale: int = 2) -> Dict[str, Tuple[str, str]]:
    return {
        role: (
            render_buddy_data_uri(role, frame=0, scale=scale),
            render_buddy_data_uri(role, frame=1, scale=scale),
        )
        for role, _, _ in BUDDY_SPECS
    }


def export_ui_js_bundle(out_path: Path | str | None = None, scale: int = 2) -> Path:
    dst = Path(out_path) if out_path else REPO_ROOT / "ui" / "agy-buddy-sprites.js"
    payload = {k: list(v) for k, v in get_all_buddy_data_uris(scale=scale).items()}
    js = "/* Auto-generated by organs/avatar/buddy_sprites.py */\n"
    js += "window.AGY_BUDDY_SPRITES = " + json.dumps(payload, separators=(",", ":")) + ";\n"
    dst.write_text(js, encoding="utf-8")
    return dst


def render_contact_sheet(out_path: Path | str | None = None, scale: int = 3) -> Path:
    """Render Visual QA contact sheet with f0 & f1 at 3x NEAREST (72x72) + captions."""
    dst = Path(out_path) if out_path else REPO_ROOT / "tmp" / "buddy_buttons_sheet.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    cols = 4
    rows = (len(BUDDY_SPECS) + cols - 1) // cols
    cell_w, cell_h = 200, 118
    sheet = Image.new("RGBA", (cols * cell_w + 16, rows * cell_h + 44), (16, 18, 26, 255))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("consola.ttf", 13)
        title_font = ImageFont.truetype("consolab.ttf", 15)
    except Exception:
        font = title_font = ImageFont.load_default()
    dr.text((14, 10), "open-source host Antigravity Deck — 23 Hi-Bit Pixel Buddies (24x24 -> 3x NEAREST, f0 / f1)", fill=(238, 242, 252, 255), font=title_font)
    px_sz = 24 * scale
    for idx, (role, label, _) in enumerate(BUDDY_SPECS):
        cx = 8 + (idx % cols) * cell_w
        cy = 36 + (idx // cols) * cell_h
        dr.rounded_rectangle((cx + 3, cy + 3, cx + cell_w - 5, cy + cell_h - 5), radius=6, fill=(28, 32, 44, 255), outline=(68, 78, 104, 255))
        for fi in (0, 1):
            bx = cx + 16 + fi * (px_sz + 18)
            by = cy + 10
            dr.rectangle((bx - 2, by - 2, bx + px_sz + 1, by + px_sz + 1), fill=(19, 22, 31, 255), outline=(44, 52, 72, 255))
            sp = render_buddy_image(role, frame=fi, scale=scale)
            sheet.alpha_composite(sp, (bx, by))
        dr.text((cx + 12, cy + px_sz + 15), f"{role} ({label})", fill=(216, 226, 244, 255), font=font)
    sheet.save(dst, format="PNG", optimize=True)
    return dst


if __name__ == "__main__":
    sheet_path = render_contact_sheet()
    js_path = export_ui_js_bundle()
    print(f"OK: {len(BUDDY_SPECS)} roles -> {sheet_path} & {js_path} ({js_path.stat().st_size} bytes)")
