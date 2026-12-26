"""Live logs & Antigravity connection diagnostics window for GurenLagun."""
from __future__ import annotations

from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional

from core import APP_TITLE, __version__, get_app_dir
from core.settings import load_settings
from organs.console.ui_theme import ACC, BG, CARD, FG, GREEN, MUTED, RED, apply_app_icon
from organs.ide_bridge.agy_window_bridge import find_antigravity_window

ROOT_DIR = get_app_dir()
LOG_FILE_DEFAULT = ROOT_DIR / 'data' / 'guren_lagun.log'


def read_log_tail(log_path: Path, max_lines: int = 250) -> str:
    """Read last N lines of the GurenLagun log file safely."""
    if not log_path.is_file():
        return '(Лог пока пуст — события появятся после запуска пульта или отправки команд.)'
    try:
        lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
        return '\n'.join(lines[-max_lines:]) if lines else '(Лог пуст.)'
    except Exception as exc:
        return f'(Не удалось прочитать лог: {exc})'


def open_logs_window(parent: tk.Misc, *, log_path: Optional[Path] = None) -> tk.Toplevel:
    """Open live logs, Antigravity connection status, copy, and export-to-file window."""
    target = Path(log_path) if log_path else LOG_FILE_DEFAULT
    win = tk.Toplevel(parent)
    win.title(f'{APP_TITLE} — Логи и диагностика')
    win.configure(bg=BG)
    win.geometry('640x430')
    win.minsize(500, 320)
    win.attributes('-topmost', True)
    apply_app_icon(win)

    top = tk.Frame(win, bg=CARD, bd=1, relief='solid')
    top.pack(fill='x', padx=12, pady=(10, 6))
    status_lbl = tk.Label(top, text='Проверка подключения к Antigravity...', bg=CARD, fg=FG,
                          font=('Segoe UI', 9, 'bold'), anchor='w')
    status_lbl.pack(fill='x', padx=10, pady=(6, 2))
    meta_lbl = tk.Label(top, text='', bg=CARD, fg=MUTED, font=('Segoe UI', 8), anchor='w')
    meta_lbl.pack(fill='x', padx=10, pady=(0, 6))

    body = tk.Frame(win, bg=CARD, bd=1, relief='solid')
    body.pack(fill='both', expand=True, padx=12, pady=4)
    scroll = tk.Scrollbar(body)
    scroll.pack(side='right', fill='y')
    text = tk.Text(body, bg='#0d111b', fg='#d6deeb', insertbackground=FG, relief='flat',
                   font=('Consolas', 9), wrap='word', yscrollcommand=scroll.set, padx=8, pady=6)
    text.pack(fill='both', expand=True)
    scroll.configure(command=text.yview)

    auto_var = tk.BooleanVar(value=True)
    last_raw = {'val': ''}

    def _refresh(force: bool = False) -> None:
        if not win.winfo_exists():
            return
        try:
            hwnd, rect, fg = find_antigravity_window()
        except Exception:
            hwnd, rect, fg = (0, None, False)
        if hwnd:
            status_lbl.configure(text=f'● Antigravity подключён (hwnd={hwnd}, active={fg})', fg=GREEN)
            rect_txt = str(rect) if rect else '—'
        else:
            status_lbl.configure(text='○ Antigravity не найден (открой окно Antigravity)', fg=RED)
            rect_txt = '—'
        s = load_settings()
        meta_lbl.configure(
            text=f'{APP_TITLE} v{__version__} · профиль={s.profile} · монитор={s.monitor_mode} · rect={rect_txt} · {target.name}'
        )
        raw = read_log_tail(target)
        if force or raw != last_raw['val']:
            last_raw['val'] = raw
            text.configure(state='normal')
            text.delete('1.0', 'end')
            text.insert('1.0', raw)
            text.see('end')
            text.configure(state='disabled')

    def _tick() -> None:
        if not win.winfo_exists():
            return
        if auto_var.get():
            _refresh()
        win.after(2000, _tick)

    def _save_as() -> None:
        stamp = time.strftime('%Y%m%d_%H%M%S')
        dst = filedialog.asksaveasfilename(
            parent=win,
            title='Сохранить лог GurenLagun',
            defaultextension='.txt',
            initialfile=f'guren_lagun_log_{stamp}.txt',
            filetypes=[('Text / Log', '*.txt *.log'), ('All files', '*.*')],
        )
        if not dst:
            return
        try:
            header = f'{status_lbl.cget("text")}\n{meta_lbl.cget("text")}\n---\n'
            Path(dst).write_text(header + read_log_tail(target, max_lines=2000) + '\n', encoding='utf-8')
            messagebox.showinfo('Сохранено', f'Лог сохранён:\n{dst}', parent=win)
        except Exception as exc:
            messagebox.showerror('Ошибка', f'Не удалось сохранить лог:\n{exc}', parent=win)

    def _copy() -> None:
        win.clipboard_clear()
        win.clipboard_append(f'{status_lbl.cget("text")}\n{meta_lbl.cget("text")}\n\n{read_log_tail(target, 500)}')

    def _clear() -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('', encoding='utf-8')
        _refresh(force=True)

    btns = tk.Frame(win, bg=BG)
    btns.pack(fill='x', padx=12, pady=(6, 10))
    tk.Button(btns, text='Обновить', command=lambda: _refresh(True), bg=CARD, fg=ACC,
              relief='flat', padx=10, pady=4, cursor='hand2').pack(side='left')
    tk.Button(btns, text='Копировать', command=_copy, bg=CARD, fg=FG,
              relief='flat', padx=10, pady=4, cursor='hand2').pack(side='left', padx=5)
    tk.Button(btns, text='Очистить', command=_clear, bg=CARD, fg=MUTED,
              relief='flat', padx=10, pady=4, cursor='hand2').pack(side='left')
    tk.Checkbutton(btns, text='Авто (2с)', variable=auto_var, bg=BG, fg=MUTED,
                   selectcolor=CARD, activebackground=BG, activeforeground=FG,
                   font=('Segoe UI', 8)).pack(side='left', padx=10)
    tk.Button(btns, text='Сохранить лог…', command=_save_as, bg=ACC, fg='#0b1020',
              font=('Segoe UI', 9, 'bold'), relief='flat', padx=12, pady=4, cursor='hand2').pack(side='right')

    _refresh(force=True)
    _tick()
    return win
