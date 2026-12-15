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
# A definition question naming a language is general too ("What is Python indentation?"),
# unless a word points at the owner or their work.
_LANGUAGES = set("python java javascript typescript html css sql".split())
_ABOUT_OWNER = set(
    """you your yours u ur my me i project projects opulence digital balaguru balaguruai used use using built
    build experience skill skills level resume portfolio work""".split()
)
_LINKING = set("a an the in of and or vs between is are core".split())


def is_general_tech_question(question: str) -> bool:
    """True for a definition-style question made only of technical words."""
    match = _DEFINITION.match(question)
    if not match:
        return False
    words = re.findall(r"[a-z0-9+#]+", match["what"].lower())
    if any(w in _LANGUAGES for w in words) and not any(w in _ABOUT_OWNER for w in words):
        return True
    return any(w in _TECH for w in words) and all(w in _TECH or w in _LINKING for w in words)


# Facts marked "only_when_asked" (contact details, invitations to get in touch) are
# searched only for questions like these, so they aren't pushed on every visitor.
_WANTS_CONTACT = re.compile(
    r"\b(?:contact\w*|e-?mail\w*|mail|reach|connect\w*|touch|linked ?in|git ?hub|collaborat\w*|freelanc\w*|"
    r"clients?|project idea|hire (?:you|u)|available|"
    r"work(?:ing)? (?:together|with (?:me|us|you|u))|work for (?:me|us)|"
    r"(?:build|make|create|develop|design)\b[^?.!]*\b(?:for (?:me|us|my|our)|(?:me|us) an?)|"
    r"(?:website|web site|app|application) for (?:me|us|my|our))\b",
    re.IGNORECASE,
)


def wants_contact(question: str) -> bool:
    return _WANTS_CONTACT.search(question) is not None


# Facts that can be given verbatim.
FIXED_ANSWER_IDS = ("hire-01", "role-01", "client-work-01", "collab-01", "love-01", "contact-all")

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
# Client work and collaboration: the model tended to drop the sentence with the email.
_CLIENT = re.compile(
    r"\b(?:open to|available for|interested in|accept(?:ing)?|(?:do|can) you (?:take(?: on)?|do))\s+"
    r"(?:any )?(?:client|freelance) (?:work|projects?)\b"
    r"|\bcan you (?:build|make|create|develop|design) (?:(?:me|us) )?(?:a |an |my |our )?"
    r"(?:\w+ )?(?:website|web site|app|application)(?: for (?:me|us|my \w+|our \w+))?\W*$",
    re.IGNORECASE,
)
_COLLABORATE = re.compile(
    r"\b(?:can|could|shall|may) (?:we|i) (?:collaborate|work together)\b"
    r"|\b(?:open to|interested in) (?:collaborat\w+|working together)\b"
    r"|\b(?:want|like|love) to collaborate\b|\bcollaborate with you\b",
    re.IGNORECASE,
)
# Asking how to get in touch. "you" must follow the verb, so "How did you reach 20 sources?"
# and "Can I talk to you about…" are not contact questions.
_CONTACT = re.compile(
    r"\b(?:contact|reach|e-?mail|message|mail|connect with|get in touch with|find|follow) (?:you|u)\b"
    r"|\bget in touch\b|\breach out\b"
    r"|\b(?:your|ur) (?:e-?mail|mail id|contact|linked ?in|git ?hub(?! (?:actions|pages|copilot)))"
    r"|^\W*(?:contact|e-?mail|linked ?in|git ?hub)(?: (?:details|info|id|address|profile|link))?\W*$",
    re.IGNORECASE,
)
# Only the open question: "What do you love about Python?" is answered normally.
_LOVE = re.compile(
    r"^\W*(?:(?:so|ok|okay|and)\W+)?(?:what (?:all )?(?:things )?do you (?:love|like|enjoy)(?: doing| to do)?(?: the)?(?: most)?"
    r"|what are your (?:hobbies|interests)(?: and interests| and hobbies)?)(?: sai| jyothi)*\W*$",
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
    elif _LOVE.match(question):
        fact_id = "love-01"
    elif _CLIENT.search(question):
        fact_id = "client-work-01"
    elif _COLLABORATE.search(question):
        fact_id = "collab-01"
    elif _CONTACT.search(question):
        fact_id = "contact-all"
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


# When no fact matches, a message shaped like a question or a request was understood but
# isn't covered; anything else ("Careful, school.", background speech turned into words)
# was probably not understood, so the visitor is asked to say it again.
_ASKS = re.compile(
    r"\?|^\W*(?:what|what's|whats|who|whom|whose|where|when|why|how|which|do|does|did|are|is|was|were|am|"
    r"can|could|would|will|should|shall|may|might|have|has|had|tell|explain|describe|show|give|list|share|"
    r"talk|introduce|please|i (?:want|would like|'d like) to know|any)\b|\b(?:you|your|yours|yourself|u|ur)\b",
    re.IGNORECASE,
)


def looks_like_a_question(message: str) -> bool:
    """True if the message reads as a question or request to the twin (see _ASKS)."""
    return bool(_ASKS.search(message))
