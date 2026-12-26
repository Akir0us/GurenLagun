"""Local .env provider config & read-only connectivity tests (OpenRouter, Ollama, Gemini, OpenAI)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
import urllib.error
import urllib.request

from core import get_app_dir

ROOT_DIR = get_app_dir()
ENV_FILE_DEFAULT = ROOT_DIR / '.env'
ALLOWED_KEYS = ('OPENROUTER_API_KEY', 'OLLAMA_HOST', 'OLLAMA_MODEL', 'GEMINI_API_KEY', 'OPENAI_API_KEY')


def mask_secret(val: str) -> str:
    """Mask an API key for safe display in logs or UI."""
    s = str(val or '').strip()
    if not s:
        return ''
    if len(s) <= 10:
        return '***'
    return f'{s[:6]}...{s[-4:]}'


def load_env_config(path: Optional[Path] = None) -> Dict[str, str]:
    """Read provider settings from local .env (falling back to process env)."""
    target = Path(path) if path else ENV_FILE_DEFAULT
    out = {k: os.environ.get(k, '').strip() for k in ALLOWED_KEYS}
    if not out['OLLAMA_HOST']:
        out['OLLAMA_HOST'] = 'http://127.0.0.1:11434'
    if not out['OLLAMA_MODEL']:
        out['OLLAMA_MODEL'] = 'gemma4:12b'
    if target.is_file():
        for raw in target.read_text(encoding='utf-8', errors='replace').splitlines():
            line = raw.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            k = k.strip()
            if k in ALLOWED_KEYS:
                out[k] = v.strip().strip('"').strip("'")
    return out


def save_env_config(values: Dict[str, str], path: Optional[Path] = None) -> Path:
    """Update ONLY allowed provider keys in local gitignored .env, preserving all other lines."""
    target = Path(path) if path else ENV_FILE_DEFAULT
    updates = {k: str(values[k] or '').strip() for k in ALLOWED_KEYS if k in values}
    if not updates:
        return target
    raw_lines = (
        target.read_text(encoding='utf-8', errors='replace').splitlines()
        if target.is_file() else ['# Local GurenLagun provider config (gitignored — NEVER commit!)']
    )
    seen = set()
    out_lines = []
    for line in raw_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            k = stripped.split('=', 1)[0].strip()
            if k in updates:
                out_lines.append(f'{k}={updates[k]}')
                seen.add(k)
                continue
        out_lines.append(line)
    for k in ALLOWED_KEYS:
        if k in updates and k not in seen:
            out_lines.append(f'{k}={updates[k]}')
    tmp = target.with_suffix('.env.tmp')
    tmp.write_text('\n'.join(out_lines) + '\n', encoding='utf-8')
    tmp.replace(target)
    return target


def test_ollama(host: str = 'http://127.0.0.1:11434', timeout_sec: float = 2.5) -> Dict[str, Any]:
    """Read-only ping to local Ollama /api/tags endpoint."""
    base = str(host or 'http://127.0.0.1:11434').strip().rstrip('/')
    if not base.startswith(('http://', 'https://')):
        return {'ok': False, 'error': 'Неверный адрес Ollama', 'models': []}
    try:
        with urllib.request.urlopen(f'{base}/api/tags', timeout=float(timeout_sec)) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace'))
        models = [str(m.get('name', '')) for m in (data.get('models') or []) if isinstance(m, dict)]
        return {'ok': True, 'host': base, 'models': models[:12]}
    except Exception as exc:
        return {'ok': False, 'host': base, 'error': str(exc), 'models': []}


def test_openrouter(api_key: str, timeout_sec: float = 4.0) -> Dict[str, Any]:
    """Read-only $0 auth check against OpenRouter /api/v1/auth/key."""
    key = str(api_key or '').strip()
    if not key:
        return {'ok': False, 'error': 'Ключ OpenRouter пуст'}
    req = urllib.request.Request(
        'https://openrouter.ai/api/v1/auth/key',
        headers={'Authorization': f'Bearer {key}', 'Accept': 'application/json'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=float(timeout_sec)) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace')).get('data') or {}
        return {'ok': True, 'label': str(data.get('label') or 'valid'), 'is_free_tier': bool(data.get('is_free_tier', False))}
    except urllib.error.HTTPError as exc:
        return {'ok': False, 'error': f'HTTP {exc.code} (проверь ключ)'}
    except Exception as exc:
        return {'ok': False, 'error': str(exc)}
