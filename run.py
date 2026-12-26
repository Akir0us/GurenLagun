"""Standalone launcher for GurenLagun (open-source modular app + Antigravity plugin)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import threading
import time
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import APP_ID, APP_TITLE, __version__
from core.bus import SignalBus
from core.config import BuildProfile, load_profile
from core.settings import load_settings
from core.updater import check_for_updates
from organs.autopilot.controller import execute_deck_action, get_deck_status
from organs.ide_bridge.agy_window_bridge import find_antigravity_window, send_to_antigravity_input
from organs.ide_bridge.monitors import get_all_monitors, pick_monitor

LOG_FILE = ROOT / 'data' / 'guren_lagun.log'


def _log(msg: str) -> None:
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open('a', encoding='utf-8') as f:
            f.write(f'[{time.strftime("%Y-%m-%d %H:%M:%S")}] {msg}\n')
    except Exception:
        pass


def _ide_rect_from_find(win: Any) -> Optional[tuple[int, int, int, int]]:
    if isinstance(win, tuple) and len(win) >= 2 and isinstance(win[1], tuple) and len(win[1]) == 4:
        return win[1]
    return None


def _run_headless(profile: BuildProfile, bus: SignalBus) -> int:
    status = get_deck_status() if profile.autopilot_enabled else {'ok': True, 'mode': {}}
    win = find_antigravity_window() if profile.ide_bridge_enabled else None
    payload = {
        'app': APP_ID, 'title': APP_TITLE, 'version': __version__,
        'profile': profile.to_dict(),
        'ide_window_found': bool(win and win[0]),
        'ide_rect': _ide_rect_from_find(win),
        'autopilot_ok': bool(status.get('ok')),
        'gear': (status.get('mode') or {}).get('gear'),
        'zone': (status.get('session') or {}).get('zone'),
    }
    bus.emit('system.status', payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _send_command(text: str, *, submit: bool, pre_action: Optional[Dict[str, Any]],
                  label: str, mons: list, bar: Any, profile: BuildProfile) -> None:
    def _worker() -> None:
        try:
            res = send_to_antigravity_input(
                text,
                submit=submit,
                pre_action=pre_action if profile.autopilot_enabled else None,
                monitors=mons,
                deck_executor=(lambda act: execute_deck_action(act, source='guren-lagun-deck'))
                if profile.autopilot_enabled else None,
            )
            ok = bool(res.get('ok'))
            msg = f'{label}: отправлено' if ok else f"{label}: {res.get('error', 'не отправлено')}"
            _log(f'SEND {label} ok={ok} res={res}')
        except Exception as exc:
            msg = f'{label}: ошибка {exc}'
            _log(f'SEND_ERR {label} {exc!r}')
        try:
            bar.root.after(0, lambda m=msg: bar.set_toast(m))
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()


def _run_mini_deck(profile: BuildProfile, bus: SignalBus, monitor_mode: str, check_upd: bool, repo: str) -> int:
    """Mount K.I.T.T. console across ALL monitors with ZERO avatar & ZERO animations."""
    import tkinter as tk
    from organs.console.quick_bar import AntigravityQuickBar
    from organs.console.settings_dialog import open_settings_window
    from organs.console.ui_theme import apply_app_icon
    from organs.console.update_dialog import show_update_dialog

    root = tk.Tk()
    root.title(f'{APP_TITLE} — Пульт')
    apply_app_icon(root)
    root.withdraw()
    mons = get_all_monitors()
    win_info = find_antigravity_window() if profile.ide_bridge_enabled else None
    spawn_mon = pick_monitor(mons, mode=monitor_mode, ide_rect=_ide_rect_from_find(win_info))

    def _on_close() -> None:
        bus.emit('system.stop', {})
        try:
            root.quit()
            root.destroy()
        except Exception:
            pass

    def _on_slash(cmd: str, deck_action: Optional[Dict[str, Any]], label: str) -> None:
        bus.emit('console.slash', {'cmd': cmd, 'label': label})
        if profile.ide_bridge_enabled and cmd:
            _send_command(cmd, submit=True, pre_action=deck_action, label=label,
                          mons=get_all_monitors(), bar=bar, profile=profile)
        elif deck_action and profile.autopilot_enabled:
            execute_deck_action(deck_action, source='guren-lagun-deck')

    def _on_mode(preset: str) -> None:
        bus.emit('console.mode', {'preset': preset})
        if profile.autopilot_enabled:
            st = execute_deck_action({'action': 'set_mode', 'preset': preset}, source='guren-lagun-deck')
            bar.update_status(st)

    def _on_gear(gear: int) -> None:
        bus.emit('console.gear', {'gear': int(gear)})
        if profile.autopilot_enabled:
            st = execute_deck_action({'action': 'set_mode', 'gear': int(gear)}, source='guren-lagun-deck')
            bar.update_status(st)
            bar.set_toast(f'Передача {int(gear)}')

    def _open_menu() -> None:
        import subprocess
        subprocess.Popen([sys.executable, str(ROOT / 'run.py'), '--menu'], cwd=str(ROOT))

    bar = AntigravityQuickBar(
        root, on_slash=_on_slash, on_mode=_on_mode,
        on_skill=lambda c: _on_slash(c, None, 'СКИЛЛ'),
        on_close=_on_close, on_gear=_on_gear,
        on_horn=lambda: _on_slash('Проверь статус и продолжи следующий шаг.', None, 'ГУДОК'),
        on_banana=lambda: _send_command('/banana ', submit=False, pre_action=None, label='BANANA',
                                        mons=get_all_monitors(), bar=bar, profile=profile)
        if profile.ide_bridge_enabled else None,
        on_fractal=lambda: _on_slash('/fractal', None, 'ФРАКТ.'),
        on_open_settings=lambda: open_settings_window(root),
        on_open_menu=_open_menu,
        close_label='Закрыть GurenLagun',
    )
    if not profile.tooltips_enabled and hasattr(bar, '_tooltip'):
        bar._tooltip = None
    # Pick spawn monitor ONLY; pass ALL monitors so dragging across screens is unrestricted!
    bar.show(spawn_mon[2] - 240, spawn_mon[3] - 260, monitors=mons, in_place=True)
    bar.win.protocol('WM_DELETE_WINDOW', _on_close)
    bar.win.bind('<Escape>', lambda _e: _on_close())

    def _refresh_loop() -> None:
        if profile.autopilot_enabled:
            try:
                bar.update_status(get_deck_status())
            except Exception as exc:
                _log(f'REFRESH_ERR {exc!r}')
        try:
            root.after(2000, _refresh_loop)
        except Exception:
            pass

    _refresh_loop()
    if check_upd:
        def _upd() -> None:
            res = check_for_updates(repo)
            cur_skip = load_settings().skipped_version
            if res.get('update_available') and res.get('latest_version') != cur_skip:
                root.after(0, lambda r=res: (bar.set_toast(f"Доступна {r['latest_version']}"), show_update_dialog(root, r)))
        threading.Thread(target=_upd, daemon=True).start()
    _log(f'MINI_DECK_START monitors={mons} spawn={spawn_mon}')
    root.mainloop()
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    settings = load_settings()
    p = argparse.ArgumentParser(description='GurenLagun — open-source пульт и компаньон для IDE')
    p.add_argument('--profile', default=None, choices=('full', 'mini_deck', 'headless'))
    p.add_argument('--menu', action='store_true')
    p.add_argument('--settings', action='store_true')
    p.add_argument('--logs', action='store_true')
    p.add_argument('--routing', action='store_true')
    p.add_argument('--check-update', action='store_true')
    p.add_argument('--no-avatar', action='store_true')
    p.add_argument('--no-anim', action='store_true')
    p.add_argument('--no-tooltips', action='store_true')
    p.add_argument('--monitor', default=None, choices=('primary', 'ide', 'left'))
    p.add_argument('--check', action='store_true')
    args = p.parse_args(argv)

    if args.check_update:
        print(json.dumps(check_for_updates(settings.github_repo), ensure_ascii=False, indent=2))
        return 0
    if args.menu:
        from organs.console.app_menu import run_launcher_menu
        return run_launcher_menu()
    if args.settings:
        import tkinter as tk
        from organs.console.settings_dialog import open_settings_window
        root = tk.Tk()
        root.withdraw()
        win = open_settings_window(root)
        win.protocol('WM_DELETE_WINDOW', root.destroy)
        root.mainloop()
        return 0
    if args.logs:
        import tkinter as tk
        from organs.console.logs_dialog import open_logs_window
        root = tk.Tk()
        root.withdraw()
        win = open_logs_window(root)
        win.protocol('WM_DELETE_WINDOW', root.destroy)
        root.mainloop()
        return 0
    if args.routing:
        import tkinter as tk
        from organs.console.routing_dialog import open_routing_window
        root = tk.Tk()
        root.withdraw()
        win = open_routing_window(root)
        win.protocol('WM_DELETE_WINDOW', root.destroy)
        root.mainloop()
        return 0

    chosen = args.profile or settings.profile
    ov: Dict[str, Any] = {}
    if args.profile is None:
        ov.update({
            'avatar_enabled': settings.avatar_enabled,
            'animations_enabled': settings.animations_enabled,
            'tooltips_enabled': settings.tooltips_enabled,
            'follow_ide_typing': settings.follow_ide_typing,
        })
    if args.no_avatar:
        ov['avatar_enabled'] = False
    if args.no_anim:
        ov['animations_enabled'] = False
        ov['follow_ide_typing'] = False
    if args.no_tooltips:
        ov['tooltips_enabled'] = False

    profile = load_profile(chosen, override=ov)
    bus = SignalBus()
    mon_mode = args.monitor or settings.monitor_mode

    if args.check or profile.name == 'headless' or not profile.console_enabled:
        return _run_headless(profile, bus)
    if not profile.avatar_enabled:
        return _run_mini_deck(profile, bus, mon_mode, settings.check_updates_on_start, settings.github_repo)

    import tkinter as tk
    from organs.console.ui_theme import apply_app_icon
    from organs.desktop_app import AntigravityBuddyApp
    root = tk.Tk()
    apply_app_icon(root)
    app = AntigravityBuddyApp(
        root, animations_enabled=profile.animations_enabled,
        tooltips_enabled=profile.tooltips_enabled, follow_ide_typing=profile.follow_ide_typing,
    )
    try:
        root.mainloop()
    finally:
        app.close(confirm=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
