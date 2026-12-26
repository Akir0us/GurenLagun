"""Crisp 84x84 integer pixel-art canvas (strict 0/255 alpha) & steampunk micro-props."""
import math
from PIL import Image

# Crisp 3x5 pixel digits + degree/minus/question symbols for the brass nameplate
DIGITS_3X5 = {
    '0': ['111', '101', '101', '101', '111'],
    '1': ['010', '110', '010', '010', '111'],
    '2': ['111', '001', '111', '100', '111'],
    '3': ['111', '001', '111', '001', '111'],
    '4': ['101', '101', '111', '001', '001'],
    '5': ['111', '100', '111', '001', '111'],
    '6': ['111', '100', '111', '101', '111'],
    '7': ['111', '001', '010', '010', '010'],
    '8': ['111', '101', '111', '101', '111'],
    '9': ['111', '101', '111', '001', '111'],
    '°': ['110', '110', '000', '000', '000'],
    '-': ['000', '000', '111', '000', '000'],
    '?': ['111', '001', '010', '000', '010'],
    '!': ['010', '010', '010', '000', '010'],
}


class PxCanvas:
    """Integer pixel-art canvas with strict binary alpha (0 or 255) for Tkinter chroma-key."""

    def __init__(self, w=84, h=84):
        self.w = w
        self.h = h
        self.img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        self.pix = self.img.load()

    def px(self, x, y, col):
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < self.w and 0 <= yi < self.h:
            self.pix[xi, yi] = col

    def get(self, x, y):
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < self.w and 0 <= yi < self.h:
            return self.pix[xi, yi]
        return (0, 0, 0, 0)

    def rect(self, x1, y1, x2, y2, col):
        x1i, x2i = int(round(min(x1, x2))), int(round(max(x1, x2)))
        y1i, y2i = int(round(min(y1, y2))), int(round(max(y1, y2)))
        for yy in range(max(0, y1i), min(self.h - 1, y2i) + 1):
            for xx in range(max(0, x1i), min(self.w - 1, x2i) + 1):
                self.pix[xx, yy] = col

    def hline(self, x1, x2, y, col):
        self.rect(x1, y, x2, y, col)

    def vline(self, x, y1, y2, col):
        self.rect(x, y1, x, y2, col)

    def line(self, x0, y0, x1, y1, col, thick=1):
        """Crisp Bresenham-like line with optional 2px thickness."""
        steps = max(1, int(math.hypot(x1 - x0, y1 - y0) * 2))
        for i in range(steps + 1):
            t = i / float(steps)
            x = int(round(x0 + (x1 - x0) * t))
            y = int(round(y0 + (y1 - y0) * t))
            self.px(x, y, col)
            if thick >= 2:
                self.px(x + 1, y, col)
                self.px(x, y + 1, col)

    def disk(self, cx, cy, r, col, dither_edge=False):
        r2 = (r + 0.35) ** 2
        inner2 = (max(0.5, r - 0.8)) ** 2
        for yy in range(int(math.floor(cy - r - 1)), int(math.ceil(cy + r + 1)) + 1):
            for xx in range(int(math.floor(cx - r - 1)), int(math.ceil(cx + r + 1)) + 1):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                    if d2 <= r2:
                        if dither_edge and d2 > inner2 and ((xx + yy) & 1):
                            continue
                        self.pix[xx, yy] = col

    def oval(self, x1, y1, x2, y2, col, dither_edge=False):
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        rx = max(0.5, (x2 - x1) / 2.0 + 0.35)
        ry = max(0.5, (y2 - y1) / 2.0 + 0.35)
        for yy in range(int(math.floor(y1)), int(math.ceil(y2)) + 1):
            for xx in range(int(math.floor(x1)), int(math.ceil(x2)) + 1):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
                    if d <= 1.0:
                        if dither_edge and d > 0.72 and ((xx + yy) & 1):
                            continue
                        self.pix[xx, yy] = col

    def ring(self, cx, cy, r_in, r_out, col):
        ri2 = (r_in - 0.2) ** 2
        ro2 = (r_out + 0.35) ** 2
        for yy in range(int(math.floor(cy - r_out - 1)), int(math.ceil(cy + r_out + 1)) + 1):
            for xx in range(int(math.floor(cx - r_out - 1)), int(math.ceil(cx + r_out + 1)) + 1):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                    if ri2 <= d2 <= ro2:
                        self.pix[xx, yy] = col

    def ellipse(self, cx, cy, rx, ry, col, outline=None):
        """Filled ellipse centered at (cx, cy) with optional crisp 1px dark outline."""
        if outline is not None:
            self.oval(cx - rx - 1, cy - ry - 1, cx + rx + 1, cy + ry + 1, outline)
        self.oval(cx - rx, cy - ry, cx + rx, cy + ry, col)

    def round_rect(self, x1, y1, x2, y2, r, col, outline=None):
        """Filled rounded rectangle with optional crisp 1px dark outline."""
        x1i, x2i = int(round(min(x1, x2))), int(round(max(x1, x2)))
        y1i, y2i = int(round(min(y1, y2))), int(round(max(y1, y2)))
        ri = max(0, min(int(r), (x2i - x1i) // 2, (y2i - y1i) // 2))
        if outline is not None:
            for yy in range(max(0, y1i), min(self.h - 1, y2i) + 1):
                for xx in range(max(0, x1i), min(self.w - 1, x2i) + 1):
                    dx = max(x1i + ri - xx, 0, xx - (x2i - ri))
                    dy = max(y1i + ri - yy, 0, yy - (y2i - ri))
                    if dx * dx + dy * dy <= (ri + 0.35) ** 2:
                        self.pix[xx, yy] = outline
            ix1, iy1, ix2, iy2 = x1i + 1, y1i + 1, x2i - 1, y2i - 1
            iri = max(0, ri - 1)
            for yy in range(max(0, iy1), min(self.h - 1, iy2) + 1):
                for xx in range(max(0, ix1), min(self.w - 1, ix2) + 1):
                    dx = max(ix1 + iri - xx, 0, xx - (ix2 - iri))
                    dy = max(iy1 + iri - yy, 0, yy - (iy2 - iri))
                    if dx * dx + dy * dy <= (iri + 0.35) ** 2:
                        self.pix[xx, yy] = col
        else:
            for yy in range(max(0, y1i), min(self.h - 1, y2i) + 1):
                for xx in range(max(0, x1i), min(self.w - 1, x2i) + 1):
                    dx = max(x1i + ri - xx, 0, xx - (x2i - ri))
                    dy = max(y1i + ri - yy, 0, yy - (y2i - ri))
                    if dx * dx + dy * dy <= (ri + 0.35) ** 2:
                        self.pix[xx, yy] = col

    def digit_3x5(self, x, y, ch, col):
        rows = DIGITS_3X5.get(str(ch))
        if not rows:
            return
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == '1':
                    self.px(x + rx, y + ry, col)

    def draw_text_3x5(self, text, x, y, col, spacing=1, shadow=None):
        cx = int(x)
        for ch in str(text):
            rows = DIGITS_3X5.get(ch)
            if not rows:
                cx += 2
                continue
            w = len(rows[0])
            for ry, row in enumerate(rows):
                for rx, bit in enumerate(row):
                    if bit == '1':
                        if shadow is not None:
                            self.px(cx + rx + 1, y + ry + 1, shadow)
                        self.px(cx + rx, y + ry, col)
            cx += (2 if ch == '°' else w) + spacing

    def draw_outlined_limb(self, pts, fill, hi, shade, outline, radius=2.1):
        """Draw a smooth pixel-art articulated pipe/arm with crisp 1px dark outline."""
        core = set()
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2.5))
            for s in range(steps + 1):
                t = s / float(steps)
                px = x0 + (x1 - x0) * t
                py = y0 + (y1 - y0) * t
                r_int = int(math.ceil(radius))
                for dy in range(-r_int, r_int + 1):
                    for dx in range(-r_int, r_int + 1):
                        if dx * dx + dy * dy <= radius * radius:
                            xi, yi = int(round(px + dx)), int(round(py + dy))
                            if 0 <= xi < self.w and 0 <= yi < self.h:
                                core.add((xi, yi))
        for x, y in core:
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if (x + dx, y + dy) not in core:
                    self.px(x + dx, y + dy, outline)
        for x, y in core:
            if (x, y - 1) not in core or (x - 1, y) not in core:
                self.px(x, y, hi)
            elif (x, y + 1) not in core or (x + 1, y) not in core:
                self.px(x, y, shade)
            else:
                self.px(x, y, fill)

    def blit(self, other, dx=0, dy=0):
        op = other.pix
        for yy in range(other.h):
            ty = yy + dy
            if not (0 <= ty < self.h):
                continue
            for xx in range(other.w):
                tx = xx + dx
                if not (0 <= tx < self.w):
                    continue
                col = op[xx, yy]
                if col[3] == 255:
                    self.pix[tx, ty] = col


# Shared BMO-exact Animator's Survival Kit 8-frame forward run cycle (for direction=+1)
# Ground stance pushes FRONT -> BACK (+9 -> +2 -> -6); airborne swing drives HIGH KNEE FORWARD!
BMO_RUN_LEG = (
    # (knee_dx, knee_dy, ankle_dx, ankle_dy, foot_tilt)
    (5, 6, 9, 13, -1),   # 0: Contact (front touchdown)
    (6, 5, 2, 11, 0),    # 1: Down / Squash (planted flat)
    (-1, 7, -6, 13, 1),  # 2: Push-off (driving back)
    (-5, 6, -11, 10, 1), # 3: Airborne stretch (kick back)
    (-6, 4, -12, 5, 1),  # 4: Back heel curl up
    (-1, 5, -8, 7, 1),   # 5: Recovery (thigh forward, heel tucked)
    (7, 4, 2, 10, 0),    # 6: High knee drive forward
    (8, 5, 10, 11, -1),  # 7: Air reach forward
)

BMO_RUN_ARM = (
    # (elbow_dx, elbow_dy, hand_dx, hand_dy)
    (-6, 3, -10, -1),
    (-4, 6, -6, 8),
    (-1, 7, 4, 7),
    (4, 6, 8, 2),
    (5, 5, 9, -1),
    (2, 7, 5, 6),
    (-4, 6, -6, 6),
    (-7, 2, -10, -2),
)

BMO_RUN_BOUNCE = (0, 2, 0, -3, 0, 2, 0, -3)


def fit_to_squad_canvas(img_84, scale=0.80, src_ground_y=77, dst_ground_y=142):
    """Scale an 84x84 crisp pixel-art image onto a canonical 168x168 canvas aligned to VPN's ground plane.

    Uses fixed ground-line mapping (so jump arcs are fully preserved) and NEAREST resampling
    so alpha stays strictly binary {0, 255} with zero anti-aliasing fringe.
    """
    tw = max(16, int(round(168 * scale)))
    th = max(16, int(round(168 * scale)))
    scaled = img_84.resize((tw, th), Image.Resampling.NEAREST)
    out = Image.new('RGBA', (168, 168), (0, 0, 0, 0))
    dx = (168 - tw) // 2
    dy = int(round(dst_ground_y - (src_ground_y / 84.0) * th))
    out.paste(scaled, (dx, dy))
    return out


def draw_steam_puff(c, cx, cy, r, outline=(36, 30, 32, 255)):
    """Fluffy cartoon pixel steam cloud with soft cool-white shading & crisp outline."""
    white = (248, 250, 255, 255)
    mid = (212, 222, 234, 255)
    shade = (158, 172, 190, 255)
    blobs = [
        (cx, cy, r),
        (cx - r * 0.72, cy + r * 0.2, r * 0.72),
        (cx + r * 0.72, cy + r * 0.18, r * 0.7),
        (cx + r * 0.15, cy - r * 0.55, r * 0.65),
    ]
    core = set()
    for bx, by, br in blobs:
        r2 = (br + 0.3) ** 2
        for yy in range(int(by - br - 1), int(by + br + 2)):
            for xx in range(int(bx - br - 1), int(bx + br + 2)):
                if (xx - bx) ** 2 + (yy - by) ** 2 <= r2:
                    if 0 <= xx < c.w and 0 <= yy < c.h:
                        core.add((xx, yy))
    for x, y in core:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (x + dx, y + dy) not in core:
                c.px(x + dx, y + dy, outline)
    for x, y in core:
        if y > cy + r * 0.45:
            c.px(x, y, shade)
        elif y > cy + r * 0.05 or x > cx + r * 0.6:
            c.px(x, y, mid)
        else:
            c.px(x, y, white)


def draw_gear(c, cx, cy, hi=(255, 232, 134, 255), mid=(218, 158, 52, 255),
              dark=(78, 46, 18, 255), phase=0):
    """Tiny 7x7 rotating golden steampunk cogwheel sparkle."""
    teeth = [(-3, 0), (3, 0), (0, -3), (0, 3)] if (phase % 2 == 0) else [(-2, -2), (2, -2), (-2, 2), (2, 2)]
    for dx, dy in teeth:
        c.px(cx + dx, cy + dy, mid)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if abs(dx) + abs(dy) <= 3:
                if dx == 0 and dy == 0:
                    c.px(cx, cy, dark)
                elif dx <= 0 and dy <= 0:
                    c.px(cx + dx, cy + dy, hi)
                else:
                    c.px(cx + dx, cy + dy, mid)


def draw_sparkle(c, cx, cy, col=(255, 236, 146, 255)):
    c.px(cx, cy, (255, 255, 240, 255))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        c.px(cx + dx, cy + dy, col)


def draw_sweat(c, x, y, outline=(36, 30, 32, 255)):
    """Expressive blue anime/pixel sweat drop."""
    drop = [(0, -2), (-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0), (0, 1)]
    pts = {(x + dx, y + dy) for dx, dy in drop}
    for px, py in pts:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (px + dx, py + dy) not in pts:
                c.px(px + dx, py + dy, outline)
    for dx, dy in drop:
        col = (220, 248, 255, 255) if (dx, dy) in ((0, -1), (-1, -1)) else (86, 192, 248, 255)
        c.px(x + dx, y + dy, col)


def draw_z(c, x, y, size=4, col=(250, 224, 152, 255), outline=(36, 28, 24, 255)):
    """Crisp pixel Zzz sleep glyph."""
    pts = set()
    for i in range(size):
        pts.add((x + i, y))
        pts.add((x + i, y + size - 1))
        pts.add((x + (size - 1 - i), y + i))
    for px, py in pts:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (px + dx, py + dy) not in pts:
                c.px(px + dx, py + dy, outline)
    for px, py in pts:
        c.px(px, py, col)


def draw_heart(c, cx, cy, col=(255, 118, 96, 255), outline=(44, 24, 22, 255)):
    shape = [(-1, -1), (1, -1), (-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)]
    pts = {(cx + dx, cy + dy) for dx, dy in shape}
    for px, py in pts:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (px + dx, py + dy) not in pts:
                c.px(px + dx, py + dy, outline)
    for px, py in pts:
        c.px(px, py, (255, 210, 190, 255) if (px == cx - 1 and py == cy - 1) else col)


def draw_music_note(c, x, y, col=(255, 214, 108, 255), outline=(38, 26, 20, 255)):
    shape = [(0, 2), (1, 2), (0, 3), (1, 3), (1, 1), (1, 0), (2, -1), (3, -1), (4, -1),
             (4, 0), (4, 1), (3, 1), (3, 2), (4, 2)]
    pts = {(x + dx, y + dy) for dx, dy in shape}
    for px, py in pts:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if (px + dx, py + dy) not in pts:
                c.px(px + dx, py + dy, outline)
    for px, py in pts:
        c.px(px, py, col)
