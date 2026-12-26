"""Standalone GurenLagun core skeleton (single-process, modular organs, open-source)."""
from __future__ import annotations

from pathlib import Path
import sys

APP_ID = 'guren_lagun'
APP_TITLE = 'GurenLagun'
APP_REPO_DEFAULT = 'Akir0us/GurenLagun'
MUTEX_NAME = r'Local\GUREN_LAGUN_BUDDY'
__version__ = '0.3.0'


def get_app_dir() -> Path:
    """Return writable install/repo root (exe folder when frozen, repo root otherwise)."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def get_resource_dir() -> Path:
    """Return read-only bundled resource root (_MEIPASS when frozen, repo root otherwise)."""
    if getattr(sys, 'frozen', False):
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]
