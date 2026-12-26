"""Standalone smoke, security, settings, updater, plugin, UI & hygiene tests for GurenLagun."""
from __future__ import annotations

import json
import pathlib
import py_compile
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import APP_ID, APP_REPO_DEFAULT, APP_TITLE, get_app_dir, get_resource_dir
from core.bus import SignalBus
from core.config import load_profile
from core.providers import load_env_config, mask_secret, save_env_config
from core.settings import UserSettings, load_settings, save_settings
from core.updater import is_newer_version, is_safe_external_url, parse_semver, validate_repo_slug
from organs.autopilot.controller import GEAR_SPECS, PRESET_MULTI_COMMANDS, _LocalMailbox, get_deck_status
from organs.console.kitt_master_art import KITT_HITBOXES, render_kitt_master_panel
from organs.console.logs_dialog import read_log_tail
from organs.ide_bridge.monitors import pick_monitor


class TestGurenLagunStandalone(unittest.TestCase):
    def test_unified_identity(self) -> None:
        self.assertEqual(APP_ID, 'guren_lagun')
        self.assertEqual(APP_TITLE, 'GurenLagun')
        self.assertEqual(APP_REPO_DEFAULT, 'Akir0us/GurenLagun')
        self.assertTrue((ROOT / 'assets' / 'icon.ico').is_file())
        self.assertTrue((ROOT / 'assets' / 'icon.png').is_file())
        self.assertTrue(get_app_dir().is_dir())
        self.assertTrue(get_resource_dir().is_dir())

    def test_zero_host_repo_imports(self) -> None:
        pat = re.compile(
            r'(?:from|import)\s+(?:tools\.(?:antigravity_monitor|buddy_house|buddy_bus|typewriter_monitor|temp_monitor)'
            r'|organs\.(?:antigravity_deck|autonomy)|core\.(?:contracts|main|supervisor))\b'
        )
        leaks = []
        for base in (ROOT / 'core', ROOT / 'organs', ROOT / 'packaging'):
            for p in base.rglob('*.py'):
                txt = p.read_text(encoding='utf-8')
                for i, ln in enumerate(txt.splitlines(), 1):
                    if pat.search(ln):
                        leaks.append(f'{p.relative_to(ROOT)}:{i}: {ln.strip()}')
        self.assertEqual(leaks, [], f'Leaked host imports: {leaks}')

    def test_all_py_compile(self) -> None:
        for base in (ROOT / 'core', ROOT / 'organs', ROOT / 'packaging'):
            for p in base.rglob('*.py'):
                py_compile.compile(str(p), doraise=True)
        py_compile.compile(str(ROOT / 'run.py'), doraise=True)

    def test_profiles_and_traversal_guard(self) -> None:
        full = load_profile('full')
        self.assertTrue(full.avatar_enabled and full.animations_enabled and not full.host_link_enabled)
        mini = load_profile('mini_deck')
        self.assertFalse(mini.avatar_enabled or mini.animations_enabled)
        self.assertTrue(mini.console_enabled)
        headless = load_profile('headless')
        self.assertFalse(headless.avatar_enabled or headless.console_enabled)
        bad = load_profile('../../etc/passwd')
        self.assertEqual(bad.name, 'full')

    def test_settings_and_env_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sp = pathlib.Path(td) / 'settings.json'
            s = UserSettings(profile='full', avatar_enabled=False, skipped_version='v0.4.0', monitor_mode='ide')
            save_settings(s, sp)
            loaded = load_settings(sp)
            self.assertEqual(loaded.profile, 'full')
            self.assertEqual(loaded.skipped_version, 'v0.4.0')
            self.assertEqual(loaded.monitor_mode, 'ide')

            ep = pathlib.Path(td) / '.env'
            ep.write_text('CUSTOM_USER_VAR=keep_me\nOPENROUTER_API_KEY=old\n', encoding='utf-8')
            save_env_config({'OPENROUTER_API_KEY': 'new_secret_123456', 'OPENAI_API_KEY': 'sk-test-1234'}, ep)
            raw = ep.read_text(encoding='utf-8')
            self.assertIn('CUSTOM_USER_VAR=keep_me', raw)
            cfg = load_env_config(ep)
            self.assertEqual(cfg['OPENROUTER_API_KEY'], 'new_secret_123456')
            self.assertEqual(cfg['OPENAI_API_KEY'], 'sk-test-1234')
            self.assertIn('...', mask_secret('new_secret_123456'))

    def test_updater_security_and_semver(self) -> None:
        self.assertEqual(parse_semver('v1.2.3'), (1, 2, 3))
        self.assertTrue(is_newer_version('v0.4.0', '0.3.0'))
        self.assertFalse(is_newer_version('0.3.0', '0.3.0'))
        self.assertEqual(validate_repo_slug('Akir0us/GurenLagun'), 'Akir0us/GurenLagun')
        self.assertEqual(validate_repo_slug('../../evil'), APP_REPO_DEFAULT)
        self.assertEqual(validate_repo_slug('a/./b'), APP_REPO_DEFAULT)
        self.assertTrue(is_safe_external_url('https://github.com/Akir0us/GurenLagun/releases'))
        self.assertTrue(is_safe_external_url('https://openrouter.ai/keys'))
        self.assertFalse(is_safe_external_url('http://localhost.evil.com/steal'))
        self.assertFalse(is_safe_external_url('javascript:alert(1)'))

    def test_pick_monitor_and_logs_tail(self) -> None:
        mons = [(-1920, 0, 0, 1080), (0, 0, 1920, 1080)]
        self.assertEqual(pick_monitor(mons, 'primary'), (0, 0, 1920, 1080))
        self.assertEqual(pick_monitor(mons, 'ide', (-1000, 100, -200, 800)), (-1920, 0, 0, 1080))
        with tempfile.TemporaryDirectory() as td:
            lp = pathlib.Path(td) / 'test.log'
            self.assertIn('пуст', read_log_tail(lp))
            lp.write_text('line1\nline2\nline3\n', encoding='utf-8')
            self.assertEqual(read_log_tail(lp, max_lines=2), 'line2\nline3')

    def test_plugin_manifest_launcher_and_docs(self) -> None:
        manifest = json.loads((ROOT / 'plugin' / 'plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['name'], 'guren-lagun')
        self.assertEqual(manifest['repository'], 'https://github.com/Akir0us/GurenLagun')
        self.assertTrue((ROOT / 'plugin' / 'skills' / 'guren-lagun' / 'SKILL.md').is_file())
        self.assertTrue((ROOT / 'LICENSE').is_file())
        self.assertTrue((ROOT / 'RELEASES.md').is_file())
        cs = (ROOT / 'packaging' / 'GurenLagunLauncher.cs').read_text(encoding='utf-8')
        self.assertIn('Python312', cs)
        self.assertIn('pyw.exe', cs)
        req = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
        self.assertIn('numpy', req)
        self.assertIn('comtypes', req)
        self.assertTrue((ROOT / 'packaging' / 'Install_GurenLagun.ps1').is_file())
        self.assertTrue((ROOT / 'packaging' / 'Install_GurenLagun.bat').is_file())

    def test_signal_bus_and_controller(self) -> None:
        bus = SignalBus()
        seen = []
        bus.subscribe('console.gear', lambda t, p: seen.append((t, p['gear'])))
        self.assertEqual(bus.emit('console.gear', {'gear': 4}), 1)
        self.assertEqual(seen, [('console.gear', 4)])
        self.assertEqual(sorted(GEAR_SPECS.keys()), [1, 2, 3, 4, 5])
        with tempfile.TemporaryDirectory() as td:
            mp = pathlib.Path(td) / 'mb.json'
            self.assertTrue(get_deck_status(mailbox_path=mp)['ok'])
            mb = _LocalMailbox(mp)
            mb.submit('ping', origin='ui')
            self.assertEqual(get_deck_status(mailbox_path=mp)['mailbox']['queued'], 1)

    def test_no_personal_skills_and_fallback_works(self) -> None:
        self.assertNotIn('skills_toggle', KITT_HITBOXES)
        for k in list(PRESET_MULTI_COMMANDS):
            self.assertFalse(k.startswith('skill_'), f'Unexpected personal skill button: {k}')
        img = render_kitt_master_panel(active_gear=4, pinned=False)
        self.assertGreater(img.width, 150)

        import importlib
        import sys as _sys
        from unittest.mock import patch
        import organs.autopilot.controller as ctrl
        orig_common = ctrl._agy_common
        orig_sys_common = _sys.modules.get('common')
        with tempfile.TemporaryDirectory() as td:
            old_dir = pathlib.Path(td)
            try:
                with patch.dict('os.environ', {'DECK_HOOKS_DIR': str(old_dir / 'missing_hooks')}):
                    _sys.modules['common'] = None  # force ImportError -> standalone _FallbackCommon
                    importlib.reload(ctrl)
                    ctrl._agy_common._STATE_FILE = old_dir / 'control_state.json'
                    ctrl._agy_common._HANDOFF_FILE = old_dir / 'handoff.md'
                    r1 = ctrl.execute_deck_action({'action': 'set_gear', 'gear': 3}, mailbox_path=old_dir / 'mb.json')
                    self.assertTrue(r1['ok'])
                    self.assertEqual(r1['mode']['gear'], 3)
                    r2 = ctrl.execute_deck_action({'action': 'compact_rom'}, mailbox_path=old_dir / 'mb.json')
                    self.assertTrue(r2['ok'])
                    self.assertTrue(pathlib.Path(r2['capsule_path']).is_file())
            finally:
                if orig_sys_common is not None:
                    _sys.modules['common'] = orig_sys_common
                else:
                    _sys.modules.pop('common', None)
                ctrl._agy_common = orig_common
                importlib.reload(ctrl)

    def test_no_ide_term_in_user_texts(self) -> None:
        ide_pat = re.compile(r'\bIDE\b')
        hits = []
        targets = [
            ROOT / 'README.md',
            ROOT / 'RELEASES.md',
            ROOT / 'run.py',
            *(ROOT / 'plugin').rglob('*'),
            *(ROOT / 'organs' / 'console').rglob('*.py'),
            *(ROOT / 'organs' / 'autopilot').rglob('*.py'),
        ]
        for p in targets:
            if not p.is_file() or p.suffix.lower() not in {'.py', '.md', '.json'}:
                continue
            for i, ln in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
                if ide_pat.search(ln):
                    hits.append(f'{p.relative_to(ROOT)}:{i}: {ln.strip()}')
        self.assertEqual(hits, [], f'Unexpected user-facing IDE mentions: {hits}')

    def test_run_py_flags_and_signature(self) -> None:
        txt = (ROOT / 'run.py').read_text(encoding='utf-8')
        self.assertNotIn('press_enter=', txt)
        self.assertIn('submit=True', txt)
        self.assertIn('monitors=mons', txt)
        self.assertIn('--logs', txt)
        self.assertIn('--routing', txt)
        self.assertIn('Закрыть GurenLagun', txt)

    def test_zero_private_lore_and_old_brand(self) -> None:
        pat = re.compile(
            r'\b(?:stroyka|neuroku|jaglizeum|sai_link|baron_m|akirous|hydrataur|teremok|'
            r'SAI_IPC_TOKEN|X-SAI-Organ|X-SAI-Token|SAI_AGY_BUDDY_SPRITES|kochuyka|shetoksim|'
            r'gurren_lagann|gurren-lagann|gurrenlagann|STATE_PASSPORT|antigravity_handoff)\b',
            re.I,
        )
        hits = []
        for base in (ROOT / 'core', ROOT / 'organs', ROOT / 'profiles', ROOT / 'plugin', ROOT / 'packaging'):
            for p in base.rglob('*'):
                if not p.is_file() or p.suffix.lower() not in {'.py', '.json', '.md', '.cs', '.spec'}:
                    continue
                txt = p.read_text(encoding='utf-8')
                for i, ln in enumerate(txt.splitlines(), 1):
                    if pat.search(ln):
                        hits.append(f'{p.relative_to(ROOT)}:{i}: {ln.strip()}')
        self.assertEqual(hits, [], f'Old brand or lore remnants found: {hits}')


if __name__ == '__main__':
    unittest.main()
