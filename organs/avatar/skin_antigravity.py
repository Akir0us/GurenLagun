"""16-bit SNES SD Mecha-Gobot / Sportbike / Saucer Buddy ('Антигравик', 56x56 -> 112x112).

Variant 2 ('Retro 80s SD Mecha-Gobot') across 13 poses & 3 skins (`google_classic` default),
strict binary alpha {0, 255}, zero (255, 0, 255) pixels, and 2x NEAREST scaling (112x112).
"""
from __future__ import annotations

from functools import lru_cache
from PIL import Image

from organs.avatar.sd_gobot_sprites_data import (
    DEFAULT_SKIN,
    IDX_ARMOR_HI,
    IDX_ARMOR_LIGHT,
    IDX_ARMOR_MID,
    IDX_CYAN_CORE,
    IDX_CYAN_DEEP,
    IDX_CYAN_GLOW,
    IDX_G_BLUE,
    IDX_G_GREEN,
    IDX_G_RED,
    IDX_G_YELLOW,
    IDX_MASK_DARK,
    IDX_OUTLINE,
    IDX_TIRE_DARK,
    IDX_TIRE_MID,
    NATIVE_SIZE,
    SKINS,
    SPRITE_SIZE,
    decode_base_grid,
)
from organs.avatar.skin_gobot_forms import (
    G_IDXS,
    IdxGrid,
    draw_bike_grid,
    draw_saucer_grid,
    draw_transform_bike_grid,
    draw_transform_saucer_grid,
)


def _normalize_pose(pose: str, happy: bool = False) -> str:
    p = str(pose or 'idle').strip().lower()
    if happy and p not in ('bike', 'bike_turbo', 'transform_bike', 'saucer', 'transform_saucer'):
        return 'happy'
    if p in ('bike_turbo', 'turbo'):
        return 'bike_turbo'
    if p in ('bike', 'moto', 'motorcycle', 'ride'):
        return 'bike'
    if p in ('transform_bike', 'to_bike'):
        return 'transform_bike'
    if p in ('saucer', 'ufo', 'pod', 'disc'):
        return 'saucer'
    if p in ('transform_saucer', 'to_saucer'):
        return 'transform_saucer'
    if p in ('run', 'walk', 'flee'):
        return 'walk'
    if p in ('sit', 'dock', 'perch'):
        return 'sit'
    if p in ('float', 'boost', 'levitate', 'max'):
        return 'float'
    if p in ('wave', 'hi', 'hello'):
        return 'wave'
    if p in ('happy', 'cheer', 'jump'):
        return 'happy'
    if p in ('alert', 'warn', 'alarm', 'red'):
        return 'alert'
    if p in ('bonk', 'hit', 'dizzy'):
        return 'bonk'
    if p in ('chibi', 'chill', 'bored', 'sleep', 'coffee'):
        return 'chibi'
    return 'idle'


def _is_l_arm(x: int, y: int, _v: int) -> bool:
    return (20 <= y <= 29 and x <= 19) or (30 <= y <= 41 and x <= 20)


def _is_r_arm(x: int, y: int, _v: int) -> bool:
    return (20 <= y <= 30 and x >= 37) or (31 <= y <= 37 and x >= 36) or (38 <= y <= 41 and x >= 38)


def _is_torso(x: int, y: int, v: int) -> bool:
    return 20 <= y <= 37 and not _is_l_arm(x, y, v) and not _is_r_arm(x, y, v)


def _is_l_leg(x: int, y: int, v: int) -> bool:
    return y >= 38 and x <= 28 and not _is_l_arm(x, y, v)


def _is_r_leg(x: int, y: int, v: int) -> bool:
    return y >= 38 and x >= 29 and not _is_r_arm(x, y, v)


def _draw_raised_arm(ig: IdxGrid, side: int, dy: int, wiggle: int) -> None:
    bx = (14 if side < 0 else 39) + wiggle
    by = 13 + dy
    ig.rect(bx, by + 4, bx + 3, by + 11, IDX_ARMOR_LIGHT, outline=IDX_OUTLINE)
    ig.vline(bx + 1, by + 5, by + 10, IDX_ARMOR_HI)
    fist_col = IDX_G_RED if side < 0 else IDX_G_BLUE
    ig.rect(bx - 1, by, bx + 4, by + 4, fist_col, outline=IDX_OUTLINE)
    ig.px(bx + 1, by + 1, IDX_ARMOR_HI)

def _draw_seated_legs_and_holo_kb(ig: IdxGrid, f: int, bob: int) -> None:
    """Bent armored Gundam knees/boots + floating 4-color holographic mini-keyboard in front of fists."""
    ig.rect(20, 41 + bob, 36, 48 + bob, IDX_TIRE_DARK, outline=IDX_OUTLINE)
    for side, lx, accent, tap in (
        (-1, 16, IDX_G_BLUE, -1 if (f % 4 < 2) else 0),
        (1, 33, IDX_G_GREEN, -1 if (f % 4 >= 2) else 0),
    ):
        by = 45 + tap
        ig.rect(lx, 41 + bob, lx + 7, 46 + bob, IDX_ARMOR_MID, outline=IDX_OUTLINE)
        ig.hline(lx + 1, lx + 6, 42 + bob, IDX_ARMOR_HI)
        ig.rect(lx - (1 if side < 0 else 0), by, lx + 7 + (1 if side > 0 else 0), by + 6, IDX_ARMOR_LIGHT, outline=IDX_OUTLINE)
        ig.rect(lx + 1, by + 1, lx + 6, by + 3, accent)
        ig.hline(lx + 1, lx + 6, by + 5, IDX_G_YELLOW)


def _draw_holo_keyboard(ig: IdxGrid, f: int, bob: int) -> None:
    ky = 42 + bob
    ig.rect(20, ky, 36, ky + 4, IDX_MASK_DARK, outline=IDX_OUTLINE)
    ig.hline(21, 35, ky, IDX_CYAN_DEEP)
    for idx, col in enumerate(G_IDXS):
        kx = 22 + idx * 3
        lit = IDX_CYAN_CORE if ((f + idx) % 4 == 0) else col
        ig.rect(kx, ky + 1, kx + 2, ky + 3, lit)


def _draw_sd_gobot_grid(
    ig: IdxGrid, p: str, f: int, blink: bool, alarm: bool, direction: int, full_max: bool, gaze: int = 0,
) -> None:
    robot = decode_base_grid('robot')
    is_sit = (p == 'sit')
    drop = (7 + (1 if (f % 6 >= 3) else 0)) if is_sit else 0
    bob = 0
    body_dx = 0
    if p == 'idle':
        bob = -1 if (f % 8 >= 4) else 0
    elif p == 'walk':
        bob = -1 if (f % 4 in (1, 2)) else 0
    elif p == 'wave':
        bob = -1 if (f % 6 >= 3) else 0
    elif p == 'happy':
        bob = -2 if (f % 4 < 2) else 0
    elif p == 'float':
        bob = -3 if (f % 6 < 3) else -2
    elif p == 'alert':
        bob = -1 if (f % 2 == 0) else 0
    elif p == 'bonk':
        bob = -1 if (f % 2 == 0) else 0
        body_dx = -1 if (f % 4 < 2) else 1

    # 1. Legs & Gundam armored boots
    if is_sit:
        _draw_seated_legs_and_holo_kb(ig, f, drop - 7)
    elif p == 'walk':
        ph = f % 8
        step = (-2, -1, 0, 1, 2, 1, 0, -1)[ph] * (1 if direction >= 0 else -1)
        lift_l = -2 if ph in (1, 2, 3) else 0
        lift_r = -2 if ph in (5, 6, 7) else 0
        ig.blit(robot, dx=step, dy=lift_l, mask_fn=_is_l_leg)
        ig.blit(robot, dx=-step, dy=lift_r, mask_fn=_is_r_leg)
    else:
        spread = 1 if p in ('happy', 'alert', 'bonk') else 0
        leg_dy = bob if p in ('happy', 'float', 'bonk') else 0
        ig.blit(robot, dx=body_dx - spread, dy=leg_dy, mask_fn=_is_l_leg)
        ig.blit(robot, dx=body_dx + spread, dy=leg_dy, mask_fn=_is_r_leg)
        if bob < 0 and leg_dy == 0:
            ig.rect(22, 37, 26, 38, IDX_TIRE_MID)
            ig.rect(31, 37, 35, 38, IDX_TIRE_MID)
        if p == 'float':
            for jx in (21, 33):
                jy = 50 + leg_dy
                ig.rect(jx, jy, jx + 3, jy + 3 + (f % 2), IDX_G_YELLOW)
                ig.vline(jx + 1, jy, jy + 4 + (f % 2), IDX_CYAN_GLOW)
                ig.px(jx + 2, jy + 1, IDX_CYAN_CORE)

    # 2. Torso & 4-color Google chest
    ub_dy = drop + bob
    ig.blit(robot, dx=body_dx, dy=ub_dy, mask_fn=_is_torso)

    # 3. Articulated SD-Gobot arms
    if is_sit:
        ig.blit(robot, dx=2, dy=ub_dy - 1 + (f % 2), mask_fn=_is_l_arm)
        ig.blit(robot, dx=-2, dy=ub_dy - 1 + ((f + 1) % 2), mask_fn=_is_r_arm)
        _draw_holo_keyboard(ig, f, drop - 7)
    elif p == 'wave':
        ig.blit(robot, dx=body_dx, dy=ub_dy, mask_fn=_is_l_arm)
        _draw_raised_arm(ig, 1, ub_dy, -1 if (f % 4 < 2) else 1)
        ig.sparkle(46, 10, G_IDXS[f % 4])
    elif p == 'happy':
        w = -1 if (f % 2 == 0) else 1
        _draw_raised_arm(ig, -1, ub_dy, -w)
        _draw_raised_arm(ig, 1, ub_dy, w)
        for i, (sx, sy) in enumerate(((8, 14), (47, 13), (9, 31), (47, 30))):
            ig.sparkle(sx, sy, G_IDXS[(i + f) % 4])
    elif p == 'walk':
        sw = (-1, 0, 1, 1, 1, 0, -1, -1)[f % 8]
        ig.blit(robot, dx=-sw, dy=ub_dy, mask_fn=_is_l_arm)
        ig.blit(robot, dx=sw, dy=ub_dy, mask_fn=_is_r_arm)
    else:
        out = 1 if p in ('alert', 'bonk') else 0
        ig.blit(robot, dx=body_dx - out, dy=ub_dy, mask_fn=_is_l_arm)
        ig.blit(robot, dx=body_dx + out, dy=ub_dy, mask_fn=_is_r_arm)

    # 4. SD Gundam Head, V-fin, Forehead Sensor & Visor Eyes (supports subtle head-turn `gaze` -1..+1)
    head_dx = body_dx + max(-1, min(1, int(gaze)))
    ig.blit(robot, dx=head_dx, dy=ub_dy, mask_fn=lambda _x, y, _v: y <= 19)
    sx, sy = 31 + head_dx, 7 + ub_dy
    if p == 'alert' or alarm:
        ig.rect(sx - 1, sy - 1, sx, sy + 1, IDX_G_RED)
        ig.px(sx, sy, IDX_G_YELLOW)
    elif full_max or p in ('float', 'happy'):
        ig.rect(sx - 1, sy - 1, sx, sy + 1, IDX_G_YELLOW)
        ig.px(sx, sy, IDX_CYAN_CORE)
    elif f % 4 < 2:
        ig.px(sx, sy, IDX_CYAN_CORE)

    vy = 15 + ub_dy
    vx = 25 + head_dx
    if blink:
        ig.rect(vx, vy, vx + 9, vy + 2, IDX_MASK_DARK)
        lid = IDX_G_RED if (p == 'alert' or alarm) else IDX_CYAN_DEEP
        ig.hline(vx + 1, vx + 3, vy + 1, lid)
        ig.hline(vx + 7, vx + 8, vy + 1, lid)
    elif p == 'happy':
        ig.rect(vx, vy, vx + 9, vy + 2, IDX_MASK_DARK)
        for ex in (vx + 1, vx + 6):
            ig.px(ex, vy + 2, IDX_CYAN_GLOW)
            ig.hline(ex + 1, ex + 2, vy + 1, IDX_CYAN_CORE)
    elif p == 'bonk':
        ig.rect(vx, vy, vx + 9, vy + 2, IDX_MASK_DARK)
        ig.px(vx + 1, vy, IDX_G_YELLOW)
        ig.px(vx + 2, vy + 1, IDX_CYAN_CORE)
        ig.px(vx + 1, vy + 2, IDX_G_YELLOW)
        ig.px(vx + 8, vy, IDX_G_YELLOW)
        ig.px(vx + 7, vy + 1, IDX_CYAN_CORE)
        ig.px(vx + 8, vy + 2, IDX_G_YELLOW)
        for i, ox in enumerate((21, 28, 35)):
            ig.sparkle(ox + (f % 2), 3, G_IDXS[(i + f) % 4])
    elif p == 'alert' or alarm:
        for y in range(vy, vy + 3):
            for x in range(vx + 1, vx + 9):
                if ig.g[y][x] in (IDX_CYAN_CORE, IDX_CYAN_GLOW, IDX_CYAN_DEEP):
                    ig.g[y][x] = IDX_G_RED
        ig.px(vx + 2, vy + 1, IDX_G_YELLOW)
        ig.px(vx + 7, vy + 1, IDX_G_YELLOW)
        if f % 2 == 0:
            ig.sparkle(13, 10 + ub_dy, IDX_G_RED)
            ig.sparkle(43, 10 + ub_dy, IDX_G_RED)
    elif f % 4 >= 2:
        ig.px(vx + 2, vy, IDX_CYAN_CORE)
        ig.px(vx + 7, vy, IDX_CYAN_CORE)


@lru_cache(maxsize=512)
def _cached_gobot(
    mode_state: str, frame: int, jump_bucket: int, blink: bool,
    pose: str, happy: bool, direction: int, skin: str, flip_x: bool, gaze: int = 0,
) -> Image.Image:
    _ = jump_bucket
    p = _normalize_pose(pose, happy=happy)
    f = int(frame) % 16
    gz = max(-1, min(1, int(gaze)))
    st_low = str(mode_state or '').lower()
    alarm = st_low in ('alarm', 'alert', 'red', 'critical')
    full_max = (st_low == 'busy')
    ig = IdxGrid(NATIVE_SIZE, NATIVE_SIZE)

    if p == 'transform_bike':
        draw_transform_bike_grid(ig, frame=f)
    elif p in ('bike', 'bike_turbo'):
        draw_bike_grid(ig, frame=f, turbo=(p == 'bike_turbo'))
    elif p == 'transform_saucer':
        draw_transform_saucer_grid(ig, frame=f)
    elif p == 'saucer':
        draw_saucer_grid(ig, frame=f, alert=alarm)
    elif p == 'chibi':
        # 45s keyboard-idle Easter-egg: exact 16-bit dark stealth Chibi-SD Gundam playing his 4-color mini-deck!
        _draw_sd_gobot_grid(ig, 'sit', f, blink, alarm, direction, full_max=full_max, gaze=gz)
        chibi_skin = 'cyber_carbon' if skin == 'google_classic' else ('google_classic' if skin == 'cyber_carbon' else 'cyber_carbon')
        return ig.to_image(skin=chibi_skin, flip_x=flip_x)
    else:
        _draw_sd_gobot_grid(ig, p, f, blink, alarm, direction, full_max=full_max, gaze=gz)

    return ig.to_image(skin=skin, flip_x=flip_x)


def antigravity_image(
    mode_state: str = 'ok', frame: int = 0, jump_phase: float = 0.0,
    blink: bool = False, pose: str = 'idle', happy: bool = False,
    direction: int = 1, skin: str = DEFAULT_SKIN, flip_x: bool = False, gaze: int = 0,
) -> Image.Image:
    sk = skin if skin in SKINS else DEFAULT_SKIN
    jb = int(round(max(0.0, min(1.0, float(jump_phase))) * 4))
    d = -1 if int(direction) < 0 else 1
    gz = max(-1, min(1, int(gaze)))
    return _cached_gobot(
        str(mode_state or 'ok'), int(frame) % 16, jb, bool(blink),
        str(pose or 'idle'), bool(happy), d, sk, bool(flip_x), gz,
    ).copy()
