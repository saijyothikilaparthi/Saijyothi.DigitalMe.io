"""L1 working memory: the last few turns of one conversation.

Never written anywhere, so Presentation Mode stays read-only. A voice connection keeps
it in RAM; typed chat is one HTTP request per question, so the server hands the memory
to the page as a signed token (`to_token`) and the page sends it back with the next
question. The signature stops a visitor editing it: a changed token is ignored, and the
facts are looked up again by id, never taken from the page.

Only answers that used facts are kept (the question, the facts and the reply the visitor
saw); greetings and the "not in my knowledge base" fallback are not.

Follow-ups ("Is it live?") match no fact on their own. When retrieval finds nothing
for a question that refers back, it is retried with an earlier question joined on,
newest first, so a chain of follow-ups still reaches the question that named the topic.
Questions that don't refer back are not retried, so an unrelated question ("How much
do you charge?") still gets the fallback instead of the previous topic's facts.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
from collections import deque
from dataclasses import dataclass

# Turns sent back to the model. Each costs prompt tokens (its facts and reply).
MAX_TURNS = 3
# Longest memory token accepted: 3 turns of a 500-character question and a long reply.
MAX_TOKEN_CHARS = 16_000

_FOLLOW_UP = re.compile(
    r"\b(?:it|its|that|this|those|these|they|them|their|there|then|else|more|before|after|same)\b"
    r"|^\W*(?:and|also|so|but|what about|how about)\b"
    # Asking for the last answer again in other words ("Can you explain in simple terms?").
    # "explain" counts only with no topic after it, so "Can you explain RAG?" stays standalone.
    r"|\b(?:simpler|simply|elaborate|in (?:simple|plain|easy|easier) (?:terms|words|english)"
    r"|in (?:more )?details?|more details?)\b"
    r"|\bexplain\b(?=\W*(?:$|in\b|again\b|further\b|better\b|please\b))",
    re.IGNORECASE,
)


def is_follow_up(question: str) -> bool:
    """True if the question refers back to something said earlier."""
    return bool(_FOLLOW_UP.search(question))


@dataclass(frozen=True)
class Turn:
    question: str
    fact_ids: tuple[str, ...]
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

    def add(self, question: str, fact_ids: list[str], facts: list[str], reply: str) -> None:
        if facts and reply.strip():
            self.turns.append(Turn(question, tuple(fact_ids), tuple(facts), reply.strip()))

    def to_token(self, key: bytes) -> str:
        """The memory as text the page can keep and send back, signed with `key`."""
        data = {
            "audience": self.audience,
            "chosen": self.chosen,
            "turns": [{"q": t.question, "f": list(t.fact_ids), "r": t.reply} for t in self.turns],
        }
        body = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode()
        return f"{body}.{_sign(body, key)}"

    @classmethod
    def from_token(cls, token: str | None, key: bytes, known: dict[str, str]) -> Conversation:
        """The memory a token holds; an empty one if the token is missing, too long, edited,
        or names facts that aren't in `known` (id -> text)."""
        conversation = cls()
        if not token or len(token) > MAX_TOKEN_CHARS or "." not in token:
            return conversation
        body, signature = token.rsplit(".", 1)
        if not hmac.compare_digest(signature, _sign(body, key)):
            return conversation
        try:
            data = json.loads(base64.urlsafe_b64decode(body))
            conversation.audience = str(data["audience"])
            conversation.chosen = data["chosen"]
            for turn in data["turns"][-MAX_TURNS:]:
                ids = [str(i) for i in turn["f"]]
                if all(i in known for i in ids):
                    conversation.add(str(turn["q"]), ids, [known[i] for i in ids], str(turn["r"]))
        except (ValueError, KeyError, TypeError):
            return cls()
        return conversation

    def questions(self) -> list[str]:
        """Remembered questions, newest first."""
        return [t.question for t in reversed(self.turns)]

    def facts(self) -> list[str]:
        """Every fact the model saw in the remembered turns."""
        return [f for t in self.turns for f in t.facts]


def _sign(body: str, key: bytes) -> str:
    return base64.urlsafe_b64encode(hmac.new(key, body.encode(), hashlib.sha256).digest()).decode().rstrip("=")
