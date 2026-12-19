"""Recognize short, direct weather requests without forwarding transcripts."""
import re

from .information import Lookup

_REQUEST = re.compile(
    r"(?:(?:hey )?j[ae]rvis )?(?:please )?(?:(?:can|could|would) you )?(?:please )?"
    r"(?:(?:what(?:'s|s| is)|how(?:'s|s| is)|give me|tell me|show me|check|get|report|read me) )?"
    r"(?:(?:the|my|a|our|local|current|today's|todays) )*"
    r"(?:weather(?: report| forecast)?|forecast)(?: like)?"
    r"(?: (?:today|for today|right now|now))?"
    r"(?: (?:in|at|for|around) (?P<city>.+?))?"
    r"(?: (?:today|for today|right now|now))?"
)


def normalize(text):
    return ' '.join(re.sub(r'[,!?.]+', ' ', text.casefold().replace('’', "'")).split())


def weather_city(text: str) -> str | None:
    """An empty string requests the saved city. None leaves the prompt to Hermes."""
    if len(text) > 240:
        return None
    prompt = normalize(text).removesuffix(' please')
    if re.search(r"\b(?:what is|what's|whats) (?:a )?(?:weather|forecast)$", prompt):
        return None
    match = _REQUEST.fullmatch(prompt)
    if not match:
        return None
    city = match['city'] or ''
    if re.search(r'\b(?:and|then|tomorrow|next|yesterday)\b', city):
        return None
    return city


async def weather_report(city: str, information):
    """Use only configured coordinates. Never return a different city's data."""
    saved = information.config.location
    if not information.config.enabled:
        return 'Internet lookups are disabled. Enable them in Settings → Location & internet for weather.'
    if not saved:
        return 'Save your city in Settings → Location & internet for local weather.'
    if city and city not in ('my city', 'my area', 'my location', 'my saved city'):
        name = normalize(saved.name)
        names = {name, name.removesuffix(' city')}
        if saved.country_code == 'PH' and 'mandaue' in names:
            # Parakeet sometimes hears Mandaue as “Mandawi”.
            names.update({'mandaue city', 'mandawi', 'mandawi city'})
            city = re.sub(r' (?:philippines|ph)$', '', city).removesuffix(' cebu')
        else:
            city = city.removesuffix(' ' + normalize(saved.country))
        if city not in names:
            return 'For weather in a different city, change the saved city in Settings → Location & internet.'
    try:
        result = await information.lookup(Lookup(kind='weather'))
        summary = result['verified_summary'].replace('Open-Meteo model estimate', '[Open-Meteo](https://open-meteo.com/) model estimate')
        return re.sub(r'(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})', r'\1 at \2', summary)
    except (ValueError, AttributeError, TypeError, KeyError):
        return 'I couldn’t verify the weather with Open-Meteo. Please try again shortly.'
