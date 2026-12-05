import unittest

from backend.app.brain.questions import (
    expand_shorthand,
    fixed_answer_id,
    is_general_tech_question,
    is_introduction,
    names_unlisted_skill,
)

from backend.app.brain.questions import fixed_answer_id, is_introduction


class Introductions(unittest.TestCase):
    def test_spellings_visitors_type(self):
        for q in ["introduce yourself", "Introduce your self", "Tell me about your self.", "Who are you?"]:
            self.assertTrue(is_introduction(q), q)

    def test_other_questions_are_not_introductions(self):
        for q in ["introduce my self", "Tell me about your projects", "introduce your team"]:
            self.assertFalse(is_introduction(q), q)


class FixedAnswers(unittest.TestCase):
    FACTS = {
        "hire-01": "You should hire me because ...",
        "role-01": "I'm looking for a job as an AI-native developer or a Forward Deployed Engineer.",
    }

    def test_hire_questions(self):
        for q in ["Why should we hire you?", "why should I hire you", "Why should a company hire you over others?",
                  "What makes you a good fit?", "Why would we choose you?"]:
            self.assertEqual(fixed_answer_id(q, self.FACTS), "hire-01", q)

    def test_role_questions(self):
        for q in ["What role are you looking for?", "What kind of job do you want?", "What roles are you interested in?",
                  "Are you interested in a forward deployed engineer role?", "Are you open to AI-native developer jobs?"]:
            self.assertEqual(fixed_answer_id(q, self.FACTS), "role-01", q)

    def test_other_questions(self):
        for q in ["Are you interested in a data scientist role?", "Do you want to work in sales?",
                  "What are your career goals?", "Who should hire me?", "Tell me about your job at AI Karyashala"]:
            self.assertIsNone(fixed_answer_id(q, self.FACTS), q)

    def test_needs_the_fact(self):
        self.assertIsNone(fixed_answer_id("Why should we hire you?", {}))


class ShorthandTest(unittest.TestCase):
    def test_hire_question_in_chat_spelling(self):
        self.assertEqual(fixed_answer_id("y should we hire u?", {"hire-01": "x"}), "hire-01")

    def test_unlisted_skill_in_chat_spelling(self):
        self.assertTrue(names_unlisted_skill("do u know React Native?", ["I know React.js."]))

    def test_introduction_in_chat_spelling(self):
        self.assertTrue(is_introduction("who r u"))

    def test_the_language_r_is_not_expanded(self):
        self.assertEqual(expand_shorthand("Do you know R?"), "Do you know R?")


class GeneralTechQuestions(unittest.TestCase):
    def test_textbook_questions_are_recognised(self):
        for m in ["what are python strings jyothi?", "What is Python?", "Explain Python decorators",
                  "Can you explain what is a list in Python", "what's the difference between list and tuple",
                  "How does recursion work?", "Define inheritance in Java", "Tell me what is FastAPI"]:
            self.assertTrue(is_general_tech_question(m), m)

    def test_questions_about_the_owner_are_not_caught(self):
        for m in ["What are your Python skills?", "Do you know Python?", "What is your database experience?",
                  "What is the database used in Opulence?", "What is Opulence?", "What is Digital Me?",
                  "Explain your projects", "How does Digital Me work?", "What about Angular?", "What is it?"]:
            self.assertFalse(is_general_tech_question(m), m)


if __name__ == "__main__":
    unittest.main()
