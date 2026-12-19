"""Private subprocess transports for authenticated Hermes cloud requests."""
import asyncio
from contextlib import asynccontextmanager, suppress
import json
from pathlib import Path
import re
import tempfile
import time

import anyio
from fastapi import HTTPException

from .config import ROOT
from .memory import redact
from .provider_accounts import account_home
from .runtime import discover_runtime

LIMIT = 1024 * 1024
FAILURE = 'Hermes could not complete the provider request. Check credentials, model access and quota.'


def runtime_for(settings):
    runtime = discover_runtime(ROOT, environ={'HERMES_SOURCE': settings.hermes_source,
                                             'HERMES_PYTHON': settings.hermes_python})
    if (runtime.source / '.env').exists():
        raise HTTPException(409, 'Cloud chat requires a Hermes source checkout without a shared .env.')
    return runtime


@asynccontextmanager
async def process(settings, runtime, operation, provider):
    with tempfile.TemporaryDirectory(prefix='jarvis-chat-') as temp:
        home = account_home(settings.state_dir, provider).resolve() if operation == 'credential' else Path(temp)
        pythonpath = str(runtime.source)
        if provider == 'anthropic':
            pythonpath += ':' + str(ROOT / '.runtime/cloud-sdk')
        env = dict(HOME=str(home), HERMES_HOME=str(home), PYTHONPATH=pythonpath,
                   PATH='/usr/bin:/bin', PYTHONNOUSERSITE='1', HERMES_DISABLE_LAZY_INSTALLS='1',
                   DO_NOT_TRACK='1', HF_HUB_DISABLE_TELEMETRY='1')
        proc = await asyncio.create_subprocess_exec(
            str(runtime.python), str(ROOT / 'backend/app/cloud_worker.py'), operation, cwd=temp, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            limit=LIMIT)
        try:
            yield proc
        finally:
            with anyio.CancelScope(shield=True):
                if proc.returncode is None:
                    with suppress(ProcessLookupError):
                        proc.kill()
                # A cancelled or oversized stream can leave stdout paused at
                # its buffer limit. Drain it so wait() can observe pipe EOF.
                while await proc.stdout.read(65536):
                    pass
                await proc.wait()


async def worker(settings, operation, provider, **args):
    async with process(settings, runtime_for(settings), operation, provider) as proc:
        try:
            payload = json.dumps(dict(operation=operation, provider=provider, **args)).encode()
            out, _ = await asyncio.wait_for(proc.communicate(payload), 35)
            if proc.returncode or len(out) > LIMIT:
                raise ValueError
            return json.loads(out)
        except (TimeoutError, ValueError, OSError):
            raise HTTPException(502, FAILURE) from None


class ReplySlot:
    """Keep at most one unused interpreter ready. It has no account or prompt."""
    def __init__(self, settings):
        self.settings = settings
        self.blank = None
        self.expiry = None

    async def close(self):
        if self.blank:
            _, _, context, _ = self.blank
            self.blank = None
            self.expiry.cancel()
            await context.__aexit__(None, None, None)

    async def prepare(self, provider):
        runtime = runtime_for(self.settings)
        if self.blank and self.blank[:2] == (provider, runtime) and self.blank[3].returncode is None:
            return
        await self.close()
        context = process(self.settings, runtime, 'reply', provider)
        proc = await context.__aenter__()
        self.blank = (provider, runtime, context, proc)
        self.expiry = asyncio.get_running_loop().call_later(60, self._expire, proc)

    def _expire(self, proc):
        if self.blank and self.blank[3] is proc:
            # Detach this exact process before scheduling cleanup. A new
            # request can already have installed a replacement when it runs.
            context = self.blank[2]
            self.blank = None
            asyncio.create_task(context.__aexit__(None, None, None))

    @asynccontextmanager
    async def take(self, provider):
        await self.prepare(provider)
        _, _, context, proc = self.blank
        self.blank = None
        self.expiry.cancel()
        try:
            yield proc
        finally:
            await context.__aexit__(None, None, None)


def safe_preview(text, key):
    # Hold the unfinished word (a token can span deltas). Defer credential-like
    # content and structured responses to the final whole-message redactor.
    if (key in text or re.search(r'[{}\[\]:=]|\b(?:bearer|password|secret|token|authorization)\b', text, re.I)
            or redact(text) != text):
        return ''
    words = text.rsplit(maxsplit=1)
    return text.strip() if text[-1:].isspace() else words[0].strip() if len(words) == 2 else ''


async def reply_frames(proc, provider, **args):
    payload = json.dumps(dict(operation='reply', provider=provider, **args)).encode()
    proc.stdin.write(payload)
    await proc.stdin.drain()
    proc.stdin.close()
    total = 0
    draft = last = ''
    sent = 0
    while line := await proc.stdout.readline():
        total += len(line)
        if total > LIMIT:
            raise ValueError
        frame = json.loads(line)
        if not isinstance(frame, dict):
            raise ValueError
        if isinstance(frame.get('answer'), str):
            answer = frame['answer']
            if not answer.strip() or args['key'] in answer:
                raise ValueError
            yield 'delta', redact(answer)
            return
        if not isinstance(frame.get('text'), str):
            raise ValueError
        draft += frame['text']
        if len(draft) <= 16000 and time.monotonic() - sent >= .09:
            text = safe_preview(draft, args['key'])
            if text and text != last:
                last, sent = text, time.monotonic()
                yield 'preview', text
    raise ValueError('No completed answer')
