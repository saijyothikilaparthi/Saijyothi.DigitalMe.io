import unittest
from collections import deque

from backend.app.brain.memory import Conversation, is_follow_up


class FollowUps(unittest.TestCase):
    def test_questions_that_refer_back(self):
        for q in ["Is it live?", "And before that?", "Anything else?", "What about Angular?",
                  "Who is it for?", "Tell me more", "and your goals?",
                  "Can you explain in simple terms?", "Explain please", "Can you explain?",
                  "Could you elaborate?", "Say it in plain English", "In more detail?"]:
            self.assertTrue(is_follow_up(q), q)

    def test_standalone_questions(self):
        for q in ["How much do you charge?", "What is the capital of France?", "Where did you study?",
                  "Do you know React?", "Brand new topic", "Can you explain RAG?",
                  "Explain your Opulence project"]:
            self.assertFalse(is_follow_up(q), q)


class Turns(unittest.TestCase):
    def test_keeps_only_the_last_turns(self):
        c = Conversation(max_turns=2)
        for i in range(3):
            c.add(f"q{i}", [f"id{i}"], [f"fact{i}"], f"reply{i}")
        self.assertEqual([t.question for t in c.turns], ["q1", "q2"])
        self.assertEqual(c.questions(), ["q2", "q1"])
        self.assertEqual(c.facts(), ["fact1", "fact2"])

    def test_turns_without_facts_or_reply_are_not_kept(self):
        c = Conversation()
        c.add("hello", [], [], "Hi!")
        c.add("q", ["id"], ["fact"], "  ")
        self.assertEqual(len(c.turns), 0)
        self.assertEqual(c.questions(), [])


class Tokens(unittest.TestCase):
    KEY = b"test-key"
    KNOWN = {"proj-1": "I built Opulence.", "edu-1": "I studied CSE."}

    def remembered(self) -> Conversation:
        c = Conversation()
        c.set_audience("recruiter", None)
        c.add("Tell me about Opulence", ["proj-1"], ["I built Opulence."], "I built Opulence.")
        return c

    def test_a_token_brings_the_memory_back(self):
        back = Conversation.from_token(self.remembered().to_token(self.KEY), self.KEY, self.KNOWN)
        self.assertEqual(back.questions(), ["Tell me about Opulence"])
        self.assertEqual(back.facts(), ["I built Opulence."])
        self.assertEqual((back.audience, back.chosen), ("recruiter", "recruiter"))

    def test_an_edited_or_foreign_token_is_ignored(self):
        token = self.remembered().to_token(self.KEY)
        body, signature = token.rsplit(".", 1)
        edited = body[:-4] + ("AAAA" if body[-4:] != "AAAA" else "BBBB") + "." + signature
        for bad in [edited, self.remembered().to_token(b"other-key"), "", None, "x" * 20_000, "no-dot", "a.b"]:
            self.assertEqual(Conversation.from_token(bad, self.KEY, self.KNOWN).turns, deque(), bad and bad[:20])

    def test_facts_come_from_the_server_not_the_token(self):
        # A turn naming a fact the server doesn't have is dropped.
        self.assertEqual(Conversation.from_token(self.remembered().to_token(self.KEY), self.KEY, {}).turns, deque())


if __name__ == "__main__":
    unittest.main()
