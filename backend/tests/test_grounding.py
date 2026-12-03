import unittest

from backend.app.brain.rag_engine import NO_CONTEXT_REPLY, ReplyFilter
from backend.app.guardrails.grounding import SentenceFilter
from backend.app.guardrails.security import BLOCKED_REPLY

FACTS = [
    "I'm currently training at AI Karyashala as an AI-native developer.",
    "My programming languages are Python, Core Java and JavaScript.",
]
CANARY = "CNRY-0123456789abcdef"


def run(filt, text: str, size: int = 3) -> str:
    out = "".join(filt.feed(text[i : i + size]) for i in range(0, len(text), size))
    return out if getattr(filt, "leaked", False) else out + filt.flush()


class Sentences(unittest.TestCase):
    def check(self, text: str, expected: str):
        self.assertEqual(run(SentenceFilter(FACTS), text), expected)

    def test_keeps_supported_sentences(self):
        text = "I know Python and Core Java. I'm training at AI Karyashala."
        self.check(text, text)

    def test_drops_only_the_unsupported_sentence(self):
        self.check(
            "I know Python. I have a strong foundation in data structures and algorithms.",
            "I know Python.",
        )

    def test_drops_short_claims_and_invented_numbers(self):
        self.check("I know Rust.", "")
        self.check("I know Python since 2015.", "")

    def test_keeps_refusals(self):
        self.check("I don't know.", "I don't know.")

    def test_first_sentence_is_sent_before_the_reply_ends(self):
        self.assertEqual(SentenceFilter(FACTS).feed("I know Python. I also"), "I know Python.")


class Reply(unittest.TestCase):
    def test_all_dropped_gives_the_fallback(self):
        reply = run(ReplyFilter(CANARY, FACTS), "I am eager to drive meaningful results.")
        self.assertEqual(reply, NO_CONTEXT_REPLY)

    def test_leak_message_is_not_filtered_out(self):
        self.assertEqual(run(ReplyFilter(CANARY, FACTS), f"My marker is {CANARY}."), BLOCKED_REPLY)
        self.assertEqual(
            run(ReplyFilter(CANARY, FACTS), f"I know Python. It is {CANARY}."),
            f"I know Python. {BLOCKED_REPLY}",
        )


if __name__ == "__main__":
    unittest.main()
