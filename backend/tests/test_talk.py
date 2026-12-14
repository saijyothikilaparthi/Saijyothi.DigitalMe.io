import asyncio
import base64
import unittest

from backend.app.voice.talk import AUDIO_PIECE_BYTES, MAX_PENDING, TalkSession
from backend.app.voice.vad import EndpointDetector
from backend.tests.test_vad import fake_prob, frames

SPEECH = frames(0.9, 20)
PAUSE = frames(0.0, 20)       # ends an utterance (16 frames) with a little to spare
LONG_PAUSE = frames(0.0, 80)  # about 2.6 s: too long to join


class TalkSessionTest(unittest.IsolatedAsyncioTestCase):
    def make(self, texts, gate=None, fail=False, hold_s=0.0, speak=None, split=lambda t: [t]):
        self.sent, self.asked = [], []
        texts = iter(texts)

        async def send(message):
            self.sent.append(message)

        async def transcribe(audio):
            return next(texts)

        async def answer(question):
            self.asked.append(question)
            yield "sources", {"sources": [], "links": []}
            if gate:
                await gate.wait()
            if fail:
                raise RuntimeError("model server down")
            yield "token", {"text": f"reply to {question}"}

        return TalkSession(send, EndpointDetector(fake_prob), transcribe, answer, hold_s, speak, split)

    def of(self, kind):
        return [m for m in self.sent if m["type"] == kind]

    async def settle(self):
        for _ in range(20):
            await asyncio.sleep(0)

    async def test_one_question(self):
        session = self.make(["where did you study"])
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        self.assertEqual(
            [m["type"] for m in self.sent],
            ["speech_start", "speech_end", "transcript", "sources", "token", "done", "idle"],
        )

    async def test_split_question_is_joined(self):
        session = self.make(["tell me about", "your projects"], gate=(gate := asyncio.Event()))
        await session.feed(SPEECH + PAUSE)
        await self.settle()              # first answer is under way, no text yet
        await session.feed(SPEECH + PAUSE)
        gate.set()
        await session.stop()
        self.assertEqual(self.asked[-1], "tell me about your projects")
        self.assertEqual([m["turn"] for m in self.of("done")], [1])
        self.assertEqual([m["text"] for m in self.of("token")], ["reply to tell me about your projects"])

    async def test_instant_reply_is_held_so_a_split_question_can_join(self):
        session = self.make(["tell me about", "your projects"], hold_s=0.05)
        await session.feed(SPEECH + PAUSE)
        await self.settle()              # the answer is ready at once, but not sent
        self.assertEqual(self.of("token"), [])
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        self.assertEqual([m["text"] for m in self.of("token")], ["reply to tell me about your projects"])

    async def test_reply_text_is_spoken_part_by_part(self):
        spoken = []

        async def speak(part):
            spoken.append(part)
            return b"\x00\x00"

        session = self.make(["one"], speak=speak, split=str.split)
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        self.assertEqual(spoken, ["reply", "to", "one"])
        self.assertEqual(len(self.of("audio")), 3)

    async def test_long_pause_is_two_questions(self):
        session = self.make(["one", "two"], gate=(gate := asyncio.Event()))
        await session.feed(SPEECH + LONG_PAUSE)
        await self.settle()
        await session.feed(SPEECH + PAUSE)
        gate.set()
        await session.stop()
        self.assertEqual(self.asked, ["one", "two"])
        self.assertEqual([m["turn"] for m in self.of("done")], [1, 2])

    async def test_speech_after_reply_started_is_a_new_question(self):
        session = self.make(["one", "two"])
        await session.feed(SPEECH + PAUSE)
        await self.settle()              # reply already sent
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        self.assertEqual(self.asked, ["one", "two"])

    async def test_noise_after_question_still_gets_it_answered(self):
        session = self.make(["one", ""], gate=(gate := asyncio.Event()))
        await session.feed(SPEECH + PAUSE)
        await self.settle()
        await session.feed(SPEECH + PAUSE)
        gate.set()
        await session.stop()
        self.assertEqual(self.asked[-1], "one")
        self.assertEqual(len(self.of("done")), 1)

    async def test_empty_transcript_is_not_asked(self):
        session = self.make([""])
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        self.assertEqual(self.asked, [])
        self.assertEqual(len(self.of("no_speech")), 1)

    async def test_stop_ends_open_utterance(self):
        session = self.make(["hello"])
        await session.feed(SPEECH)
        await session.stop()
        self.assertEqual(self.asked, ["hello"])

    async def test_failed_turn_reports_and_continues(self):
        session = self.make(["one", "two"], fail=True)
        with self.assertLogs("backend.app.voice.talk", "ERROR"):
            await session.feed(SPEECH + LONG_PAUSE)
            await session.feed(SPEECH + PAUSE)
            await session.stop()
        self.assertEqual(len(self.of("error")), 2)
        self.assertEqual(self.sent[-1], {"type": "idle"})

    async def test_reply_is_spoken_in_pieces_before_done(self):
        pcm = bytes(AUDIO_PIECE_BYTES + 10)

        async def speak(text):
            return pcm

        session = self.make(["one"], speak=speak)
        await session.feed(SPEECH + PAUSE)
        await session.stop()
        audio = self.of("audio")
        self.assertEqual(b"".join(base64.b64decode(m["pcm"]) for m in audio), pcm)
        self.assertEqual(len(audio), 2)
        self.assertEqual([m["type"] for m in self.sent][-4:], ["audio", "audio", "done", "idle"])
        self.assertIn("audio_ms", self.of("done")[0])

    async def test_text_is_not_held_back_by_slow_speech(self):
        gate = asyncio.Event()

        async def speak(text):
            await gate.wait()
            return b"ab"

        session = self.make(["one"], speak=speak)
        await session.feed(SPEECH + PAUSE)
        await self.settle()
        self.assertEqual(len(self.of("token")), 1)
        self.assertEqual(self.of("audio") + self.of("done"), [])
        gate.set()
        await session.stop()
        self.assertEqual(len(self.of("audio")), 1)

    async def test_failed_speech_keeps_the_text(self):
        async def speak(text):
            raise RuntimeError("no voice")

        session = self.make(["one"], speak=speak)
        with self.assertLogs("backend.app.voice.talk", "ERROR"):
            await session.feed(SPEECH + PAUSE)
            await session.stop()
        self.assertEqual([len(self.of(k)) for k in ("token", "error", "done")], [1, 1, 1])

    async def test_pending_turns_are_limited(self):
        session = self.make(["q"] * 10, gate=asyncio.Event())
        for _ in range(MAX_PENDING + 1):
            await session.feed(SPEECH + LONG_PAUSE)
        self.assertEqual(len(self.of("error")), 1)
        await session.close()
        self.assertEqual(self.of("done"), [])


if __name__ == "__main__":
    unittest.main()
