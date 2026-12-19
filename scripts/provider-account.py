"""Run the official Hermes credential manager in a dedicated private home."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.provider_accounts import PROVIDERS, account_home, saved_accounts


def main(state, source, python, provider, action):
    if os.geteuid() == 0 or not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError('Use a local desktop terminal as your normal user.')
    os.umask(0o077)
    state = Path(state)
    home = account_home(state, provider)
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    descriptor = os.open(home / 'setup.lock', os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Account setup is already open.') from None
        saved = saved_accounts(state)[provider]
        if action == 'remove' and saved:
            if input(f'Type REMOVE to forget the local {provider} credential: ').strip() != 'REMOVE':
                return
            args = ['remove', provider, 'Jarvis']
        elif action == 'connect' and not saved:
            print(f'Jarvis account setup for {provider}. Connecting alone does not switch your model.')
            args = ['add', provider, '--type', PROVIDERS[provider], '--label', 'Jarvis']
        else:
            raise ValueError('Refresh the account list before continuing.')
        env = {key: os.environ[key] for key in ('LANG', 'TERM', 'COLORTERM', 'USER') if key in os.environ}
        env.update(HOME=str(home), HERMES_HOME=str(home), PYTHONPATH=source, PATH='/usr/bin:/bin',
                   PYTHONNOUSERSITE='1', HERMES_DISABLE_LAZY_INSTALLS='1', DO_NOT_TRACK='1')
        subprocess.run([python, '-m', 'hermes_cli.main', 'auth', *args], cwd=home, env=env, check=True)
        if saved_accounts(state)[provider] != (action == 'connect'):
            raise ValueError('Hermes did not confirm the requested credential change.')
        print('Done. Refresh accounts in Jarvis Settings.')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except (KeyboardInterrupt, EOFError, subprocess.CalledProcessError):
        sys.exit('Account setup cancelled or failed. Check the Hermes message above.')
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
