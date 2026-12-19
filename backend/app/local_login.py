"""Allow a direct browser on the same Linux account to start a local session."""
import asyncio
import os
from pathlib import Path
import subprocess
import time

from fastapi import HTTPException

from .lan import normalize_private_ipv4


def owns_loopback_socket(client_port: int, server_port: int) -> bool:
    # Match the client end, never the accepted socket (owned by Jarvis).
    # Some browsers use an IPv4-mapped IPv6 socket to reach 127.0.0.1.
    for table, address in (('tcp', '0100007F'), ('tcp6', '0000000000000000FFFF00000100007F')):
        local = f'{address}:{client_port:04X}'
        remote = f'{address}:{server_port:04X}'
        try:
            with (Path('/proc/net') / table).open() as rows:
                for row in rows:
                    fields = row.split()
                    if len(fields) >= 10 and fields[1:4] == [local, remote, '01']:
                        return fields[7] == str(os.geteuid()) and fields[9] != '0'
        except OSError:
            continue
    return False


def local_browser(request, settings) -> bool:
    # A development proxy owns its upstream connection. Require approval there.
    if (settings.lan_mode or request.scope.get('server') != ('127.0.0.1', settings.port)
            or request.headers.get('host') not in {f'127.0.0.1:{settings.port}', f'localhost:{settings.port}'}):
        return False
    return owns_loopback_socket(request.client.port, settings.port)


def browser_address(request, settings) -> str:
    """Only direct browser requests may ask the desktop for access."""
    headers = request.headers
    if (not request.client or headers.get('sec-fetch-site') != 'same-origin'
            or headers.get('origin') != f"{request.url.scheme}://{headers.get('host')}"
            or 'authorization' in headers or 'forwarded' in headers
            or any(key.startswith('x-forwarded-') for key in headers)):
        raise HTTPException(403, 'Use a direct connection from the Jarvis browser page.')
    if settings.lan_mode:
        try:
            return normalize_private_ipv4(request.client.host)
        except ValueError:
            raise HTTPException(403, 'Use a private LAN connection.') from None
    if request.client.host != '127.0.0.1':
        raise HTTPException(403, 'Local browser required.')
    return request.client.host


def ask_desktop(address: str, reference: str) -> bool:
    keys = {'PATH', 'HOME', 'USER', 'LANG', 'DISPLAY', 'WAYLAND_DISPLAY',
            'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS', 'XDG_CURRENT_DESKTOP', 'XAUTHORITY'}
    env = {k: v for k, v in os.environ.items() if k in keys}
    message = (f'Allow the browser at {address} to control Jarvis on this PC?\n\n'
               f'Check that its screen shows {reference}. Only allow a request you initiated.\n\n'
               'Access includes personal data and desktop controls for up to 12 hours.')
    try:
        result = subprocess.run(
            ['/usr/bin/zenity', '--question', '--default-cancel', '--no-markup', '--timeout=60',
             '--title=Jarvis browser access', '--ok-label=Allow access', '--cancel-label=Deny',
             '--text=' + message], env=env, timeout=65, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(503, 'Cannot open the approval dialog. Check Zenity on the Jarvis PC.') from None
    return result.returncode == 0


class DesktopApproval:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.next_request = 0.0

    async def confirm(self, address: str, reference: str):
        if self.lock.locked() or time.monotonic() < self.next_request:
            raise HTTPException(429, 'Another access request was just made. Wait a moment and retry.')
        async with self.lock:
            self.next_request = time.monotonic() + 10
            if not await asyncio.to_thread(ask_desktop, address, reference):
                raise HTTPException(403, 'Access was declined or timed out on the Jarvis PC.')
