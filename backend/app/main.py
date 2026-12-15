"""FastAPI entry point for the Digital Me brain.

Run:  .venv/bin/uvicorn backend.app.main:app --port 8765

Endpoints
- GET  /health   liveness + knowledge-base size
- POST /chat     typed chat, streamed as Server-Sent Events. Body:
                 {"question": "...", "audience"?: "recruiter", "memory"?: "<token>"}
                 Events: sources (with links) -> token... -> topics -> done (with the new memory
                 token). Memory: the page sends back the token from the last "done", so follow-ups
                 work across requests and server instances (see brain/memory.py).
- WS   /ws/talk  voice in, text and speech out; client sends binary 16 kHz mono 16-bit PCM and
                 {"type": "stop"} when the microphone closes. Events: see voice/talk.py. Voice
                 is two-way and continuous, so it keeps a WebSocket; its memory stays in RAM.
- /              the built page (frontend/out), when it exists.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.brain.audience import AUDIENCES, stated_audience
from backend.app.brain.memory import MAX_TOKEN_CHARS, Conversation
from backend.app.brain.rag_engine import RAGEngine, RetrievedChunk
from backend.app.guardrails.limits import ALLOWED_ORIGINS, AudioBudget, Limits, origin_allowed
from backend.app.voice import cloned_tts
from backend.app.voice.speaker import Speaker
from backend.app.voice.stt import Transcriber
from backend.app.voice.talk import TalkSession
from backend.app.voice.tts import Synthesizer
from backend.app.voice.vad import EndpointDetector, SileroVAD

# Largest audio message accepted: about 2 s of 16 kHz 16-bit mono.
MAX_AUDIO_BYTES = 64_000
BUSY_DETAIL = "Too many answers are being written for you at once. Please wait for one to finish."

log = logging.getLogger("uvicorn.error")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    audience: Literal["recruiter", "client", "developer", "visitor"] | None = None
    memory: str | None = Field(default=None, max_length=MAX_TOKEN_CHARS)


def _sources(chunks: list[RetrievedChunk]) -> list[dict]:
    return [{"id": c.id, "category": c.category, "distance": round(c.distance, 3)} for c in chunks]


def _load_speaker(engine: RAGEngine) -> Speaker | None:
    """The owner's cloned voice when it is prepared (TTS_ENGINE=kokoro forces the stock
    voice), else Kokoro; None (replies stay text only) if no voice model is downloaded."""
    try:
        if os.environ.get("TTS_ENGINE", "").lower() != "kokoro" and cloned_tts.available():
            synthesizer = cloned_tts.ClonedSynthesizer(
                pronunciations=engine.persona.get("pronunciation_cloned"))
            log.info("Speaking in the owner's cloned voice (Pocket TTS)")
        else:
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


def voice_enabled() -> bool:
    """Speech needs requirements-voice.txt, which the hosted server doesn't install.
    VOICE=off turns it off on the laptop too."""
    return os.environ.get("VOICE", "").lower() != "off" and importlib.util.find_spec("faster_whisper") is not None


_setup_lock = asyncio.Lock()


async def _ready(app: FastAPI) -> None:
    """Loads the models once. Called at start (lifespan) and again by every endpoint, so the
    server also works where the start-up step isn't run, such as some hosted platforms."""
    if getattr(app.state, "ready", False):
        return
    async with _setup_lock:
        if getattr(app.state, "ready", False):
            return
        app.state.limits = Limits()
        engine = RAGEngine()
        await asyncio.to_thread(engine.ingest_persona)
        await engine.awarmup()
        app.state.engine = engine
        app.state.stt = app.state.speaker = None
        if voice_enabled():
            stt = Transcriber(hotwords=engine.persona.get("speech_hints"))
            stt.warmup()
            app.state.stt = stt
            app.state.speaker = _load_speaker(engine)
        else:
            log.info("Voice is off: typed chat only")
        # One transcription at a time across all connections: each already uses 4 threads.
        app.state.stt_lock = asyncio.Lock()
        app.state.ready = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _ready(app)
    yield


app = FastAPI(title="Digital Me Brain", lifespan=lifespan)
# A page served from another address (npm run dev, a separately hosted page) calls /chat
# across origins; browsers allow that only for the origins listed here.
app.add_middleware(CORSMiddleware, allow_origins=sorted(ALLOWED_ORIGINS), allow_methods=["GET", "POST"],
                   allow_headers=["content-type"])

# Vercel's proxy sets X-Forwarded-For to the visitor's address (it replaces any value the
# visitor sent), so it is used there; elsewhere the connection's own address is used.
_BEHIND_VERCEL = bool(os.environ.get("VERCEL"))


def _visitor(connection: Request | WebSocket) -> str:
    if _BEHIND_VERCEL and (forwarded := connection.headers.get("x-forwarded-for")):
        return forwarded.split(",")[0].strip()
    own = connection.client.host if connection.client else "unknown"
    # Through a Cloudflare Tunnel every visitor arrives from this machine (cloudflared), and
    # Cloudflare names the real visitor in CF-Connecting-IP. Only trusted from this machine:
    # the server listens on 127.0.0.1, so no one else can send it.
    if own in ("127.0.0.1", "::1") and (visitor := connection.headers.get("cf-connecting-ip")):
        return visitor.strip()
    return own


def _allowed(connection: Request | WebSocket) -> bool:
    return origin_allowed(connection.headers.get("origin"), host=connection.headers.get("host"))


async def _answer(engine: RAGEngine, question: str, conversation: Conversation) -> AsyncIterator[tuple[str, dict]]:
    """One answer as events, shared by typed chat and voice: the facts found and their
    links, the reply in pieces, then the topics it was answered from."""
    chunks = await engine.aretrieve(question, previous=conversation.questions(), audience=conversation.audience)
    yield "sources", {"sources": _sources(chunks), "links": engine.links_for(chunks)}
    parts: list[str] = []
    async for tok in engine.astream(question, chunks, conversation):
        parts.append(tok)
        yield "token", {"text": tok}
    # Sent after the reply, when it's known whether any facts were used.
    yield "topics", {"topics": engine.topics_for(chunks, "".join(parts))}


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


@app.get("/health")
async def health() -> dict:
    await _ready(app)
    engine: RAGEngine = app.state.engine
    return {"status": "ok", "model": engine.model, "facts": engine.collection.count(), "voice": app.state.stt is not None}


@app.post("/chat")
async def chat(req: ChatRequest, request: Request) -> StreamingResponse:
    """Typed chat: one streamed answer per request (Server-Sent Events)."""
    await _ready(app)
    if not _allowed(request):
        log.warning("refused a request from origin %s", request.headers.get("origin"))
        raise HTTPException(403, "This page isn't allowed to use the twin.")
    limits: Limits = app.state.limits
    visitor = _visitor(request)
    if not limits.connect("chat", visitor):
        raise HTTPException(429, BUSY_DETAIL)
    if refused := limits.question(visitor):
        limits.disconnect("chat", visitor)
        raise HTTPException(429, refused)
    engine: RAGEngine = app.state.engine
    conversation = Conversation.from_token(req.memory, engine.memory_key, engine.public_facts())
    conversation.set_audience(req.audience, stated_audience(req.question)[0])

    async def events() -> AsyncIterator[str]:
        try:
            t0 = time.perf_counter()
            ttft = None
            async for kind, payload in _answer(engine, req.question, conversation):
                if kind == "token" and ttft is None:
                    ttft = time.perf_counter() - t0
                yield _sse({"type": kind, **payload})
            total = time.perf_counter() - t0
            yield _sse({
                "type": "done",
                "ttft_ms": round((ttft or total) * 1000, 1),
                "total_ms": round(total * 1000, 1),
                "memory": conversation.to_token(engine.memory_key),
            })
        finally:
            limits.disconnect("chat", visitor)

    # no-cache and no proxy buffering, so each piece reaches the page as soon as it's written.
    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.websocket("/ws/talk")
async def ws_talk(ws: WebSocket) -> None:
    await _ready(ws.app)
    limits: Limits = ws.app.state.limits
    visitor = _visitor(ws)
    if not _allowed(ws):
        log.warning("refused a connection from origin %s", ws.headers.get("origin"))
        await ws.close(code=1008)
        return
    if not limits.connect("talk", visitor):
        await ws.close(code=1013)  # "try again later"
        return
    try:
        await ws.accept()
        if ws.app.state.stt is None:
            await ws.send_json({"type": "error", "detail": "Voice isn't available here yet. Please type your question."})
            await ws.close(code=1000)
            return
        await _talk(ws, visitor)
    except WebSocketDisconnect:
        pass
    finally:
        limits.disconnect("talk", visitor)


async def _talk(ws: WebSocket, visitor: str) -> None:
    engine: RAGEngine = ws.app.state.engine
    stt: Transcriber = ws.app.state.stt
    stt_lock: asyncio.Lock = ws.app.state.stt_lock
    budget = AudioBudget()
    conversation = Conversation()
    chosen = ws.query_params.get("audience")
    conversation.set_audience(chosen if chosen in AUDIENCES else None, None)

    async def transcribe(audio: np.ndarray) -> str:
        async with stt_lock:
            return (await asyncio.to_thread(stt.transcribe, audio)).text

    async def answer(question: str) -> AsyncIterator[tuple[str, dict]]:
        if refused := ws.app.state.limits.question(visitor):
            yield "sources", {"sources": [], "links": []}
            yield "token", {"text": refused}
            return
        conversation.set_audience(None, stated_audience(question)[0])
        async for event in _answer(engine, question, conversation):
            yield event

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
    finally:
        await session.close()


# The built page (`npm run build:share` in frontend/), served at / when it exists, so one
# address (a shared tunnel link) serves both the page and the chat. Mounted last: the
# routes above win.
PAGE_DIR = Path(__file__).resolve().parents[2] / "frontend" / "out"
if PAGE_DIR.is_dir():
    app.mount("/", StaticFiles(directory=PAGE_DIR, html=True), name="page")
