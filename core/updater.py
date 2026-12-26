"""Safe read-only GitHub Releases update checker for GurenLagun (stdlib only, no auto-exec)."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Tuple
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from core import APP_REPO_DEFAULT, __version__


def parse_semver(version: str) -> Tuple[int, int, int]:
    """Extract comparable (major, minor, patch) tuple from strings like 'v0.3.0' or '0.3.1-beta'."""
    nums = [int(x) for x in re.findall(r'\d+', str(version or ''))[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_newer_version(latest: str, current: str) -> bool:
    return parse_semver(latest) > parse_semver(current)


def validate_repo_slug(repo: str) -> str:
    """Validate 'owner/repo' GitHub slug strictly to prevent URL injection and traversal."""
    slug = str(repo or '').strip().strip('/')
    if '..' in slug or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', slug):
        return APP_REPO_DEFAULT
    return slug


def check_for_updates(
    repo: str = APP_REPO_DEFAULT,
    current_version: str = __version__,
    timeout_sec: float = 4.0,
) -> Dict[str, Any]:
    """Query GitHub Releases API (read-only) and return structured update status."""
    slug = validate_repo_slug(repo)
    api_url = f'https://api.github.com/repos/{slug}/releases/latest'
    fallback_url = f'https://github.com/{slug}/releases'
    req = urllib.request.Request(
        api_url,
        headers={'Accept': 'application/vnd.github+json', 'User-Agent': f'GurenLagun/{current_version}'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=float(timeout_sec)) as resp:
            data = json.loads(resp.read().decode('utf-8', errors='replace'))
        tag = str(data.get('tag_name') or data.get('name') or '').strip()
        html_url = str(data.get('html_url') or fallback_url)
        body = str(data.get('body') or '')[:800]
        assets = [
            {'name': str(a.get('name', '')), 'url': str(a.get('browser_download_url', '')), 'size': int(a.get('size') or 0)}
            for a in (data.get('assets') or []) if isinstance(a, dict)
        ]
        newer = bool(tag) and is_newer_version(tag, current_version)
        return {
            'ok': True,
            'repo': slug,
            'current_version': current_version,
            'latest_version': tag or current_version,
            'update_available': newer,
            'release_url': html_url,
            'releases_url': fallback_url,
            'notes': body,
            'assets': assets,
        }
    except urllib.error.HTTPError as exc:
        msg = 'Релизы ещё не опубликованы' if exc.code == 404 else f'HTTP {exc.code}'
        return {
            'ok': False, 'repo': slug, 'current_version': current_version,
            'latest_version': current_version, 'update_available': False,
            'release_url': fallback_url, 'releases_url': fallback_url,
            'error': msg, 'notes': '', 'assets': [],
        }
    except Exception as exc:
        return {
            'ok': False, 'repo': slug, 'current_version': current_version,
            'latest_version': current_version, 'update_available': False,
            'release_url': fallback_url, 'releases_url': fallback_url,
            'error': str(exc), 'notes': '', 'assets': [],
        }


def is_safe_external_url(url: str) -> bool:
    """Allow strictly official HTTPS pages (GitHub, OpenRouter, Google AI Studio, OpenAI, Ollama)."""
    try:
        parsed = urllib.parse.urlparse(str(url or '').strip())
    except Exception:
        return False
    if parsed.scheme != 'https' or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    allowed = (
        'github.com', 'openrouter.ai', 'aistudio.google.com',
        'ollama.com', 'platform.openai.com', 'developers.openai.com',
    )
    return host in allowed or any(host.endswith('.' + d) for d in allowed)


def open_release_page(url: str) -> bool:
    """Open release or official provider URL safely in the user's default browser."""
    if not is_safe_external_url(url):
        return False
    return bool(webbrowser.open(str(url).strip()))
