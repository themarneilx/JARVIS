"""Spoken dates and literal pronunciation entries from reviewed Hermes memory."""
import asyncio
import re

MONTHS = ('January February March April May June July August September October November December').split()
_ABBR = {name[:3].casefold(): name for name in MONTHS}
_ABBR['sept'] = 'September'
_DAY = r'(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?'
_MONTH = r'\b(' + '|'.join(_ABBR) + r')\b'
_BEFORE_DAY = re.compile(_MONTH + rf'\.?(?=\s+{_DAY}\b)', re.I)
_AFTER_DAY = re.compile(rf'\b({_DAY}\s+)' + _MONTH, re.I)

# Only this compact, human-readable form is interpreted as a speech rule.
WORD = r"[^\W\d_][^\W_]{0,31}"
SOUNDS = r"[^\W\d_](?:[^\W\d_]|[ '-](?=[^\W\d_])){0,47}"
_RULE = re.compile(rf'Pronounce "({WORD})" as "({SOUNDS})"\.')


def rule(text):
    match = _RULE.fullmatch(text)
    return match.groups() if match else None


def spoken_words(text, replacements=None):
    # Keep the permission dialog's readback verbatim, including the decision and target.
    if text.startswith('Your permission is required to '):
        return text
    text = _BEFORE_DAY.sub(lambda m: _ABBR[m[1].casefold()], text)
    text = _AFTER_DAY.sub(lambda m: m[1] + _ABBR[m[2].casefold()], text)
    if replacements:
        # One pass. Never evaluate a user-supplied regular expression or recurse.
        text = re.sub(r'\b\w+\b', lambda m: replacements.get(m[0].casefold(), m[0]), text)
    return text


class Pronunciations:
    """Cache only the parsed rules for the current memory epoch, never the profile."""
    def __init__(self, memory):
        self.memory = memory
        self.epoch = None
        self.words = {}

    async def current(self):
        if self.epoch != self.memory.epoch:
            async with self.memory.lock:
                if self.epoch != self.memory.epoch:
                    try:
                        view = await self.memory.inventory()
                    except (ValueError, OSError, asyncio.TimeoutError):
                        return {}  # Ordinary speech must work without the memory bridge.
                    words = {}
                    for entry in view['entries']:
                        if not entry['previously_deleted'] and (pair := rule(entry['text'])):
                            words[pair[0].casefold()] = pair[1]
                    self.words = words
                    self.epoch = view['epoch']
        return self.words
