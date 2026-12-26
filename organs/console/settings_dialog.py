"""Settings & Updates dialog for standalone GurenLagun (dark theme, zero telemetry)."""
from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from core import APP_TITLE, __version__
from core.settings import UserSettings, load_settings, save_settings
from core.updater import check_for_updates
from organs.console.logs_dialog import open_logs_window
from organs.console.routing_dialog import open_routing_window
from organs.console.ui_theme import ACC, BG, CARD, FG, MUTED, ROOT_DIR, apply_app_icon, open_folder
from organs.console.update_dialog import show_update_dialog


def open_settings_window(
    parent: tk.Misc,
    *,
    on_saved: Optional[Callable[[UserSettings], None]] = None,
    settings_path: Optional[Path] = None,
) -> tk.Toplevel:
    """Open the Preferences, Updates & Open-Source info window."""
    cur = load_settings(settings_path)
    win = tk.Toplevel(parent)
    win.title(f'{APP_TITLE} — Настройки и обновления')
    win.configure(bg=BG)
    win.resizable(False, False)
    win.attributes('-topmost', True)
    apply_app_icon(win)

    pad = {'padx': 14, 'pady': 4}
    tk.Label(win, text=f'{APP_TITLE} v{__version__}', bg=BG, fg=ACC,
             font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=14, pady=(12, 2))
    tk.Label(win, text='Открытый код (MIT) · локальные настройки без телеметрии',
             bg=BG, fg=MUTED, font=('Segoe UI', 8)).pack(anchor='w', padx=14, pady=(0, 8))

    form = tk.Frame(win, bg=CARD, bd=1, relief='solid')
    form.pack(fill='x', padx=14, pady=4)

    prof_var = tk.StringVar(value=cur.profile)
    mon_var = tk.StringVar(value=cur.monitor_mode)
    avatar_var = tk.BooleanVar(value=cur.avatar_enabled)
    anim_var = tk.BooleanVar(value=cur.animations_enabled)
    tips_var = tk.BooleanVar(value=cur.tooltips_enabled)
    follow_var = tk.BooleanVar(value=cur.follow_ide_typing)
    upd_var = tk.BooleanVar(value=cur.check_updates_on_start)
    repo_var = tk.StringVar(value=cur.github_repo)

    def _row_combo(label: str, var: tk.StringVar, values: tuple[str, ...]) -> None:
        r = tk.Frame(form, bg=CARD)
        r.pack(fill='x', padx=10, pady=4)
        tk.Label(r, text=label, bg=CARD, fg=FG, font=('Segoe UI', 9), width=22, anchor='w').pack(side='left')
        ttk.Combobox(r, textvariable=var, values=values, state='readonly', width=18).pack(side='right')

    def _chk(label: str, var: tk.BooleanVar) -> None:
        tk.Checkbutton(form, text=label, variable=var, bg=CARD, fg=FG,
                       selectcolor=BG, activebackground=CARD, activeforeground=FG,
                       font=('Segoe UI', 9)).pack(anchor='w', padx=10, pady=2)

    _row_combo('Профиль запуска:', prof_var, ('mini_deck', 'full', 'headless'))
    _row_combo('Монитор:', mon_var, ('primary', 'ide', 'left'))
    _chk('Показывать аватар (чувачка)', avatar_var)
    _chk('Анимации и езда за курсором', anim_var)
    _chk('Всплывающие подсказки', tips_var)
    _chk('Следовать за печатью в Antigravity', follow_var)
    _chk('Проверять обновления на GitHub при старте', upd_var)

    rr = tk.Frame(form, bg=CARD)
    rr.pack(fill='x', padx=10, pady=(6, 10))
    tk.Label(rr, text='GitHub репо:', bg=CARD, fg=MUTED, font=('Segoe UI', 9)).pack(side='left')
    tk.Entry(rr, textvariable=repo_var, bg=BG, fg=FG, insertbackground=FG,
             relief='flat', width=26).pack(side='right', padx=(6, 0))

    tools = tk.Frame(win, bg=BG)
    tools.pack(fill='x', padx=14, pady=(6, 2))
    tk.Button(tools, text='🧭 Провайдеры / ЭКО+', command=lambda: open_routing_window(win),
              bg=CARD, fg=ACC, relief='flat', padx=10, pady=4, cursor='hand2').pack(side='left')
    tk.Button(tools, text='📋 Логи Antigravity', command=lambda: open_logs_window(win),
              bg=CARD, fg=FG, relief='flat', padx=10, pady=4, cursor='hand2').pack(side='left', padx=6)

    status_var = tk.StringVar(value='Готово')
    tk.Label(win, textvariable=status_var, bg=BG, fg=MUTED, font=('Segoe UI', 8),
             wraplength=340, justify='left').pack(anchor='w', **pad)

    def _on_check_updates() -> None:
        status_var.set('Проверяю GitHub Releases...')
        def _worker() -> None:
            res = check_for_updates(repo=repo_var.get())
            def _ui() -> None:
                if not win.winfo_exists():
                    return
                if res.get('update_available'):
                    status_var.set(f"Доступна {res['latest_version']} (текущая {res['current_version']})")
                    show_update_dialog(win, res, settings_path=settings_path)
                elif res.get('ok'):
                    status_var.set(f"Актуальная версия: {res['current_version']}")
                else:
                    status_var.set(f"Не удалось проверить: {res.get('error', 'нет связи')}")
            win.after(0, _ui)
        threading.Thread(target=_worker, daemon=True).start()

    def _on_save() -> None:
        new_s = UserSettings(
            profile=prof_var.get(),
            avatar_enabled=bool(avatar_var.get()),
            animations_enabled=bool(anim_var.get()),
            tooltips_enabled=bool(tips_var.get()),
            follow_ide_typing=bool(follow_var.get()),
            monitor_mode=mon_var.get(),
            check_updates_on_start=bool(upd_var.get()),
            github_repo=repo_var.get().strip(),
            skipped_version=cur.skipped_version,
            auto_compact=cur.auto_compact,
            auto_relay=cur.auto_relay,
        )
        save_settings(new_s, settings_path)
        status_var.set('Сохранено: data/settings.json.')
        if on_saved:
            on_saved(new_s)

    btns = tk.Frame(win, bg=BG)
    btns.pack(fill='x', padx=14, pady=(4, 12))
    tk.Button(btns, text='Обновления', command=_on_check_updates, bg=CARD, fg=ACC,
              relief='flat', padx=10, pady=4).pack(side='left')
    tk.Button(btns, text='Исходники', command=lambda: open_folder(ROOT_DIR),
              bg=CARD, fg=FG, relief='flat', padx=10, pady=4).pack(side='left', padx=6)
    tk.Button(btns, text='Сохранить', command=_on_save, bg=ACC, fg='#0b1020',
              font=('Segoe UI', 9, 'bold'), relief='flat', padx=12, pady=4).pack(side='right')
    return win
