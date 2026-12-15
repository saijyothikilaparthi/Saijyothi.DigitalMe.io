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

    def test_short_chat_messages_get_the_right_reply(self):
        for expected, messages in {
            "anything else you'd like": ["okay", "Ok.", "k", "Okay, got it.", "cool", "that's nice", "Hmm", "i see"],
            "Goodbye": ["see u", "See you.", "see ya later", "okay bye", "ok thanks, bye", "no thanks", "that's all", "take care"],
            "You're welcome": ["thanks", "okay thank you", "great, thanks so much", "Thanks for having us.",
                               "thank you for your time", "thanks for the chat"],
            "going well": ["how's your day?", "Hi, how is it going", "what's up", "sup", "how have you been?"],
            "Nice to meet you too": ["nice to meet you", "Hello, glad to meet you!", "pleased to meet you"],
            "chatting with you": ["what are you doing?", "what r u up to now"],
            "kind of you": ["You are great", "you're really impressive", "Nice work!", "great project",
                            "Your project is amazing", "I like it", "ok I love your work, thanks"],
            "what would you like": ["yes", "sure please"],
            "let's start": ["So, we will start.", "Shall we start?", "Can we begin now?", "Let's get started!",
                            "ok let's go", "Ready?", "are you ready to start?", "I'm ready", "We can start",
                            "Can I ask you something?", "May I ask a few questions?", "start"],
        }.items():
            for m in messages:
                self.assertIn(expected, reply(m) or "", m)
        for m in ["okay what are your skills", "good projects?", "are you fine with relocation", "see your projects",
                  "no experience?", "nice, where did you study", "Let's start with your projects",
                  "When can you start?", "Are you ready to relocate?", "Can I ask about your skills?",
                  "when did you start coding"]:
            self.assertIsNone(reply(m), m)

    def test_name_questions_say_the_name(self):
        for m in ["What is your name?", "what's ur name", "Whats your name", "Tell me your name.",
                  "May I know your good name?", "Say your full name", "Can you say your name please?",
                  "What should I call you?", "Hi, what is your name?", "Your name?"]:
            self.assertEqual(reply(m), "My name is Sai.", m)
        for m in ["What is my name?", "What is the name of your project?", "What is your college name?",
                  "Tell me your name and skills"]:
            self.assertIsNone(reply(m), m)

    def test_greeting_uses_the_name(self):
        self.assertIn("I'm Sai.", reply("hi"))


if __name__ == "__main__":
    unittest.main()
