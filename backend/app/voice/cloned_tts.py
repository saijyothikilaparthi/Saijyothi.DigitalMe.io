"""Text-to-speech in the owner's own cloned voice, with Pocket TTS (Kyutai, CPU).

Pocket TTS copies a voice from a short recording. The owner consented to cloning their own
voice (2026-12-06) and picked this result (2026-12-14). Its output stays on the owner's
laptop; nothing in this voice is published without the owner's consent (AGENTS.md).

Licences: the code is MIT; the model weights are CC-BY-4.0, by Kyutai (credited in
README.md). The recording and the prepared voice live in data/media/ (gitignored).

The voice is prepared from the recording once and saved, so the server doesn't spend
seconds on it at every start:
    .venv/bin/python -m backend.app.voice.cloned_tts prepare data/media/voice_clip_original.wav

Speak some text in it:
    .venv/bin/python -m backend.app.voice.cloned_tts say "Hello there." --out hello.wav
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import time
from pathlib import Path

import numpy as np

from backend.app.voice.tts import SAMPLE_RATE, Speech, float_to_pcm16, save_wav

VOICE_FILE = Path(os.environ.get(
    "CLONED_VOICE_FILE", Path(__file__).resolve().parents[3] / "data" / "media" / "my_voice.safetensors"
))
THREADS = 2  # fastest on the owner's i5-1235U: 0.66-0.72 s of work per second of speech (4: 0.72-0.83, 8: 0.92-0.95)


def available(voice_file: Path = VOICE_FILE) -> bool:
    """True when the prepared voice exists and Pocket TTS is installed."""
    if not voice_file.is_file():
        return False
    try:
        import pocket_tts  # noqa: F401
    except ImportError:
        return False
    return True


def _load_model(threads: int):
    import torch  # heavy imports, keep them lazy
    from pocket_tts import TTSModel

    torch.set_num_threads(threads)
    return TTSModel.load_model()


def prepare_voice(recording: str | Path, dest: Path = VOICE_FILE, model=None) -> Path:
    """Turn a recording of the owner into a saved voice that loads in a moment."""
    from pocket_tts.models.model_state import export_model_state

    model = model or _load_model(THREADS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    export_model_state(model.get_state_for_audio_prompt(Path(recording)), dest)
    return dest


class ClonedSynthesizer:
    """Pocket TTS with the owner's saved voice. Same interface as tts.Synthesizer."""

    def __init__(self, voice_file: Path = VOICE_FILE, threads: int = THREADS, model=None,
                 pronunciations: dict[str, str] | None = None) -> None:
        if not voice_file.is_file():
            raise FileNotFoundError(f"No prepared voice at {voice_file} (see the module docstring)")
        # Names the reply cache: a re-prepared voice gets new cached replies.
        self.voice = "cloned-" + hashlib.sha256(voice_file.read_bytes()).hexdigest()[:12]
        self.pronunciations = pronunciations or {}
        self.model = model or _load_model(threads)
        if self.model.sample_rate != SAMPLE_RATE:
            raise ValueError(f"expected {SAMPLE_RATE} Hz from Pocket TTS, got {self.model.sample_rate}")
        self.state = self.model.get_state_for_audio_prompt(voice_file)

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
            audio = self.model.generate_audio(self.state, self.spoken(text))
            pcm = float_to_pcm16(np.asarray(audio.detach().cpu(), dtype=np.float32).reshape(-1))
        return Speech(pcm, (time.perf_counter() - start) * 1000)

    def warmup(self) -> None:
        self.synthesize("Hello.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="save the voice from a recording")
    prep.add_argument("recording")
    say = sub.add_parser("say", help="speak text in the saved voice")
    say.add_argument("text")
    say.add_argument("--out", required=True)
    a = p.parse_args()
    if a.command == "prepare":
        start = time.perf_counter()
        print(f"Saved {prepare_voice(a.recording)} in {time.perf_counter() - start:.1f} s")
        return
    tts = ClonedSynthesizer()
    tts.warmup()
    speech = tts.synthesize(a.text)
    save_wav(a.out, speech.pcm)
    print(f"{a.out}: {speech.audio_s:.1f} s of audio, synthesized in {speech.elapsed_ms:.0f} ms")


if __name__ == "__main__":
    main()
