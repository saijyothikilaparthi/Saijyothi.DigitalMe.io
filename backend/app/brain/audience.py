"""Who the visitor says they are, and questions about the owner's work as a whole.

The visitor picks a type on the page or says it ("I'm a recruiter"); it is never
guessed. It changes the welcome, which facts answer a broad question and the tone,
never the facts. The wording and fact ids are under "audiences" in persona.json.
"""

from __future__ import annotations

import re

AUDIENCES = ("recruiter", "client", "developer", "visitor")
DEFAULT_AUDIENCE = "visitor"

_GREETING = r"(?:(?:hi+|hello+|hey+|namaste)(?: there| sai| jyothi)*\W+)?"
_I_AM = r"(?:i am|i'm|im|we are|we're)"
_STATED = [
    ("recruiter", rf"{_I_AM} (?:a |an |the )?(?:technical )?(?:recruiter|hr(?: manager)?|hiring manager)"
                  rf"|{_I_AM} (?:from (?:the )?hr|hiring)(?: team)?"),
    ("client", rf"{_I_AM} (?:a |an )?(?:potential )?(?:client|customer|business owner)"),
    ("developer", rf"{_I_AM} (?:a |an )?(?:software )?(?:developer|engineer|programmer|student)"),
    ("visitor", rf"{_I_AM} just (?:curious|visiting|looking)(?: around)?"),
]
# The statement must open the message; whatever follows it is the question.
_STATED = [(a, re.compile(rf"^\W*{_GREETING}(?:{p})\b(?P<rest>.*)$", re.IGNORECASE | re.DOTALL)) for a, p in _STATED]

_WORK_OVERVIEW = re.compile(
    r"^\W*(?:(?:so|ok|okay)\W+)?(?:(?:can|could|will) (?:you|u) )?(?:please )?"
    r"(?:(?:tell me (?:about|more about)|explain(?: me)?|show me|walk me through|describe)"
    r" (?:your (?:work|projects)|what (?:you have|you've|you) (?:done|built|made))"
    r"|what (?:projects )?(?:have (?:you|u) (?:done|built|made|worked on)|(?:you|u) have (?:done|built|made))"
    r"|what (?:are your projects|do (?:you|u) do))"
    r"(?: so far| till now)?(?: please)?\W*$",
    re.IGNORECASE,
)


def stated_audience(message: str) -> tuple[str | None, str]:
    """(type the visitor says they are, the question after saying it).
    ("recruiter", "") for a bare introduction; (None, message) if nothing is stated."""
    for audience, pattern in _STATED:
        if match := pattern.match(message):
            rest = re.sub(r"^\W*(?:(?:and|so)\b\W*)?", "", match["rest"]).strip()
            # "I am a developer advocate" goes on with the description, not a question.
            if rest and not re.match(r"^\s*[,.!?;:]|^\s+(?:and|so)\b", match["rest"]):
                continue
            return audience, rest
    return None, message


def is_work_overview(question: str) -> bool:
    return _WORK_OVERVIEW.match(question) is not None
