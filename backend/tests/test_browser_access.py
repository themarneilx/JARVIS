from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from app import local_login
from app.config import Settings
from app.main import create_app

LOCAL = 'http://127.0.0.1:8787'
LAN = 'https://192.168.20.3:8787'
RESUME = {'method': 'resume'}
REQUEST = {'method': 'request', 'reference': '3B27FF01'}
LOGIN = '/api/auth/login'


@pytest.fixture
def anyio_backend():
    return 'asyncio'


def browser(tmp_path, lan=False, address=None):
    origin = LAN if lan else LOCAL
    settings = Settings(state_dir=tmp_path, lan_mode=lan, lan_host='192.168.20.3' if lan else '')
    peer = address or ('192.168.20.4' if lan else '127.0.0.1')
    transport = httpx.ASGITransport(app=create_app(settings), client=(peer, 54321))
    return httpx.AsyncClient(transport=transport, base_url=origin,
                             headers={'origin': origin, 'sec-fetch-site': 'same-origin'})


@pytest.mark.anyio
async def test_same_account_resume_logout_and_csrf(tmp_path, monkeypatch):
    peer = Mock(return_value=True)
    monkeypatch.setattr(local_login, 'owns_loopback_socket', peer)
    async with browser(tmp_path) as client:
        assert not (tmp_path / 'login.token').exists()
        assert (await client.get('/api/telemetry')).status_code == 401
        csrf = (await client.post(LOGIN, json=RESUME)).json()['csrf']
        peer.assert_called_once_with(54321, 8787)
        assert (await client.post(LOGIN, json=RESUME)).json()['csrf'] == csrf
        assert (await client.post('/api/auth/logout')).status_code == 403
        assert (await client.post('/api/auth/logout', headers={'x-csrf-token': csrf})).status_code == 200
        peer.return_value = False
        assert (await client.post(LOGIN, json=RESUME)).json() == {'approval_required': True}
        assert (await client.get('/api/auth/session')).status_code == 401


@pytest.mark.anyio
async def test_remote_needs_real_decision_and_session_resumes(tmp_path, monkeypatch):
    decision = Mock(return_value=True)
    monkeypatch.setattr(local_login, 'ask_desktop', decision)
    async with browser(tmp_path, lan=True) as client:
        assert (await client.post(LOGIN, json=RESUME)).json() == {'approval_required': True}
        assert (await client.get('/api/auth/session')).status_code == 401
        assert (await client.post(LOGIN, json={**REQUEST, 'reference':'--help'})).status_code == 422
        assert not decision.called
        accepted = await client.post(LOGIN, json=REQUEST)
        assert 'secure' in accepted.headers['set-cookie'].lower()
        assert (await client.post(LOGIN, json=RESUME)).json() == accepted.json()
        decision.assert_called_once_with('192.168.20.4', REQUEST['reference'])


@pytest.mark.anyio
async def test_rejection_and_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(local_login, 'ask_desktop', lambda *_: False)
    async with browser(tmp_path, lan=True) as client:
        assert (await client.post(LOGIN, json=REQUEST)).status_code == 403
        assert (await client.post(LOGIN, json=REQUEST)).status_code == 429
        assert not client.cookies


@pytest.mark.anyio
async def test_login_rejects_wrong_site_forwarding_and_public_peer(tmp_path, monkeypatch):
    monkeypatch.setattr(local_login, 'ask_desktop', lambda *_: pytest.fail('Unexpected dialog'))
    async with browser(tmp_path) as client:
        for headers in ({'sec-fetch-site':'cross-site'}, {'x-forwarded-for':'127.0.0.1'},
                        {'authorization':'Bearer private'}, {'origin':'http://localhost:8787'}):
            assert (await client.post(LOGIN, headers=headers, json=REQUEST)).status_code == 403
    async with browser(tmp_path, lan=True, address='203.0.113.4') as client:
        assert (await client.post(LOGIN, json=REQUEST)).status_code == 403


def test_socket_owner_checks_client_not_server(tmp_path, monkeypatch):
    real_open = Path.open
    monkeypatch.setattr(local_login.os, 'geteuid', lambda: 3000)
    def fake_open(path, *a, **kw):
        return real_open(tmp_path / path.name if path.parent == Path('/proc/net') else path, *a, **kw)
    monkeypatch.setattr(Path, 'open', fake_open)
    server, client = '0100007F:2253', '0100007F:D431'
    table = tmp_path / 'tcp'
    table.write_text(f'0: {server} {client} 01 - - - 3000 0 1234\n1: {client} {server} 01 - - - 5000 0 5678\n')
    assert not local_login.owns_loopback_socket(54321, 8787)
    table.write_text(f'0: {client} {server} 01 - - - 3000 0 5678\n')
    assert local_login.owns_loopback_socket(54321, 8787)
