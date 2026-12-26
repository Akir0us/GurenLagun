"""Lightweight standalone host shims replacing open-source host BuddyBus & BuddyHouse."""
from __future__ import annotations

from pathlib import Path
import tkinter as tk
from typing import Any, Callable, Dict, Optional, Tuple
from PIL import Image


def squad_slots(primary_monitor: Tuple[int, int, int, int]) -> Dict[str, Tuple[int, int]]:
    """Default bottom-right docking slot for standalone GurenLagun."""
    _ml, _mt, mr, mb = primary_monitor
    return {'guren_lagun': (mr - 180, mb - 190)}


def make_buddy_menu(parent: tk.Misc) -> tk.Menu:
    """Create a dark pixel-styled Tkinter popup menu."""
    return tk.Menu(
        parent, tearoff=0,
        bg='#161a26', fg='#e6edf3',
        activebackground='#2b7fff', activeforeground='#ffffff',
        bd=1, relief='solid', font=('Segoe UI', 9),
    )


def scale_buddy_sprite(img: Image.Image, scale: float) -> Image.Image:
    """Nearest-neighbor sprite scaling preserving crisp pixel edges."""
    sc = max(0.5, min(2.0, float(scale)))
    if abs(sc - 1.0) < 0.01:
        return img
    w = max(1, int(round(img.width * sc)))
    h = max(1, int(round(img.height * sc)))
    return img.resize((w, h), Image.NEAREST)


def apply_control_hide(
    house: Any,
    *,
    on_hide_desktop: Callable[[], None],
    on_hide_docked: Optional[Callable[[], None]] = None,
    bus: Any = None,
    x: int = 0,
    y: int = 0,
    **_kwargs: Any,
) -> None:
    """Hide buddy cleanly in standalone mode (no external dock dependency)."""
    if house is not None and getattr(house, 'inside_house', False) and on_hide_docked:
        on_hide_docked()
        return
    on_hide_desktop()


class BuddyBus:
    """Minimal no-op presence bus for standalone operation (zero cross-process deps)."""

    def __init__(self, buddy_id: str, bus_dir: Optional[Path] = None) -> None:
        self.buddy_id = buddy_id
        self.bus_dir = Path(bus_dir) if bus_dir is not None else None
        self.last_state: Dict[str, Any] = {}

    def publish(self, x: int, y: int, pose: str = 'idle', state: str = 'ok',
                visible: bool = True, force: bool = False, **_kw: Any) -> None:
        self.last_state = {
            'id': self.buddy_id, 'x': int(x), 'y': int(y),
            'pose': pose, 'state': state, 'visible': bool(visible),
        }

    def check_collision(self, x: int, y: int) -> Tuple[Optional[Dict[str, Any]], int]:
        return (None, 0)

    def send_event(self, _peer_id: str, _event: str, **_kw: Any) -> None:
        return None

    def poll_event(self) -> Optional[Dict[str, Any]]:
        return None

    def is_point_in_house(self, _x: int, _y: int) -> bool:
        return False

    def get_house_state(self) -> Optional[Dict[str, Any]]:
        return None

    def find_free_spot(self, x: int, y: int, *_args: Any, **_kw: Any) -> Tuple[int, int]:
        return (int(x), int(y))

    def remove_presence(self) -> None:
        return None


class BuddyHouseClient:
    """Standalone stub for optional dock client (always free-floating on desktop)."""

    def __init__(self, bus: Any, on_enter_hide: Callable[[], None],
                 on_leave_show: Callable[..., None], get_telemetry: Callable[[], Any],
                 **_kw: Any) -> None:
        self.bus = bus
        self.on_enter_hide = on_enter_hide
        self.on_leave_show = on_leave_show
        self.get_telemetry = get_telemetry
        self.inside_house = False
        self.enter_phase: Optional[str] = None

    def is_house_available(self) -> bool:
        return False

    def can_enter(self) -> bool:
        return False

    def enter_house(self, *_a: Any, **_kw: Any) -> bool:
        return False

    def _finish_enter(self, *_a: Any, **_kw: Any) -> None:
        self.inside_house = False

    def leave_house(self, *_a: Any, **_kw: Any) -> None:
        self.inside_house = False

    def force_outside(self) -> bool:
        self.inside_house = False
        return True

    def send_all_to_house(self) -> None:
        return None

    def step(self, *_a: Any, **_kw: Any) -> None:
        return None
