import tempfile
import unittest
from pathlib import Path

from backend.app.brain.small_talk import all_replies, small_talk_reply
from backend.app.voice.speaker import Speaker
from backend.app.voice.tts import Speech


class FakeSynthesizer:
    def __init__(self, voice="af_heart"):
        self.voice, self.calls = voice, []

    def spoken(self, text):
        return text

    def synthesize(self, text):
        self.calls.append(text)
        return Speech(f"{self.voice}:{text}".encode(), 0.0)


class SpeakerTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    async def test_fixed_reply_is_made_once_and_reused_after_restart(self):
        first = Speaker(FakeSynthesizer(), self.dir)
        self.assertEqual(first.prepare(["Hello."]), 1)
        again = Speaker(synth := FakeSynthesizer(), self.dir)
        self.assertEqual(again.prepare(["Hello."]), 0)
        self.assertEqual(await again.speak(" Hello. "), b"af_heart:Hello.")
        self.assertEqual(synth.calls, [])

    async def test_ready_replies_are_not_cut_but_others_are(self):
        ready = "Yes, I'm open to client work. If you want me to build a website or an application for you, write."
        speaker = Speaker(FakeSynthesizer(), self.dir)
        speaker.prepare([ready])
        self.assertEqual(speaker.pieces(ready), [ready])
        self.assertGreater(len(speaker.pieces(ready.replace("Yes", "No"))), 1)

    async def test_other_text_is_synthesized_and_not_saved(self):
        speaker = Speaker(synth := FakeSynthesizer(), self.dir)
        speaker.prepare([])
        await speaker.speak("Something new.")
        await speaker.speak("Something new.")
        self.assertEqual(len(synth.calls), 2)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_new_voice_replaces_old_files(self):
        Speaker(FakeSynthesizer("af_heart"), self.dir).prepare(["Hello."])
        self.assertEqual(Speaker(FakeSynthesizer("bf_emma"), self.dir).prepare(["Hello."]), 1)
        self.assertEqual(len(list(self.dir.glob("*.pcm"))), 1)

    def test_all_small_talk_replies_are_listed(self):
        for message in ["hi", "how are you", "thanks", "bye", "help"]:
            self.assertIn(small_talk_reply(message, "A"), all_replies("A"))


if __name__ == "__main__":
    unittest.main()
