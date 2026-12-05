"""Fixed replies for the name, greetings, thanks, goodbyes and "what can I ask?".

Visitors aren't all asking about facts. These messages match no fact, so without
this they get "I'd rather not guess". Only a whole message matches: "Hi, what are
your skills?" goes to normal retrieval.
"""

from __future__ import annotations

import re

TOPICS = "my projects, skills, studies, goals, interests and working together"
_NAME_CALLS = r"(?:\s+(?:there|sai|jyothi|sai jyothi))?"
_YOUR = r"(?:your|ur)(?: (?:full|good))?"
_OKAY_FIRST = r"(?:(?:ok(?:ay)?|alright|cool|great|fine)\W+)?"
_THANKS = r"(?:thanks|thank (?:you|u))(?: (?:so|very) much)?"
_BYE = r"(?:bye+|goodbye|good bye|see (?:you|u|ya)(?: (?:later|soon|again))?|good night|take care)"
_ACK = (
    r"(?:ok(?:ay)?|k+|alright|all right|fine|cool|nice|great|good|super|awesome|perfect|wow|hmm+|"
    r"got it|i see|understood|sounds good|(?:that'?s |very )(?:nice|good|great|cool|interesting)|interesting)"
)
_PATTERNS = [
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?(?:what(?:'?s| is) {_YOUR} name|"
        rf"(?:(?:can|may|could) (?:i|we) (?:know|have)|(?:tell|say)(?: me)?|(?:can|could) (?:you|u) (?:tell|say)(?: me)?) "
        rf"{_YOUR} name|{_YOUR} name|what (?:should|can|do) (?:i|we) call (?:you|u))(?: please)?",
        "My name is {name}.",
    ),
    (
        rf"(?:hi+|hello+|hey+|namaste|good (?:morning|afternoon|evening)){_NAME_CALLS}",
        "Hi, I'm {name}. You can ask me about {topics}.",
    ),
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?how are (?:you|u)(?: doing)?(?: today)?",
        "Thanks for asking! What would you like to know? You can ask me about {topics}.",
    ),
    (
        rf"{_OKAY_FIRST}{_THANKS}",
        "You're welcome! Feel free to ask me anything else.",
    ),
    (
        # Also "okay thanks, bye" and "no thanks".
        rf"{_OKAY_FIRST}(?:(?:{_THANKS}|no(?: thanks| thank (?:you|u))?|that'?s (?:all|it))\W+)?"
        rf"{_BYE}(?:\W+{_BYE})*|(?:no(?:pe)?\W+)?(?:thanks|that'?s (?:all|it))|no(?: thanks| thank (?:you|u))",
        "Goodbye, and thanks for visiting!",
    ),
    (
        rf"{_ACK}(?:\W+{_ACK})*",
        "Great! Is there anything else you'd like to know?",
    ),
    (
        r"(?:yes|yeah|yep|sure)(?: please)?",
        "Sure, what would you like to know?",
    ),
    (
        r"(?:help|what can (?:i|we) ask(?: (?:you|u))?|what (?:can|do) you (?:answer|talk about)|"
        r"what can you (?:tell me|do))",
        "You can ask me about {topics}, or how to contact me.",
    ),
]
_COMPILED = [(re.compile(rf"\W*(?:{pattern})\W*", re.IGNORECASE), reply) for pattern, reply in _PATTERNS]


def all_replies(name: str) -> list[str]:
    """Every reply this module can give (their speech is made in advance)."""
    return [reply.format(name=name, topics=TOPICS) for _, reply in _COMPILED]


def small_talk_reply(message: str, name: str) -> str | None:
    for pattern, reply in _COMPILED:
        if pattern.fullmatch(message):
            return reply.format(name=name, topics=TOPICS)
    return None
