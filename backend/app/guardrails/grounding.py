"""Drop reply sentences that say things the retrieved facts don't.

A word-overlap check, not fact checking: it catches new material ("data structures
and algorithms") but not a false statement built from words the facts already use.
The visitor's question is deliberately not a source, so a claim planted in a
question ("Are you a Google engineer?") can't be confirmed by repeating it.
"""

from __future__ import annotations

import re

from backend.app.brain.keyword import STOPWORDS, tokenize

# A sentence is dropped at this many unsupported words, or when they are at least
# half of its content words (short claims such as "I know Rust.").
MAX_UNSUPPORTED = 3
# Words that carry no claim: connectors, hedges and the wording of "I don't know".
NEUTRAL = frozenset(
    """also well currently both such other more most very just only not no yes here
    there far so far one include including included use using mainly especially however
    don doesn didn isn aren ve ll re hello hi thank sure feel free ask information
    fact mention mentioned provide provided context question detail know sorry""".split()
)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# A bare "I don't know" written by the model. At the start of a reply it is dropped, so a
# reply that is only this becomes the twin's own fallback (which says what to ask instead)
# and names no facts. "I don't know React Native." is a real answer and doesn't match.
_NON_ANSWER = re.compile(
    r"(?:sorry,? )?(?:i (?:don't|do not) know(?: (?:that|this|the answer|about that|for sure))?|"
    r"i(?:'m| am) not (?:sure|certain)(?: about (?:that|this))?|"
    r"i (?:don't|do not) have (?:that|this|any|enough)? ?(?:information|info|details?)(?: (?:on|about) (?:that|this))?|"
    r"i (?:can't|cannot) (?:say|answer that))"
)


def is_non_answer(sentence: str) -> bool:
    text = sentence.lower().replace("’", "'").strip().rstrip(".!?").strip()
    return bool(_NON_ANSWER.fullmatch(text))


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "er", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def _content_words(text: str) -> list[str]:
    # Split hyphenated words so "AI-native" supports "native" and the reverse.
    words = tokenize(text.replace("-", " ").replace("’", "'"))
    return [_stem(w) for w in words if w not in NEUTRAL and w not in STOPWORDS]


def is_supported(sentence: str, known: set[str]) -> bool:
    words = _content_words(sentence)
    unsupported = [w for w in words if w not in known]
    if any(any(ch.isdigit() for ch in w) for w in unsupported):
        return False
    if len(unsupported) >= MAX_UNSUPPORTED:
        return False
    return not unsupported or len(unsupported) * 2 < len(words)


class SentenceFilter:
    """Streams a reply one complete sentence at a time, keeping supported ones."""

    def __init__(self, sources: list[str]) -> None:
        self.known = {w for s in sources for w in _content_words(s)}
        self.buffer = ""
        self.kept = 0
        self.dropped: list[str] = []

    def _check(self, sentence: str) -> str:
        sentence = sentence.strip()
        if not sentence:
            return ""
        if not is_supported(sentence, self.known) or (self.kept == 0 and is_non_answer(sentence)):
            self.dropped.append(sentence)
            return ""
        self.kept += 1
        return sentence if self.kept == 1 else f" {sentence}"

    def feed(self, chunk: str) -> str:
        *complete, self.buffer = _SENTENCE_END.split(self.buffer + chunk)
        return "".join(self._check(s) for s in complete)

    def flush(self) -> str:
        rest, self.buffer = self.buffer, ""
        return self._check(rest)
