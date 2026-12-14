"""One voice conversation over a WebSocket: audio in, transcript and reply text out.

    PCM chunks -> EndpointDetector -> speech-to-text -> brain -> JSON events (text, then audio)

Receiving audio never waits for transcription or the reply; those run in a task
per turn, and replies are sent in the order the questions were asked.

A pause can split one question in two. Reply text is therefore held until MERGE_MS
after the end of speech (a half question often gets an instant "I don't know").
If the visitor speaks again within that time and no reply text has been sent, the
pending answer is cancelled and both pieces are answered as one question (same
"turn" number, so the client replaces what it showed). Otherwise new speech is a
new question, answered after the current one. There is no interrupting a reply yet.

Events sent (all but "ready", "idle" and "error" carry "turn"):
    ready, speech_start, speech_end, transcript, no_speech,
    sources, token, audio, done, idle, error

With `speak`, each piece of reply text (whole sentences) is also sent as "audio"
events: base64 16-bit mono PCM, at most a second each, in order. Speech is made in
a separate task, so slow synthesis never holds back the text.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field

import numpy as np

from backend.app.voice.tts import SAMPLE_RATE as SPEECH_RATE
from backend.app.voice.vad import EndpointDetector, Event

log = logging.getLogger(__name__)

# A new utterance joins the previous one if its start is detected within this long
# of the previous end. With 500 ms of silence to end and 250 ms to detect a start,
# that is a pause of up to about 1.75 s.
MERGE_MS = 1500
MAX_PIECES = 4            # utterances that can be joined into one question
MAX_PENDING = 3           # turns waiting or being answered, per connection
MAX_QUESTION_CHARS = 500  # same limit as typed questions
AUDIO_PIECE_BYTES = SPEECH_RATE * 2  # one second of 16-bit mono per "audio" event

Send = Callable[[dict], Awaitable[None]]
Transcribe = Callable[[np.ndarray], Awaitable[str]]
# question -> ("sources", {...}) once, then ("token", {"text": ...}) many times
Answer = Callable[[str], AsyncIterator[tuple[str, dict]]]
Speak = Callable[[str], Awaitable[bytes]]   # reply text -> PCM


@dataclass(eq=False)
class _Turn:
    number: int
    previous: asyncio.Task | None                   # the turn to finish before replying
    pieces: list[asyncio.Task] = field(default_factory=list)  # one transcription per utterance
    ended_ms: float = 0.0                           # stream position of the last "end"
    ended_at: float = 0.0                           # clock time of the last "end"
    replying: bool = False                          # reply text has been sent
    task: asyncio.Task | None = None


class TalkSession:
    def __init__(
        self, send: Send, detector: EndpointDetector, transcribe: Transcribe, answer: Answer,
        hold_s: float = MERGE_MS / 1000,   # no reply text sooner than this after end of speech
        speak: Speak | None = None,        # None: text only
        split: Callable[[str], list[str]] = lambda text: [text],  # parts to speak one at a time
    ) -> None:
        self.speak = speak
        self.split = split
        self.hold_s = hold_s
        self._send_raw = send
        self._send_lock = asyncio.Lock()
        self.detector = detector
        self.transcribe = transcribe
        self.answer = answer
        self._last: _Turn | None = None
        self._open: _Turn | None = None   # turn that the utterance being spoken continues
        self._number = 0
        self._tasks: set[asyncio.Task] = set()

    async def send(self, message: dict) -> None:
        async with self._send_lock:
            await self._send_raw(message)

    async def feed(self, pcm: bytes) -> None:
        for event in self.detector.feed(pcm):
            await self._on_event(event)

    async def stop(self) -> None:
        """The visitor stopped the microphone: end any utterance, finish replying."""
        for event in self.detector.flush():
            await self._on_event(event)
        if self._last and self._last.task:
            await asyncio.wait([self._last.task])
        await self.send({"type": "idle"})

    async def close(self) -> None:
        """The connection is gone: drop all pending work."""
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.wait(self._tasks)

    async def _on_event(self, event: Event) -> None:
        if event.kind == "start":
            await self._on_start(event)
        else:
            await self._on_end(event)

    async def _on_start(self, event: Event) -> None:
        turn = self._last
        if (
            turn
            and not turn.replying
            and not turn.task.done()
            and event.at_ms - turn.ended_ms <= MERGE_MS
            and len(turn.pieces) < MAX_PIECES
        ):
            # Cancels the answer only: transcriptions are separate tasks and carry on.
            turn.task.cancel()
            await asyncio.wait([turn.task])
            self._open = turn
        await self.send({"type": "speech_start", "turn": turn.number if self._open else self._number + 1})

    async def _on_end(self, event: Event) -> None:
        turn, self._open = self._open, None
        if turn is None:
            if sum(1 for t in self._tasks if t.get_name() == "turn" and not t.done()) >= MAX_PENDING:
                await self.send({"type": "error", "detail": "Too many questions waiting; that one was skipped."})
                return
            self._number += 1
            turn = _Turn(self._number, previous=self._last.task if self._last else None)
            self._last = turn
        turn.ended_ms, turn.ended_at = event.at_ms, time.perf_counter()
        turn.pieces.append(self._spawn(self.transcribe(event.audio), "stt"))
        turn.task = self._spawn(self._reply(turn), "turn")
        await self.send({"type": "speech_end", "turn": turn.number})

    def _spawn(self, work, name: str) -> asyncio.Task:
        task = asyncio.create_task(work, name=name)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def _reply(self, turn: _Turn) -> None:
        n = turn.number
        ms = lambda: round((time.perf_counter() - turn.ended_at) * 1000, 1)  # since end of speech
        try:
            # asyncio.wait leaves what it waits for running if this task is cancelled.
            await asyncio.wait(turn.pieces)
            question = " ".join(filter(None, (p.result().strip() for p in turn.pieces)))
            question = question[:MAX_QUESTION_CHARS]
            stt_ms = ms()
            if not question:
                await self.send({"type": "no_speech", "turn": n})
                return
            await self.send({"type": "transcript", "turn": n, "text": question})
            if turn.previous:
                await asyncio.wait([turn.previous])
            first = first_audio = voice = None
            texts: asyncio.Queue[str | None] = asyncio.Queue()

            async def say() -> None:
                nonlocal first_audio
                try:
                    while (text := await texts.get()) is not None:
                        for part in self.split(text):
                            pcm = await self.speak(part)
                            for i in range(0, len(pcm), AUDIO_PIECE_BYTES):
                                first_audio = first_audio if first_audio is not None else ms()
                                piece = base64.b64encode(pcm[i : i + AUDIO_PIECE_BYTES]).decode("ascii")
                                await self.send({"type": "audio", "turn": n, "sample_rate": SPEECH_RATE, "pcm": piece})
                except Exception:
                    # The text still gets through.
                    log.exception("speech for voice turn %d failed", n)
                    await self.send({"type": "error", "detail": "Audio isn't available for this answer."})

            try:
                async for kind, data in self.answer(question):
                    if kind == "token" and not turn.replying:
                        await asyncio.sleep(max(0.0, turn.ended_at + self.hold_s - time.perf_counter()))
                        turn.replying = True
                        first = ms()
                        if self.speak:
                            voice = self._spawn(say(), "tts")
                    await self.send({"type": kind, "turn": n, **data})
                    if kind == "token" and voice:
                        texts.put_nowait(data["text"])
                if voice:
                    texts.put_nowait(None)
                    await voice
            finally:
                if voice and not voice.done():
                    voice.cancel()
            total = ms()
            done = {"type": "done", "turn": n, "stt_ms": stt_ms,
                    "ttft_ms": first if first is not None else total, "total_ms": total}
            if first_audio is not None:
                done["audio_ms"] = first_audio  # end of speech to first audio
            await self.send(done)
        except Exception:
            # One failed turn (model server down, bad audio) must not end the conversation.
            log.exception("voice turn %d failed", n)
            try:
                await self.send({"type": "error", "detail": "Sorry, I couldn't answer that. Please try again."})
            except Exception:
                pass  # the socket is already gone
