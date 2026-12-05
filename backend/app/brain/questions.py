"""Code checks for question types that retrieval plus a small model get wrong.

- Skill questions: llama3.2:3b turns a near match into a claim (a React.js fact
  becomes "I know React Native"), so the named skill must be written in a fact.
- Introductions: "Tell me about yourself" is not close to any single fact.
- Fixed answers: for "Why should we hire you?" and "What role do you want?" the
  owner approved exact wording, but the model rewrites it and the sentence check
  then drops the rewrite. These questions get the fact's text verbatim.

- General technical questions get a fixed redirect.

These work on fixed phrasings only. Other wordings fall through to normal retrieval.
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


# General technical questions ("What are Python strings?"). The twin talks about the
# owner only (owner's decision), and "I don't know" would read as not knowing Python.
GENERAL_QUESTION_REPLY = (
    "I'm here to talk about my work and background, so I don't answer general technical questions here. "
    "You can ask me how I've used these skills in my projects."
)
_DEFINITION = re.compile(
    r"^\W*(?:(?:can|could|will|would) (?:you|u) )?(?:please )?(?:(?:tell|teach) me )?(?:about )?"
    r"(?:(?:what(?:'s| is) )?the difference between|what(?:'s| is| are)|explain|define|describe|how (?:do|does))"
    r"(?:\s+what(?:'s| is| are))?\s+(?P<what>.+?)(?:\s+works?)?(?:\s+please)?(?:\W+(?:sai|jyothi|sai jyothi))?\W*$",
    re.IGNORECASE,
)
# Every word asked about must be in one of these two sets, so that questions about the
# owner's projects ("What is the database used in Opulence?") are never caught.
_TECH = set(
    """python java javascript typescript html css sql react reactjs angular fastapi django flask node nodejs
    postgres postgresql mysql mongodb supabase git github docker api apis rest restful json jwt http websocket
    string strings list lists tuple tuples dictionary dictionaries array arrays loop loops function functions
    class classes object objects decorator decorators generator generators variable variables inheritance
    polymorphism encapsulation recursion pointer pointers database databases algorithm algorithms oop oops
    rag llm""".split()
)
_LINKING = set("a an the in of and or vs between is are core".split())


def is_general_tech_question(question: str) -> bool:
    """True for a definition-style question made only of technical words."""
    match = _DEFINITION.match(question)
    if not match:
        return False
    words = re.findall(r"[a-z0-9+#]+", match["what"].lower())
    return any(w in _TECH for w in words) and all(w in _TECH or w in _LINKING for w in words)


# Facts that can be given verbatim.
FIXED_ANSWER_IDS = ("hire-01", "role-01")

_HIRE = re.compile(
    r"\bwhy (?:should|would|must) (?:we|i|they|anyone|someone|a company|companies|an employer) "
    r"(?:hire|choose|pick|select) you\b"
    r"|\bwhy (?:are|would) you (?:be )?(?:a good fit|the right (?:person|candidate|fit)|a good hire)\b"
    r"|\bwhat makes you (?:a good fit|a good hire|the right (?:person|candidate))\b",
    re.IGNORECASE,
)
_ROLE = re.compile(
    r"\bwhat (?:kind of |type of |sort of )?(?:roles?|jobs?|positions?) (?:are|do|would) you "
    r"(?:looking for|want|seeking|prefer|interested in|like)\b"
    r"|\bwhat (?:roles?|jobs?|positions?) (?:are you|you are) (?:looking for|seeking|interested in)\b",
    re.IGNORECASE,
)
# "Are you interested in a <X> role?": fixed only if <X> is in the role fact.
_ROLE_NAMED = re.compile(
    r"\b(?:are you|would you be) (?:interested in|open to|looking for) (?:a |an |the )?(?P<what>[^?.!]+?)\s+"
    r"(?:roles?|jobs?|positions?)\b",
    re.IGNORECASE,
)


# Chat spellings visitors type. "r" and "y" are only expanded where they can't be
# something else ("Do you know R?").
_SHORTHAND = [
    (re.compile(r"\bu\b", re.IGNORECASE), "you"),
    (re.compile(r"\bur\b", re.IGNORECASE), "your"),
    (re.compile(r"\br(?= you\b)|(?<=\bwho )r\b", re.IGNORECASE), "are"),
    (re.compile(r"^(\W*)y\b", re.IGNORECASE), r"\1why"),
]


def expand_shorthand(question: str) -> str:
    for pattern, full in _SHORTHAND:
        question = pattern.sub(full, question)
    return question


def fixed_answer_id(question: str, facts: dict[str, str]) -> str | None:
    """The id of the fact to give verbatim for this question, if it is one of the
    fixed-answer questions and that fact is visible."""
    question = expand_shorthand(question)
    if _HIRE.search(question):
        fact_id = "hire-01"
    elif _ROLE.search(question):
        fact_id = "role-01"
    elif (named := _ROLE_NAMED.search(question)) and "role-01" in facts:
        phrase = " ".join(_words(named["what"]))
        fact_id = "role-01" if phrase and f" {phrase} " in f" {' '.join(_words(facts['role-01']))} " else None
    else:
        fact_id = None
    return fact_id if fact_id in facts else None


def _words(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9+#]+", text.lower())
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]
    return [_ALIASES.get(w, w) for w in words]


def is_introduction(question: str) -> bool:
    return bool(_INTRODUCTION.match(expand_shorthand(question)))


def names_unlisted_skill(question: str, facts: list[str]) -> bool:
    """True if a skill question names something that no fact mentions."""
    match = _SKILL_QUESTION.search(expand_shorthand(question))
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
