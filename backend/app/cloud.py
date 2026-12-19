"""Explicit cloud conversations. No local transcript or gateway credentials cross this boundary."""
import asyncio
import hashlib
import json
import re
from contextlib import aclosing, suppress
import uuid
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .cloud_process import FAILURE, ReplySlot, reply_frames, worker
from .cloud_profile import ProfileChoice, preview, reviewed_profile
from .memory import redact
from .preferences import preference, suggest
from .map_chat import cloud_map_request
from .weather_chat import weather_city, weather_report
from .provider_accounts import saved_accounts
from .streaming import ClosingStreamingResponse, with_heartbeat


class CatalogRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    provider: Literal['openai-api', 'openai-codex', 'anthropic']


class ModelRequest(CatalogRequest):
    model: str = Field(min_length=1, max_length=100)


class CloudRequest(ModelRequest):
    text: str = Field(min_length=1, max_length=16000)
    session_id: uuid.UUID | None = None
    profile: ProfileChoice | None = None


def chat_models(provider, rows):
    pattern = (r'claude-(?:opus|haiku|sonnet|fable|[0-9])[-a-z0-9.]*' if provider == 'anthropic'
               else r'gpt-[4-9][a-z0-9.-]*')
    excluded = ('audio', 'image', 'realtime', 'search', 'translate', 'transcribe', 'tts', 'live',
                'embedding', 'moderation', 'deep-research', 'computer-use')
    names = {name for name in rows if isinstance(name, str) and len(name) <= 100
             and re.fullmatch(pattern, name) and not any(x in name for x in excluded)}
    return sorted(names, reverse=True)


def recent_history(messages):
    # Drop whole exchanges, never a partial answer or an orphaned user message.
    history = messages[-12:]
    while history and sum(len(row['content']) for row in history) > 16000:
        history = history[2:]
    return history


def register_cloud(app, settings, sessions, local_maintenance, chat_lock, active, shortcut_audio_busy, memory, maps, information):
    slot = ReplySlot(settings)

    async def warm(provider):
        # Warming is optional. A failed warm-up can be retried on demand.
        with suppress(OSError, ValueError, HTTPException):
            await slot.prepare(provider)

    def browser(request):
        if not local_maintenance(request):
            raise HTTPException(403, 'Cloud chat is available only on the Jarvis PC.')
        owner = hashlib.sha256(request.cookies.get('jarvis_session', '').encode()).hexdigest()
        if owner not in sessions:
            raise HTTPException(401, 'Pair this browser again.')
        return sessions[owner]

    async def account(provider):
        if not saved_accounts(settings.state_dir)[provider]:
            raise HTTPException(409, 'Connect this account in Settings and load its models.')
        return await worker(settings, 'credential', provider)

    @app.post('/api/cloud/models')
    async def list_models(body: CatalogRequest, request: Request):
        session = browser(request)
        if chat_lock.locked():
            raise HTTPException(409, 'Wait for the current request to finish.')
        async with chat_lock:
            auth = await account(body.provider)
            rows = await worker(settings, 'catalog', body.provider, key=auth['key'])
            models = chat_models(body.provider, rows)
            session.setdefault('catalogs', {})[body.provider] = (auth['account'], models)
            if models:
                await warm(body.provider)
            return {'models': models}

    @app.post('/api/cloud/codex-usage')
    async def codex_usage(request: Request):
        browser(request)
        if chat_lock.locked():
            raise HTTPException(409, 'Wait for the current request to finish.')
        async with chat_lock:
            if not saved_accounts(settings.state_dir)['openai-codex']:
                raise HTTPException(409, 'Sign in to OpenAI Codex in Settings to check usage.')
            try:
                auth = await account('openai-codex')
                return await worker(settings, 'usage', 'openai-codex', key=auth['key'])
            except (HTTPException, ValueError, OSError, KeyError):
                raise HTTPException(502, 'Codex usage unavailable. Retry later or check your Codex sign-in.') from None

    def model_target(session, body):
        catalog = session.get('catalogs', {}).get(body.provider)
        if not catalog or body.model not in catalog[1]:
            raise HTTPException(409, 'Load models in Settings and select an available cloud model.')
        return body.provider, body.model, catalog[0]

    @app.post('/api/cloud/profile')
    async def profile_preview(body: ModelRequest, request: Request):
        session = browser(request)
        return await preview(session, model_target(session, body), memory)

    @app.post('/api/cloud/chat')
    async def cloud_chat(body: CloudRequest, request: Request):
        session = browser(request)
        target = (*model_target(session, body), body.profile)
        if redact(body.text) != body.text:
            raise HTTPException(400, 'This looks like a credential. Remove it before sending a cloud message.')
        if not body.text.strip():
            raise HTTPException(400, 'Message is empty.')
        if chat_lock.locked() or shortcut_audio_busy():
            raise HTTPException(409, 'Wait for the current request or announcement to finish.')
        identifier = str(body.session_id or uuid.uuid4())
        previous = session.get('cloud')
        history = []
        if body.session_id:
            if not previous or previous[:2] != (identifier, target):
                raise HTTPException(409, 'Start a new conversation for this account and model.')
            history = previous[2]

        await chat_lock.acquire()
        state = {'cancel': asyncio.Event(), 'closed': asyncio.Event(), 'stop_confirmed': False,
                 'tools': frozenset(), 'native_turn': None, 'prompt_hash': '', 'answer_mode': 'local', 'online_kinds': frozenset()}
        active[identifier] = state

        def release():
            if active.pop(identifier, None) is state:
                state['closed'].set()
                chat_lock.release()

        def event(**data):
            return 'data: ' + json.dumps(data) + '\n\n'

        async def events():
            yield event(type='session', session_id=identifier)
            yield event(type='state', state='thinking')
            try:
                if personal := preference(body.text):
                    yield event(type='state', state='thinking', label='Checking Hermes memory locally…')
                    summary = await suggest(memory, personal)
                    session['cloud'] = (identifier, target, history)
                    yield event(type='delta', text=summary)
                    yield event(type='done')
                    return
                if (city := weather_city(body.text)) is not None:
                    yield event(type='state', state='thinking', label='Checking local weather…')
                    summary = await weather_report(city, information)
                    session['cloud'] = (identifier, target, history)
                    yield event(type='delta', text=summary)
                    yield event(type='done')
                    return
                location = cloud_map_request(body.text)
                if location:
                    # Only a direct user command may drive the local map. Neither the
                    # location nor the returned summary belongs in provider history.
                    if location == 'open':
                        yield event(type='map_open')
                        summary = 'Map opened.'
                    else:
                        yield event(type='map_locating')
                        try:
                            result = await maps.lookup(location)
                            yield event(type='map', receipt=result['map_receipt'])
                            summary = result['verified_summary']
                        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
                            summary = str(exc) if type(exc) is ValueError else 'The map provider returned an invalid result.'
                            yield event(type='map_error', message=summary)
                    session['cloud'] = (identifier, target, history)
                    yield event(type='delta', text=summary)
                    yield event(type='done')
                    return
                auth = await account(body.provider)
                if auth['account'] != target[2]:
                    raise HTTPException(409, 'The account changed. Reload models and start a new conversation.')
                context = {}
                if body.profile:
                    context['profile'], epoch = await reviewed_profile(session, target[:3], memory, body.profile)
                yield event(type='state', state='thinking', label='Waiting for ' + body.model + '…')
                def check_profile():
                    if body.profile and epoch != memory.epoch:
                        session.pop('cloud', None)
                        raise HTTPException(409, 'Memory changed during this reply. Review the profile again.')

                async with slot.take(body.provider) as proc:
                    check_profile()
                    frames = reply_frames(proc, body.provider, key=auth['key'], model=body.model,
                                          text=body.text, history=history, **context)
                    async with asyncio.timeout(115), aclosing(frames):
                        async for kind, text in frames:
                            if kind == 'preview':
                                check_profile()
                                yield event(type='preview', text=text)
                            else:
                                answer = text
                check_profile()
                session['cloud'] = (identifier, target, recent_history(history + [
                    {'role': 'user', 'content': body.text}, {'role': 'assistant', 'content': answer}]))
                yield event(type='delta', text=answer)
                await warm(body.provider)
                yield event(type='done')
            except HTTPException as exc:
                yield event(type='error', message=exc.detail)
            except (OSError, ValueError, KeyError):
                yield event(type='error', message=FAILURE)

        return ClosingStreamingResponse(with_heartbeat(events(), cancel=state['cancel']), release,
                                        media_type='text/event-stream', headers={'X-Accel-Buffering':'no'})

    return slot
