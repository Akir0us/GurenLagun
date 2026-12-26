"""Update notification popup for GurenLagun (read-only GitHub Releases, preserves old releases)."""
from __future__ import annotations

from pathlib import Path
import tkinter as tk
from typing import Any, Dict, Optional

from core import APP_TITLE, __version__
from core.settings import load_settings, save_settings
from core.updater import open_release_page
from organs.console.ui_theme import ACC, BG, CARD, FG, GREEN, MUTED, apply_app_icon


def show_update_dialog(
    parent: tk.Misc,
    info: Dict[str, Any],
    *,
    settings_path: Optional[Path] = None,
) -> Optional[tk.Toplevel]:
    """Show a non-intrusive popup when a newer GitHub release is available."""
    latest = str(info.get('latest_version') or '').strip()
    if not latest or not info.get('update_available'):
        return None
    cur = load_settings(settings_path)
    release_url = str(info.get('release_url') or '')
    releases_url = str(info.get('releases_url') or release_url)
    notes = str(info.get('notes') or 'Подробности изменений опубликованы на странице релиза.').strip()

    win = tk.Toplevel(parent)
    win.title(f'{APP_TITLE} — Доступно обновление {latest}')
    win.configure(bg=BG)
    win.resizable(False, False)
    win.attributes('-topmost', True)
    apply_app_icon(win)

    tk.Label(win, text=f'Доступна новая версия {latest}', bg=BG, fg=GREEN,
             font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=16, pady=(14, 2))
    tk.Label(win, text=f'Текущая: v{__version__} · Старые релизы остаются в архиве GitHub Releases.',
             bg=BG, fg=MUTED, font=('Segoe UI', 8)).pack(anchor='w', padx=16, pady=(0, 8))

    box = tk.Frame(win, bg=CARD, bd=1, relief='solid')
    box.pack(fill='both', expand=True, padx=16, pady=4)
    txt = tk.Text(box, height=7, width=48, bg=CARD, fg=FG, relief='flat',
                  font=('Segoe UI', 9), wrap='word', padx=8, pady=6)
    txt.insert('1.0', notes)
    txt.configure(state='disabled')
    txt.pack(fill='both', expand=True)

    def _skip() -> None:
        cur.skipped_version = latest
        save_settings(cur, settings_path)
        win.destroy()

    btns = tk.Frame(win, bg=BG)
    btns.pack(fill='x', padx=16, pady=(10, 14))
    tk.Button(btns, text='Открыть релиз', bg=ACC, fg='#0b1020', font=('Segoe UI', 9, 'bold'),
              relief='flat', padx=12, pady=5, cursor='hand2',
              command=lambda: open_release_page(release_url)).pack(side='left')
    tk.Button(btns, text='Все релизы', bg=CARD, fg=FG, font=('Segoe UI', 9),
              relief='flat', padx=10, pady=5, cursor='hand2',
              command=lambda: open_release_page(releases_url)).pack(side='left', padx=6)
    tk.Button(btns, text='Пропустить эту', bg=CARD, fg=MUTED, font=('Segoe UI', 8),
              relief='flat', padx=8, pady=5, cursor='hand2',
              command=_skip).pack(side='right')
    return win
