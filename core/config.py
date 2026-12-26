"""Organ contracts and profile configuration for standalone GurenLagun."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Any, Dict, Protocol

from core import get_resource_dir

ROOT_DIR = get_resource_dir()
PROFILES_DIR = ROOT_DIR / 'profiles'


class Organ(Protocol):
    """Minimal contract shared by every pluggable GurenLagun organ."""

    name: str

    def status(self) -> Dict[str, Any]: ...


@dataclass
class BuildProfile:
    """Feature flags allowing flexible assembly without touching organ code."""

    name: str = 'full'
    avatar_enabled: bool = True
    animations_enabled: bool = True
    console_enabled: bool = True
    ide_bridge_enabled: bool = True
    autopilot_enabled: bool = True
    host_link_enabled: bool = False
    follow_ide_typing: bool = True
    tooltips_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


BUILTIN_PROFILES: Dict[str, BuildProfile] = {
    'full': BuildProfile(name='full'),
    'mini_deck': BuildProfile(
        name='mini_deck',
        avatar_enabled=False,
        animations_enabled=False,
        console_enabled=True,
        ide_bridge_enabled=True,
        autopilot_enabled=True,
        host_link_enabled=False,
        follow_ide_typing=False,
        tooltips_enabled=True,
    ),
    'headless': BuildProfile(
        name='headless',
        avatar_enabled=False,
        animations_enabled=False,
        console_enabled=False,
        ide_bridge_enabled=True,
        autopilot_enabled=True,
        host_link_enabled=False,
        follow_ide_typing=False,
        tooltips_enabled=False,
    ),
}


def load_profile(name: str = 'full', *, override: Dict[str, Any] | None = None) -> BuildProfile:
    """Load profile from profiles/<name>.json (falling back to BUILTIN_PROFILES) with CLI overrides."""
    safe_name = str(name or 'full').strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{1,32}', safe_name):
        safe_name = 'full'
    base = BUILTIN_PROFILES.get(safe_name, BuildProfile(name=safe_name))
    data = base.to_dict()
    pfile = (PROFILES_DIR / f'{safe_name}.json').resolve()
    try:
        pfile.relative_to(PROFILES_DIR.resolve())
    except ValueError:
        pfile = None
    if pfile is not None and pfile.is_file():
        loaded = json.loads(pfile.read_text(encoding='utf-8'))
        for k, v in loaded.items():
            if k in data:
                data[k] = v
    if override:
        for k, v in override.items():
            if v is not None and k in data:
                data[k] = v
    data['name'] = safe_name
    return BuildProfile(**data)
