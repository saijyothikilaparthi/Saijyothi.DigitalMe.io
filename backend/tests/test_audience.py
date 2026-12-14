import unittest

from backend.app.brain.audience import is_work_overview, stated_audience
from backend.app.brain.memory import Conversation


class Stated(unittest.TestCase):
    def test_bare_introductions(self):
        for message, audience in [("I am a recruiter", "recruiter"), ("Hi, I'm a recruiter.", "recruiter"),
                                  ("we are hiring", "recruiter"), ("I'm from HR", "recruiter"),
                                  ("hello im a client", "client"), ("I am a student", "developer"),
                                  ("I'm just curious", "visitor")]:
            self.assertEqual(stated_audience(message), (audience, ""), message)

    def test_introduction_then_a_question(self):
        self.assertEqual(stated_audience("I am a recruiter. Tell me about your work"),
                         ("recruiter", "Tell me about your work"))
        self.assertEqual(stated_audience("I'm a developer, and how does Digital Me work?"),
                         ("developer", "how does Digital Me work?"))

    def test_nothing_stated(self):
        for message in ["Are you a developer?", "I am a developer advocate", "What do recruiters ask you?",
                        "I am hiring-curious", "My client wants a website"]:
            self.assertEqual(stated_audience(message), (None, message), message)

    def test_an_unchanged_button_does_not_undo_what_was_said(self):
        c = Conversation()
        c.set_audience("client", None)
        c.set_audience("client", "developer")
        c.set_audience("client", None)
        self.assertEqual(c.audience, "developer")
        c.set_audience("recruiter", None)
        self.assertEqual(c.audience, "recruiter")


class WorkOverview(unittest.TestCase):
    def test_broad_questions(self):
        for q in ["Tell me about your work", "What projects have you done?", "what have u built so far",
                  "Can you explain your projects?", "What do you do?", "Walk me through your projects"]:
            self.assertTrue(is_work_overview(q), q)

    def test_specific_questions(self):
        for q in ["Tell me about your work experience", "What have you built with Django?",
                  "Explain your projects in Java", "What do you do for fun?", "Tell me about Opulence"]:
            self.assertFalse(is_work_overview(q), q)


if __name__ == "__main__":
    unittest.main()
