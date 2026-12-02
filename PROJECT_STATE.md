# PROJECT_STATE — Digital Me

_Last updated: 2026-12-02_

## Current phase
**Phase 1 — Local Brain & RAG Backend.** Tasks 1–2 done; Task 3 next.

## Roadmap
- [x] **P1.T1** Python venv + baseline deps, `data/persona.json`, `backend/app/brain/rag_engine.py`
- [x] **P1.T1b** Project docs: `AGENTS.md`, `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `LEARNING_LOG.md`, `PROJECT_STATE.md`
- [x] **P1.T2** FastAPI app: `/health`, `/chat` (REST), `/ws/chat` (token streaming); latency profiling + prompt caching; grounding gate
- [ ] **P1.T3** Knowledge-base ingestion beyond the persona (resume, project READMEs, chunking, `public`/`private` tags) + a small labelled question set to tune `MAX_DISTANCE` and measure invented answers
- [ ] **Phase 2** Streaming STT (Faster-Whisper int8) + TTS (Kokoro-82M / F5-TTS)
- [ ] **Phase 3** Colab T4 avatar renderer (MuseTalk 1.5) over an ngrok WebSocket
- [ ] **Phase 4** Presentation vs Campaigning modes, guardrails, JWT auth, Next.js frontend

## Next action
1. **Owner:** fill in real facts in `data/persona.json` (nothing is loaded until the `TODO`s are replaced).
2. Start **P1.T3**: document ingestion + an evaluation question set.

## Environment
- Python 3.12.3, venv at `.venv/` (created with uv); pinned deps in `requirements.txt`
- Ollama at `localhost:11434`, model `llama3.2:3b`, CPU only (WSL2)
- ChromaDB persistent store at `data/chroma/` (gitignored), collection `knowledge_base`, cosine distance
- Embeddings: Chroma default all-MiniLM-L6-v2 (ONNX, CPU), cached in `~/.cache/chroma/`

## Session log — 2026-12-02
- The repo started empty (no commits and none of the planned docs).
- Created `.venv` with uv; installed and pinned fastapi 0.165.0, uvicorn 0.55.0, chromadb 1.5.9, ollama 0.6.4, pydantic 2.14.4. All import cleanly.
- Added `data/persona.json` (identity / voice rules / core_facts schema, placeholder content).
- Added `backend/app/brain/rag_engine.py`: `RAGEngine` with idempotent persona ingestion, cosine top-k retrieval with a distance cutoff (0.8), a blocking `answer()`, and a token-streaming `stream_answer()` via Ollama.
- End-to-end smoke test **passed**: 4 facts ingested, relevant facts retrieved, grounded first-person answers generated.
- Wrote all five project docs from the original spec plus the results measured today.

### Measured latency (CPU only, llama3.2:3b)
| Run | Time to first token | Total |
|---|---|---|
| Cold (model load + one-time 79 MB embedding download) | 63.0 s | 71.8 s |
| Warm | 8.0 s | 18.1 s |

Warm TTFT is about 12x over the whole 630 ms end-to-end budget (about 40x over the LLM's own 200 ms share). Things to try in P1.T2: `keep_alive` to keep the model loaded, a shorter system prompt, a smaller `num_ctx`, and checking whether Ollama is using all CPU threads under WSL2. If CPU can't get close, consider running the LLM on the Colab GPU as well.

### Task 2: API + latency + grounding
- Committed Task 1 as `8b4a113`.
- Profiled Ollama: prefill runs at about 22 tokens/s and is the bottleneck; changing `num_ctx` reloads the model (35–39 s); a repeated prompt start is cached (0.35 s TTFT). The machine is an i5-1235U with 3.8 GB of RAM in WSL.
- Restructured the prompt: a static system message (cached) plus a user message holding context and the question. Fixed `LLM_OPTIONS`, `keep_alive=30m`, and model warmup at server start.
- Added `backend/app/main.py`: `/health`, `POST /chat`, `WS /ws/chat`, with Pydantic validation and an async engine (`AsyncClient` + `to_thread` for Chroma).
- Found that the model **invents facts** (made-up universities) when context is empty or weak. Fixed with:
  ingestion skipping `TODO` facts, a code-level gate that returns `NO_CONTEXT_REPLY` with no LLM call, `MAX_DISTANCE` lowered from 0.8 to 0.7, temperature lowered from 0.3 to 0.1, and an explicit "don't add details" rule.
- Verified on the live server: `/health` works; empty question returns 422; bad WebSocket input returns an error and the socket stays open; the gate replies in 1–14 ms; streaming works. Verified grounded answers with a temporary test persona (your real persona was not touched).

| Metric (warm) | Before | After |
|---|---|---|
| LLM time to first token | 8.0 s | 0.3–3.4 s |
| No-match question | 2–9 s plus an invented answer | 1–14 ms, honest fallback |

### Known issues
- **Embellishment:** even with the correct fact in context, llama3.2:3b adds details that aren't in it ("JavaScript", "Rust", "my previous roles"). Options for Task 3 or later: few-shot examples in the system prompt; a post-check that flags proper nouns not present in the context; or a larger model on the Colab GPU.
- **`MAX_DISTANCE = 0.7` was tuned on 4 questions.** The gap between true and false matches was narrow (0.68 vs 0.74). Retune with real facts and a labelled set.
- **Still slower than the budget:** 0.3–3.4 s TTFT against a 200 ms LLM budget, and decoding at 3.5–6 tokens/s is borderline for speech.

## Handoff notes
- **Owner action:** replace the `TODO` placeholders in `data/persona.json` with real facts. Until then, every answer is the fallback.
- Smoke test: `.venv/bin/python -m backend.app.brain.rag_engine "your question"`
- API: `.venv/bin/uvicorn backend.app.main:app --port 8000` (see `SETUP_GUIDE.md` §2)
