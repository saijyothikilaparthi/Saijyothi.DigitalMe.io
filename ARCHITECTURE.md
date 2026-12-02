# ARCHITECTURE.md — Digital Me

Status key: ✅ built and tested · 🚧 in progress · 📐 designed, not built

## 1. What it is
A real-time AI digital twin that looks like the owner (a lip-synced neural avatar), speaks in their cloned voice, and answers questions from a personal knowledge base.

## 2. Topology

```
 Browser (Next.js) 📐
   │  mic audio ▲ avatar video + audio
   ▼            │
 ┌──────────────────────────── Local laptop (CPU) ────────────────────────────┐
 │ FastAPI + WebSockets 📐                                                    │
 │   ├─ STT: Faster-Whisper int8, streaming 📐                                │
 │   ├─ Brain: RAGEngine ✅  (backend/app/brain/rag_engine.py)                │
 │   │     ├─ ChromaDB (data/chroma, cosine, all-MiniLM-L6-v2) ✅             │
 │   │     └─ Ollama llama3.2:3b (localhost:11434) ✅                         │
 │   ├─ Guardrails: NeMo Guardrails, canary tokens, rate limits 📐            │
 │   └─ TTS: Kokoro-82M (fast) / F5-TTS (voice clone) 📐                      │
 └───────────────┬─────────────────────────────────────────────────────────────┘
                 │ audio chunks ──► ngrok WebSocket tunnel ──► video frames
 ┌───────────────▼──────── Google Colab (free T4 GPU) ─────────────────────────┐
 │ MuseTalk 1.5 / LivePortrait lip-sync renderer, target 30+ FPS 📐           │
 └──────────────────────────────────────────────────────────────────────────────┘
```

## 3. Request data flow (one spoken turn)
1. The browser streams mic audio to `/ws/talk`.
2. Faster-Whisper produces partial transcripts and a final transcript when the speaker pauses (end-of-speech detection).
3. Guardrails check the transcript (Presentation Mode).
4. `RAGEngine.retrieve()` runs a top-k cosine search over ChromaDB and drops chunks with distance > 0.8.
5. `RAGEngine.stream_answer()` streams tokens from Ollama.
6. A sentence splitter groups tokens into sentences, and each sentence goes to TTS as soon as it's complete.
7. TTS audio chunks go (a) to the browser and (b) through ngrok to Colab.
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
| L1 Working | Current conversation turns | In-process buffer (last N turns) | One session | 📐 |
| L2 Episodic | Summaries of past sessions, reflections, goals | ChromaDB collection `episodic` (Campaigning only) | Persistent | 📐 |
| L3 Semantic | Facts: skills, projects, resume, docs | ChromaDB collection `knowledge_base`, tagged `public`/`private` | Persistent | ✅ (persona facts only) |
| L4 Identity | Who the twin is, voice and tone rules | `data/persona.json` → system prompt | Versioned in git | ✅ |

The prompt is assembled as: L4 rules + L3 retrieved facts (+ L2 episodes in Campaigning Mode) + L1 recent turns + the user's question.

## 6. Latency budget: target under 630 ms from end of speech to first avatar frame
| Stage | Budget | Measured |
|---|---|---|
| STT finalization after end of speech | 150 ms | — |
| Guardrails | 50 ms | — |
| Retrieval (embed + top-k) | 30 ms | not isolated yet |
| LLM time to first token | 200 ms | **8.0 s warm / 63 s cold** ❌ |
| TTS first audio chunk | 120 ms | — |
| Network + first avatar frame | 80 ms | — |
| **Total** | **630 ms** | — |

The LLM stage is currently about 40x over its own budget. See `PROJECT_STATE.md` for the plan to fix it.

## 7. Code map
| Path | Purpose |
|---|---|
| `backend/app/brain/rag_engine.py` | `RAGEngine`: ingest, retrieve, answer, stream_answer |
| `data/persona.json` | L4 identity + seed L3 facts |
| `data/chroma/` | ChromaDB persistent store (gitignored, rebuilt by ingestion) |
