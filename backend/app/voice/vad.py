"""End-of-speech detection for streamed microphone audio.

Audio arrives as 16 kHz mono 16-bit PCM in chunks of any size. It is cut
into 32 ms frames; Silero VAD scores each frame as speech or not, and
`EndpointDetector` turns those scores into utterances:

    start  first frames of real speech (shorter blips are ignored)
    end    silence long enough that the visitor has finished; carries the
           utterance audio (with a little audio from before the start)

The Silero model is the one bundled with faster-whisper (no extra
download). Its own wrapper resets the model state on every call, so
`SileroVAD` calls the ONNX session directly and keeps the state.

Try it on a file from the repo root:
    .venv/bin/python -m backend.app.voice.vad AUDIO_FILE [--transcribe]
"""

from __future__ import annotations

import argparse
import os
import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable

import numpy as np

from backend.app.voice.stt import SAMPLE_RATE, pcm16_to_float

FRAME = 512                       # samples per VAD frame (32 ms), fixed by Silero at 16 kHz
FRAME_MS = FRAME * 1000 / SAMPLE_RATE
_CONTEXT = 64                     # samples of the previous frame Silero expects in front


@lru_cache(maxsize=1)
def _session():
    """The loaded model, shared by every stream (the per-stream state is passed in)."""
    import onnxruntime
    from faster_whisper.utils import get_assets_path

    opts = onnxruntime.SessionOptions()
    opts.inter_op_num_threads = 1
    opts.intra_op_num_threads = 1
    opts.log_severity_level = 4
    return onnxruntime.InferenceSession(
        os.path.join(get_assets_path(), "silero_vad_v6.onnx"),
        providers=["CPUExecutionProvider"],
        sess_options=opts,
    )


class SileroVAD:
    """Streaming Silero VAD: one call per 512-sample frame, state kept between calls."""

    def __init__(self) -> None:
        self.session = _session()
        self.reset()

    def reset(self) -> None:
        self._h = np.zeros((1, 1, 128), dtype=np.float32)
        self._c = np.zeros((1, 1, 128), dtype=np.float32)
        self._context = np.zeros(_CONTEXT, dtype=np.float32)

    def __call__(self, frame: np.ndarray) -> float:
        x = np.concatenate([self._context, frame]).reshape(1, -1).astype(np.float32)
        prob, self._h, self._c = self.session.run(None, {"input": x, "h": self._h, "c": self._c})
        self._context = frame[-_CONTEXT:]
        return float(prob.reshape(-1)[0])


@dataclass
class Event:
    kind: str                                 # "start" or "end"
    at_ms: float                              # stream position when the event fired
    audio: np.ndarray | None = field(default=None, repr=False)   # utterance, on "end" only
    forced: bool = False                      # "end" because of the length limit, not silence


class EndpointDetector:
    """Turns a PCM stream into utterances using per-frame speech probabilities."""

    def __init__(
        self,
        speech_prob: Callable[[np.ndarray], float],
        threshold: float = 0.5,          # a frame at or above this is speech
        neg_threshold: float = 0.35,     # while speaking, a frame below this is silence
        min_speech_ms: int = 250,        # shorter bursts (coughs, clicks) are ignored
        end_silence_ms: int = 500,       # this much silence ends the utterance
        pre_roll_ms: int = 300,          # audio kept from before the start
        max_utterance_ms: int = 15_000,  # force an end so one visitor can't fill RAM
    ) -> None:
        self.speech_prob = speech_prob
        self.threshold = threshold
        self.neg_threshold = neg_threshold
        self.min_speech = _frames(min_speech_ms)
        self.end_silence = _frames(end_silence_ms)
        self.max_frames = _frames(max_utterance_ms)
        self._pre = deque(maxlen=_frames(pre_roll_ms))
        self._pending = b""
        self._frames_seen = 0
        self._reset_utterance()

    def _reset_utterance(self) -> None:
        self._buf: list[np.ndarray] = []
        self._speaking = False       # "start" has been emitted
        self._run = 0                # consecutive speech frames before "start"
        self._silence = 0            # consecutive silent frames after "start"

    def feed(self, pcm: bytes) -> list[Event]:
        """Add PCM bytes (any length, even split mid-sample); return events they caused."""
        data = self._pending + pcm
        usable = len(data) - len(data) % (FRAME * 2)
        self._pending = data[usable:]
        events: list[Event] = []
        for i in range(0, usable, FRAME * 2):
            event = self._frame(pcm16_to_float(data[i : i + FRAME * 2]))
            if event:
                events.append(event)
        return events

    def flush(self) -> list[Event]:
        """The stream closed: end an utterance in progress."""
        if not self._speaking:
            return []
        return [self._finish(forced=True)]

    def _frame(self, frame: np.ndarray) -> Event | None:
        self._frames_seen += 1
        p = self.speech_prob(frame)

        if not self._speaking:
            # A possible start opens at `threshold` and stays open down to
            # `neg_threshold`: speech scores wobble (JFK's "ask" went 0.38-0.61),
            # and requiring `threshold` on every frame lost that word.
            if p >= (self.neg_threshold if self._run else self.threshold):
                self._run += 1
                self._buf.append(frame)
                if self._run >= self.min_speech:
                    self._speaking = True
                    self._buf = list(self._pre) + self._buf
                    self._pre.clear()
                    return Event("start", self._now())
            else:
                # Not enough speech yet: return the frames to the pre-roll window.
                for f in self._buf:
                    self._pre.append(f)
                self._buf, self._run = [], 0
                self._pre.append(frame)
            return None

        self._buf.append(frame)
        self._silence = self._silence + 1 if p < self.neg_threshold else 0
        if self._silence >= self.end_silence:
            return self._finish(forced=False)
        if len(self._buf) >= self.max_frames:
            return self._finish(forced=True)
        return None

    def _finish(self, forced: bool) -> Event:
        audio = np.concatenate(self._buf) if self._buf else np.zeros(0, dtype=np.float32)
        self._reset_utterance()
        return Event("end", self._now(), audio, forced)

    def _now(self) -> float:
        return self._frames_seen * FRAME_MS


def _frames(ms: int) -> int:
    return max(1, round(ms / FRAME_MS))


def main() -> None:
    from backend.app.voice.stt import Transcriber, _load_audio

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("audio")
    p.add_argument("--chunk-ms", type=int, default=100, help="size of each fed chunk, like a browser would send")
    p.add_argument("--trailing-silence-ms", type=int, default=1000, help="silence appended after the file")
    p.add_argument("--end-silence-ms", type=int, default=500)
    p.add_argument("--transcribe", action="store_true")
    a = p.parse_args()

    audio = _load_audio(a.audio)
    audio = np.concatenate([audio, np.zeros(a.trailing_silence_ms * SAMPLE_RATE // 1000, dtype=np.float32)])
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    step = a.chunk_ms * SAMPLE_RATE // 1000 * 2

    vad = SileroVAD()
    frame_ms: list[float] = []

    def timed(frame: np.ndarray) -> float:
        t = time.perf_counter()
        out = vad(frame)
        frame_ms.append((time.perf_counter() - t) * 1000)
        return out

    det = EndpointDetector(timed, end_silence_ms=a.end_silence_ms)
    stt = Transcriber() if a.transcribe else None
    if stt:
        stt.warmup()
    for i in range(0, len(pcm), step):
        for ev in det.feed(pcm[i : i + step]):
            line = f"{ev.at_ms / 1000:6.2f} s  {ev.kind}"
            if ev.kind == "end":
                line += f"  ({len(ev.audio) / SAMPLE_RATE:.2f} s of audio{', forced' if ev.forced else ''})"
                if stt:
                    r = stt.transcribe(ev.audio)
                    line += f"  STT {r.elapsed_ms:.0f} ms: {r.text!r}"
            print(line)
    for ev in det.flush():
        print(f"{ev.at_ms / 1000:6.2f} s  end at stream close ({len(ev.audio) / SAMPLE_RATE:.2f} s of audio)")
    print(f"VAD per 32 ms frame: median {statistics.median(frame_ms):.2f} ms, max {max(frame_ms):.2f} ms")


if __name__ == "__main__":
    main()
