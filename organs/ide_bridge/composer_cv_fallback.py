"""Full-window visual CV fallback & unoccluded targeting for Antigravity chat composer.

Pure stdlib + numpy/PIL module (no hard dependency on cv2 or UIA libraries).
Designed for dark and light themes, narrow screens (1366x768, 680x728),
multi-monitor negative coordinates, multi-line composers (up to 420px),
and overlay widgets (e.g. K.I.T.T.) occupying part of the input pill.
"""
from __future__ import annotations

import ctypes
import os
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

Rect = Tuple[int, int, int, int]
Point = Tuple[int, int]

TITLEBAR_SKIP_PX = 42
BOTTOM_STAGE_HEIGHT_PX = 360
MIN_PILL_HEIGHT_PX = 48
DEFAULT_MIN_PILL_WIDTH_PX = 160
DEFAULT_MAX_PILL_HEIGHT_PX = 420

_VSCODE_SIDEBAR_TITLE_RE = re.compile(
    r"(visual studio code|\bvscode\b|\s-\s*code(?:\s*\[.*\])?$|antigravity\s+ide|right\s+sidebar)",
    re.I,
)


def _clamp_rect_to_monitors(
    rect: Sequence[int],
    monitors: Optional[Sequence[Rect]] = None,
) -> Tuple[int, int, int, int, Rect]:
    """Clamp window rect `(l, t, r, b)` to the monitor containing its center."""
    left, top, right, bottom = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    if right < left:
        left, right = right, left
    if bottom < top:
        top, bottom = bottom, top
    if not monitors:
        return left, top, right, bottom, (left, top, right, bottom)
    cx = (left + right) // 2
    cy = (top + bottom) // 2
    norm_mons: List[Rect] = [(int(m[0]), int(m[1]), int(m[2]), int(m[3])) for m in monitors]
    mon = next(
        (m for m in norm_mons if m[0] <= cx < m[2] and m[1] <= cy < m[3]),
        next((m for m in norm_mons if m[0] <= cx < m[2]), norm_mons[0]),
    )
    cl = max(left, mon[0])
    ct = max(top, mon[1])
    cr = min(right, mon[2])
    cb = min(bottom, mon[3])
    if cr <= cl:
        cl, cr = mon[0], mon[2]
    if cb <= ct:
        ct, cb = mon[1], mon[3]
    return cl, ct, cr, cb, mon


def _point_in_rect(x: int, y: int, rect: Rect, pad: int = 0) -> bool:
    return (rect[0] - pad) <= x <= (rect[2] + pad) and (rect[1] - pad) <= y <= (rect[3] + pad)


def _normalize_rects(rects: Optional[Sequence[Sequence[int]]]) -> List[Rect]:
    if not rects:
        return []
    out: List[Rect] = []
    for r in rects:
        if r is None or len(r) < 4:
            continue
        x1, y1, x2, y2 = int(r[0]), int(r[1]), int(r[2]), int(r[3])
        if x2 > x1 and y2 > y1:
            out.append((x1, y1, x2, y2))
    return out


def _is_vscode_right_sidebar_title(title: str) -> bool:
    """Return True only for explicit VS Code / right-sidebar host windows, not standalone Antigravity."""
    txt = str(title or "").strip()
    if not txt:
        return False
    return bool(_VSCODE_SIDEBAR_TITLE_RE.search(txt))


def estimate_geometric_fallback(
    rect: Sequence[int],
    title: str = "",
    monitors: Optional[Sequence[Rect]] = None,
) -> Point:
    """Safe geometric click fallback without standalone `' - antigravity' -> right edge` bug."""
    cl, ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
    w = max(200, cr - cl)
    h = max(180, cb - ct)
    bottom_off = max(54, min(110, int(h * 0.13) if h < 600 else 92))

    if _is_vscode_right_sidebar_title(title):
        sidebar_w = min(max(300, int(w * 0.28)), max(300, w // 2))
        cx = cr - sidebar_w // 2
        cy = cb - min(98, max(54, h // 4))
    else:
        # Standalone Antigravity: centered conversation column (slightly right when wide nav sidebar is open)
        if w >= 1100:
            cx = cl + int(w * 0.54)
        elif w >= 700:
            cx = cl + int(w * 0.50)
        else:
            cx = cl + int(w * 0.48)
        cy = cb - bottom_off

    min_x = cl + min(24, w // 4)
    max_x = max(min_x, cr - min(24, w // 4))
    min_y = ct + min(48, h // 4)
    max_y = max(min_y, cb - min(36, h // 6))
    return (int(max(min_x, min(max_x, cx))), int(max(min_y, min(max_y, cy))))


def pick_unoccluded_point(
    input_rect: Sequence[int],
    exclude_rects: Optional[Sequence[Sequence[int]]] = None,
    point_checker: Optional[Callable[[int, int], bool]] = None,
) -> Point:
    """Pick an unoccluded click point inside `input_rect` (35..50% down, scanning across width)."""
    x1, y1, x2, y2 = int(input_rect[0]), int(input_rect[1]), int(input_rect[2]), int(input_rect[3])
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    w = max(1, x2 - x1)
    h = max(1, y2 - y1)
    excl = _normalize_rects(exclude_rects)

    pad_x = min(28, max(4, w // 10)) if w > 16 else 0
    sx1, sx2 = x1 + pad_x, max(x1 + pad_x, x2 - pad_x)
    span_x = sx2 - sx1

    # Preferred horizontal order: left-center text zone first, then sweep whole safe width
    step_x = max(8, min(28, max(1, span_x // 16)))
    xs_grid = list(range(sx1, sx2 + 1, step_x))
    if sx2 not in xs_grid:
        xs_grid.append(sx2)
    pref_x = sx1 + int(span_x * 0.25)
    mid_x = sx1 + span_x // 2
    anchor_xs = [pref_x, mid_x, sx1 + int(span_x * 0.72), sx1 + int(span_x * 0.12), sx1 + int(span_x * 0.88)]
    ordered_xs: List[int] = []
    seen_x = set()
    for val in anchor_xs + sorted(xs_grid, key=lambda vx: abs(vx - pref_x)):
        vx = int(max(x1, min(x2, val)))
        if vx not in seen_x:
            seen_x.add(vx)
            ordered_xs.append(vx)

    # Primary vertical band: 35%..50% of input_rect height; secondary fallback band if completely blocked
    primary_ys = [
        int(max(y1, min(y2, round(y1 + h * frac))))
        for frac in (0.42, 0.35, 0.50)
    ]
    fallback_ys = [
        int(max(y1, min(y2, round(y1 + h * frac))))
        for frac in (0.28, 0.62, 0.20, 0.75)
    ]
    # Deduplicate preserving order
    primary_ys = list(dict.fromkeys(primary_ys))
    fallback_ys = [yv for yv in dict.fromkeys(fallback_ys) if yv not in primary_ys]

    def _scan(ys: List[int], pad: int) -> Optional[Point]:
        for cy in ys:
            for cx in ordered_xs:
                if any(_point_in_rect(cx, cy, r, pad=pad) for r in excl):
                    continue
                if point_checker is not None:
                    try:
                        if not bool(point_checker(cx, cy)):
                            continue
                    except Exception:
                        continue
                return (cx, cy)
        return None

    for ys, pad in ((primary_ys, 2), (primary_ys, 0), (fallback_ys, 2), (fallback_ys, 0)):
        if not ys:
            continue
        hit = _scan(ys, pad)
        if hit is not None:
            return hit

    return (int((x1 + x2) // 2), int(max(y1, min(y2, round(y1 + h * 0.42)))))


def _to_rgb_array(image_or_array: Any) -> Optional[Any]:
    import numpy as np

    if image_or_array is None:
        return None
    if hasattr(image_or_array, "convert"):
        return np.asarray(image_or_array.convert("RGB"), dtype=np.uint8)
    arr = np.asarray(image_or_array)
    if arr.ndim != 3 or arr.shape[2] < 3:
        return None
    return np.ascontiguousarray(arr[:, :, :3], dtype=np.uint8)


def _fill_excluded_with_local_median(
    lum: Any,
    exclude_rects: List[Rect],
) -> Tuple[Any, Any]:
    """Return `(filled_lum, occluded_mask)` filling excluded widget regions with local background median."""
    import numpy as np

    h, w = lum.shape
    occluded = np.zeros((h, w), dtype=bool)
    clipped: List[Rect] = []
    for ex1, ey1, ex2, ey2 in exclude_rects:
        cx1, cy1, cx2, cy2 = max(0, ex1), max(0, ey1), min(w, ex2), min(h, ey2)
        if cx2 > cx1 and cy2 > cy1:
            occluded[cy1:cy2, cx1:cx2] = True
            clipped.append((cx1, cy1, cx2, cy2))
    if not clipped:
        return lum, occluded

    filled = lum.copy()
    valid_global = lum[~occluded]
    global_med = float(np.median(valid_global)) if valid_global.size > 0 else float(np.median(lum))
    ring = 16
    for cx1, cy1, cx2, cy2 in clipped:
        rx1, ry1, rx2, ry2 = max(0, cx1 - ring), max(0, cy1 - ring), min(w, cx2 + ring), min(h, cy2 + ring)
        roi_vals = lum[ry1:ry2, rx1:rx2]
        roi_free = ~occluded[ry1:ry2, rx1:rx2]
        samples = roi_vals[roi_free]
        local_med = float(np.median(samples)) if samples.size >= 16 else global_med
        filled[cy1:cy2, cx1:cx2] = int(round(local_med))
    return filled, occluded


def _merge_occluded_segments(
    segs: List[Tuple[int, int]],
    occ_row: Any,
    min_seg_len: int,
) -> List[Tuple[int, int]]:
    """Merge horizontal edge segments separated primarily by an occluded widget mask."""
    if not segs:
        return []
    merged: List[Tuple[int, int]] = []
    cur_l, cur_r = segs[0]
    for nxt_l, nxt_r in segs[1:]:
        gap_l, gap_r = cur_r + 1, nxt_l
        if gap_r > gap_l:
            gap_occ_ratio = float(occ_row[gap_l:gap_r].mean())
            if gap_occ_ratio >= 0.65:
                cur_r = nxt_r
                continue
        if (cur_r - cur_l) >= min_seg_len:
            merged.append((cur_l, cur_r))
        cur_l, cur_r = nxt_l, nxt_r
    if (cur_r - cur_l) >= min_seg_len:
        merged.append((cur_l, cur_r))
    return merged


def _compute_input_rect(pill_rect: Rect) -> Rect:
    """Return upper text entry region strictly ABOVE the bottom 36-42px composer button row."""
    bx1, by1, bx2, by2 = pill_rect
    ph = by2 - by1
    if ph >= 120:
        toolbar_h = 42
    elif ph >= 84:
        toolbar_h = 40
    elif ph >= 64:
        toolbar_h = 38
    elif ph >= 54:
        toolbar_h = 36
    else:
        toolbar_h = max(22, ph - 24)
    top_pad = 6 if ph >= 68 else 4
    ix1 = bx1 + min(12, max(4, (bx2 - bx1) // 30))
    ix2 = max(ix1 + 10, bx2 - min(12, max(4, (bx2 - bx1) // 30)))
    iy1 = by1 + top_pad
    iy2 = by2 - toolbar_h
    if iy2 <= iy1 + 8:
        iy1 = by1 + 2
        iy2 = max(iy1 + 10, by2 - min(toolbar_h, max(20, ph - 14)))
    return (int(ix1), int(iy1), int(ix2), int(iy2))


def detect_composer_pill_smart(
    rgb: Any,
    exclude_rects: Optional[Sequence[Sequence[int]]] = None,
    min_width: int = DEFAULT_MIN_PILL_WIDTH_PX,
    max_height: int = DEFAULT_MAX_PILL_HEIGHT_PX,
) -> Optional[Dict[str, Any]]:
    """Detect chat composer pill on dark/light themes, narrow windows, and multi-line heights."""
    import numpy as np

    arr = _to_rgb_array(rgb)
    if arr is None:
        return None
    h, w, _ = arr.shape
    min_w = max(80, int(min_width))
    max_h = max(MIN_PILL_HEIGHT_PX + 8, int(max_height))
    if h < MIN_PILL_HEIGHT_PX + 12 or w < min_w + 8:
        return None

    excl = _normalize_rects(exclude_rects)
    lum_raw = (arr[:, :, 0].astype(np.int16) + arr[:, :, 1].astype(np.int16) + arr[:, :, 2].astype(np.int16)) // 3
    lum, occluded = _fill_excluded_with_local_median(lum_raw, excl)

    # Combine 2px gradient (soft edges) and 1px gradient (crisp 1px pill borders)
    dy2 = np.abs(lum[2:, :] - lum[:-2, :])
    dy1_top = np.abs(lum[1:-1, :] - lum[:-2, :])
    dy1_bot = np.abs(lum[2:, :] - lum[1:-1, :])
    dy = np.maximum(dy2, np.maximum(dy1_top, dy1_bot))
    occ_y = occluded[1:-1, :] | occluded[:-2, :] | occluded[2:, :]
    edge_h = (dy >= 6) & (dy <= 145) & (~occ_y)

    dx2 = np.abs(lum[:, 2:] - lum[:, :-2])
    dx1_l = np.abs(lum[:, 1:-1] - lum[:, :-2])
    dx1_r = np.abs(lum[:, 2:] - lum[:, 1:-1])
    dx = np.maximum(dx2, np.maximum(dx1_l, dx1_r))
    occ_x = occluded[:, 1:-1] | occluded[:, :-2] | occluded[:, 2:]
    dx = np.where(occ_x, 0, dx)

    min_raw_seg = max(48, min(96, int(min_w * 0.45)))
    min_seg_len = max(80, min(min_w - 28, int(min_w * 0.78)))
    max_bw = int(w * 0.97)
    kern = np.ones(9, dtype=np.int16)

    horiz_segs: List[Tuple[int, int, int, float]] = []
    for y in range(3, h - 4):
        sm = np.convolve(edge_h[y - 1].astype(np.int16), kern, mode="same") >= 5
        xs = np.where(sm)[0]
        if xs.size < min_raw_seg:
            continue
        raw_parts: List[Tuple[int, int]] = []
        for part in np.split(xs, np.where(np.diff(xs) > 12)[0] + 1):
            if part.size >= min_raw_seg:
                raw_parts.append((int(part[0]), int(part[-1])))
        if not raw_parts:
            continue
        for x1, x2 in _merge_occluded_segments(raw_parts, occ_y[y - 1], min_seg_len):
            if (x2 - x1) <= max_bw:
                free_vals = dy[y - 1, x1:x2 + 1][~occ_y[y - 1, x1:x2 + 1]]
                strength = float(free_vals.mean()) if free_vals.size > 0 else 0.0
                if strength >= 5.0:
                    horiz_segs.append((y, x1, x2, strength))

    best_candidate: Optional[Dict[str, Any]] = None
    best_score = -1.0
    for i, (y1, l1, r1, s1) in enumerate(horiz_segs):
        w1 = r1 - l1
        for y2, l2, r2, s2 in horiz_segs[i + 1:]:
            ph = y2 - y1
            if ph < MIN_PILL_HEIGHT_PX:
                continue
            if ph > max_h:
                break
            w2 = r2 - l2
            # Detect whether either segment endpoint actually terminates against an excluded widget rect
            def _end_touches_occ(row_y: int, x_edge: int, side: int) -> bool:
                ry_a, ry_b = max(0, row_y - 3), min(h, row_y + 4)
                if side < 0:
                    xa, xb = max(0, x_edge - 16), min(w, x_edge + 6)
                else:
                    xa, xb = max(0, x_edge - 6), min(w, x_edge + 16)
                sl = occluded[ry_a:ry_b, xa:xb]
                return bool(sl.size > 0 and sl.mean() >= 0.20)

            l1_occ = _end_touches_occ(y1, l1, -1)
            l2_occ = _end_touches_occ(y2, l2, -1)
            r1_occ = _end_touches_occ(y1, r1, 1)
            r2_occ = _end_touches_occ(y2, r2, 1)
            left_occluded = l1_occ or l2_occ
            right_occluded = r1_occ or r2_occ

            ov = min(r1, r2) - max(l1, l2)
            min_ov_ratio = 0.42 if (left_occluded or right_occluded) else 0.58
            if ov < max(72, int(max(w1, w2) * min_ov_ratio)):
                continue
            bx1 = max(0, min(l1, l2) - 8)
            bx2 = min(w - 1, max(r1, r2) + 8)
            bw = bx2 - bx1
            if bw < min_w or bw > max_bw:
                continue

            left_occ_y = occluded[y1:y2, max(0, bx1 - 6):min(w, bx1 + 22)]
            right_occ_y = occluded[y1:y2, max(0, bx2 - 22):min(w, bx2 + 6)]
            left_occluded = left_occluded or bool(left_occ_y.size > 0 and left_occ_y.mean() >= 0.30)
            right_occluded = right_occluded or bool(right_occ_y.size > 0 and right_occ_y.mean() >= 0.30)
            if not left_occluded and abs(l1 - l2) > 48:
                continue
            if not right_occluded and abs(r1 - r2) > 48:
                continue

            ym1 = y1 + max(4, ph // 5)
            ym2 = y2 - max(4, ph // 5)
            if ym2 <= ym1:
                continue
            vl_slice = dx[ym1:ym2, max(0, bx1 - 6):min(w - 2, bx1 + 22)]
            vr_slice = dx[ym1:ym2, max(0, bx2 - 22):min(w - 2, bx2 + 6)]
            v_l = float(vl_slice.max(axis=1).mean()) if vl_slice.size > 0 else 0.0
            v_r = float(vr_slice.max(axis=1).mean()) if vr_slice.size > 0 else 0.0
            if (not left_occluded and v_l < 5.0) or (not right_occluded and v_r < 5.0):
                continue
            if left_occluded and right_occluded and max(v_l, v_r) < 5.0:
                continue

            # Contrast between unoccluded interior and exterior strip above/below
            ix1_c, ix2_c = min(w - 1, bx1 + 16), max(bx1 + 17, bx2 - 16)
            in_roi = lum[y1 + 5:max(y1 + 6, y2 - 5), ix1_c:ix2_c]
            in_free = ~occluded[y1 + 5:max(y1 + 6, y2 - 5), ix1_c:ix2_c]
            out_above = lum[max(0, y1 - 12):max(1, y1 - 2), ix1_c:ix2_c]
            out_above_free = ~occluded[max(0, y1 - 12):max(1, y1 - 2), ix1_c:ix2_c]
            if in_free.sum() < 24:
                continue
            in_med = float(np.median(in_roi[in_free]))
            contrast = abs(in_med - float(np.median(out_above[out_above_free]))) if out_above_free.sum() >= 24 else 0.0

            out_below_s = min(h - 1, y2 + 2)
            out_below_e = min(h, y2 + 12)
            below_contrast = contrast
            if out_below_e > out_below_s:
                ob = lum[out_below_s:out_below_e, ix1_c:ix2_c]
                ob_free = ~occluded[out_below_s:out_below_e, ix1_c:ix2_c]
                if ob_free.sum() >= 24:
                    below_contrast = abs(in_med - float(np.median(ob[ob_free])))
            if out_above_free.sum() < 24 and (out_below_e <= out_below_s):
                continue

            eff_contrast = max(contrast, below_contrast)
            strong_border = (s1 >= 10.0 and s2 >= 10.0 and max(v_l, v_r) >= 9.0)
            if eff_contrast < 5.0 and not strong_border:
                continue
            # Reject flat window-spanning header/footer slabs unless clearly pill-bordered
            if bw > int(w * 0.92) and not strong_border:
                continue

            # Score balances width, vertical crispness, fill contrast, and bottom preference
            edge_bonus = min(70.0, (v_l + v_r) * 1.1) + min(55.0, (s1 + s2) * 0.7)
            contrast_bonus = min(85.0, eff_contrast * 1.8 + min(contrast, below_contrast) * 0.9)
            width_bonus = min(860.0, float(bw)) * 0.45
            height_fit = 28.0 if 58 <= ph <= 320 else 8.0
            pos_bonus = (y2 / float(max(1, h))) * 65.0
            if ph > int(h * 0.78) and eff_contrast < 10.0:
                continue
            score = round(edge_bonus + contrast_bonus + width_bonus + height_fit + pos_bonus, 3)

            if score > best_score:
                pill = (int(bx1), int(y1), int(bx2), int(y2))
                inp = _compute_input_rect(pill)
                pt = pick_unoccluded_point(inp, exclude_rects=excl)
                best_score = score
                best_candidate = {
                    "pill_rect": pill,
                    "input_rect": inp,
                    "click_point": pt,
                    "score": float(score),
                }
    return best_candidate


def _default_grab_bbox(bbox: Rect) -> Any:
    from PIL import ImageGrab

    return ImageGrab.grab(bbox=bbox, all_screens=True)


def _window_unavailable(hwnd: int) -> bool:
    if os.name != "nt":
        return False
    if not hwnd:
        return True
    u32 = ctypes.windll.user32
    return (not u32.IsWindow(int(hwnd))) or bool(u32.IsIconic(int(hwnd)))


def locate_composer_visual_full(
    hwnd: int,
    rect: Sequence[int],
    monitors: Optional[Sequence[Rect]] = None,
    exclude_rects: Optional[Sequence[Sequence[int]]] = None,
    grab_fn: Optional[Callable[[Rect], Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Staged visual composer search: bottom 360px -> center 20..85% -> full window (skip 42px titlebar)."""
    if grab_fn is None and _window_unavailable(hwnd):
        return None

    cl, ct, cr, cb, _mon = _clamp_rect_to_monitors(rect, monitors)
    win_w = cr - cl
    win_h = cb - ct
    if win_w < DEFAULT_MIN_PILL_WIDTH_PX + 20 or win_h < 120:
        return None

    body_top = min(cb - 64, ct + TITLEBAR_SKIP_PX) if win_h > TITLEBAR_SKIP_PX + 64 else ct
    bottom_top = max(body_top, cb - BOTTOM_STAGE_HEIGHT_PX)
    center_top = max(body_top, ct + int(win_h * 0.20))
    center_bot = min(cb, ct + int(win_h * 0.85))

    stages: List[Tuple[str, Rect]] = [("bottom_360", (cl, bottom_top, cr, cb))]
    if center_bot - center_top >= MIN_PILL_HEIGHT_PX + 24:
        stages.append(("center_band", (cl, center_top, cr, center_bot)))
    stages.append(("full_window", (cl, body_top, cr, cb)))

    seen_bboxes = set()
    excl_screen = _normalize_rects(exclude_rects)
    grab = grab_fn or _default_grab_bbox
    min_w = max(DEFAULT_MIN_PILL_WIDTH_PX, min(220, int(win_w * 0.25))) if win_w >= 640 else DEFAULT_MIN_PILL_WIDTH_PX

    for stage_name, bbox in stages:
        if bbox in seen_bboxes:
            continue
        seen_bboxes.add(bbox)
        bx1, by1, bx2, by2 = bbox
        if (bx2 - bx1) < min_w + 8 or (by2 - by1) < MIN_PILL_HEIGHT_PX + 12:
            continue
        try:
            frame = grab(bbox)
        except Exception:
            continue
        arr = _to_rgb_array(frame)
        if arr is None:
            continue

        local_excl: List[Rect] = []
        fh, fw, _ = arr.shape
        for ex1, ey1, ex2, ey2 in excl_screen:
            lx1 = max(0, ex1 - bx1)
            ly1 = max(0, ey1 - by1)
            lx2 = min(fw, ex2 - bx1)
            ly2 = min(fh, ey2 - by1)
            if lx2 > lx1 and ly2 > ly1:
                local_excl.append((lx1, ly1, lx2, ly2))

        found = detect_composer_pill_smart(
            arr,
            exclude_rects=local_excl,
            min_width=min_w,
            max_height=DEFAULT_MAX_PILL_HEIGHT_PX,
        )
        if found is None:
            continue

        px1, py1, px2, py2 = found["pill_rect"]
        ix1, iy1, ix2, iy2 = found["input_rect"]
        screen_pill = (bx1 + px1, by1 + py1, bx1 + px2, by1 + py2)
        screen_input = (bx1 + ix1, by1 + iy1, bx1 + ix2, by1 + iy2)
        click_pt = pick_unoccluded_point(screen_input, exclude_rects=excl_screen)
        return {
            "pill_rect": screen_pill,
            "input_rect": screen_input,
            "click_point": click_pt,
            "score": float(found["score"]),
            "stage": stage_name,
        }
    return None


__all__ = [
    "detect_composer_pill_smart",
    "locate_composer_visual_full",
    "estimate_geometric_fallback",
    "pick_unoccluded_point",
]
