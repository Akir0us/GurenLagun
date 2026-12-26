"""Hi-Bit 8-bit Floating Callout Footnote Tooltips with Hover Rise & Auto-Hide for MOTO-DECK.

Renders crisp notched pixel-art callout balloons (`WS_EX_NOACTIVATE`) that smoothly rise up above
`AntigravityQuickBar` on button hover and auto-hide after 3.4s or when the cursor leaves.
"""
from __future__ import annotations

import ctypes
from functools import lru_cache
import os
import textwrap
import tkinter as tk
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageTk

from organs.avatar.buddy_sprites import render_buddy_image
from organs.ide_bridge.agy_window_bridge import GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, apply_noactivate_exstyle
from organs.console.quick_bar_art import OUTLINE, _cropped_buddy, _hex_rgb, _load_ui_font, _mix, _notched_rect

WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020


def _apply_clickthrough_exstyle(tk_win: tk.Toplevel) -> None:
    """Make layered callout tooltip 100% mouse-transparent & non-activating on Win32."""
    apply_noactivate_exstyle(tk_win)
    if os.name != 'nt':
        return
    try:
        u32 = ctypes.windll.user32
        hwnd = int(tk_win.winfo_id())
        root_hwnd = int(u32.GetParent(hwnd) or hwnd)
        get_long = getattr(u32, 'GetWindowLongPtrW', u32.GetWindowLongW)
        set_long = getattr(u32, 'SetWindowLongPtrW', u32.SetWindowLongW)
        cur = int(get_long(root_hwnd, GWL_EXSTYLE))
        set_long(
            root_hwnd, GWL_EXSTYLE,
            cur | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST,
        )
    except Exception:
        pass

TRANSPARENT_KEY = '#ff00ff'
TRANSPARENT_RGBA = (255, 0, 255, 255)

# key -> (header_title, badge_tag, buddy_role, accent_hex, explanation_text)
BUTTON_TOOLTIPS: Dict[str, Tuple[str, str, str, str, str]] = {
    'fuel': (
        'ПАМЯТЬ ЧАТА', '0 ТОК.', 'boost', '#34A853',
        'Заполнение контекста до порога и активный режим. За шапку панель можно перетащить.',
    ),
    'auto_compact': (
        'АВТО-СЖАТИЕ [АВТО]', 'АВАРИЙКА', 'compact', '#34A853',
        'Авто-сжатие у 125k: когда включено, мягко мигает аварийка поворотников с затуханием.',
    ),
    'autopilot': (
        'АВТО-ЧАТ [ПИЛОТ]', 'СВЕТ+ЧАТ', 'rom', '#22d3ee',
        'Дельта-курс автоперехода в новый чистый чат (/compact-rom у 125k): при ВКЛ загорается вся приборная доска и панелька.',
    ),
    'visor_gauge': (
        'ВИЗОР ПАМЯТИ K.I.T.T.', '0 ТОК.', 'boost', '#38bdf8',
        'Шкала контекста до красной зоны (145k) в стиле приборки 80-х. Потяни за визор или край корпуса, чтобы перетащить пульт.',
    ),
    'turn_left': (
        'ПОВОРОТНИК ◄', 'ДЕКОР', 'boost', '#34A853',
        'Тактильный левый указатель поворота 80-х: мигает по клику и при подъезде/отъезде Гобота.',
    ),
    'turn_right': (
        'ПОВОРОТНИК ►', 'ДЕКОР', 'boost', '#34A853',
        'Тактильный правый указатель поворота 80-х: мигает по клику и при подъезде/отъезде Гобота.',
    ),
    'headlight': (
        'СВЕТ ПРИБОРКИ', 'ДЕКОР', 'boost', '#38bdf8',
        'Включает яркую ночную подсветку приборки, рамки и шкалы телеметрии K.I.T.T.',
    ),
    'horn': (
        'ГУДОК (КЛАКСОН)', 'ПИНОК ИИ', 'boost', '#FBBC05',
        '1 клик — короткий «Бип-бип!»: посылает толкательный импульс в чат, чтобы ИИ проверил статус и сделал следующий шаг без пауз.',
    ),
    'turbo_banana': (
        'TURBO BANANA', 'NANO', 'design', '#FBBC05',
        'Разблокирует генератор Nano Banana на любой передаче (1..5) и вставляет префикс в поле ввода без авто-Enter.',
    ),
    'gear_1': (
        '1 · ДЕШЁВЫЙ', '0 ТОК.', 'eco', '#34A853',
        'L0_CPU + быстрая модель для простых бытовых и ТГ-запросов с минимальным расходом токенов.',
    ),
    'gear_2': (
        '2 · НОРМ', '0 ТОК.', 'eco', '#38BDF8',
        'Штатный рабочий режим eco-agents без ручных блокировок (0 токенов).',
    ),
    'gear_3': (
        '3 · ЭКО+', '0 ТОК.', 'eco', '#A855F7',
        'Гибридный профиль экономии и разгрузки (бесплатный пул / offload, 0 токенов).',
    ),
    'gear_4': (
        '4 · ГИБРИД', '0 ТОК.', 'otk', '#FBBC05',
        'Гибридный режим: кодинг, наука и ОТК строго на старшей модели (flash-субагенты заблокированы) + L0_CPU + worker node.',
    ),
    'gear_5': (
        '5 · МАКС (SOLO+ОТК)', '0 ТОК.', 'full', '#2B7FFF',
        'SOLO-MAX + ОТК-MAX: 100% одна старшая модель без субагентов (Nano Banana разрешён через TURBO BANANA).',
    ),
    'reset': (
        'СБРОС ПОЗИЦИИ', 'ОКНО', '', '#38bdf8',
        'Вернуть пульт на авто-место рядом с Гоботом в стороне от поля ввода.',
    ),
    'close': (
        'СКРЫТЬ ПУЛЬТ [×]', 'ОКНО', '', '#EA4335',
        'Свернуть кнопки; Гобот останется рядом до следующего вызова.',
    ),
    '/compact': (
        'СЖАТЬ · ГИПЕРКУБ', 'ROM+ЧАТ', 'compact', '#EA4335',
        '4D-тессеракт сжатия (красная обводка при нажатии и у порога): пакует ROM-паспорт на диск и сжимает историю (/compact).',
    ),
    '/boost': (
        'ТУРБО (/boost)', '2 КЛИКА', 'boost', '#f43f5e',
        'Защита тумблера: 1-й клик поднимает красную крышку, 2-й включает Умный ОТК и отправляет «/boost» в чат.',
    ),
    '/plan': (
        'ПЛАН (/plan)', '2 КЛИКА', 'plan', '#4285F4',
        'Защита 2 клика (1-й — верхний диод, 2-й — оба): отправляет «/plan» в чат для согласования плана до правок.',
    ),
    '/goal': (
        'ГОЛ! (/goal)', '2 КЛИКА', 'goal', '#FBBC05',
        'Защита 2 клика (1-й — верхний диод, 2-й — оба): отправляет «/goal» в чат для марафона до полного результата.',
    ),
    '/grill-me': (
        'ВОПРОСЫ (/grill)', '2 КЛИКА', 'grill', '#EA4335',
        'Защита 2 клика (1-й — верхний диод, 2-й — оба): отправляет «/grill-me» в чат для уточнения спорных развилок.',
    ),
    '/fractal': (
        'ФРАКТАЛЬНЫЙ АВТОПИЛОТ', '2 КЛИКА', 'rom', '#22d3ee',
        '2 клика (защита): включает ПИЛОТ, проверяет КПП для агентов и запускает /fractal — глубокий многовекторный цикл до полного результата.',
    ),
    '/learn': (
        'ЗАПОМНИТЬ (/learn)', 'В ЧАТ', 'learn', '#38bdf8',
        'Закрепляет найденное решение или твоё правило для будущих чатов.',
    ),
    'solo-max': (
        'СОЛО · 1 МОДЕЛЬ', '0 ТОК.', 'solo', '#FBBC05',
        'Блокирует субагентов: 100% мощности одной старшей модели (0 токенов).',
    ),
    'smart-otk': (
        'ОТК · ТОП-АГЕНТЫ', '0 ТОК.', 'otk', '#4285F4',
        'Топовые субагенты (inherit, без авто-flash) + жёсткий 2-этапный ОТК старшей моделью (0 токенов).',
    ),
    'otk-max': (
        'ОТК · АУДИТ', '0 ТОК.', 'otk', '#4285F4',
        'Двухступенчатый контроль: пересчёт скриптом, проверка правил и осмотр рендера глазами.',
    ),
    'full-max': (
        'МАКС · СОЛО+ОТК', '0 ТОК.', 'full', '#EA4335',
        'Оба замка: 1 старшая модель без субагентов + жёсткий ОТК (для правки хуков и ручного соло).',
    ),
    'eco-agents': (
        'АВТО · ТОП-АГЕНТЫ', '0 ТОК.', 'eco', '#34A853',
        'Снимает ручные замки: топовые субагенты (inherit, без flash), ОТК авто для критичных доменов.',
    ),
    'compact_rom': (
        'СЕЙВ · ROM-СНИМОК', '0 ТОК.', 'rom', '#38bdf8',
        'Тихо сохраняет снимок состояния сессии на диск и сбрасывает счётчики перегрева (0 токенов).',
    ),
    'skills_toggle': (
        'РОЛИ И СКИЛЛЫ (8)', 'МЕНЮ', 'shturman', '#4285F4',
        'Раскрыть или свернуть 8 профильных ролей (стройка, код, юрист, финансы, дизайн).',
    ),
    'skill_engineering': (
        'ДОМЕН: ИНЖЕНЕРИЯ', 'ОТК+ЧАТ', 'engineering', '#FBBC05',
        'Сметы, ведомости объёмов, акты, расчёт материалов скриптом + авто-замок ОТК.',
    ),
    'skill_analytics': (
        'ДОМЕН: АНАЛИТИКА', 'ОТК+ЧАТ', 'analytics', '#34A853',
        'CV/метрики, исследования и гранты: логическая цепь + защита Zero-PII + ОТК.',
    ),
    'skill_dev': (
        'DEV / Host СИСТЕМЫ', 'В ЧАТ', 'dev', '#4285F4',
        'Разработка open-source host, умного дома, Python/Electron/Kotlin и ботов с обязательными автотестами.',
    ),
    'skill_legal': (
        'ЮРИСТ · ДОГОВОРЫ / PRIVACY', 'ОТК+ЧАТ', 'legal', '#EA4335',
        'Правовой аудит контрактов, претензий, договоров подряда и приватности + авто-замок ОТК.',
    ),
    'skill_finance': (
        'ФИНАНСЫ И МАРЖА', 'В ЧАТ', 'finance', '#34A853',
        'Бюджет, кэшфлоу, маржинальность проектов, налоги и сметы строго через скрипт.',
    ),
    'skill_design': (
        'ДИЗАЙН · UI И ПИКСЕЛИ', 'В ЧАТ', 'design', '#f472b6',
        'Арт-дирекшн, UI/UX, пиксель-арт спрайты, презентации, афиши и визуальное ревью.',
    ),
    'skill_hardware': (
        'ЭЛЕКТРИКА / CAD / 3D', 'В ЧАТ', 'hardware', '#FBBC05',
        'Электрощиты, нагрузки/автоматы, 3D-печать/STL и подбор электроники.',
    ),
    'skill_brainstorm': (
        'ШТУРМ И СТРАТЕГИЯ', 'В ЧАТ', 'brainstorm', '#38bdf8',
        'Продуктовый брейншторм, стыки проектов, выбор стратегии и тезисы для писем и переговоров.',
    ),
}


@lru_cache(maxsize=128)
def render_callout_card(
    tip_key: str,
    width: int = 237,
    tail_x: int = 118,
    tail_bottom: bool = True,
) -> Image.Image:
    """Render an 8-bit notched callout footnote card with pointer tail & mini-buddy badge."""
    title, badge, role, accent_hex, body = BUTTON_TOOLTIPS.get(
        tip_key, ('ПОДСКАЗКА ПУЛЬТА', 'ИНФО', 'boost', '#4285F4', str(tip_key)),
    )
    w = max(196, int(width))
    acc = _hex_rgb(accent_hex)
    lines = textwrap.wrap(body, width=max(26, (w - 18) // 6))[:4]
    box_h = 30 + len(lines) * 13 + 8
    tail_h = 7
    total_h = box_h + tail_h

    img = Image.new('RGBA', (w, total_h), TRANSPARENT_RGBA)
    dr = ImageDraw.Draw(img)
    by0 = 0 if tail_bottom else tail_h
    by1 = by0 + box_h - 1

    # Outer dark border + neon accent rim + deep obsidian interior
    _notched_rect(dr, 0, by0, w - 1, by1, OUTLINE)
    rim = _mix(acc, (255, 255, 255), 0.16)
    _notched_rect(dr, 1, by0 + 1, w - 2, by1 - 1, rim)
    face = _mix(acc, (11, 15, 26), 0.90)
    _notched_rect(dr, 2, by0 + 2, w - 3, by1 - 2, face)
    dr.rectangle((4, by0 + 2, w - 5, by0 + 4), fill=(acc[0], acc[1], acc[2], 255))

    # Mini-buddy icon (cropped 1x NEAREST) + bold title + right action pill
    tx = 8
    if role:
        sp = _cropped_buddy(role, frame=1, scale=1)
        sy = by0 + max(4, (27 - sp.height) // 2)
        img.alpha_composite(sp, (6, sy))
        tx = 6 + sp.width + 4

    f_hdr = _load_ui_font(9, bold=True)
    f_tag = _load_ui_font(8, bold=True)
    f_body = _load_ui_font(10, bold=False)

    if badge:
        bb = dr.textbbox((0, 0), badge, font=f_tag)
        bw = (bb[2] - bb[0]) + 8
        bx1 = w - bw - 6
        dr.rectangle((bx1, by0 + 7, w - 7, by0 + 20), fill=_mix(acc, (14, 18, 30), 0.58), outline=OUTLINE)
        dr.text((bx1 + 4, by0 + 8), badge, fill=_mix(acc, (255, 255, 255), 0.65), font=f_tag)

    dr.text((tx, by0 + 9), title, fill=OUTLINE, font=f_hdr)
    dr.text((tx, by0 + 8), title, fill=(255, 255, 255, 255), font=f_hdr)
    dr.line((7, by0 + 27, w - 8, by0 + 27), fill=_mix(acc, (24, 32, 52), 0.65))

    for idx, ln in enumerate(lines):
        ly = by0 + 30 + idx * 13
        dr.text((8, ly + 1), ln, fill=OUTLINE, font=f_body)
        dr.text((8, ly), ln, fill=(218, 228, 248, 255), font=f_body)

    # 8-bit pixel pointer notch (▼ at bottom or ▲ at top)
    px_c = max(18, min(w - 18, int(tail_x)))
    for step in range(tail_h):
        half = (tail_h - 1 - step) if tail_bottom else step
        yy = (by1 + 1 + step) if tail_bottom else step
        dr.line((px_c - half - 1, yy, px_c + half + 1, yy), fill=OUTLINE)
        if half >= 1:
            inner = rim if step >= tail_h - 2 else face
            dr.line((px_c - half, yy, px_c + half, yy), fill=inner)

    return img


class ArcadeCalloutTooltip:
    """Floating non-activating 8-bit footnote popup with slide-up rise & auto-hide."""

    RISE_OFFSETS: Tuple[int, ...] = (12, 6, 2, 0)
    HIDE_OFFSETS: Tuple[int, ...] = (4, 10)

    def __init__(self, root: tk.Misc, auto_hide_ms: int = 3500) -> None:
        self.root = root
        self.auto_hide_ms = max(1200, int(auto_hide_ms))
        self.visible = False
        self.current_key: Optional[str] = None
        self._photo: Optional[ImageTk.PhotoImage] = None
        self._anim_job: Optional[str] = None
        self._auto_job: Optional[str] = None
        self._leave_job: Optional[str] = None
        self._debounce_job: Optional[str] = None
        self._target_xy: Tuple[int, int] = (0, 0)
        self._rise_dir: int = 1

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=TRANSPARENT_KEY)
        try:
            self.win.attributes('-transparentcolor', TRANSPARENT_KEY)
        except tk.TclError:
            pass
        self.win.attributes('-topmost', True)
        self.lbl = tk.Label(self.win, bg=TRANSPARENT_KEY, bd=0, highlightthickness=0)
        self.lbl.pack()
        _apply_clickthrough_exstyle(self.win)

    def _cancel(self, attr: str) -> None:
        jid = getattr(self, attr, None)
        if jid is not None:
            setattr(self, attr, None)
            try:
                self.root.after_cancel(jid)
            except Exception:
                pass

    def _cancel_all(self) -> None:
        for attr in ('_anim_job', '_auto_job', '_leave_job', '_debounce_job'):
            self._cancel(attr)

    def show_for_widget(
        self,
        tip_key: str,
        widget: tk.Widget,
        panel_win: tk.Toplevel,
        monitors: Optional[List[Tuple[int, int, int, int]]] = None,
        debounce_ms: int = 75,
    ) -> None:
        self._cancel('_leave_job')
        self._cancel('_debounce_job')
        if debounce_ms <= 0:
            self._present(tip_key, widget, panel_win, monitors)
        else:
            self._debounce_job = self.root.after(
                int(debounce_ms),
                lambda: self._present(tip_key, widget, panel_win, monitors),
            )

    def _present(
        self,
        tip_key: str,
        widget: tk.Widget,
        panel_win: tk.Toplevel,
        monitors: Optional[List[Tuple[int, int, int, int]]],
    ) -> None:
        self._debounce_job = None
        if tip_key not in BUTTON_TOOLTIPS:
            return
        try:
            panel_win.update_idletasks()
            px = int(panel_win.winfo_rootx())
            pw = max(196, int(panel_win.winfo_width()))
            wx = int(widget.winfo_rootx()) + max(10, int(widget.winfo_width()) // 2)
            wy_top = int(widget.winfo_rooty())
            wy_bot = wy_top + max(18, int(widget.winfo_height()))
        except Exception:
            px, pw, wx, wy_top, wy_bot = 0, 198, 99, 200, 228

        mon_top = 0
        if monitors:
            cx_p = px + pw // 2
            for m in monitors:
                if m[0] <= cx_p < m[2]:
                    mon_top = int(m[1])
                    break

        probe = render_callout_card(tip_key, width=pw, tail_x=pw // 2, tail_bottom=True)
        card_h = probe.height
        above_ok = (wy_top - card_h - 3 >= mon_top + 6)
        tail_rel = max(20, min(pw - 20, wx - px))
        pil_card = render_callout_card(tip_key, width=pw, tail_x=tail_rel, tail_bottom=above_ok)

        tx = px
        ty = (wy_top - pil_card.height - 2) if above_ok else (wy_bot + 3)
        self._rise_dir = 1 if above_ok else -1
        already_up = (self.visible and self.current_key is not None)
        self.current_key = tip_key
        self._target_xy = (tx, ty)
        self._photo = ImageTk.PhotoImage(pil_card)
        self.lbl.configure(image=self._photo)

        self._cancel('_anim_job')
        self._cancel('_auto_job')
        offsets = (6, 2, 0) if already_up else self.RISE_OFFSETS
        start_y = ty + offsets[0] * self._rise_dir
        self.win.geometry(f'+{int(tx)}+{int(start_y)}')
        if not self.visible:
            self.visible = True
            self.win.deiconify()
            self.win.lift()
            self.win.attributes('-topmost', True)
            _apply_clickthrough_exstyle(self.win)
        self._step_rise(list(offsets[1:]))
        self._auto_job = self.root.after(self.auto_hide_ms, self._auto_retract)

    def _step_rise(self, remaining: List[int]) -> None:
        if not self.visible or not remaining:
            self._anim_job = None
            return
        dy = remaining.pop(0) * self._rise_dir
        tx, ty = self._target_xy
        self.win.geometry(f'+{int(tx)}+{int(ty + dy)}')
        self._anim_job = self.root.after(22, lambda: self._step_rise(remaining))

    def _auto_retract(self) -> None:
        self._auto_job = None
        if not self.visible:
            return
        self._step_hide(list(self.HIDE_OFFSETS))

    def _step_hide(self, remaining: List[int]) -> None:
        if not self.visible:
            return
        if not remaining:
            self.hide_now()
            return
        dy = remaining.pop(0) * self._rise_dir
        tx, ty = self._target_xy
        self.win.geometry(f'+{int(tx)}+{int(ty + dy)}')
        self._anim_job = self.root.after(22, lambda: self._step_hide(remaining))

    def schedule_hide(self, delay_ms: int = 85) -> None:
        self._cancel('_debounce_job')
        self._cancel('_leave_job')
        if not self.visible:
            return
        self._leave_job = self.root.after(int(delay_ms), self._auto_retract)

    def hide_now(self) -> None:
        self._cancel_all()
        self.visible = False
        self.current_key = None
        try:
            self.win.withdraw()
        except Exception:
            pass

    def destroy(self) -> None:
        self.hide_now()
        try:
            self.win.destroy()
        except Exception:
            pass
