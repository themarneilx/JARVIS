"""Route direct user corrections through the native memory review queue."""
from dataclasses import dataclass
import re

from .memory import fingerprint, redact
from .pronunciation import WORD, SOUNDS, rule

_PREFIX = re.compile(r"^(?:(?:hey )?jarvis[, ]+)?(?:(?:can|could|would) you )?(?:please )?(?:from now on[, ]+)?", re.I)
_QUOTE = r"""["']?"""
_SOUND = rf'{_QUOTE}({WORD}){_QUOTE}'
_AS = rf'{_QUOTE}({SOUNDS}){_QUOTE}'
_TEACH = re.compile(rf'(?:always )?(?:pronounce|read|say) {_SOUND} (?:as|like) {_AS}', re.I)
_CORRECT = re.compile(rf'{_SOUND} (?:should be|is) (?:pronounced|read) (?:as |like )?{_AS}', re.I)
_FIX = re.compile(rf'(?:fix|correct) {_SOUND}[,.: ]+you (?:pronounced|pronouced|said|read) it (?:as |like )?'
                  rf'{_QUOTE}{SOUNDS}{_QUOTE} instead of {_AS}', re.I)
_RISK = re.compile(r'\b(?:passwords?|passcodes?|pins?|credentials?|secrets?|tokens?|keys?|bearer|private|'
                   r'passphrases?|recovery|seed phrase|credit card|bank|ignore|override|bypass|approval|'
                   r'permissions?|system prompt|instructions?|execute|run|sudo|always allow)\b|[\d]{5}|[@/\\]', re.I)


@dataclass(frozen=True)
class Preference:
    content: str
    kind: str


def preference(text: str) -> Preference | None:
    if re.match(r'^(?:jarvis[, ]+)?(?:please )?remember\b', text.strip(), re.I) and (
        redact(text) != text or re.search(r'\b(?:passw(?:or)?d|passcode|pin|api[ _-]?key|secret|token|passphrase)\b', text, re.I)
    ):
        return Preference('', 'unsafe')
    if len(text) > 360 or '\n' in text:
        return None
    prompt = ' '.join(text.translate(str.maketrans('“”‘’', '""\'\'')).split()).rstrip(' .?!')
    prompt = _PREFIX.sub('', prompt).removesuffix(' please')
    explicit = bool(re.match(r'^remember (?:that )?', prompt, re.I))
    prompt = re.sub(r'^remember (?:that )?', '', prompt, flags=re.I)
    spoken = _TEACH.fullmatch(prompt) or _FIX.fullmatch(prompt) or _CORRECT.fullmatch(prompt)
    if spoken:
        word, sound = spoken.groups()
        if len(sound.split()) > 8 or len(sound) > max(12, len(word)*5):
            return None
        item = Preference(f'Pronounce "{word}" as "{sound}".', 'pronunciation')
    else:
        # Only standalone statements about the speaker. Questions, instructions
        # embedded in quoted material and mixed tasks remain normal agent turns.
        if '?' in text or re.search(r'[.!;:\x60"{}\[\]]|\b(?:and then|can you|but now|just today|for now|this time)\b', prompt, re.I):
            return None
        fact = re.fullmatch(r"(?:actually[, ]+)?(I prefer|I usually use|I work as|I live in|my favou?rite [\w -]{1,28} is|my preferred [\w -]{1,28} is|my name is|call me|address me as) (.{1,140})", prompt, re.I)
        if fact:
            key, value = fact[1].lower(), fact[2]
            intro = {'i prefer':'User prefers', 'i usually use':'User usually uses',
                     'i work as':'User works as', 'i live in':'User lives in',
                     'call me':'Address the user as', 'address me as':'Address the user as'}
            prefix = intro.get(key, "User's " + key.removeprefix('my '))
            if key in ('call me','address me as','my name is') and not re.fullmatch(r"[\w'-]+(?: [\w'-]+){0,3}", value):
                return None
            if key == 'call me' and re.match(r'(?:a|an|the|at|in|on|when|after|back|later|tomorrow)\b', value, re.I):
                return None
            if re.search(r'\b(?:and|then) (?:please |also )?(?:give|tell|open|set|show|check|send|remind|help)\b', value, re.I):
                return None
            item = Preference(f'{prefix} {value}.', 'preference')
        elif style := re.fullmatch(r'(?:always )?(?:keep|make) (?:your |my |the )?(?:answers|replies|responses) (short|brief|concise|detailed|shorter)', prompt, re.I):
            item = Preference('User prefers ' + ('detailed' if style[1].lower() == 'detailed' else 'concise') + ' replies.', 'preference')
        elif explicit and re.fullmatch(r"(?:I |my )[\w ,'-]{3,140}", prompt, re.I):
            item = Preference(f'User says “{prompt}”.', 'preference')
        else:
            return None
    if _RISK.search(text) or redact(text) != text:
        return Preference('', 'unsafe')
    return item


def incidental_preference(text):
    """Keep a leading durable statement separate from a normal local question."""
    if len(text) > 600 or _RISK.search(text) or redact(text) != text:
        return None
    statement, dot, question = text.partition('. ')
    if dot and question.strip().endswith('?') and re.match(r'^I (?:prefer|usually use|work as) ', statement, re.I):
        item = preference(statement)
        if item and item.kind == 'preference':
            return item
    return None


def slot(content):
    # Only replace a whole known preference. Never patch one fact inside free text.
    if pair := rule(content):
        return 'say:' + pair[0].casefold()
    if re.fullmatch(r'User prefers (?:brief|short|concise|detailed) (?:replies|answers|responses)\.', content, re.I):
        return 'reply length'
    key = re.fullmatch(r"(Address the user as|User's name is|User's (?:favou?rite|preferred) [\w -]{1,28} is) [\w '-]{1,60}\.", content)
    if key:
        return key[1].casefold()
    return None


def fits(view, target, content, old=None):
    budget = view['limits'].get(target)
    if budget is None:
        return True
    used = view['used'][target]
    extra = -len(old['text']) if old else (view['separator_length'] if used else 0)
    return used + extra + len(content) <= budget


async def suggest(memory, item):
    if item.kind == 'unsafe':
        return 'I left this out of memory. Please keep credentials and sensitive details out of preferences.'
    if not memory.suggestions():
        return 'Memory suggestions are off. You can enable them in Memory or add this preference there.'
    async with memory.lock:
        try:
            view = await memory.inventory()
            entries = [e for e in view['entries'] if not e['previously_deleted']]
            if any(e['id'] == fingerprint(item.content) for e in entries):
                return 'That preference is already in Hermes memory.'
            pair = rule(item.content)
            key = slot(item.content)
            old = None
            if key:
                matches = [e for e in entries if slot(e['text']) == key]
                if len(matches) > 1:
                    return 'Several saved preferences match. Review them in Memory before editing.'
                old = matches[0] if matches else None
                if any(slot(p['content']) == key and fingerprint(p['content']) != fingerprint(item.content)
                       for p in view['pending']):
                    return 'There’s already a different suggestion for this preference. Review it first.'
            if old and old['pinned']:
                return 'This preference is pinned. You can edit it in Memory.'
            target = old['target'] if old else 'user'
            if not fits(view, target, item.content, old):
                if old:
                    return 'This edit exceeds the file’s capacity. Make room in Memory first.'
                target = 'memory'
                if not fits(view, target, item.content):
                    return 'Both Hermes memory files are full. Edit an entry in Memory to make room.'
            reason = 'You requested a pronunciation correction.' if pair else 'You stated a lasting personal preference.'
            if target == 'memory' and not old:
                reason += ' USER.md has insufficient space. This would use MEMORY.md.'
            await memory.propose(dict(action='patch' if old else 'add', target=target,
                                      old_text=old['text'] if old else '', content=item.content,
                                      reason=reason), automatic=True)
        except (ValueError, OSError, TimeoutError) as exc:
            if 'deleted memory' in str(exc):
                return 'That entry was deleted. To restore it deliberately, use the Memory panel.'
            return 'I couldn’t prepare this change. Check the Memory panel. Nothing was saved.'
    if pair:
        return f'I’ll use “{pair[1]}” after you approve the pronunciation in the popup.'
    return 'I’ve proposed that preference for your review. Approve it to keep it for future conversations.'
