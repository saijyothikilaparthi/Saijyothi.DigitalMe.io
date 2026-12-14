"""Speech-to-text with Faster-Whisper (CPU, int8).

Whisper transcribes a whole clip at once. Streaming is built around it:
the caller buffers 16 kHz mono PCM while the visitor speaks and calls
`transcribe()` when speech ends. What matters for latency is the time
from end of speech to final text, measured by `bench()` below.

Run a benchmark from the repo root:
    .venv/bin/python -m backend.app.voice.stt AUDIO_FILE [--models tiny.en base.en] [--runs 3]
"""

from __future__ import annotations

import argparse
import os
import resource
import statistics
import time
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16_000
DEFAULT_MODEL = os.environ.get("STT_MODEL", "base.en")


@dataclass
class Transcript:
    text: str
    audio_s: float      # length of the audio given
    elapsed_ms: float   # time spent transcribing


def pcm16_to_float(pcm: bytes) -> np.ndarray:
    """Little-endian signed 16-bit mono PCM -> float32 in [-1, 1]."""
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


class Transcriber:
    """One loaded Whisper model, reused for every utterance."""

    def __init__(self, model: str = DEFAULT_MODEL, threads: int = 4, hotwords: list[str] | None = None) -> None:
        from faster_whisper import WhisperModel  # heavy import, keep it lazy

        self.model_name = model
        # Names Whisper has never heard ("AI Karyashala" came out as "A.I. Carrier Shala").
        # Measured on 8 spoken questions: 1 of 8 names right without hints, 8 of 8 with them;
        # silence, noise and unrelated speech still came out empty or as said.
        self.hotwords = ", ".join(hotwords) if hotwords else None
        self.model = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=threads)

    def transcribe(self, audio: np.ndarray) -> Transcript:
        """Transcribe one finished utterance (float32, 16 kHz mono)."""
        start = time.perf_counter()
        segments, _ = self.model.transcribe(
            audio,
            language="en",
            beam_size=1,                      # greedy: much faster, small accuracy cost
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=False,                 # the caller decides where speech ends
            hotwords=self.hotwords,
        )
        text = " ".join(s.text.strip() for s in segments).strip()  # segments is lazy: work happens here
        return Transcript(text, len(audio) / SAMPLE_RATE, (time.perf_counter() - start) * 1000)

    def warmup(self) -> None:
        self.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32))


def _load_audio(path: str) -> np.ndarray:
    # faster_whisper.decode_audio breaks on PyAV 19 (removed `metadata_errors`
    # argument), so decode with the ffmpeg binary. The live path gets raw PCM.
    import subprocess

    pcm = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", path, "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    return pcm16_to_float(pcm)


def _word_error_rate(ref: str, hyp: str) -> float:
    norm = lambda s: "".join(c for c in s.lower() if c.isalnum() or c.isspace()).split()
    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
    return d[len(h)] / max(len(r), 1)


def bench(path: str, models: list[str], runs: int, reference: str | None) -> None:
    audio = _load_audio(path)
    print(f"{path}: {len(audio) / SAMPLE_RATE:.1f} s of audio")
    for name in models:
        rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        t0 = time.perf_counter()
        stt = Transcriber(name)
        stt.warmup()
        load_s = time.perf_counter() - t0
        times, text = [], ""
        for _ in range(runs):
            result = stt.transcribe(audio)
            times.append(result.elapsed_ms)
            text = result.text
        rss_mb = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - rss_before) / 1024
        wer = f"  WER {_word_error_rate(reference, text):.0%}" if reference else ""
        print(
            f"{name:10s} load+warmup {load_s:5.1f} s  median {statistics.median(times):6.0f} ms  "
            f"max {max(times):6.0f} ms  RTF {statistics.median(times) / 1000 / (len(audio) / SAMPLE_RATE):.2f}  "
            f"peak RSS +{rss_mb:.0f} MB{wer}\n    {text!r}"
        )
        del stt


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("audio")
    p.add_argument("--models", nargs="+", default=[DEFAULT_MODEL])
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--reference", help="expected transcript, to report word error rate")
    a = p.parse_args()
    bench(a.audio, a.models, a.runs, a.reference)


if __name__ == "__main__":
    main()
