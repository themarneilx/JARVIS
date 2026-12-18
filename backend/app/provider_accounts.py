"""Credential setup lives outside both Hermes chat profiles."""
import json
import os
from pathlib import Path
import stat

PROVIDERS = {'openai-codex': 'oauth', 'openai-api': 'api_key', 'anthropic': 'api_key'}


def account_home(state: Path, provider: str) -> Path:
    if provider not in PROVIDERS:
        raise ValueError('Unknown account provider.')
    base = state / 'provider-accounts'
    home = base / provider
    if any(path.is_symlink() for path in (state, base, home)):
        raise ValueError('Account directories cannot be symlinks.')
    return home


def saved_accounts(state: Path) -> dict[str, bool]:
    saved = {}
    for name, kind in PROVIDERS.items():
        path = account_home(state, name) / 'auth.json'
        saved[name] = False
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_size > 1024 * 1024):
            raise ValueError('Check the permissions of the private Hermes account store.')
        try:
            rows = json.loads(path.read_bytes()).get('credential_pool', {}).get(name, [])
            saved[name] = any(row.get('label') == 'Jarvis' and row.get('auth_type') == kind
                              and bool(row.get('access_token')) for row in rows)
        except (AttributeError, ValueError, TypeError, OSError):
            raise ValueError('Could not read the private Hermes account store.') from None
    return saved


def account_command(root, settings, provider, action):
    from .runtime import discover_runtime
    runtime = discover_runtime(root, environ={'HERMES_SOURCE':settings.hermes_source,
                                              'HERMES_PYTHON':settings.hermes_python})
    if provider not in PROVIDERS or action not in ('connect', 'remove'):
        raise ValueError('Unknown account operation.')
    runner = root / 'scripts/provider-account.py'
    if not os.access('/usr/bin/kitty', os.X_OK) or not runner.is_file():
        raise ValueError('Account setup requires Kitty on the Jarvis PC.')
    return ['/usr/bin/kitty', '--detach', '--session', 'none', '--hold', '--title', 'Jarvis accounts',
            '--directory', str(root), '--', str(root / '.venv/bin/python'), str(runner),
            str(settings.state_dir.resolve()), str(runtime.source), str(runtime.python), provider, action]
