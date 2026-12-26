"""Persistent local user settings for GurenLagun (stored in gitignored data/settings.json)."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Dict, Optional

from core import APP_REPO_DEFAULT

ROOT_DIR = Path(__file__).resolve().parents[1]
SETTINGS_FILE_DEFAULT = ROOT_DIR / 'data' / 'settings.json'


@dataclass
class UserSettings:
    """User-editable preferences exposed via the Settings GUI & CLI."""

    profile: str = 'mini_deck'
    avatar_enabled: bool = False
    animations_enabled: bool = False
    tooltips_enabled: bool = True
    follow_ide_typing: bool = False
    monitor_mode: str = 'primary'  # 'primary' | 'ide' | 'left'
    check_updates_on_start: bool = True
    github_repo: str = APP_REPO_DEFAULT
    skipped_version: str = ''
    auto_compact: bool = True
    auto_relay: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_settings(path: Optional[Path] = None) -> UserSettings:
    """Load settings from JSON, falling back safely to defaults on missing/invalid file."""
    target = Path(path) if path else SETTINGS_FILE_DEFAULT
    defaults = UserSettings().to_dict()
    if target.is_file():
        try:
            raw = json.loads(target.read_text(encoding='utf-8'))
            if isinstance(raw, dict):
                for k in defaults:
                    if k in raw:
                        defaults[k] = raw[k]
        except Exception:
            pass
    if defaults['profile'] not in ('full', 'mini_deck', 'headless'):
        defaults['profile'] = 'mini_deck'
    if defaults['monitor_mode'] not in ('primary', 'ide', 'left'):
        defaults['monitor_mode'] = 'primary'
    defaults['skipped_version'] = str(defaults.get('skipped_version') or '')
    return UserSettings(**defaults)


def save_settings(settings: UserSettings, path: Optional[Path] = None) -> Path:
    """Persist settings atomically to local JSON (never committed to Git)."""
    target = Path(path) if path else SETTINGS_FILE_DEFAULT
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(settings.to_dict(), ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(target)
    return target
