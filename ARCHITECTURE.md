# ARCHITECTURE.md — Digital Me

Status key: ✅ built and tested · 🚧 in progress · 📐 designed, not built

## 1. What it is
A real-time AI digital twin that looks like the owner (a lip-synced neural avatar), speaks in their cloned voice, and answers questions from a personal knowledge base.

## 2. Topology

```
 Browser (Next.js) 🚧 text chat
   │  mic audio ▲ avatar video + audio
   ▼            │
 ┌──────────────────────────── Local laptop (CPU) ────────────────────────────┐
 │ FastAPI + WebSockets ✅ /health /chat /ws/chat /ws/talk (app/main.py)      │
 │   ├─ STT: Faster-Whisper int8 🚧 (stt.py)                                │
 │   ├─ Brain: RAGEngine ✅  (backend/app/brain/rag_engine.py)                │
 │   │     ├─ ChromaDB (data/chroma, cosine, all-MiniLM-L6-v2) ✅             │
 │   │     └─ language model: Groq API (hosted, outside the laptop) ✅        │
 │   ├─ Guardrails: NeMo Guardrails, canary tokens, rate limits 📐            │
 │   └─ TTS: Kokoro-82M ✅ (tts.py) / F5-TTS (voice clone) 📐                │
 └───────────────┬─────────────────────────────────────────────────────────────┘
                 │ audio chunks ──► ngrok WebSocket tunnel ──► video frames
 ┌───────────────▼──────── Google Colab (free T4 GPU) ─────────────────────────┐
 │ MuseTalk 1.5 / LivePortrait lip-sync renderer, target 30+ FPS 📐           │
 └──────────────────────────────────────────────────────────────────────────────┘
```

## 3. Request data flow (one spoken turn)
1. The browser 📐 streams mic audio (16 kHz mono 16-bit PCM) to `/ws/talk` ✅.
2. End-of-speech detection 🚧 (`vad.py`): the audio is cut into 32 ms frames, Silero VAD scores each one, and an utterance starts after 250 ms of speech (with 300 ms of earlier audio kept) and ends after 500 ms of silence (forced at 15 s). Then Faster-Whisper transcribes the whole utterance once 🚧 (`stt.py`). No partial transcripts: each Whisper call costs about the same on this CPU, however short the audio. `TalkSession` ✅ (`talk.py`) runs each turn in its own task so receiving never waits. If speech resumes within 1.5 s of an end and no reply text has been sent, the pending answer is cancelled (transcriptions carry on) and the pieces are answered as one question; reply text is held until that window closes.
3. Input cleaning ✅: Unicode normalization, invisible characters and typed `<context>` tags removed (`clean_input`). A classifier-based check of the transcript is 📐.
4. `RAGEngine.retrieve()` runs hybrid search: a fact qualifies by cosine distance ≤ 0.7 (`MAX_DISTANCE`, provisional) **or** a BM25 keyword match on a distinctive word (in at most 3 facts, not a stopword). Qualifiers are ordered by reciprocal rank fusion and cut to top-k. If nothing qualifies and the question refers back (`is_follow_up`: "it", "that", "else", "and…", "what about…"), the search is repeated with each remembered question joined on, newest first (`memory.py`). Code checks run first (`questions.py`): a skill question naming something no visible fact mentions retrieves nothing; "Why should we hire you?" and "What role do you want?" phrasings return one fact whose text is sent verbatim with no LLM call (owner-approved wording); an introduction request returns the "about" facts.
5. **Grounding gate:** if no chunk survives, the fixed `NO_CONTEXT_REPLY` is returned and the model is never called. Otherwise `RAGEngine.astream()` streams the reply from Groq ✅ (`llm.py`; local Ollama if there is no key). The prompt is a static system message, the remembered turns as they were sent, then `<context>` and the question. **Only public facts, remembered turns and the question leave the machine**; sending a private fact raises an error. A rate limit or failure gives a fixed polite reply that isn't remembered.
6. The sentence check already releases whole sentences; each goes to TTS ✅ (`tts.py`: Kokoro-82M int8, 24 kHz PCM) in a separate task. Fixed replies come from audio made at server start (`speaker.py`).
7. TTS audio goes (a) to the browser as `audio` events ✅ and (b) through a tunnel to the avatar renderer 📐 (hosting undecided, see `PROJECT_STATE.md`).
Every reply passes through `LeakGuard` ✅, which blocks the canary placed at the start of the system prompt, even when split across tokens. Then `SentenceFilter` ✅ releases one complete sentence at a time and drops those with material not in the retrieved facts.
8. MuseTalk renders mouth-region frames for each audio chunk and streams them back to the browser, synced with the audio.

**Key principle:** stream everything. Every stage starts on partial input from the stage before it, so latencies overlap instead of adding up.

## 4. Operational modes
| | Presentation Mode (public) 📐 | Campaigning Mode (private) 📐 |
|---|---|---|
| Audience | Portfolio visitors | Owner only |
| Auth | None (rate limited) | `Role_Twin_Owner` JWT |
| Memory access | Read-only: L3 public + L4 | Read/write: L1–L4, including private |
| Guardrails | NeMo Guardrails (<100 ms), canary tokens, per-IP rate limits | Lighter checks; the owner is trusted |
| Purpose | Answer questions about skills and projects | Reflection companion, goal tracking |

## 5. Four-layer cognitive memory stack
| Layer | Holds | Store | Lifetime | Status |
|---|---|---|---|---|
| L1 Working | Current conversation turns | `Conversation` in `memory.py`: last 3 turns that reached the model, per `/ws/chat` or `/ws/talk` connection, RAM only | One connection | ✅ |
| L2 Episodic | Summaries of past sessions, reflections, goals | ChromaDB collection `episodic` (Campaigning only) | Persistent | 📐 |
| L3 Semantic | Facts: skills, projects, resume, docs | ChromaDB collection `knowledge_base`, each fact tagged `visibility: public/private` | Persistent | ✅ (persona facts: 37 public + 4 private) |
| L4 Identity | Who the twin is, voice and tone rules | `data/persona.json` → system prompt | Versioned in git | ✅ |

### Public vs private facts ✅
| File | In git? | Visibility | Contents |
|---|---|---|---|
| `data/persona.json` | Yes (public repo) | `public` | Resume, skills, education, projects, interests, district-level hometown |
| `data/persona.private.json` | **No** (gitignored) | `private` (forced at load) | Village, family, phone number |

`retrieve()` filters with `where={"visibility": "public"}` **inside the Chroma query** unless `include_private=True`. Private facts never reach the LLM prompt in Presentation Mode, so no prompt trick can leak them. All current API endpoints are public-only; `include_private=True` will be wired up only behind the `Role_Twin_Owner` JWT (Phase 4).

The prompt is assembled as: L4 rules + L3 retrieved facts (+ L2 episodes in Campaigning Mode) + L1 recent turns + the user's question.

## 6. Latency budget: target under 630 ms from end of speech to first avatar frame
| Stage | Budget | Measured |
|---|---|---|
| End-of-speech detection | — | **about 650 ms** after the last word with a 500 ms silence setting (VAD itself 0.09 ms per 32 ms frame) |
| STT finalization after end of speech | 150 ms | **median 0.53 s `tiny.en`, 0.87 s `base.en`** on a 3.2 s clip (int8, 4 threads; Whisper always encodes 30 s, so short clips save little). Through `/ws/talk`, last word to transcript: 1.4–1.9 s, end detection included ❌ |
| Guardrails | 50 ms | — |
| Retrieval (embed + top-k) | 30 ms | **median 80–83 ms** (one reused embedding model; was 345 ms) ❌ |
| LLM time to first token | 200 ms | **Groq: first sentence 0.46–1.57 s** over 12 questions (was 3 s or more locally) ❌ |
| TTS first audio chunk | 120 ms | **fixed replies: none to make**; model-written: 4–12 s after the first text (a whole sentence is synthesized first) ❌ |
| Network + first avatar frame | 80 ms | — |
| **Total** | **630 ms** | — |

Speech synthesis on the CPU is now the slowest stage. Measurements of the earlier local model are in `PROJECT_STATE.md`.

## 7. API (backend/app/main.py) ✅
| Endpoint | Request | Response |
|---|---|---|
| `GET /health` | — | `{"status","model","facts"}` |
| `POST /chat` | `{"question": str(1–500), "k": int(1–5)=3}` | `{"answer","sources":[{id,category,distance}],"links":[{label,url}],"ttft_ms","total_ms"}`; invalid input returns 422 |
| `WS /ws/chat` | send `{"question", "k"}` (repeat on the same socket; the socket remembers its last 3 turns) | `sources` (with `links`) → many `token` → `done{ttft_ms,total_ms}`; invalid input returns `{"type":"error"}` and the socket stays open |
| `WS /ws/talk` | binary PCM messages (16 kHz mono 16-bit, ≤ 64,000 bytes each); `{"type":"stop"}` when the mic closes | `ready`; per turn `speech_start`, `speech_end`, `transcript`, `sources`, `token`…, `audio{sample_rate,pcm}`… (base64 16-bit mono, ≤ 1 s each), `done{stt_ms,ttft_ms,total_ms,audio_ms}` (times from the end event) or `no_speech`; `idle` after stop; `error`. Events carry `turn`; a repeated turn number replaces what was shown |

The engine is created once in the FastAPI `lifespan` hook: it syncs persona facts, then warms the model. The STT model is loaded and warmed there too; one transcription runs at a time across connections. Chroma calls run in a thread (`asyncio.to_thread`); Ollama uses `AsyncClient`, so the event loop never blocks.

## 8. Code map
| Path | Purpose |
|---|---|
| `backend/app/main.py` | FastAPI app, request/response models, REST + WebSocket endpoints |
| `backend/app/brain/rag_engine.py` | `RAGEngine`: ingest public + private facts (skips TODO facts, deletes stale ones), visibility-filtered retrieve, grounding gate, sync + async generation, warmup |
| `backend/app/brain/keyword.py` | BM25 keyword search used by `retrieve()` |
| `backend/app/brain/memory.py` | L1 working memory (`Conversation`) and follow-up detection |
| `backend/app/brain/questions.py` | Skill-claim, introduction and fixed-answer (hire, role) checks used by `retrieve()` |
| `backend/app/guardrails/security.py` | Input cleaning, canary, streaming leak guard |
| `backend/app/guardrails/grounding.py` | Drops reply sentences not supported by the retrieved facts |
| `backend/app/voice/stt.py` | `Transcriber` (Faster-Whisper, CPU int8, one model reused) and an STT benchmark |
| `backend/app/voice/vad.py` | Streaming Silero VAD (`SileroVAD`) and `EndpointDetector`: PCM stream in, utterance start/end events out |
| `backend/app/voice/tts.py` | `Synthesizer` (Kokoro-82M, ONNX Runtime, CPU) |
| `backend/app/voice/speaker.py` | `Speaker`: fixed replies synthesized in advance and cached in `data/tts_cache/`; others on demand |
| `backend/app/voice/talk.py` | `TalkSession`: one voice conversation (turns, split-question joining, events) |
| `backend/tests/` | Unit tests |
| `backend/app/companion/` | Placeholders for the owner's private mode (auth, episodic memory, goals); empty on purpose 📐 |
| `backend/app/brain/llm.py` | Hosted model client (Groq, streaming) |
| `frontend/app/page.tsx` | Public chat page: one `/ws/chat` socket per visit |
| `frontend/lib/chat.ts` | Server events → what the page shows (tested in `chat.test.ts`) |
| `data/.canary` | Saved leak-detection marker (gitignored) |
| `backend/app/brain/small_talk.py` | Fixed replies for greetings, thanks, goodbyes and "what can I ask?" |
| `backend/app/brain/eval_retrieval.py` | Retrieval eval over `data/eval_questions.json` |
| `docs/blueprint/` | Original implementation sketch, reference only (not current) |
| `data/persona.private.json` | Private L3 facts (gitignored) |
| `data/persona.json` | L4 identity + seed L3 facts |
| `data/chroma/` | ChromaDB persistent store (gitignored, rebuilt by ingestion) |
