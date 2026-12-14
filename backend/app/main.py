"""FastAPI entry point for the Digital Me brain.

Run:  .venv/bin/uvicorn backend.app.main:app --port 8000

Endpoints
- GET  /health   liveness + knowledge-base size
- POST /chat     one-shot answer (JSON in, JSON out)
- WS   /ws/chat  streaming tokens; client sends {"question": "...", "k": 3}
                 server replies {"type":"sources", "links": [...]} -> many {"type":"token"} -> {"type":"topics"} -> {"type":"done"}
                 Each connection remembers its last few turns (RAM only), so follow-ups work.
                 POST /chat is stateless.
- WS   /ws/talk  voice in, text and speech out; client sends binary 16 kHz mono 16-bit PCM and
                 {"type": "stop"} when the microphone closes. Events: see voice/talk.py.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError

from backend.app.brain.audience import AUDIENCES, stated_audience
from backend.app.brain.memory import Conversation
from backend.app.brain.rag_engine import RAGEngine, RetrievedChunk
from backend.app.guardrails.limits import (
    LIMIT_REPLY,
    TOTAL_LIMIT_REPLY,
    AudioBudget,
    Limits,
    origin_allowed,
)
from backend.app.voice.speaker import Speaker
from backend.app.voice.stt import Transcriber
from backend.app.voice.talk import TalkSession
from backend.app.voice.tts import Synthesizer
from backend.app.voice.vad import EndpointDetector, SileroVAD

# Largest audio message accepted: about 2 s of 16 kHz 16-bit mono.
MAX_AUDIO_BYTES = 64_000
# Largest text message accepted on a WebSocket: a 500-character question with room to spare.
MAX_MESSAGE_CHARS = 4_000

log = logging.getLogger("uvicorn.error")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    k: int = Field(default=3, ge=1, le=5)
    audience: Literal["recruiter", "client", "developer", "visitor"] | None = None


class Source(BaseModel):
    id: str
    category: str
    distance: float


class Link(BaseModel):
    label: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    links: list[Link]
    topics: list[str]
    ttft_ms: float
    total_ms: float


def _sources(chunks: list[RetrievedChunk]) -> list[Source]:
    return [Source(id=c.id, category=c.category, distance=round(c.distance, 3)) for c in chunks]


def _load_speaker(engine: RAGEngine) -> Speaker | None:
    """None (replies stay text only) if the voice model files aren't downloaded."""
    try:
        synthesizer = Synthesizer(pronunciations=engine.persona.get("pronunciation"))
    except FileNotFoundError as exc:
        log.warning("Spoken replies are off: %s", exc)
        return None
    synthesizer.warmup()
    speaker = Speaker(synthesizer)
    t0 = time.perf_counter()
    made = speaker.prepare(engine.fixed_replies())
    log.info("Fixed replies ready: %d newly synthesized, %.1f s", made, time.perf_counter() - t0)
    return speaker


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = RAGEngine()
    engine.ingest_persona()
    await engine.awarmup()
    app.state.engine = engine
    stt = Transcriber(hotwords=engine.persona.get("speech_hints"))
    stt.warmup()
    app.state.stt = stt
    # One transcription at a time across all connections: each already uses 4 threads.
    app.state.stt_lock = asyncio.Lock()
    app.state.speaker = _load_speaker(engine)
    app.state.limits = Limits()
    yield


app = FastAPI(title="Digital Me Brain", lifespan=lifespan)


def _visitor(connection: Request | WebSocket) -> str:
    return connection.client.host if connection.client else "unknown"


async def _accept(ws: WebSocket, kind: str) -> bool:
    """False (socket closed) for another website's page or too many connections."""
    if not origin_allowed(ws.headers.get("origin")):
        log.warning("refused a connection from origin %s", ws.headers.get("origin"))
        await ws.close(code=1008)
        return False
    if not ws.app.state.limits.connect(kind, _visitor(ws)):
        await ws.close(code=1013)  # "try again later"
        return False
    try:
        await ws.accept()
    except BaseException:
        ws.app.state.limits.disconnect(kind, _visitor(ws))
        raise
    return True


@app.get("/health")
async def health() -> dict:
    engine: RAGEngine = app.state.engine
    return {"status": "ok", "model": engine.model, "facts": engine.collection.count()}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request) -> ChatResponse:
    if refused := app.state.limits.question(_visitor(request)):
        raise HTTPException(429, refused)
    engine: RAGEngine = app.state.engine
    t0 = time.perf_counter()
    conversation = Conversation()
    conversation.set_audience(req.audience, stated_audience(req.question)[0])
    chunks = await engine.aretrieve(req.question, req.k, audience=conversation.audience)
    parts: list[str] = []
    ttft = None
    async for tok in engine.astream(req.question, chunks, conversation):
        if ttft is None:
            ttft = time.perf_counter() - t0
        parts.append(tok)
    total = time.perf_counter() - t0
    return ChatResponse(
        answer="".join(parts),
        sources=_sources(chunks),
        links=engine.links_for(chunks) if engine.topics_for(chunks, "".join(parts)) else [],
        topics=engine.topics_for(chunks, "".join(parts)),
        ttft_ms=round((ttft or total) * 1000, 1),
        total_ms=round(total * 1000, 1),
    )


@app.websocket("/ws/chat")
async def ws_chat(ws: WebSocket) -> None:
    engine: RAGEngine = ws.app.state.engine
    if not await _accept(ws, "chat"):
        return
    # Working memory for this connection only; dropped when the socket closes.
    conversation = Conversation()
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            text = message.get("text")  # None for a binary message
            try:
                if text is None or len(text) > MAX_MESSAGE_CHARS:
                    raise ValueError("not a short text message")
                req = ChatRequest.model_validate_json(text)
            except (ValidationError, ValueError):
                detail = 'Send {"question": "..."} with 1 to 500 characters.'
                await ws.send_json({"type": "error", "detail": detail})
                continue

            if refused := ws.app.state.limits.question(_visitor(ws)):
                # Sent as an ordinary reply so the page shows the reason.
                await ws.send_json({"type": "token", "text": refused})
                await ws.send_json({"type": "done", "ttft_ms": 0, "total_ms": 0})
                continue

            t0 = time.perf_counter()
            conversation.set_audience(req.audience, stated_audience(req.question)[0])
            chunks = await engine.aretrieve(
                req.question, req.k, previous=conversation.questions(), audience=conversation.audience
            )
            await ws.send_json(
                {
                    "type": "sources",
                    "sources": [s.model_dump() for s in _sources(chunks)],
                    "links": engine.links_for(chunks),
                }
            )

            ttft = None
            parts: list[str] = []
            async for tok in engine.astream(req.question, chunks, conversation):
                if ttft is None:
                    ttft = time.perf_counter() - t0
                parts.append(tok)
                await ws.send_json({"type": "token", "text": tok})
            # Sent after the reply, when it's known whether any facts were used.
            await ws.send_json({"type": "topics", "topics": engine.topics_for(chunks, "".join(parts))})

            total = time.perf_counter() - t0
            await ws.send_json(
                {"type": "done", "ttft_ms": round((ttft or total) * 1000, 1), "total_ms": round(total * 1000, 1)}
            )
    except WebSocketDisconnect:
        pass
    finally:
        ws.app.state.limits.disconnect("chat", _visitor(ws))


@app.websocket("/ws/talk")
async def ws_talk(ws: WebSocket) -> None:
    engine: RAGEngine = ws.app.state.engine
    stt: Transcriber = ws.app.state.stt
    stt_lock: asyncio.Lock = ws.app.state.stt_lock
    if not await _accept(ws, "talk"):
        return
    budget = AudioBudget()
    conversation = Conversation()
    chosen = ws.query_params.get("audience")
    conversation.set_audience(chosen if chosen in AUDIENCES else None, None)

    async def transcribe(audio: np.ndarray) -> str:
        async with stt_lock:
            return (await asyncio.to_thread(stt.transcribe, audio)).text

    async def answer(question: str) -> AsyncIterator[tuple[str, dict]]:
        if refused := ws.app.state.limits.question(_visitor(ws)):
            yield "sources", {"sources": [], "links": []}
            yield "token", {"text": refused}
            return
        conversation.set_audience(None, stated_audience(question)[0])
        chunks = await engine.aretrieve(question, previous=conversation.questions(), audience=conversation.audience)
        sources = [s.model_dump() for s in _sources(chunks)]
        yield "sources", {"sources": sources, "links": engine.links_for(chunks)}
        parts: list[str] = []
        async for tok in engine.astream(question, chunks, conversation):
            parts.append(tok)
            yield "token", {"text": tok}
        yield "topics", {"topics": engine.topics_for(chunks, "".join(parts))}

    speaker: Speaker | None = ws.app.state.speaker
    session = TalkSession(
        ws.send_json, EndpointDetector(SileroVAD()), transcribe, answer,
        speak=speaker.speak if speaker else None,
        split=speaker.pieces if speaker else (lambda text: [text]),
    )
    try:
        await session.send({"type": "ready"})
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            if (pcm := message.get("bytes")) is not None:
                if len(pcm) > MAX_AUDIO_BYTES:
                    await session.send({"type": "error", "detail": "Audio message too large."})
                    continue
                if not budget.take(len(pcm)):
                    await session.send({"type": "error", "detail": "Voice session ended. Press Talk to start again."})
                    await ws.close(code=1008)
                    break
                await session.feed(pcm)
                continue
            try:
                text = message.get("text") or ""
                control = json.loads(text) if len(text) <= 100 else None
            except ValueError:
                control = None
            if control == {"type": "stop"}:
                await session.stop()
            else:
                await session.send({"type": "error", "detail": 'Send PCM bytes or {"type": "stop"}.'})
    except WebSocketDisconnect:
        pass
    finally:
        ws.app.state.limits.disconnect("talk", _visitor(ws))
        await session.close()
