import unittest

from backend.app.brain.keyword import is_specific_match


class SpecificMatch(unittest.TestCase):
    def test_a_name_in_the_fact_is_enough(self):
        self.assertTrue(is_specific_match("Do you know React?", "I build pages with React and Next.js."))
        self.assertTrue(is_specific_match("Have you worked with LLMs?", "I used LLM APIs in two projects."))
        self.assertTrue(is_specific_match("Does it use WhatsApp?", "Orders are sent on WhatsApp."))

    def test_one_plain_word_is_not(self):
        self.assertFalse(is_specific_match("The one good.", "My dream is to build a good home for my family."))
        self.assertFalse(is_specific_match("Can you explain in simple terms?", "It falls back to a simple summary."))

    def test_a_capital_at_sentence_start_is_not_a_name(self):
        self.assertFalse(is_specific_match("What did building teach you?", "Building projects taught me a lot."))

    def test_two_shared_words_are_enough(self):
        self.assertTrue(is_specific_match("good home dream", "My dream is to build a good home."))
