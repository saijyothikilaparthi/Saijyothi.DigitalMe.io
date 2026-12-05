"""Hosted language model (Groq, OpenAI-compatible API), used instead of local Ollama.

What leaves the machine: the instructions, the retrieved PUBLIC facts, the
remembered turns and the visitor's question. `RAGEngine` refuses to send a
private fact.

The key comes from GROQ_API_KEY, in the environment or in .env (gitignored).
It is only ever put in the request header, never logged.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx

URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
MAX_TOKENS = 600  # reasoning included; replies are a few sentences
TIMEOUT_S = 30.0
ENV_PATH = Path(__file__).resolve().parents[3] / ".env"
# The model likes typographic hyphens and spaces ("AI‑native"), which the sentence
# check, the speech engine and copy-paste handle badly.
_PLAIN = str.maketrans({"‐": "-", "‑": "-", " ": " ", " ": " "})


class LLMError(Exception):
    """The hosted model couldn't answer. `busy` means a rate limit."""

    def __init__(self, detail: str, busy: bool = False) -> None:
        super().__init__(detail)
        self.busy = busy


def load_key(env_path: Path = ENV_PATH) -> str | None:
    if key := os.environ.get("GROQ_API_KEY"):
        return key
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "GROQ_API_KEY":
                return value.strip().strip("\"'") or None
    return None


def _text_of(line: str) -> str | None:
    """The reply text in one line of the event stream; None when the stream is over."""
    if not line.startswith("data:"):
        return ""
    data = line[5:].strip()
    if data == "[DONE]":
        return None
    try:
        event = json.loads(data)
        if "error" in event:
            raise LLMError(str(event["error"])[:300])
        choices = event.get("choices") or [{}]
        # "reasoning" deltas are deliberately ignored.
        return (choices[0].get("delta", {}).get("content") or "").translate(_PLAIN)
    except (ValueError, AttributeError) as exc:
        raise LLMError(f"unreadable reply: {exc}") from exc


def _check(status: int, body: str) -> None:
    if status != 200:
        raise LLMError(f"HTTP {status}: {body[:300]}", busy=status == 429)


class HostedLLM:
    def __init__(
        self,
        key: str,
        model: str = DEFAULT_MODEL,
        transport: httpx.BaseTransport | None = None,
        async_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model = model
        headers = {"Authorization": f"Bearer {key}"}
        self.client = httpx.Client(headers=headers, timeout=TIMEOUT_S, transport=transport)
        self.aclient = httpx.AsyncClient(headers=headers, timeout=TIMEOUT_S, transport=async_transport)

    def _body(self, messages: list[dict], temperature: float) -> dict:
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_completion_tokens": MAX_TOKENS,
            "stream": True,
        }
        if "gpt-oss" in self.model:
            body["reasoning_effort"] = "low"
        return body

    def stream(self, messages: list[dict], temperature: float) -> Iterator[str]:
        try:
            with self.client.stream("POST", URL, json=self._body(messages, temperature)) as response:
                if response.status_code != 200:
                    _check(response.status_code, response.read().decode(errors="replace"))
                for line in response.iter_lines():
                    if (text := _text_of(line)) is None:
                        return
                    if text:
                        yield text
        except httpx.HTTPError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc

    async def astream(self, messages: list[dict], temperature: float) -> AsyncIterator[str]:
        try:
            async with self.aclient.stream("POST", URL, json=self._body(messages, temperature)) as response:
                if response.status_code != 200:
                    _check(response.status_code, (await response.aread()).decode(errors="replace"))
                async for line in response.aiter_lines():
                    if (text := _text_of(line)) is None:
                        return
                    if text:
                        yield text
        except httpx.HTTPError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc
