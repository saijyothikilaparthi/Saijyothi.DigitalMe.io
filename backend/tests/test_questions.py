import unittest

from backend.app.brain.questions import (
    expand_shorthand,
    fixed_answer_id,
    is_general_tech_question,
    is_introduction,
    names_unlisted_skill,
    wants_contact,
)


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

    def test_client_and_collaboration_questions(self):
        facts = {"client-work-01": "x", "collab-01": "y"}
        for q in ["Are you open to client work?", "Do you take freelance work?", "Can you build a website for me?",
                  "can u make me an app", "Can you develop a website for our shop?"]:
            self.assertEqual(fixed_answer_id(q, facts), "client-work-01", q)
        for q in ["Can we collaborate on a project?", "Are you open to collaboration?", "I'd like to collaborate",
                  "Can we work together?"]:
            self.assertEqual(fixed_answer_id(q, facts), "collab-01", q)
        for q in ["What did you build for your client?", "Did you collaborate with a team on Opulence?",
                  "Can you build REST APIs?", "How did you build the website?", "Do you work with Python?"]:
            self.assertIsNone(fixed_answer_id(q, facts), q)

    def test_contact_questions(self):
        facts = {"contact-all": "x", "client-work-01": "y", "collab-01": "z"}
        for q in ["How can I contact you?", "How do I reach you?", "What is your email?", "what's ur email id",
                  "Where can I find you online?", "How can I get in touch?", "Can I email you?",
                  "What's your LinkedIn?", "Your GitHub profile?", "contact details", "email", "How do I reach out?"]:
            self.assertEqual(fixed_answer_id(q, facts), "contact-all", q)
        # Client work and collaboration keep their own approved text.
        self.assertEqual(fixed_answer_id("Are you open to client work?", facts), "client-work-01")
        for q in ["How did you reach 20 sources?", "Can I talk to you about the scene?", "Did you use GitHub Actions?",
                  "How did you build the contact form?", "Did you use your GitHub Actions for CI?",
                  "What is your phone number?", "How did you find your first project?"]:
            self.assertIsNone(fixed_answer_id(q, facts), q)

    def test_what_do_you_love(self):
        facts = {"love-01": "x"}
        for q in ["What do you love?", "what do u like to do", "What do you enjoy doing?", "What are your hobbies?",
                  "What do you love the most?"]:
            self.assertEqual(fixed_answer_id(q, facts), "love-01", q)
        for q in ["What do you love about Python?", "What do you like to eat?", "Do you love travelling?",
                  "What are your career interests?"]:
            self.assertIsNone(fixed_answer_id(q, facts), q)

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
                  "How does recursion work?",
                  "what is python indentation", "Explain Java garbage collection", "What are lambda functions in Python?", "Define inheritance in Java", "Tell me what is FastAPI"]:
            self.assertTrue(is_general_tech_question(m), m)

    def test_questions_about_the_owner_are_not_caught(self):
        for m in ["What are your Python skills?", "Do you know Python?", "What is your database experience?",
                  "What is the database used in Opulence?", "What is Opulence?", "What is Digital Me?",
                  "Explain your projects", "How does Digital Me work?", "What about Angular?", "What is it?",
                  "What is the Python project?", "What is Python used for in Opulence?", "Explain how you use Java"]:
            self.assertFalse(is_general_tech_question(m), m)


class ContactIntent(unittest.TestCase):
    def test_questions_that_want_contact_details(self):
        for m in ["How can I contact you?", "What is your email?", "Can we collaborate on a project?",
                  "Are you open to collaboration?", "Can you build a website for me?", "Do you take freelance work?",
                  "Are you on LinkedIn?", "Where is your GitHub?", "How do I get in touch?", "Can you make us an app?",
                  "Are you available?", "Can we work together?", "Are you open to client work?"]:
            self.assertTrue(wants_contact(m), m)

    def test_other_questions_do_not(self):
        for m in ["What projects have you done?", "Can you explain your projects?", "What have you built?",
                  "I am a recruiter. Tell me about your work", "What technologies do you work with?",
                  "What are your skills?", "How does Digital Me work?", "What did you build in Opulence?"]:
            self.assertFalse(wants_contact(m), m)


if __name__ == "__main__":
    unittest.main()
