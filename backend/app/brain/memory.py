"""L1 working memory: the last few turns of one conversation.

Held in RAM for one connection and never written anywhere, so Presentation Mode
stays read-only. Only turns that reached the model are kept (a question, the facts
it was given, and the reply the visitor saw); fixed replies such as greetings or
the "not in my knowledge base" fallback are not.

Follow-ups ("Is it live?") match no fact on their own. When retrieval finds nothing
for a question that refers back, it is retried with an earlier question joined on,
newest first, so a chain of follow-ups still reaches the question that named the topic.
Questions that don't refer back are not retried, so an unrelated question ("How much
do you charge?") still gets the fallback instead of the previous topic's facts.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass

# Turns sent back to the model. Each costs prompt tokens (its facts and reply).
MAX_TURNS = 3

_FOLLOW_UP = re.compile(
    r"\b(?:it|its|that|this|those|these|they|them|their|there|then|else|more|before|after|same)\b"
    r"|^\W*(?:and|also|so|but|what about|how about)\b",
    re.IGNORECASE,
)


def is_follow_up(question: str) -> bool:
    """True if the question refers back to something said earlier."""
    return bool(_FOLLOW_UP.search(question))


@dataclass(frozen=True)
class Turn:
    question: str
    facts: tuple[str, ...]
    reply: str


class Conversation:
    def __init__(self, max_turns: int = MAX_TURNS) -> None:
        self.turns: deque[Turn] = deque(maxlen=max_turns)
        self.audience = "visitor"           # who the visitor says they are (audience.py)
        self.chosen: str | None = None      # the type last picked on the page

    def set_audience(self, chosen: str | None, stated: str | None) -> None:
        """A newly picked type or a spoken one replaces the current one; a button
        that hasn't changed doesn't undo what the visitor said since."""
        if chosen and chosen != self.chosen:
            self.audience = self.chosen = chosen
        if stated:
            self.audience = stated

    def add(self, question: str, facts: list[str], reply: str) -> None:
        if facts and reply.strip():
            self.turns.append(Turn(question, tuple(facts), reply.strip()))

    def questions(self) -> list[str]:
        """Remembered questions, newest first."""
        return [t.question for t in reversed(self.turns)]

    def facts(self) -> list[str]:
        """Every fact the model saw in the remembered turns."""
        return [f for t in self.turns for f in t.facts]
