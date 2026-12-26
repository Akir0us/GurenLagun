"""Shared dark UI palette and buddy-head icon helper for GurenLagun dialogs."""
from __future__ import annotations

import os
from pathlib import Path
import tkinter as tk

from core import get_app_dir, get_resource_dir

ROOT_DIR = get_app_dir()
RES_DIR = get_resource_dir()
ICON_ICO = (ROOT_DIR / 'assets' / 'icon.ico') if (ROOT_DIR / 'assets' / 'icon.ico').is_file() else (RES_DIR / 'assets' / 'icon.ico')
ICON_PNG = (ROOT_DIR / 'assets' / 'icon.png') if (ROOT_DIR / 'assets' / 'icon.png').is_file() else (RES_DIR / 'assets' / 'icon.png')

BG = '#121622'
FG = '#e6edf3'
CARD = '#1b2133'
ACC = '#38bdf8'
GREEN = '#34d399'
YELLOW = '#fbbc05'
PURPLE = '#a855f7'
RED = '#f87171'
MUTED = '#94a3b8'


def apply_app_icon(win: tk.Misc) -> None:
    """Attach the buddy-head icon to a Tk/Toplevel window when available."""
    try:
        if os.name == 'nt' and ICON_ICO.is_file():
            win.iconbitmap(default=str(ICON_ICO))
            return
    except Exception:
        pass
    try:
        if ICON_PNG.is_file():
            img = tk.PhotoImage(file=str(ICON_PNG))
            win.iconphoto(True, img)
            setattr(win, '_guren_icon_ref', img)
    except Exception:
        pass


def open_folder(path: Path) -> None:
    """Open a local folder in the OS file manager safely."""
    try:
        if os.name == 'nt':
            os.startfile(str(path))
    except Exception:
        pass
