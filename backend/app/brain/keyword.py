"""Keyword (BM25) search, the exact-word half of hybrid retrieval.

Pure Python and rebuilt per query: the corpus is a few dozen facts. Revisit
once chunked documents make it large enough to show up in retrieval time.
"""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.5
B = 0.75
# A query word found in more documents than this says too little about relevance.
MAX_DOC_FREQ = 3
# Question scaffolding. A match on these alone must never get a fact past the gate.
STOPWORDS = frozenset(
    """a about am an and any are as at be been being but by can could did do does done for from
    had has have having how i if in into is it its know like many me mine much my of on or
    our please should so some tell than that the their them then there these they thing this
    those to us use used using was we were what when where which who whom why will with work
    worked working would you your yours yourself""".split()
)

# Short names people use, keyed as they look after plural stripping.
ALIASES = {"postgre": "postgresql"}


def tokenize(text: str) -> list[str]:
    """Lowercase content words, with a plain plural 's' removed ('apis' -> 'api').
    Hyphenated words stay whole, so 'AI-native' does not match 'React Native'."""
    found = re.findall(r"[a-z0-9+#]+(?:-[a-z0-9+#]+)*", text.lower())
    words = (w for w in found if len(w) > 1 and w not in STOPWORDS)
    stems = (w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words)
    return [ALIASES.get(w, w) for w in map(_verb_stem, stems)]


def _verb_stem(word: str) -> str:
    """'learned', 'learning' -> 'learn'; 'building' -> 'build'. Only when a stem of 4+
    letters is left, so 'need', 'red' and 'king' stay as they are."""
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4 and "-" not in word:
            return word[: -len(suffix)]
    return word


def is_specific_match(query: str, text: str) -> bool:
    """Whether a keyword match says enough on its own to use a fact that is far in meaning.

    True if the query and the fact share two or more words, or one word that the fact writes
    as a name: with a capital not at the start of a sentence, or a digit ('React', 'LLMs',
    'PostgreSQL', 'Opulence'). One plain shared word ('good', 'simple', 'look') is not enough:
    "The one good." used to pull in "my dream is to build a good home"."""
    shared = set(tokenize(query)) & set(tokenize(text))
    if len(shared) >= 2:
        return True
    names: set[str] = set()
    for m in re.finditer(r"[A-Za-z0-9+#]+(?:-[A-Za-z0-9+#]+)*", text):
        word = m.group()
        sentence_start = not text[: m.start()].strip() or text[: m.start()].rstrip()[-1] in ".!?:;"
        if any(c.isdigit() for c in word) or any(c.isupper() for c in word[1:]) or (
            word[0].isupper() and not sentence_start
        ):
            names.update(tokenize(word))
    return bool(shared & names)


def keyword_search(query: str, docs: dict[str, str]) -> list[str]:
    """Ids of docs sharing a distinctive word with the query, best BM25 score first."""
    tokenized = {i: Counter(tokenize(text)) for i, text in docs.items()}
    if not tokenized:
        return []
    n = len(tokenized)
    avg_len = sum(sum(c.values()) for c in tokenized.values()) / n or 1.0
    scores: dict[str, float] = {}
    for term in set(tokenize(query)):
        matches = [i for i, counts in tokenized.items() if term in counts]
        if not matches or len(matches) > MAX_DOC_FREQ:
            continue
        idf = math.log(1 + (n - len(matches) + 0.5) / (len(matches) + 0.5))
        for i in matches:
            tf = tokenized[i][term]
            norm = K1 * (1 - B + B * sum(tokenized[i].values()) / avg_len)
            scores[i] = scores.get(i, 0.0) + idf * tf * (K1 + 1) / (tf + norm)
    return sorted(scores, key=lambda i: (-scores[i], i))
