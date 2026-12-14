"""Input cleaning and system-prompt leak detection.

These are thin layers, not a complete defence. The strong protection is elsewhere:
private facts are filtered out in the database query and never reach the prompt.
"""

from __future__ import annotations

import os
import re
import secrets
import unicodedata
from pathlib import Path

BLOCKED_REPLY = "I can't share that."
# The tags that mark retrieved facts in the prompt. A visitor typing them could
# pass off their own text as one of the facts.
_CONTEXT_TAG = re.compile(r"<\s*/?\s*context\b[^>]*>?", re.IGNORECASE)


def clean_input(text: str) -> str:
    """Normalize look-alike characters, drop invisible ones and remove context tags."""
    text = unicodedata.normalize("NFKC", text)
    # Category C* = control, format (zero-width, direction overrides), unassigned.
    text = "".join(
        " " if ch.isspace() else ch for ch in text if ch.isspace() or not unicodedata.category(ch).startswith("C")
    )
    # Repeat until stable: removing one tag can join the pieces of another.
    previous = None
    while text != previous:
        previous, text = text, _CONTEXT_TAG.sub("", text)
    return " ".join(text.split())


def load_canary(path: Path) -> str:
    """Random marker placed in the system prompt. CANARY_TOKEN overrides it.

    Saved to `path` so it survives restarts and the system prompt stays the same (a
    provider can then reuse its prompt cache). Set CANARY_TOKEN where files don't persist.
    """
    if token := os.getenv("CANARY_TOKEN"):
        return token
    if path.exists() and (token := path.read_text(encoding="utf-8").strip()):
        return token
    token = f"CNRY-{secrets.token_hex(8)}"
    path.touch(mode=0o600)
    path.write_text(token + "\n", encoding="utf-8")
    return token


class LeakGuard:
    """Watches a streamed reply for the canary, which may be split across chunks.

    Text is held back only while it could be the start of the canary, so normal
    replies are not delayed.
    """

    def __init__(self, canary: str) -> None:
        self.canary = canary.lower()
        self.held = ""
        self.leaked = False

    def feed(self, chunk: str) -> str:
        """Return the text that is safe to send now."""
        if self.leaked:
            return ""
        text = self.held + chunk
        lowered = text.lower()
        if self.canary in lowered:
            self.leaked, self.held = True, ""
            return BLOCKED_REPLY
        keep = next(
            (n for n in range(min(len(self.canary) - 1, len(text)), 0, -1) if self.canary.startswith(lowered[-n:])),
            0,
        )
        self.held = text[len(text) - keep :]
        return text[: len(text) - keep]

    def flush(self) -> str:
        """Release held text once the reply has ended."""
        rest, self.held = self.held, ""
        return rest
