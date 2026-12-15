import tempfile
import unittest
from pathlib import Path

import numpy as np

from backend.app.voice import cloned_tts
from backend.app.voice.cloned_tts import ClonedSynthesizer
from backend.app.voice.tts import SAMPLE_RATE


class FakeAudio:
    def __init__(self, samples):
        self.samples = samples

    def detach(self):
        return self

    def cpu(self):
        return self

    def __array__(self, dtype=None, copy=None):
        return np.asarray(self.samples, dtype=dtype)


class FakePocket:
    sample_rate = SAMPLE_RATE

    def __init__(self):
        self.spoken = []

    def get_state_for_audio_prompt(self, path):
        return f"voice from {Path(path).name}"

    def generate_audio(self, state, text):
        self.spoken.append((state, text))
        return FakeAudio([0.0, 0.5, -0.5, 2.0])


class ClonedSynthesizerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.voice = Path(self.dir.name) / "voice.safetensors"
        self.voice.write_bytes(b"prepared voice")
        self.model = FakePocket()

    def tearDown(self):
        self.dir.cleanup()

    def test_speaks_in_the_saved_voice_as_16_bit_pcm(self):
        tts = ClonedSynthesizer(self.voice, model=self.model)
        speech = tts.synthesize("Hello there.")
        self.assertEqual(self.model.spoken, [("voice from voice.safetensors", "Hello there.")])
        samples = np.frombuffer(speech.pcm, "<i2")
        self.assertEqual(samples.tolist(), [0, 16383, -16383, 32767])  # loud samples clipped

    def test_nothing_to_say_gives_empty_audio(self):
        tts = ClonedSynthesizer(self.voice, model=self.model)
        self.assertEqual(tts.synthesize(" ... ").pcm, b"")
        self.assertEqual(self.model.spoken, [])

    def test_pronunciations_change_only_the_spoken_text(self):
        tts = ClonedSynthesizer(self.voice, model=self.model, pronunciations={"Jyothi": "Joethee"})
        tts.synthesize("I'm Jyothi.")
        self.assertEqual(self.model.spoken[0][1], "I'm Joethee.")

    def test_a_new_voice_file_gets_a_new_cache_name(self):
        first = ClonedSynthesizer(self.voice, model=self.model).voice
        self.voice.write_bytes(b"re-prepared voice")
        self.assertNotEqual(first, ClonedSynthesizer(self.voice, model=self.model).voice)

    def test_wrong_sample_rate_is_refused(self):
        self.model.sample_rate = 16_000
        with self.assertRaises(ValueError):
            ClonedSynthesizer(self.voice, model=self.model)

    def test_missing_voice_file(self):
        missing = Path(self.dir.name) / "none.safetensors"
        self.assertFalse(cloned_tts.available(missing))
        with self.assertRaises(FileNotFoundError):
            ClonedSynthesizer(missing, model=self.model)


if __name__ == "__main__":
    unittest.main()
