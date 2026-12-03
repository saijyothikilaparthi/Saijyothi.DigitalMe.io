import unittest

from backend.app.brain.small_talk import small_talk_reply


def reply(message: str):
    return small_talk_reply(message, "Sai")


class SmallTalk(unittest.TestCase):
    def test_casual_messages_get_a_reply(self):
        for m in ["hi", "Hiii!", "hello there", "Hey Sai Jyothi", "good morning", "namaste", "how are you?",
                  "Hi, how are you doing today?", "thanks", "ok thank you so much!", "bye", "see you later",
                  "what can I ask you?", "help"]:
            self.assertIsNotNone(reply(m), m)

    def test_real_questions_are_not_captured(self):
        for m in ["Hi, what are your skills?", "hello can you build a website for me", "how are your projects going?",
                  "thanks, where did you study?", "help me with Python", "What can you do with FastAPI?",
                  "Do you know React?", "history"]:
            self.assertIsNone(reply(m), m)

    def test_greeting_uses_the_name(self):
        self.assertIn("I'm Sai.", reply("hi"))


if __name__ == "__main__":
    unittest.main()
