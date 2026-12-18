import re
from decimal import Decimal, localcontext
from fractions import Fraction


def simple_intent(text):
    text=' '.join(text.casefold().replace('’',"'").split()).strip(' .!?')
    if re.fullmatch(r'(?:hello|hi|hey|good morning|good afternoon|good evening)(?:[ ,]+jarvis)?',text):
        return 'greeting'
    if re.fullmatch(r'(?:jarvis[, ]+)?are you there',text):
        return 'attention'
    if re.fullmatch(r"(?:what is|what's) your name(?: again)?|who are you",text):
        return 'assistant_name'
    if re.fullmatch(r"(?:and )?(?:what is|what's) my name(?: again)?|do you (?:know|remember) my name",text):
        return 'user_name'
    return None


def simple_reply(intent,entries=()):
    if intent=='greeting':return 'Hello, sir.'
    if intent=='attention':return 'At your service, sir.'
    if intent=='assistant_name':return 'My name is Jarvis, sir.'
    if intent!='user_name':return None
    names=set()
    for entry in entries:
        if entry.get('previously_deleted') or entry.get('target') not in ('user','memory'):continue
        text=entry.get('text','')
        # Only explicit user-name statements qualify, never account paths or assistant descriptions.
        prefix=r"(?:User name changed to |(?:The )?User(?:'s)? (?:preferred |real )?name\s*(?:is |: ?)|User is named )"
        if entry.get('target')=='user':prefix=r'(?:'+prefix+r'|My name is )'
        match=re.match('^'+prefix+r"([\w'-]+(?: [\w'-]+){0,4})(?=[,.;\n]|$)",text,re.I)
        if match:
            name=match[1].strip()
            if name.casefold() not in ('jarvis','j.a.r.v.i.s','unknown','not known'):
                names.add(name)
    if len(names)==1:return f'Your name is {names.pop()}, sir.'
    return 'What would you like me to call you, sir?'


def arithmetic_reply(text):
    """Verify only a whole, two-operand calculation, never code or a subexpression."""
    if len(text) > 128:
        return None
    prompt = ' '.join(text.casefold().replace('’', "'").split()).rstrip('?! .')
    number = r'([+-]?[0-9]{1,12}(?:\.[0-9]{1,8})?)'
    match = re.fullmatch(
        r"(?:jarvis[, ]+)?(?:what is |what's |how much is |calculate )?"
        + number + r'\s*([+*/×÷x-]|plus|minus|times|multiplied by|divided by)\s*' + number, prompt)
    if not match:
        return None
    left, op, right = match.groups()
    a, b = Fraction(left), Fraction(right)
    if op in ('plus', '+'):
        value = a + b
    elif op in ('minus', '-'):
        value = a - b
    elif op in ('times', 'multiplied by', '*', '×', 'x'):
        value = a * b
    elif b:
        value = a / b
    else:
        return 'Division by zero is undefined.'
    with localcontext() as context:
        context.prec = 64
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
        result = format(decimal, 'f') if Fraction(decimal) == value else str(value)
    return result + '.'


def identification_question(text):
    prompt = text.casefold().strip().rstrip('?.!')
    return bool(re.fullmatch(r"(?:jarvis[, ]+)?who (?:is|was) [\w'-]+(?: [\w'-]+){0,4}", prompt)
                and not re.search(r'\b(?:and|why|how|what|details?|explain|describe|compare|list)\b', prompt))


def concise_identification(text, reply):
    if not identification_question(text) or any(c in reply for c in '[]*\x60'):
        return reply
    for end in re.finditer(r'[.!?](?=\s+[A-Z])', reply):
        sentence = reply[:end.end()]
        if len(sentence.split()) >= 5 and not re.search(r'\b(?:Dr|Mr|Mrs|Ms|Prof|[A-Z])\.$', sentence):
            return sentence
    return reply
