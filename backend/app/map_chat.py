"""Direct map commands. Only the user's place names enter geocoding."""
import re
from typing import Literal

from .hermes import geographic_request
from .information import Lookup

_PREFIX = re.compile(
    r"^(?:(?:hey\s+)?jarvis[,!:.\s]+)?(?:(?:can|could|would) you )?(?:please )?", re.I)
_OPEN = r"(?:open(?: up)?|show|bring up|pull up|launch|go to)(?: me)? (?:the |a )?(?:jarvis )?maps?"
_PANEL = re.compile(
    rf"(?:{_OPEN}(?: (?:view|app|panel))?(?: (?:on|in) (?:the )?jarvis(?: app)?)?|maps?)", re.I)
_ON_MAP = r" (?:on|in) (?:the |a )?(?:jarvis )?map"
_DESTINATION = re.compile(
    rf"(?:{_OPEN} (?:of|for|at|in|to|and (?:locate|show(?: me)?|find|zoom (?:in )?(?:on|to)))|"
    rf"map of|zoom (?:in )?(?:on|to)|locate|where(?: is|'s)|"
    rf"(?:show|find|look up|pin|pull up)(?: me)?(?= .+{_ON_MAP}$)) (.+)", re.I)
_ROUTE = re.compile(
    r"(?:(?:give|show|get)(?: me)? )?(?:driving )?(?:directions?|(?:a |the )?route) "
    r"(?:from (.+?) )?to (.+)|(?:navigate to|how (?:do i|to) (?:get|go) to) (.+)", re.I)
_PRIVATE_OR_AMBIGUOUS = re.compile(
    r"\b(?:and then|and show|and tell|and open|and send|email|username|secret|api|session|"
    r"profile|account|address|downloads|documents|jarvis|stored|saved|codex|in the app|"
    r"maps?|it|that|here|there|login|credentials?|passphrase|wallet)\b", re.I)


def _prompt(text):
    prompt = _PREFIX.sub('', ' '.join(text.split()).replace('’', "'")).rstrip('?.! ')
    return re.sub(r'[, ]+please$', '', prompt, flags=re.I)


def opens_map(text: str) -> bool:
    return bool(_PANEL.fullmatch(_prompt(text)))


def cloud_map_request(text: str) -> Lookup | Literal['open'] | None:
    if len(text) > 350:
        return None
    prompt = _prompt(text)
    if _PANEL.fullmatch(prompt):
        return 'open'
    origin = ''
    route = _ROUTE.fullmatch(prompt)
    if route:
        origin = route[1] or ''
        target = route[2] or route[3]
        if not origin:
            parts = re.split(r' from ', target, maxsplit=1, flags=re.I)
            if len(parts) == 2:
                target, origin = parts
    else:
        match = _DESTINATION.fullmatch(prompt)
        if not match:
            return None
        target = match[1]
    target = re.sub(_ON_MAP + '$', '', target, flags=re.I).strip()
    if not route and target.casefold() in ('my location', 'my saved city', 'my city'):
        return Lookup(kind='map')
    for place in [target] + ([origin] if origin else []):
        if (not re.fullmatch(r"[\w\s,'’().-]{2,120}", place)
                or not geographic_request('locate ' + place)
                or _PRIVATE_OR_AMBIGUOUS.search(place)):
            return None
    return Lookup(kind='directions' if route else 'map', query=target, origin=origin)
