"""Unified standalone menu / control hub for GurenLagun (zero proprietary deps)."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import threading
import tkinter as tk
from typing import Callable, Optional

from core import APP_TITLE, __version__, get_app_dir
from core.settings import load_settings
from core.updater import check_for_updates, open_release_page
from organs.console.logs_dialog import open_logs_window
from organs.console.routing_dialog import open_routing_window
from organs.console.settings_dialog import open_settings_window
from organs.console.ui_theme import ACC, BG, CARD, FG, MUTED, apply_app_icon, open_folder
from organs.console.update_dialog import show_update_dialog

ROOT_DIR = get_app_dir()


def _source_dir() -> Path:
    src_open = ROOT_DIR / 'source_open'
    return src_open if src_open.is_dir() else ROOT_DIR


def _spawn_profile(profile: str) -> None:
    exe = ROOT_DIR / 'GurenLagun.exe'
    if exe.is_file() and getattr(sys, 'frozen', False):
        subprocess.Popen([str(exe), '--profile', profile], cwd=str(ROOT_DIR))
    else:
        subprocess.Popen([sys.executable, str(ROOT_DIR / 'run.py'), '--profile', profile], cwd=str(ROOT_DIR))


def build_context_menu(
    parent: tk.Misc,
    *,
    on_open_settings: Optional[Callable[[], None]] = None,
    on_quit: Optional[Callable[[], None]] = None,
) -> tk.Menu:
    """Reusable right-click menu shared by mini_deck, full buddy, and tray."""
    m = tk.Menu(parent, tearoff=0, bg=CARD, fg=FG, activebackground=ACC, activeforeground='#0b1020', bd=1)
    m.add_command(label=f'{APP_TITLE} v{__version__}', state='disabled')
    m.add_separator()
    m.add_command(label='Иерархия и провайдеры (ЭКО+)…', command=lambda: open_routing_window(parent))
    m.add_command(label='Логи и подключение к Antigravity…', command=lambda: open_logs_window(parent))
    m.add_command(label='Настройки и обновления…', command=on_open_settings or (lambda: open_settings_window(parent)))
    m.add_command(label='Открыть папку с исходным кодом', command=lambda: open_folder(_source_dir()))
    m.add_command(label='Открыть GitHub', command=lambda: open_release_page(f'https://github.com/{load_settings().github_repo}'))
    m.add_separator()
    m.add_command(label='Выход', command=on_quit or parent.quit)
    return m


def run_launcher_menu() -> int:
    """Show compact open-source launcher hub (Full / Mini-Deck / Routing / Logs / Settings / Updates)."""
    settings = load_settings()
    root = tk.Tk()
    root.title(f'{APP_TITLE} — Меню')
    root.configure(bg=BG)
    root.resizable(False, False)
    apply_app_icon(root)

    tk.Label(root, text=APP_TITLE, bg=BG, fg=ACC, font=('Segoe UI', 14, 'bold')).pack(padx=24, pady=(16, 2))
    tk.Label(root, text=f'v{__version__} · Open-Source (MIT) · автономный пульт Antigravity',
             bg=BG, fg=MUTED, font=('Segoe UI', 8)).pack(padx=24, pady=(0, 12))

    info = tk.StringVar(value=f'Текущий профиль: {settings.profile} · монитор: {settings.monitor_mode}')

    def _launch(prof: str) -> None:
        _spawn_profile(prof)
        root.destroy()

    def _check_upd() -> None:
        info.set('Проверяю GitHub Releases...')

        def _worker() -> None:
            res = check_for_updates(settings.github_repo)

            def _ui() -> None:
                if not root.winfo_exists():
                    return
                if res.get('update_available'):
                    info.set(f"Доступна новая версия {res['latest_version']}!")
                    show_update_dialog(root, res)
                elif res.get('ok'):
                    info.set(f"Актуально: v{res['current_version']}")
                else:
                    info.set(f"Обновления: {res.get('error', 'офлайн')}")
            root.after(0, _ui)
        threading.Thread(target=_worker, daemon=True).start()

    frame = tk.Frame(root, bg=BG)
    frame.pack(fill='x', padx=22, pady=4)
    for label, cmd, primary in (
        ('▶ Запустить только пульт (Mini-Deck)', lambda: _launch('mini_deck'), True),
        ('▶ Запустить с аватаром (Full)', lambda: _launch('full'), False),
        ('🧭 Иерархия моделей и провайдеры (ЭКО+)', lambda: open_routing_window(root), False),
        ('📋 Логи и подключение к Antigravity', lambda: open_logs_window(root), False),
        ('⚙ Настройки', lambda: open_settings_window(root), False),
        ('↻ Проверить обновления', _check_upd, False),
        ('📂 Открыть исходный код', lambda: open_folder(_source_dir()), False),
    ):
        tk.Button(
            frame, text=label, command=cmd,
            bg=ACC if primary else CARD, fg='#0b1020' if primary else FG,
            font=('Segoe UI', 9, 'bold' if primary else 'normal'),
            relief='flat', anchor='w', padx=12, pady=6, cursor='hand2',
        ).pack(fill='x', pady=3)

    tk.Label(root, textvariable=info, bg=BG, fg=MUTED, font=('Segoe UI', 8)).pack(padx=22, pady=(8, 12))
    root.mainloop()
    return 0
