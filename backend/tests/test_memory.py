import unittest

from backend.app.brain.memory import Conversation, is_follow_up


class FollowUps(unittest.TestCase):
    def test_questions_that_refer_back(self):
        for q in ["Is it live?", "And before that?", "Anything else?", "What about Angular?",
                  "Who is it for?", "Tell me more", "and your goals?"]:
            self.assertTrue(is_follow_up(q), q)

    def test_standalone_questions(self):
        for q in ["How much do you charge?", "What is the capital of France?", "Where did you study?",
                  "Do you know React?", "Brand new topic"]:
            self.assertFalse(is_follow_up(q), q)


class Turns(unittest.TestCase):
    def test_keeps_only_the_last_turns(self):
        c = Conversation(max_turns=2)
        for i in range(3):
            c.add(f"q{i}", [f"fact{i}"], f"reply{i}")
        self.assertEqual([t.question for t in c.turns], ["q1", "q2"])
        self.assertEqual(c.questions(), ["q2", "q1"])
        self.assertEqual(c.facts(), ["fact1", "fact2"])

    def test_turns_without_facts_or_reply_are_not_kept(self):
        c = Conversation()
        c.add("hello", [], "Hi!")
        c.add("q", ["fact"], "  ")
        self.assertEqual(len(c.turns), 0)
        self.assertEqual(c.questions(), [])


if __name__ == "__main__":
    unittest.main()
