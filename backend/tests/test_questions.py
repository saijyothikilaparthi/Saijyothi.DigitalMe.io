import unittest

from backend.app.brain.questions import is_introduction


class Introductions(unittest.TestCase):
    def test_spellings_visitors_type(self):
        for q in ["introduce yourself", "Introduce your self", "Tell me about your self.", "Who are you?"]:
            self.assertTrue(is_introduction(q), q)

    def test_other_questions_are_not_introductions(self):
        for q in ["introduce my self", "Tell me about your projects", "introduce your team"]:
            self.assertFalse(is_introduction(q), q)


if __name__ == "__main__":
    unittest.main()
