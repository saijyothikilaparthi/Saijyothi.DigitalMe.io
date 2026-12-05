"""Fixed replies for greetings, thanks, goodbyes and "what can I ask?".

Visitors aren't all asking about facts. These messages match no fact, so without
this they get "I'd rather not guess". Only a whole message matches: "Hi, what are
your skills?" goes to normal retrieval.
"""

from __future__ import annotations

import re

TOPICS = "my projects, skills, studies, goals, interests and working together"
_NAME_CALLS = r"(?:\s+(?:there|sai|jyothi|sai jyothi))?"
_PATTERNS = [
    (
        rf"(?:hi+|hello+|hey+|namaste|good (?:morning|afternoon|evening)){_NAME_CALLS}",
        "Hi, I'm {name}. You can ask me about {topics}.",
    ),
    (
        rf"(?:(?:hi|hello|hey){_NAME_CALLS}\W+)?how are (?:you|u)(?: doing)?(?: today)?",
        "Thanks for asking! What would you like to know? You can ask me about {topics}.",
    ),
    (
        r"(?:ok(?:ay)?\W+)?(?:thanks|thank you|thank u)(?: (?:so|very) much)?",
        "You're welcome! Feel free to ask me anything else.",
    ),
    (
        r"(?:ok(?:ay)?\W+)?(?:bye+|goodbye|good bye|see you(?: later)?|good night)",
        "Goodbye, and thanks for visiting!",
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
