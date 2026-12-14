import unittest

import numpy as np

from backend.app.voice.tts import SAMPLE_RATE, Synthesizer, float_to_pcm16, speech_pieces


class FakeKokoro:
    def __init__(self, rate=SAMPLE_RATE):
        self.rate, self.calls = rate, []

    def create(self, text, voice, lang):
        self.calls.append((text, voice, lang))
        return np.zeros(self.rate, dtype=np.float32), self.rate


class PiecesTest(unittest.TestCase):
    def test_long_sentence_is_cut_at_natural_breaks(self):
        text = ("I studied a Bachelor of Technology in Computer Science and Engineering at Godavari Institute "
                "of Engineering and Technology, Rajahmundry, from 2022 to 2026, with a CGPA of 8.94.")
        pieces = speech_pieces(text)
        self.assertGreater(len(pieces), 2)
        self.assertEqual(" ".join(pieces), text)
        self.assertTrue(all(len(p) <= 100 for p in pieces), pieces)

    def test_short_text_and_numbers_stay_whole(self):
        self.assertEqual(speech_pieces("You're welcome!"), ["You're welcome!"])
        self.assertEqual(speech_pieces("It costs 1,000.5 units.", longest=10), ["It costs 1,000.5 units."])


class SynthesizerTest(unittest.TestCase):
    def test_pcm_is_clipped_16_bit(self):
        pcm = float_to_pcm16(np.array([0.0, 1.0, -1.0, 2.0, -2.0], dtype=np.float32))
        self.assertEqual(np.frombuffer(pcm, "<i2").tolist(), [0, 32767, -32767, 32767, -32767])

    def test_sentence_becomes_audio(self):
        speech = Synthesizer("af_heart", model=(fake := FakeKokoro())).synthesize("Hello.")
        self.assertEqual(speech.audio_s, 1.0)
        self.assertEqual(fake.calls, [("Hello.", "af_heart", "en-us")])

    def test_british_voice_uses_british_pronunciation(self):
        Synthesizer("bf_emma", model=(fake := FakeKokoro())).synthesize("Hello.")
        self.assertEqual(fake.calls[0][2], "en-gb")

    def test_listed_words_are_respelled_for_the_voice_only(self):
        tts = Synthesizer(model=(fake := FakeKokoro()), pronunciations={"Jyothi": "Joethee"})
        tts.synthesize("Sai Jyothi, Jyothis.")
        self.assertEqual(fake.calls[0][0], "Sai Joethee, Jyothis.")

    def test_nothing_to_say_skips_the_model(self):
        speech = Synthesizer(model=(fake := FakeKokoro())).synthesize("  ... ")
        self.assertEqual((speech.pcm, fake.calls), (b"", []))

    def test_unexpected_sample_rate_is_an_error(self):
        with self.assertRaises(ValueError):
            Synthesizer(model=FakeKokoro(rate=16_000)).synthesize("Hello.")


if __name__ == "__main__":
    unittest.main()
