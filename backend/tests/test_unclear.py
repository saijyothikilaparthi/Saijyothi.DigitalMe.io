import unittest

from backend.app.brain.questions import looks_like_a_question
from backend.app.brain.rag_engine import NO_CONTEXT_REPLY, UNCLEAR_REPLY, RAGEngine


def without_facts(message: str) -> str:
    engine = RAGEngine.__new__(RAGEngine)  # no database needed
    engine.persona = {"identity": {"name": "Sai"}, "audiences": {}}
    return engine._reply_without_facts(message)


class UnclearTest(unittest.TestCase):
    def test_questions_and_requests_are_understood(self):
        for m in ["How old are you?", "Do you know Docker", "tell me about your family", "your salary",
                  "Where is your office", "can you build apps", "i want to know your age", "Salary?"]:
            self.assertTrue(looks_like_a_question(m), m)

    def test_noise_and_fragments_are_not(self):
        # From the owner's voice trial: background speech turned into words.
        for m in ["Careful, school.", "Tiffany.", "asdf", "Banana bread on Sunday", "the the the"]:
            self.assertFalse(looks_like_a_question(m), m)

    def test_unknown_question_gets_the_knowledge_base_reply(self):
        self.assertEqual(without_facts("How old are you?"), NO_CONTEXT_REPLY)

    def test_unclear_message_is_asked_again(self):
        self.assertEqual(without_facts("Careful, school."), UNCLEAR_REPLY)

    def test_small_talk_still_wins(self):
        self.assertIn("kind of you", without_facts("You are great"))
        self.assertIn("You're welcome", without_facts("Thanks for having us."))


if __name__ == "__main__":
    unittest.main()
