"""16-bit SNES 56x56 indexed pixel-art sprites extracted from Variant 2 SD Mecha-Gobot.

Pure-Python zlib+base64 indexed grids (56x56 uint8) for:
- ROBOT_GRID: white SD Gundam Mecha-Gobot with V-fin, cyan forehead sensor, glowing cyan eyes,
  4-color Google chest stripes, yellow chest vents, and armored Gundam boots (x=12..43, y=4..52).
- BIKE_GRID: white 16-bit Google sportbike facing RIGHT when flip_x=False (x=3..52, y=17..52).
- SAUCER_GRID: chrome flying saucer with glass dome, 4 Google rim lamps & cyan antigrav ring (x=5..50, y=9..47).
Strict binary alpha {0, 255} and guaranteed zero #ff00ff (255, 0, 255) pixels across all skins.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from typing import Dict, List, Tuple
import zlib

NATIVE_SIZE = 56
SPRITE_SIZE = 112

SKINS: Dict[str, str] = {
    'google_classic': 'SD Mecha-Gobot (Белый 16-bit)',
    'cyber_carbon': 'Gemini Carbon (Тёмный чиби-титан 16-bit)',
    'retro_g_boy': 'Retro G-Boy (Тёплый ретро 16-bit)',
}
DEFAULT_SKIN = 'google_classic'

IDX_TRANSPARENT = 0
IDX_OUTLINE = 1
IDX_ARMOR_HI = 2
IDX_ARMOR_LIGHT = 3
IDX_ARMOR_MID = 4
IDX_ARMOR_SHAD = 5
IDX_ARMOR_DEEP = 6
IDX_MASK_DARK = 7
IDX_CYAN_CORE = 8
IDX_CYAN_GLOW = 9
IDX_CYAN_DEEP = 10
IDX_G_BLUE = 11
IDX_G_RED = 12
IDX_G_YELLOW = 13
IDX_G_GREEN = 14
IDX_VENT_AMBER = 15
IDX_TIRE_DARK = 16
IDX_TIRE_MID = 17
IDX_DOME_DARK = 18
IDX_DOME_MID = 19
IDX_DOME_HI = 20

SKIN_INDEXED_PALETTES: Dict[str, Tuple[Tuple[int, int, int, int], ...]] = {
    'google_classic': (
        (0, 0, 0, 0), (14, 18, 28, 255), (248, 252, 255, 255), (218, 229, 242, 255),
        (174, 191, 212, 255), (124, 143, 168, 255), (78, 94, 120, 255), (22, 28, 44, 255),
        (226, 252, 255, 255), (74, 218, 252, 255), (34, 138, 196, 255),
        (66, 133, 244, 255), (234, 67, 53, 255), (251, 188, 5, 255), (52, 168, 83, 255),
        (214, 146, 24, 255), (28, 33, 46, 255), (54, 64, 86, 255),
        (36, 68, 92, 255), (64, 118, 148, 255), (116, 178, 206, 255),
    ),
    'cyber_carbon': (
        (0, 0, 0, 0), (12, 15, 24, 255), (134, 152, 196, 255), (86, 100, 142, 255),
        (58, 68, 104, 255), (38, 45, 72, 255), (26, 31, 52, 255), (14, 18, 32, 255),
        (230, 254, 255, 255), (64, 232, 255, 255), (28, 148, 214, 255),
        (66, 133, 244, 255), (234, 67, 53, 255), (251, 188, 5, 255), (52, 168, 83, 255),
        (232, 168, 28, 255), (24, 28, 42, 255), (48, 58, 82, 255),
        (28, 58, 86, 255), (54, 108, 146, 255), (108, 176, 214, 255),
    ),
    'retro_g_boy': (
        (0, 0, 0, 0), (22, 20, 18, 255), (252, 245, 224, 255), (232, 220, 190, 255),
        (196, 180, 148, 255), (152, 136, 106, 255), (106, 92, 70, 255), (24, 34, 30, 255),
        (226, 255, 236, 255), (92, 238, 148, 255), (42, 156, 92, 255),
        (66, 133, 244, 255), (234, 67, 53, 255), (251, 188, 5, 255), (52, 168, 83, 255),
        (218, 124, 32, 255), (32, 32, 38, 255), (62, 62, 72, 255),
        (38, 72, 68, 255), (68, 122, 114, 255), (124, 182, 170, 255),
    ),
}

ROBOT_GRID_B64 = 'eNrllt2u4zAIhA8ykKanm4Ta7/+sO0Oiam/W4dyttJH6n89gmMH9+vpPL5EmuOqAmxMzG6pNL9CPAqkmwHDpc33LuVYtR1VzBbc+uuTn4t5cQeoYz7WbACtuk1m2hoC9v93q2BhMsjVzM29VDOEYjLl6lqeeJRqADZpFPmqcMFhDlk09wkNbDRRDfs2RIvgIwy6LnHm0ZX2sy7Lg6Rl17iD3OLkRvcpZ6PJcGW99LsPL8QLFaN79zc29NaTaB3LoBtoBsN3Gc5FXypNIKiZ1KoUWvGjWA2ByeGCJA19tE1jiwIYQJJaAjcIGPHygkwMieMmMCyRGoZg7pEK5HHhD7cyyleMw7biLM6KnqL3TEq1tOk/UMyDMkP6zl27YJeq6TYsj0KPSP5Alwe/Xvm9opepNUSWcTcCefHf37/H6teFV7yyBTqAk6Z9934OV1D1ulS2ZJrL1i0NJY4+7eDIs15bsAWnvEVjM5xFp2RQxQNQftNG04rSv3A2WC6QtmC+4zt7MuHHegDFPjlVlhpHT9O+d+MQTPd9Z3zdMGSpU25yjgfDaKJjWLQc3xaaT6ZTlRF7ofDoXHCBOtc7KTOKhU5gm2KenbJIzfsM5OilMx8HAAjIi/JCSS79LTMc2MmXhURiaEIGpzXZyMTUSfpZU6RWGkVse93OlSd5t7XGmJena6hx0FPFMi77S4gEoKM44px87Wj4AcWxSABc3Wp0z8w+XGiqAwlOas+XinMOzUBnxVOWHG4NHaIXj3EQVk0vRDK10Qs6j3eXSQeQ6t//w5BzTp2t4yNC6hV5Ibq9L/CGhxG/rKT/73/lvX78Bgjka7Q=='
BIKE_GRID_B64 = 'eNrtleuu4jAMhDGxXSQ4kGz6/s+6M5MCPdCjVffPSisCKiXN58vYSQ+Hz/iMz/j/xmwcuzHr0Xuf590Yqf2geQyw7ws1rICMOX/1vR4LyOiZGx7N3kW7z1l6KSVaa2lvJvHoWMoahRvMehqAcnTcevgGCNKxZHmSxOAlMdWqH0/OES/c5YLJ2RnLAlrMdIb/EeBoIjZAy8AycQItguuQkhySK35CJptgiSrQhMFjAMMnQg79WF4dWq2NDzNx03DPkXSXEYsR58+ruzqcONKoC9ZaV3iUMu7jrVTjCrvwgyscqWwEO6WGOjD4U68Zg0yGCMxnJea3m/sIfxNjczQ9ZlopV+0cly9klm2q+dYvo6HoqaUUzchR9nq+fF2vM1KtFPxU1r1oqFQyemQGfVjqgXnC3e16RWrU1dVTtq5dsFSp3G2Ct5SQ2c/EFoVHb1c7fAfRVKAqGwR8aAsoSmJIoJch6UocgxAAYa5OiZ9oQ5bOKGe2AWyl2hAmnuoYJVSpGSxba0RaitxNOToImtVc7UKrww5TTNWAm+BedQTHbzqt2RrUH2rG5U/Yl1JAKokd/Fr7xmWNlFUGA042wn1wVCubsxYy+uB6jo02CWq5pKshjlOEnMk/FLUlsmr0ae3BRPYY1UEeXCSRnhyzothcYjzZcej1ITACR34x4sj+yuGxTaq8Le3K8z166zo8hsRYZc8j6A4yL3HrZschr8UhoRjqaokqGGqHurVVDgJ5JFCVbx0qReqP7zmjwk177MX0H16OakV5q/veS2aLs91vXvu79/U/Hr8Bxi8pgg=='
SAUCER_GRID_B64 = 'eNrtltuOwyAMRIuwkULapoD//1t3BpLm1m7SfVx1JKpI4WSwsaGXy1dfzXKjPqWkVJl9QJppmZTLadIZAZnArOdAR0jKwrHYScz7JXcKZELEWykr8DhGV3bKORwaVjvbcseGQJRJCRSMQltnLu54C5RUSilnDDyBC0XcEafKqbNSoumvnKt1ssVS4iLe7X6PIlYVrXGtKHA5YBXODcMe67FtoorB2NJMPRIgxKwo2x2IbfMsFCXpvU9PCQQzsBmZ3oBOxaNnYvGcRPgpJUTqfr9nXYfpMK9EsR6VWe2MrDSrxoIzu6vaEnRCru/JEZPrdbIbhmEE4QdOl5VDv9oBbe6VGrHbjaDAR5EorCEsuaAyR7Tm/I2GYtZWHsIqwDLmQvZ+jVMxMVag2xxE2KIpkQjvKnN89dFCzev+gKuWFV0uuYqh1wYJr2rNPVDBQbciUosWlfO6RF0rkB3bGL56zUVrfZceG7WvhXc9HzvUZahTUngqjR9DQt+1YESqeSdw+nS41GxAIhbfN26s7/rIHjeIPdVsYjw+emPsOta0YXR2hphvFqv13eHhwwuQ7dHHj+9NG/UXZlR/FltGdd4UKenmqR1SexpEJl09XYQnyPkgubbu+fP9c/UP9QPary0U'


@lru_cache(maxsize=8)
def decode_base_grid(kind: str) -> Tuple[Tuple[int, ...], ...]:
    b64 = {
        'robot': ROBOT_GRID_B64,
        'bike': BIKE_GRID_B64,
        'saucer': SAUCER_GRID_B64,
    }[kind]
    raw = zlib.decompress(base64.b64decode(b64))
    if len(raw) != NATIVE_SIZE * NATIVE_SIZE:
        raise ValueError(f'Invalid grid byte length {len(raw)} for {kind}')
    return tuple(
        tuple(raw[y * NATIVE_SIZE:(y + 1) * NATIVE_SIZE])
        for y in range(NATIVE_SIZE)
    )


def clone_grid(kind: str) -> List[List[int]]:
    return [list(row) for row in decode_base_grid(kind)]
