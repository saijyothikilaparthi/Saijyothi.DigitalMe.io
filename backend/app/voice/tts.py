"""Text-to-speech with Kokoro-82M (ONNX Runtime, CPU) and its stock voices.

One call turns one sentence into 16-bit mono PCM at 24 kHz. The reply is
already released a sentence at a time, so each can be spoken as it arrives.
Not wired into the API yet.

The model files are not in the repo; see SETUP_GUIDE.md section 3.2.

Speak some text from the repo root:
    .venv/bin/python -m backend.app.voice.tts "Hello there." --out hello.wav [--voice af_heart]
"""

from __future__ import annotations

import argparse
import os
import re
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24_000
MODEL_DIR = Path(os.environ.get("TTS_MODEL_DIR", "~/.cache/kokoro")).expanduser()
MODEL_FILE = os.environ.get("TTS_MODEL", "kokoro-v1.0.int8.onnx")
VOICES_FILE = "voices-v1.0.bin"
DEFAULT_VOICE = os.environ.get("TTS_VOICE", "af_heart")  # provisional until the owner picks one
THREADS = 2  # faster than 4 or more on the owner's i5-1235U (measured)
PIECE_CHARS = 80  # about 5 s of speech: playback of a long sentence can start after one piece
_MIN_PIECE_CHARS = 25  # shorter fragments sound chopped
# Natural places to breathe: after punctuation, or before a joining word.
_BREAK = re.compile(r"(?<=[.!?,;:])\s+|\s+(?=(?:and|but|or|so|which|where|while|with|using|because)\b)")


@dataclass
class Speech:
    pcm: bytes          # little-endian signed 16-bit mono at SAMPLE_RATE
    elapsed_ms: float   # time spent synthesizing

    @property
    def audio_s(self) -> float:
        return len(self.pcm) / 2 / SAMPLE_RATE


def speech_pieces(text: str, longest: int = PIECE_CHARS) -> list[str]:
    """A long sentence cut at natural breaks, to be spoken part by part. Joined
    with spaces the pieces give the text back; one with no break stays whole."""
    pieces: list[str] = []
    for part in _BREAK.split(text.strip()):
        if pieces and (
            len(pieces[-1]) + 1 + len(part) <= longest
            and (len(pieces[-1]) < _MIN_PIECE_CHARS or len(part) < _MIN_PIECE_CHARS or pieces[-1][-1] not in ".!?,;:")
        ):
            pieces[-1] = f"{pieces[-1]} {part}"
        else:
            pieces.append(part)
    return [p for p in pieces if p]


def float_to_pcm16(audio: np.ndarray) -> bytes:
    """float32 in [-1, 1] -> little-endian signed 16-bit; louder samples are clipped."""
    return (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def _load_model(threads: int):
    import onnxruntime  # heavy imports, keep them lazy
    from kokoro_onnx import Kokoro

    model, voices = MODEL_DIR / MODEL_FILE, MODEL_DIR / VOICES_FILE
    if missing := [str(p) for p in (model, voices) if not p.is_file()]:
        raise FileNotFoundError(f"Missing TTS files: {', '.join(missing)} (see SETUP_GUIDE.md 3.2)")
    opts = onnxruntime.SessionOptions()
    opts.intra_op_num_threads = threads
    session = onnxruntime.InferenceSession(str(model), sess_options=opts, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(voices))


class Synthesizer:
    """One loaded Kokoro model, reused for every sentence."""

    def __init__(self, voice: str = DEFAULT_VOICE, threads: int = THREADS, model=None,
                 pronunciations: dict[str, str] | None = None) -> None:
        self.voice = voice
        self.pronunciations = pronunciations or {}  # word -> spelling that sounds right
        self.model = model or _load_model(threads)

    def spoken(self, text: str) -> str:
        """The text as given to the voice. What visitors read is never changed."""
        for word, respelling in self.pronunciations.items():
            text = re.sub(rf"\b{re.escape(word)}\b", lambda _: respelling, text)
        return text

    def synthesize(self, text: str) -> Speech:
        """Speech for one sentence. Text with nothing to say gives empty audio."""
        start = time.perf_counter()
        pcm = b""
        if any(c.isalnum() for c in text):
            lang = "en-gb" if self.voice.startswith("b") else "en-us"
            audio, rate = self.model.create(self.spoken(text), voice=self.voice, lang=lang)
            if rate != SAMPLE_RATE:
                raise ValueError(f"expected {SAMPLE_RATE} Hz from the model, got {rate}")
            pcm = float_to_pcm16(audio)
        return Speech(pcm, (time.perf_counter() - start) * 1000)

    def warmup(self) -> None:
        self.synthesize("Hello.")


def save_wav(path: str | Path, pcm: bytes) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(pcm)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("text")
    p.add_argument("--out", required=True)
    p.add_argument("--voice", default=DEFAULT_VOICE)
    a = p.parse_args()
    tts = Synthesizer(a.voice)
    tts.warmup()
    speech = tts.synthesize(a.text)
    save_wav(a.out, speech.pcm)
    print(f"{a.out}: {speech.audio_s:.1f} s of audio, synthesized in {speech.elapsed_ms:.0f} ms ({a.voice})")


if __name__ == "__main__":
    main()
