import struct
import unittest

from backend.app.voice.stt import _word_error_rate, pcm16_to_float


class Pcm16ToFloatTest(unittest.TestCase):
    def test_scales_little_endian_samples(self):
        pcm = struct.pack("<4h", 0, 16384, -32768, 32767)
        out = pcm16_to_float(pcm)
        self.assertEqual(out.dtype.name, "float32")
        self.assertEqual(out.tolist()[:3], [0.0, 0.5, -1.0])
        self.assertAlmostEqual(float(out[3]), 32767 / 32768)


class WordErrorRateTest(unittest.TestCase):
    def test_ignores_case_and_punctuation(self):
        self.assertEqual(_word_error_rate("Ask not, what!", "ask not what"), 0.0)

    def test_counts_substitution_and_deletion(self):
        self.assertEqual(_word_error_rate("do you know react", "do you no"), 0.5)


if __name__ == "__main__":
    unittest.main()
