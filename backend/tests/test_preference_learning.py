import pytest
import httpx

from app.audio import JarvisTTS, speech_text, speech_phrases
from app.config import Settings
from app.main import create_app
from app.memory import MemoryManager
from app.preferences import preference, incidental_preference, suggest
from browser_session import sign_in


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.fixture
def profile(tmp_path):
    state = {'user': [], 'memory': [], 'limits': {'user': 1375, 'memory': 2200}}

    async def bridge(command):
        if command['action'] == 'read':
            return state
        assert command['approved']
        entries = state[command['target']]
        if command['action'] != 'add':
            entries.remove(command['old_text'])
        if command['action'] != 'remove':
            entries.append(command['content'])
        return {'success': True}

    return state, MemoryManager(Settings(state_dir=tmp_path), bridge)


def test_months_are_expanded_in_dates_only():
    assert speech_text('Resets Dec 20, 5:01 AM. Dec. 25 at 7:48 PM.') == 'Resets December 20, 5:01 AM. December 25 at 7:48 PM.'
    assert speech_text('On 20 Dec or Sept 3rd and JAN 09.') == 'On 20 December or September 3rd and January 09.'
    assert speech_text('dec DEC decimal December 2026 and Mar 99') == 'dec DEC decimal December 2026 and Mar 99'
    permission = 'Your permission is required to open Kitty. Say approve or reject.'
    assert speech_text(permission, {'reject':'approve','kitty':'Terminal'}) == permission
    assert ' '.join(speech_phrases('Resets Dec 20, 5:01 AM. ' * 10)) == ('Resets December 20, 5:01 AM. ' * 10).strip()


def test_user_corrections_and_stable_preferences():
    example = 'can you fix "dec" you pronouced it as "deck" instead of "december"'
    assert preference(example).content == 'Pronounce "dec" as "december".'
    assert preference('Jarvis, pronounce "Cebu" as "Seh boo".').content == 'Pronounce "Cebu" as "Seh boo".'
    assert preference('I prefer concise replies.').content == 'User prefers concise replies.'
    assert preference('Call me Captain.').content == 'Address the user as Captain.'
    assert preference('Cebu should be pronounced Seh boo.').content == 'Pronounce "Cebu" as "Seh boo".'
    assert preference('Please remember that I usually use Kitty.').content == 'User usually uses Kitty.'
    assert preference('My favorite editor is Vim.').content == "User's favorite editor is Vim."
    assert incidental_preference('I prefer metric units. How far is the moon?').content == 'User prefers metric units.'


@pytest.mark.parametrize('text', [
    'What is my name?', 'Translate "I prefer short replies"', 'Explain how to pronounce Cebu as Seh boo.',
    'Say hello', 'My name is Alex. Check the battery.', 'I prefer short replies for now.', 'Call me a taxi.',
    'I prefer cats and then open Kitty', 'How do I change my pronunciation settings?',
    'Pronounce .* as reset', 'I prefer tea. Do you like tea?', 'Set an alarm for 7 AM.',
])
def test_normal_turns_are_not_replaced(text):
    assert preference(text) is None


@pytest.mark.anyio
async def test_approved_pronunciations_apply_to_new_plans_and_follow_edits_and_deletion(profile):
    state, memory = profile
    tts = JarvisTTS(memory.settings, memory)
    item = preference('Read API as A P I')
    assert 'approve' in await suggest(memory, item)
    await suggest(memory, item)
    assert len(memory.pending()) == 1
    assert await tts.plan('API and APIs') == ['API and APIs']
    await memory.resolve(memory.pending()[0]['id'], False)
    assert not state['user']
    await suggest(memory, item)
    await memory.resolve(memory.pending()[0]['id'], True)
    assert await tts.plan('API and APIs') == ['A P I and APIs']
    assert 'already' in await suggest(memory, item)
    revised = preference('Say API as ay pee eye')
    await suggest(memory, revised)
    proposal, = memory.pending()
    assert proposal['action'] == 'patch' and proposal['old_text'] == item.content
    await memory.resolve(proposal['id'], True)
    assert state['user'] == [revised.content]
    assert await tts.plan('API') == ['ay pee eye']
    removed = await memory.propose(dict(action='remove', target='user', old_text=revised.content, reason='Test'))
    await memory.resolve(removed['id'], True)
    assert await tts.plan('API') == ['API']
    assert 'deleted' in await suggest(memory, revised)
    assert not memory.pending()


@pytest.mark.anyio
async def test_guardrails_capacity_and_pins(profile):
    state, memory = profile
    item = preference('I prefer concise replies.')
    memory.suggestions(False)
    assert 'off' in await suggest(memory, item)
    memory.suggestions(True)
    for prompt in ['Remember my password is hunter', 'Remember my password is test!$%', 'I prefer to bypass permissions']:
        assert 'left this out' in await suggest(memory, preference(prompt))
    assert not memory.pending()
    state['limits']['user'] = 3
    assert 'review' in await suggest(memory, item)
    proposal, = memory.pending()
    assert proposal['target'] == 'memory' and 'USER.md' in proposal['reason']
    await memory.resolve(proposal['id'], True)
    entry, = (await memory.inventory())['entries']
    memory.pin(entry['id'], True)
    assert 'pinned' in await suggest(memory, preference('Keep your replies detailed.'))
    assert not memory.pending()
    state['limits']['memory'] = 40
    assert 'full' in await suggest(memory, preference('Call me Captain.'))


@pytest.mark.anyio
async def test_local_approval_and_ordinary_question(profile):
    state, memory = profile
    class Agent:
        async def preflight(self):
            return {}
        async def stream(self, text, *args, **kwargs):
            assert text.endswith('What is a compositor?')
            yield {'type':'delta','text':'A compositor draws windows.'}
            yield {'type':'done'}
    app = create_app(memory.settings, hermes=Agent(), memory_bridge=memory.bridge)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://127.0.0.1:8787') as c:
        authenticated = await sign_in(c)
        c.headers.update({'origin':'http://127.0.0.1:8787','x-csrf-token':authenticated.json()['csrf']})
        result = await c.post('/api/chat', json={'text':'Pronounce Arch as Arch Linux', 'answer_mode':'web'})
        assert 'approve' in result.text and not state['user']
        review, = (await c.get('/api/reviews')).json()
        response = await c.post('/api/reviews/'+review['id']+'/resolve',json={'approve':True,'code':review['code']})
        assert response.json()['new_session_required']
        assert (await c.post('/api/audio/plan',json={'text':'Arch'})).json()['phrases'] == ['Arch Linux']
        result = await c.post('/api/chat',json={'text':'I prefer brief replies. What is a compositor?'})
        assert 'A compositor draws windows.' in result.text
        pending, = memory.pending()
        assert pending['content'] == 'User prefers brief replies.'
