"""Code checks for question types that retrieval plus a small model get wrong.

- Skill questions: llama3.2:3b turns a near match into a claim (a React.js fact
  becomes "I know React Native"), so the named skill must be written in a fact.
- Introductions: "Tell me about yourself" is not close to any single fact.

Both work on fixed phrasings only. Other wordings fall through to normal retrieval.
"""

from __future__ import annotations

import re

_SKILL_QUESTION = re.compile(
    r"\b(?:do you know|have you (?:ever )?(?:used|worked (?:with|on|in))|are you familiar with|"
    r"do you have (?:any )?experience (?:with|in)|can you (?:code|program|work) (?:in|with)|can you use)\s+"
    r"(?P<what>[^?.!]+)",
    re.IGNORECASE,
)
_INTRODUCTION = re.compile(
    r"^\W*(?:(?:can|could) you )?(?:please )?(?:tell me (?:something )?about your ?self|"
    r"introduce your ?self|who are you)(?: please)?\W*$",
    re.IGNORECASE,
)
# "Do you know where ..." asks for information, not about a skill.
_NOT_A_SKILL = {"how", "what", "where", "when", "why", "who", "which", "if", "whether", "that"}
# Words that don't name a skill.
_FILLER = set(
    """a an the any some other your my of about much well too also very all at before already
    programming language framework library tool database technology skill development""".split()
)
# What follows these describes the use, not the skill ("FastAPI in a project").
_TRAILING = re.compile(r"\s+\b(?:in|for|on|at|before|with|to)\b.*$", re.IGNORECASE)
# Keys are written as they look after plural stripping ("postgres" -> "postgre").
_ALIASES = {"postgre": "postgresql", "js": "javascript", "reactj": "react", "rest": "restful"}


def _words(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9+#]+", text.lower())
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]
    return [_ALIASES.get(w, w) for w in words]


def is_introduction(question: str) -> bool:
    return bool(_INTRODUCTION.match(question))


def names_unlisted_skill(question: str, facts: list[str]) -> bool:
    """True if a skill question names something that no fact mentions."""
    match = _SKILL_QUESTION.search(question)
    if not match:
        return False
    what = match["what"].strip()
    if what.split()[0].lower() in _NOT_A_SKILL:
        return False
    what = _TRAILING.sub("", what)
    haystacks = [f" {' '.join(_words(f))} " for f in facts]
    for item in re.split(r",|\band\b|\bor\b", what, flags=re.IGNORECASE):
        phrase = " ".join(w for w in _words(item) if w not in _FILLER)
        if phrase and not any(f" {phrase} " in h for h in haystacks):
            return True
    return False
