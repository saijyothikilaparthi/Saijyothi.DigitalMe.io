import unittest

import numpy as np

from backend.app.voice.vad import FRAME, EndpointDetector


def frames(score: float, n: int) -> bytes:
    """n frames whose samples all equal `score`; the fake VAD reads it back."""
    return (np.full(FRAME * n, score) * 32767).astype("<i2").tobytes()


def fake_prob(frame: np.ndarray) -> float:
    return float(frame[0])


def detector(**kw) -> EndpointDetector:
    # 32 ms frames: min speech 8 frames, end silence 16, pre-roll 9
    return EndpointDetector(fake_prob, **kw)


class EndpointDetectorTest(unittest.TestCase):
    def test_silence_gives_nothing(self):
        self.assertEqual(detector().feed(frames(0.0, 100)), [])

    def test_utterance_starts_and_ends_with_pre_roll(self):
        det = detector()
        events = det.feed(frames(0.0, 20) + frames(0.9, 30) + frames(0.0, 20))
        self.assertEqual([e.kind for e in events], ["start", "end"])
        # 9 pre-roll frames + 30 speech + 16 silence frames that ended it
        self.assertEqual(len(events[1].audio), FRAME * (9 + 30 + 16))
        self.assertFalse(events[1].forced)

    def test_short_blip_is_ignored(self):
        self.assertEqual(detector().feed(frames(0.9, 3) + frames(0.0, 40)), [])

    def test_wobbly_start_still_counts(self):
        wobble = b"".join(frames(s, 1) for s in [0.6, 0.4, 0.55, 0.38] * 3)
        events = detector().feed(wobble)
        self.assertEqual([e.kind for e in events], ["start"])

    def test_brief_pause_does_not_end(self):
        det = detector()
        events = det.feed(frames(0.9, 20) + frames(0.0, 10) + frames(0.9, 20))
        self.assertEqual([e.kind for e in events], ["start"])

    def test_chunk_boundaries_do_not_matter(self):
        stream = frames(0.0, 5) + frames(0.9, 20) + frames(0.0, 20)
        det = detector()
        events = [e for i in range(0, len(stream), 333) for e in det.feed(stream[i : i + 333])]
        whole = detector().feed(stream)
        self.assertEqual([e.kind for e in events], [e.kind for e in whole])
        self.assertTrue(np.array_equal(events[-1].audio, whole[-1].audio))

    def test_long_speech_is_cut(self):
        events = detector(max_utterance_ms=1000).feed(frames(0.9, 35))  # cut at 31 frames; 4 left is too few to restart
        self.assertEqual([e.kind for e in events], ["start", "end"])
        self.assertTrue(events[1].forced)

    def test_flush_ends_open_utterance(self):
        det = detector()
        det.feed(frames(0.9, 20))
        ends = det.flush()
        self.assertEqual(len(ends), 1)
        self.assertTrue(ends[0].forced)
        self.assertEqual(det.flush(), [])


if __name__ == "__main__":
    unittest.main()
