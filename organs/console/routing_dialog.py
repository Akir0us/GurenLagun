"""Visual 5-gear routing & 1-click provider connection hub ('ЭКО+ / Иерархия моделей')."""
from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from typing import Optional

from core import APP_TITLE
from core.providers import load_env_config, save_env_config, test_ollama, test_openrouter
from core.updater import open_release_page
from organs.console.ui_theme import ACC, BG, CARD, FG, GREEN, MUTED, PURPLE, YELLOW, apply_app_icon

GEAR_ROWS = (
    ('5 · МАКС', ACC, '100% одна старшая модель (SOLO-MAX + ОТК-MAX) — без субагентов.'),
    ('4 · ГИБРИД', YELLOW, 'Старшая модель на кодинг/науку/приёмку + локальные скрипты Python.'),
    ('3 · ЭКО+', PURPLE, 'Иерархия: Ollama (локально) → OpenRouter :free → Gemini/OpenAI флагман.'),
    ('2 · НОРМ', '#38bdf8', 'Штатный режим сбалансированной экономии и авто-выбора.'),
    ('1 · ДЕШЁВЫЙ', GREEN, 'Быстрая лёгкая модель и локальные расчёты с минимумом токенов.'),
)


def open_routing_window(parent: tk.Misc, *, env_path: Optional[Path] = None) -> tk.Toplevel:
    """Open visual model hierarchy & 1-click browser-assisted provider onboarding window."""
    env = load_env_config(env_path)
    win = tk.Toplevel(parent)
    win.title(f'{APP_TITLE} — Иерархия моделей и провайдеры (ЭКО+)')
    win.configure(bg=BG)
    win.resizable(False, False)
    win.attributes('-topmost', True)
    apply_app_icon(win)

    tk.Label(win, text='Иерархия моделей · ЭКО+ и провайдеры', bg=BG, fg=ACC,
             font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=14, pady=(12, 2))
    tk.Label(win, text='Ключи хранятся только локально в .env (не попадают в Git). Вход в аккаунты — на официальных сайтах.',
             bg=BG, fg=MUTED, font=('Segoe UI', 8)).pack(anchor='w', padx=14, pady=(0, 8))

    hframe = tk.LabelFrame(win, text=' Карта 5 передач (сверху — мощнее, ниже — экономнее) ',
                           bg=CARD, fg=ACC, font=('Segoe UI', 8, 'bold'), bd=1, relief='solid')
    hframe.pack(fill='x', padx=14, pady=4)
    for title, color, desc in GEAR_ROWS:
        r = tk.Frame(hframe, bg=CARD)
        r.pack(fill='x', padx=8, pady=2)
        tk.Label(r, text=title, bg=CARD, fg=color, font=('Segoe UI', 8, 'bold'), width=11, anchor='w').pack(side='left')
        tk.Label(r, text=desc, bg=CARD, fg=FG, font=('Segoe UI', 8), anchor='w').pack(side='left', padx=4)

    pframe = tk.LabelFrame(win, text=' Подключение в 1 клик (браузер → ключ в локальный .env) ',
                           bg=CARD, fg=ACC, font=('Segoe UI', 8, 'bold'), bd=1, relief='solid')
    pframe.pack(fill='x', padx=14, pady=6)

    vars_map = {
        'OPENROUTER_API_KEY': tk.StringVar(value=env['OPENROUTER_API_KEY']),
        'GEMINI_API_KEY': tk.StringVar(value=env['GEMINI_API_KEY']),
        'OLLAMA_HOST': tk.StringVar(value=env['OLLAMA_HOST']),
        'OLLAMA_MODEL': tk.StringVar(value=env['OLLAMA_MODEL']),
        'OPENAI_API_KEY': tk.StringVar(value=env['OPENAI_API_KEY']),
    }
    status_var = tk.StringVar(value='Выберите провайдер, нажмите «Открыть» и вставьте ключ — или проверьте Ollama.')

    def _set_status(msg: str) -> None:
        if win.winfo_exists():
            win.after(0, lambda: status_var.set(msg) if win.winfo_exists() else None)

    def _card(title: str, note: str, key: str, url: str, btn_lbl: str, secret: bool = True, extra=None) -> None:
        box = tk.Frame(pframe, bg='#141a2a', bd=1, relief='solid')
        box.pack(fill='x', padx=8, pady=4)
        top = tk.Frame(box, bg='#141a2a')
        top.pack(fill='x', padx=8, pady=(5, 2))
        tk.Label(top, text=title, bg='#141a2a', fg=FG, font=('Segoe UI', 9, 'bold')).pack(side='left')
        tk.Label(top, text=note, bg='#141a2a', fg=MUTED, font=('Segoe UI', 7)).pack(side='left', padx=8)
        tk.Button(top, text=btn_lbl, bg=CARD, fg=ACC, relief='flat', font=('Segoe UI', 7, 'bold'),
                  padx=8, pady=2, cursor='hand2', command=lambda u=url: open_release_page(u)).pack(side='right')
        row = tk.Frame(box, bg='#141a2a')
        row.pack(fill='x', padx=8, pady=(0, 6))
        tk.Entry(row, textvariable=vars_map[key], show='*' if secret else '', bg=BG, fg=FG,
                 insertbackground=FG, relief='flat', width=44).pack(side='left', fill='x', expand=True)
        if extra:
            extra(row)

    def _or_test(row: tk.Frame) -> None:
        tk.Button(row, text='Тест', bg=CARD, fg=GREEN, relief='flat', font=('Segoe UI', 8), padx=8,
                  command=lambda: threading.Thread(target=lambda: _set_status(
                      f"OpenRouter: OK ({(r := test_openrouter(vars_map['OPENROUTER_API_KEY'].get())).get('label', 'valid')})"
                      if r.get('ok') else f"OpenRouter: {r.get('error', 'ошибка')}"
                  ), daemon=True).start()).pack(side='right', padx=(6, 0))

    def _ol_test(row: tk.Frame) -> None:
        tk.Button(row, text='Сканировать', bg=CARD, fg=GREEN, relief='flat', font=('Segoe UI', 8), padx=8,
                  command=lambda: threading.Thread(target=lambda: _set_status(
                      f"Ollama: OK · модели: {', '.join((r := test_ollama(vars_map['OLLAMA_HOST'].get())).get('models', [])[:4]) or 'нет'}"
                      if r.get('ok') else f"Ollama: {r.get('error', 'не запущена')}"
                  ), daemon=True).start()).pack(side='right', padx=(6, 0))

    _card('OpenRouter (free + флагманы)', 'Оптимально для ЭКО+', 'OPENROUTER_API_KEY',
          'https://openrouter.ai/keys', 'Открыть ключи ↗', True, _or_test)
    _card('Google Gemini (AI Studio)', 'Флагман / быстрая', 'GEMINI_API_KEY',
          'https://aistudio.google.com/apikey', 'Открыть AI Studio ↗', True)
    _card('Ollama (локально, 0 ₽)', 'На твоей видеокарте', 'OLLAMA_HOST',
          'https://ollama.com/download', 'Скачать Ollama ↗', False, _ol_test)
    _card('OpenAI / Codex (Roadmap)', 'Задел под будущий релиз', 'OPENAI_API_KEY',
          'https://platform.openai.com/api-keys', 'Открыть OpenAI ↗', True)

    tk.Label(win, textvariable=status_var, bg=BG, fg=MUTED, font=('Segoe UI', 8),
             wraplength=520, justify='left').pack(anchor='w', padx=14, pady=4)

    def _save() -> None:
        save_env_config({k: v.get() for k, v in vars_map.items()}, env_path)
        status_var.set('Сохранено в локальный .env (остальные переменные не затронуты).')

    btns = tk.Frame(win, bg=BG)
    btns.pack(fill='x', padx=14, pady=(4, 12))
    tk.Button(btns, text='Документация Codex ↗', bg=CARD, fg=MUTED, relief='flat', padx=10, pady=4,
              command=lambda: open_release_page('https://developers.openai.com/codex')).pack(side='left')
    tk.Button(btns, text='Сохранить в .env', bg=ACC, fg='#0b1020', font=('Segoe UI', 9, 'bold'),
              relief='flat', padx=12, pady=4, cursor='hand2', command=_save).pack(side='right')
    return win
