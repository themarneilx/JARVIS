"""Reviewed, read-only exports of the dedicated Jarvis profile."""
import hashlib
from pathlib import Path
from typing import Literal
import uuid

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .memory import redact

Source = Literal['SOUL.md', 'USER.md', 'MEMORY.md']
FILES = ('SOUL.md', 'USER.md', 'MEMORY.md')


class ProfileChoice(BaseModel):
    model_config = ConfigDict(extra='forbid')
    review: uuid.UUID
    files: list[Source] = Field(min_length=1, max_length=3)


def digest(text):
    return hashlib.sha256(text.encode()).digest()


async def read_profile(memory, files):
    home = memory.settings.hermes_home
    paths = [home, home / 'memories', home / 'SOUL.md',
             home / 'memories/USER.md', home / 'memories/MEMORY.md']
    if (home.resolve() == (Path.home() / '.hermes').resolve()
            or any(p.is_symlink() for p in paths)
            or any(p.exists() and (not p.is_file() or p.stat().st_nlink != 1
                                   or p.stat().st_size > 65536) for p in paths[2:])):
        raise ValueError
    content = {}
    if 'SOUL.md' in files:
        content['SOUL.md'] = (home / 'SOUL.md').read_text(encoding='utf-8').strip()
    if 'USER.md' in files or 'MEMORY.md' in files:
        entries = (await memory.inventory())['entries']
        for name, target in [('USER.md', 'user'), ('MEMORY.md', 'memory')]:
            if name in files:
                content[name] = '\n'.join(e['text'] for e in entries if e['target'] == target
                                         and not e['previously_deleted'] and redact(e['text']) == e['text'])
    return {name: text for name, text in content.items()
            if text.strip() and len(text) <= 16000 and redact(text) == text}


async def snapshot(memory, files):
    async with memory.lock:
        try:
            return await read_profile(memory, files), memory.epoch
        except (OSError, ValueError, KeyError, TypeError):
            raise HTTPException(409, 'Cannot read the dedicated Hermes profile. Check Memory and identity.') from None


async def preview(session, target, memory):
    content, epoch = await snapshot(memory, FILES)
    if not content:
        raise HTTPException(409, 'No shareable Hermes profile entries are available.')
    review = uuid.uuid4()
    reviews = session.setdefault('profile_reviews', {})
    if len(reviews) >= 8:
        reviews.pop(next(iter(reviews)))
    reviews[review] = (target, epoch, {name: digest(text) for name, text in content.items()})
    return {'review': review, 'content': content}


async def reviewed_profile(session, target, memory, choice):
    record = session.get('profile_reviews', {}).get(choice.review)
    stale = HTTPException(409, 'Profile or model changed. Review the Hermes profile and start a new chat.')
    if not record or record[0] != target or record[1] != memory.epoch:
        raise stale
    content, epoch = await snapshot(memory, choice.files)
    if (epoch != record[1] or len(content) != len(choice.files)
            or any(record[2].get(name) != digest(text) for name, text in content.items())):
        raise stale
    return content, epoch
