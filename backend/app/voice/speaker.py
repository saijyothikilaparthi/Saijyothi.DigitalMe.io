"""Speech for replies: fixed replies are synthesized once, the rest on demand.

Synthesis on this CPU is about as slow as playback, so the replies whose wording
is known in advance (greetings, the fallback, the hire and role answers) are made
at server start, saved to disk and served from memory. Only those are cached:
what visitors cause to be said is never stored.
"""

from __future__ import annotations

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.app.voice.tts import MODEL_FILE, Synthesizer, speech_pieces

CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "tts_cache"  # gitignored


class Speaker:
    def __init__(self, synthesizer: Synthesizer, cache_dir: Path = CACHE_DIR) -> None:
        self.synthesizer = synthesizer
        self.cache_dir = cache_dir
        self._ready: dict[str, bytes] = {}
        # One thread: one sentence at a time across connections. A cancelled caller
        # can't start a second synthesis beside the one still running.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tts")

    def prepare(self, texts: list[str]) -> int:
        """Load or make speech for the fixed replies; returns how many had to be made."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        made, wanted = 0, set()
        for text in (t.strip() for t in texts):
            key = hashlib.sha256(f"{MODEL_FILE}\n{self.synthesizer.voice}\n{self.synthesizer.spoken(text)}".encode()).hexdigest()
            path = self.cache_dir / f"{key}.pcm"
            wanted.add(path)
            if not path.is_file():
                partial = path.with_suffix(".tmp")
                partial.write_bytes(self.synthesizer.synthesize(text).pcm)
                partial.replace(path)  # an interrupted start leaves no half file behind
                made += 1
            self._ready[text] = path.read_bytes()
        for old in set(self.cache_dir.glob("*.pcm")) - wanted:
            old.unlink()  # reworded replies and previous voices
        return made

    def pieces(self, text: str) -> list[str]:
        """How to speak one piece of reply text: ready audio whole, the rest in parts."""
        text = text.strip()
        return [text] if text in self._ready else speech_pieces(text)

    async def speak(self, text: str) -> bytes:
        """16-bit mono PCM for one piece of reply text."""
        text = text.strip()
        if (pcm := self._ready.get(text)) is not None:
            return pcm
        loop = asyncio.get_running_loop()
        return (await loop.run_in_executor(self._executor, self.synthesizer.synthesize, text)).pcm
