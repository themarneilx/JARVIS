import asyncio
from contextlib import asynccontextmanager
import json
from types import SimpleNamespace

import pytest

from app import cloud_process


@pytest.fixture
def anyio_backend():
    return 'asyncio'


class Pipe:
    def write(self, data):
        self.data = json.loads(data)

    async def drain(self):
        pass

    def close(self):
        pass


async def stream(*frames):
    proc = SimpleNamespace(stdin=Pipe(), stdout=asyncio.StreamReader())
    for frame in frames:
        proc.stdout.feed_data(json.dumps(frame).encode() + b'\n')
    proc.stdout.feed_eof()
    results = [item async for item in cloud_process.reply_frames(
        proc, 'openai-codex', key='fixture-key', model='gpt-6-luna', text='Hi', history=[])]
    assert proc.stdin.data['operation'] == 'reply'
    return results


@pytest.mark.anyio
async def test_previews_never_replace_final_validation():
    assert await stream({'text':'Hello there'}, {'answer':'Hello again.'}) == [
        ('preview','Hello'), ('delta','Hello again.')]
    for incomplete in ([], [{'text':'Incomplete answer'}], [{'answer':'fixture-key'}], [{'answer':''}]):
        with pytest.raises(ValueError):
            await stream(*incomplete)
    assert await stream({'text':'API key: sk-examplecredential'}, {'answer':'password=private'}) == [
        ('delta','[redacted credential]')]
    assert cloud_process.safe_preview('Here is fixture-ke', 'fixture-key') == 'Here is'
    assert cloud_process.safe_preview('Here is fixture-key now', 'fixture-key') == ''


@pytest.mark.anyio
async def test_prepared_interpreter_is_disposable_and_expires(monkeypatch):
    closed = []
    @asynccontextmanager
    async def fake(settings, runtime, operation, provider):
        proc = SimpleNamespace(returncode=None)
        try:
            yield proc
        finally:
            closed.append(id(proc))
    monkeypatch.setattr(cloud_process, 'runtime_for', lambda _: 'fixture')
    monkeypatch.setattr(cloud_process, 'process', fake)
    slot = cloud_process.ReplySlot(None)
    await slot.prepare('openai-codex')
    warm = slot.blank[3]
    async with slot.take('openai-codex') as proc:
        assert proc is warm
    assert closed == [id(warm)]
    await slot.prepare('anthropic')
    spare = slot.blank[3]
    assert spare is not warm
    slot._expire(warm)
    assert slot.blank[3] is spare
    slot._expire(spare)
    await asyncio.sleep(0)
    assert closed == [id(warm), id(spare)]
    await slot.close()
