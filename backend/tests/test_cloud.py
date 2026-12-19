"""Provider transport is simulated. These tests never use real account credentials."""
import json
from contextlib import asynccontextmanager
import uuid

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app import cloud
from browser_session import sign_in
from app.config import Settings
from app.main import create_app

ORIGIN = 'http://127.0.0.1:8787'
PROMPT = {'provider': 'openai-api', 'model': 'gpt-6.2-sol', 'text': 'Introduce yourself.'}


def test_filter_and_bound_context():
    ids = ['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-haiku-5-5', 'gpt-6.2-sol',
           'gpt-5.4-mini', 'gpt-image-1', 'gpt-4o-audio-preview', 'https://example.test', None]
    assert cloud.chat_models('openai-api', ids) == ['gpt-6.2-sol', 'gpt-5.4-mini']
    assert set(cloud.chat_models('anthropic', ids)) == set(ids[:3])
    turns = [{'content': str(i)} for i in range(24)]
    assert cloud.recent_history(turns) == turns[-12:]
    turns[-4]['content'] = 'a' * 16000
    assert cloud.recent_history(turns) == turns[-2:]


@pytest.fixture
def anyio_backend():
    return 'asyncio'


async def login(client, origin=ORIGIN):
    reply = await sign_in(client)
    return {'origin': origin, 'x-csrf-token': reply.json()['csrf']}


@pytest.fixture
async def web(tmp_path, monkeypatch):
    calls = []
    async def fake(settings, operation, provider, **kwargs):
        calls.append((operation, provider, kwargs))
        if operation == 'credential':
            return {'key':'private-key', 'account':'test-account'}
        if operation == 'catalog':
            return ['gpt-6.2-sol', 'gpt-5.4-mini', 'claude-opus-5-5']
        if kwargs['text'] == 'fail':
            raise HTTPException(502, 'Provider unavailable')
        return 'Test reply'
    class FakeSlot:
        def __init__(self, settings):
            self.settings = settings

        async def prepare(self, provider):
            pass

        @asynccontextmanager
        async def take(self, provider):
            yield self.settings

    async def replies(settings, provider, **kwargs):
        answer = await fake(settings, 'reply', provider, **kwargs)
        yield 'preview', 'Test'
        yield 'delta', answer

    monkeypatch.setattr(cloud, 'ReplySlot', FakeSlot)
    monkeypatch.setattr(cloud, 'reply_frames', replies)
    monkeypatch.setattr(cloud, 'worker', fake)
    monkeypatch.setattr(cloud, 'saved_accounts', lambda _: {p:True for p in ['openai-api','openai-codex','anthropic']})
    app = create_app(Settings(state_dir=tmp_path))
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        yield client, calls


@pytest.mark.anyio
async def test_requires_account_model_csrf_and_session(web, monkeypatch):
    client, calls = web
    assert (await client.post('/api/cloud/chat', json=PROMPT)).status_code == 401
    headers = await login(client)
    assert (await client.post('/api/cloud/chat', json=PROMPT)).status_code == 403
    assert (await client.post('/api/cloud/chat', headers=headers, json=PROMPT)).status_code == 409
    for extra in [{'provider':'custom'}, {'model':'gpt-6.2-sol','history':[]}, {'base_url':'https://other.test'}, {'key':'secret'}]:
        r = await client.post('/api/cloud/chat', headers=headers, json=PROMPT | extra)
        assert r.status_code == 422 and 'secret' not in r.text
    monkeypatch.setattr(cloud, 'saved_accounts', lambda _: {'openai-api':False})
    r = await client.post('/api/cloud/models', headers=headers, json={'provider':'openai-api'})
    assert r.status_code == 409 and not calls


@pytest.mark.anyio
async def test_private_thread_is_bound_to_browser_and_model(web):
    client, calls = web
    headers = await login(client)
    async def ask(**updates):
        return await client.post('/api/cloud/chat', headers=headers, json=PROMPT | updates)
    r = await client.post('/api/cloud/models', headers=headers, json={'provider':'openai-api'})
    assert r.json() == {'models':['gpt-6.2-sol', 'gpt-5.4-mini']}
    assert (await ask(session_id=str(uuid.uuid4()))).status_code == 409
    assert (await ask(model='gpt-unknown')).status_code == 409
    assert (await ask(text='API key: sk-privatefixturecredential')).status_code == 400
    assert [call[0] for call in calls] == ['credential','catalog']
    result = await ask()
    assert 'Test reply' in result.text and 'private-key' not in result.text
    identifier = json.loads(result.text.splitlines()[0][6:])['session_id']
    assert calls[-1][2]['history'] == []
    assert (await ask(session_id=identifier, model='gpt-5.4-mini')).status_code == 409
    assert (await ask(session_id=identifier, provider='openai-codex')).status_code == 409
    assert (await client.get('/api/conversations/'+identifier)).status_code == 409
    assert 'Test reply' in (await ask(session_id=identifier,text='Continue')).text
    assert [m['role'] for m in calls[-1][2]['history']] == ['user','assistant']
    assert 'Provider unavailable' in (await ask(text='fail')).text
    assert 'Test reply' in (await ask()).text
    assert calls[-1][2]['history'] == []
    headers = await login(client)
    assert (await ask(session_id=identifier)).status_code == 409


@pytest.mark.anyio
async def test_no_lan_cloud(tmp_path):
    origin = 'https://192.168.40.25:8787'
    app = create_app(Settings(state_dir=tmp_path, lan_mode=True, lan_host='192.168.40.25'))
    async with AsyncClient(transport=ASGITransport(client=('192.168.40.30', 5555), app=app), base_url=origin) as client:
        headers = await login(client, origin)
        for path, body in [('models', {'provider':'openai-api'}), ('chat', PROMPT), ('profile', {'provider':PROMPT['provider'], 'model':PROMPT['model']}), ('codex-usage', {})]:
            assert (await client.post('/api/cloud/'+path, json=body, headers=headers)).status_code == 403


@pytest.mark.parametrize('failure', ['tools', 'endpoint', 'provider', 'model', 'authentication', 'key_echo'])
def test_native_worker_rejects_route_drift_tool_access_and_error_output(monkeypatch, failure):
    import sys
    from types import SimpleNamespace
    from app.cloud_worker import reply, BASES

    def resolve(**kwargs):
        return {'provider': 'anthropic' if failure == 'provider' else 'openai-api',
                'base_url': BASES['openai-api'], 'api_mode': 'codex_responses'}

    def build(**kwargs):
        assert kwargs['enabled_toolsets'] == ['no_mcp'] and not kwargs['fallback_model']
        assert kwargs['skip_memory'] and kwargs['skip_background_review'] and kwargs['skip_context_files']
        def run(**turn):
            assert failure in {'authentication', 'key_echo'}, 'Unsafe agent ran'
            return {'failed': failure == 'authentication',
                    'final_response': 'fixture-key' if failure == 'key_echo' else 'upstream error'}
        return SimpleNamespace(provider=kwargs['provider'], valid_tool_names=set(),
                               tools=['terminal'] if failure == 'tools' else [],
                               model='other' if failure == 'model' else kwargs['model'],
                               base_url='https://other.test' if failure == 'endpoint' else kwargs['base_url'],
                               run_conversation=run)

    monkeypatch.setitem(sys.modules, 'hermes_cli.runtime_provider', SimpleNamespace(resolve_runtime_provider=resolve))
    monkeypatch.setitem(sys.modules, 'run_agent', SimpleNamespace(AIAgent=build))
    with pytest.raises(ValueError):
        reply('openai-api', 'fixture-key', PROMPT['model'], 'Hello', [])


@pytest.mark.anyio
async def test_codex_usage_requires_pairing_csrf_and_no_chat(web, monkeypatch):
    client, calls = web
    path = '/api/cloud/codex-usage'
    assert (await client.post(path)).status_code == 401
    headers = await login(client)
    assert (await client.post(path)).status_code == 403
    assert not calls
    data = {'windows': [{'label': 'Weekly', 'used': 13, 'reset': None}]}
    async def usage(settings, operation, provider, **kwargs):
        assert provider == 'openai-codex'
        calls.append(operation)
        if operation == 'credential':
            return {'key': 'private-key'}
        assert kwargs == {'key': 'private-key'}
        return data
    monkeypatch.setattr(cloud, 'worker', usage)
    assert (await client.post(path, headers=headers)).json() == data
    assert calls == ['credential', 'usage']
    monkeypatch.setattr(cloud, 'saved_accounts', lambda _: {'openai-codex': False})
    assert (await client.post(path, headers=headers)).status_code == 409


def test_usage_returns_only_measured_windows(monkeypatch):
    import sys
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from app.cloud_worker import usage, BASES
    now = datetime.now(timezone.utc)
    window = SimpleNamespace(label='Weekly', used_percent=37, reset_at=now)
    def fetch(provider, **kwargs):
        assert provider == 'openai-codex'
        assert kwargs == dict(api_key='fixture', base_url=BASES[provider], read_only=True)
        return SimpleNamespace(provider=provider, raw={'account':'private'}, unavailable_reason=None,
                               fetched_at=now, windows=[window])
    monkeypatch.setitem(sys.modules, 'agent.account_usage', SimpleNamespace(fetch_account_usage=fetch))
    assert usage('openai-codex', 'fixture') == {
        'checked': now.isoformat(), 'windows': [{'label':'Weekly','used':37,'reset':now.isoformat()}]}
    for bad in (None, -1, 101, float('nan')):
        window.used_percent = bad
        with pytest.raises(ValueError):
            usage('openai-codex', 'fixture')


@pytest.mark.anyio
async def test_reviewed_cloud_profile_is_read_only_and_bound_to_model_and_contents(tmp_path, monkeypatch, web):
    _, calls = web
    home = tmp_path / 'dedicated'
    home.mkdir()
    (home / 'SOUL.md').write_text('Example identity')
    native = {'user': ['Example preference', 'password=secret'], 'memory': ['Example fact']}
    async def bridge(payload):
        assert payload == {'action':'read'}
        return native
    app = create_app(Settings(state_dir=tmp_path, hermes_home=home), memory_bridge=bridge)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        headers = await login(client)
        async def post(route, body):
            return await client.post('/api/cloud/'+route, json=body, headers=headers)
        model = {'provider':PROMPT['provider'], 'model':PROMPT['model']}
        assert (await post('profile', model)).status_code == 409
        await post('models', {'provider':model['provider']})
        assert (await post('chat', PROMPT | {'profile':{'files':['.env'], 'review':str(uuid.uuid4())}})).status_code == 422
        assert 'Test reply' in (await post('chat', PROMPT)).text
        assert 'profile' not in calls[-1][2]
        preview = (await post('profile', model)).json()
        assert preview['content'] == {'SOUL.md':'Example identity','USER.md':'Example preference','MEMORY.md':'Example fact'}
        profile = {'review':preview['review'], 'files':['USER.md','SOUL.md']}
        shared = PROMPT | {'profile':profile}
        assert 'Profile or model changed' in (await post('chat', shared | {'model':'gpt-5.4-mini'})).text
        result = await post('chat', shared)
        assert 'Test reply' in result.text
        assert calls[-1][2]['profile'] == {'USER.md':'Example preference','SOUL.md':'Example identity'}
        sid = json.loads(result.text.splitlines()[0][6:])['session_id']
        assert (await post('chat', PROMPT | {'session_id':sid})).status_code == 409
        native['user'] = ['Changed since review']
        assert 'Profile or model changed' in (await post('chat', shared | {'session_id':sid})).text
        headers = await login(client)
        await post('models', {'provider':model['provider']})
        assert 'Profile or model changed' in (await post('chat', shared)).text
        assert sum(op == 'reply' for op, *_ in calls) == 2
        (home / 'SOUL.md').unlink()
        (home / 'SOUL.md').symlink_to(tmp_path / 'secret')
        assert (await post('profile', model)).status_code == 409


@pytest.mark.anyio
async def test_cloud_maps_use_only_the_requested_destination_and_skip_inference(web, monkeypatch):
    from app.information import Information
    client, calls = web
    headers = await login(client)
    async def send(text, session_id=None):
        result = await client.post('/api/cloud/chat', headers=headers,
                                   json=PROMPT | dict(text=text, session_id=session_id))
        assert result.status_code == 200
        return [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith('data: ')]

    await client.post('/api/cloud/models', headers=headers, json={'provider':PROMPT['provider']})
    before = calls.copy()
    events = await send('Open the map on the Jarvis app')
    sid = events[0]['session_id']
    assert any(e['type'] == 'map_open' for e in events)
    events = await send('Locate Cebu', sid)
    assert any(e['type'] == 'map_error' and 'disabled' in e['message'] for e in events)
    assert not any(e['type'] == 'map' for e in events)
    assert (await client.post('/api/information/settings', headers=headers, json={'enabled':True})).is_success
    queries = []

    async def fetch(self, provider, params):
        assert provider == 'map_search'
        queries.append(params['q'])
        return json.dumps([{'lat':10, 'lon':123, 'display_name':'Example place'}])
    monkeypatch.setattr(Information, 'fetch', fetch)
    events = await send('Hey Jarvis, show me Cebu on the map.', sid)
    assert queries == ['Cebu']
    assert [e['type'] for e in events] == ['session','state','map_locating','map','delta','done']
    view = await client.get('/api/maps/' + events[3]['receipt'])
    assert view.json()['selected_destination'] == 0
    assert calls == before
    normal = await send('Explain what a map projection is.', sid)
    assert any(e['type'] == 'preview' for e in normal)
    assert calls[-1][2]['history'] == []
    await send('Follow up', sid)
    assert calls[-1][2]['history'][-1]['content'] == 'Test reply'


@pytest.mark.parametrize('prompt,city', [
    ("hey jervis what's my weather today in mandawi city", 'mandawi city'),
    ('Jarvis, give me a weather report for Mandaue City, Cebu.', 'mandaue city cebu'),
    ('How’s the weather in Mandaue City today?', 'mandaue city'),
    ('What is the weather like today?', ''),
    ('Weather report', ''),
    ('Weather report for today in Mandaue City', 'mandaue city'),
    ('Please give me today’s weather.', ''),
    ('What is weather?', None),
    ('How does weather forecasting work?', None),
    ('Remind me to check the weather in Mandaue', None),
    ('Show me the weather in Cebu and open my files', None),
    ('Set an alarm with the weather at 7 am', None),
])
def test_cloud_current_weather_intent(prompt, city):
    from app.weather_chat import weather_city
    assert weather_city(prompt) == city


@pytest.mark.anyio
async def test_weather_uses_saved_coordinates_without_cloud_or_location_changes(web, monkeypatch):
    from app.information import Information

    client, calls = web
    headers = await login(client)
    await client.post('/api/cloud/models', headers=headers, json={'provider': PROMPT['provider']})
    before = calls.copy()
    requests = []

    async def fetch(self, provider, params):
        requests.append((provider, params))
        return json.dumps({'current': {'time':'2026-12-20T00:30', 'temperature_2m':25, 'weather_code':3},
                           'daily': {'time':['2026-12-20'], 'temperature_2m_min':[24],
                                     'temperature_2m_max':[30], 'precipitation_probability_max':[50]}})

    monkeypatch.setattr(Information, 'fetch', fetch)

    async def ask(text):
        response = await client.post('/api/cloud/chat', headers=headers, json=PROMPT | {'text':text})
        return next(e['text'] for e in (json.loads(line[6:]) for line in response.text.splitlines()
                                        if line.startswith('data: ')) if e['type'] == 'delta')

    assert 'disabled' in await ask('Weather today')
    place = dict(name='Mandaue City', country='Philippines', country_code='PH', id=1,
                 latitude=10.32, longitude=123.92, timezone='Asia/Manila')
    settings = {'enabled':True, 'location':place}
    await client.post('/api/information/settings', headers=headers, json=settings)
    assert 'different city' in await ask('Weather in London')
    assert not requests
    for prompt in ["hey jervis what's my weather today in mandawi city",
                   'What’s the weather in Mandaue City, Cebu?', 'Weather today']:
        report = await ask(prompt)
        assert all(string in report for string in ['Mandaue City', '25°C', '50%', 'Asia/Manila', 'Open-Meteo'])
    assert len(requests) == 1 and requests[0][0] == 'weather'
    assert requests[0][1]['latitude'] == place['latitude'] and 'query' not in requests[0][1]
    async def unavailable(*args, **kwargs):
        raise ValueError('private diagnostic')
    monkeypatch.setattr(Information, 'fetch', unavailable)
    await client.post('/api/information/settings', headers=headers, json=settings)
    assert 'try again' in await ask('Weather today')
    assert calls == before


@pytest.mark.anyio
async def test_chat_corrections_never_reach_cloud_history(tmp_path, web):
    _, calls = web
    async def bridge(payload):
        assert payload['action'] == 'read'
        return {'user': [], 'memory': []}
    app = create_app(Settings(state_dir=tmp_path), memory_bridge=bridge)
    async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
        headers = await login(client)
        await client.post('/api/cloud/models', headers=headers, json={'provider':PROMPT['provider']})
        before = calls.copy()
        response = await client.post('/api/cloud/chat',headers=headers,json=PROMPT | {'text':'I prefer short replies.'})
        assert 'review' in response.text and calls == before
        sid = json.loads(response.text.splitlines()[0][6:])['session_id']
        item, = (await client.get('/api/reviews')).json()
        assert item['content'] == 'User prefers short replies.'
        await client.post('/api/cloud/chat',headers=headers,json=PROMPT | {'session_id':sid})
        assert calls[-1][2]['history'] == []
