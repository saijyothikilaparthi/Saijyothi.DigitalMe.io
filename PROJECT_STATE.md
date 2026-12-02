# PROJECT_STATE — Digital Me

_Last updated: 2026-12-02_

## Current phase
**Phase 1 — Local Brain & RAG Backend.** Task 1 done; Task 2 next.

## Roadmap
- [x] **P1.T1** Python venv + baseline deps, `data/persona.json`, `backend/app/brain/rag_engine.py`
- [x] **P1.T1b** Project docs: `AGENTS.md`, `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `LEARNING_LOG.md`, `PROJECT_STATE.md`
- [ ] **P1.T2** FastAPI app: `/chat` (REST) + `/ws/chat` (token streaming), plus a first pass at LLM latency
- [ ] **P1.T3** Knowledge-base ingestion beyond the persona (resume, project READMEs, chunking, `public`/`private` tags)
- [ ] **Phase 2** Streaming STT (Faster-Whisper int8) + TTS (Kokoro-82M / F5-TTS)
- [ ] **Phase 3** Colab T4 avatar renderer (MuseTalk 1.5) over an ngrok WebSocket
- [ ] **Phase 4** Presentation vs Campaigning modes, guardrails, JWT auth, Next.js frontend

## Next action
Start **P1.T2**: create `backend/app/main.py` with a FastAPI app that wraps `RAGEngine`, then measure warm TTFT with `keep_alive` and a shorter prompt.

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

### Known issues
- The `TODO` placeholder facts pollute retrieval: the "interests" placeholder ranks first for unrelated questions, and the model riffs on its wording. This goes away once real facts are added.

## Handoff notes
- **Owner action:** replace the `TODO` placeholders in `data/persona.json` with real facts.
- Smoke test: `.venv/bin/python -m backend.app.brain.rag_engine "your question"`
- Nothing committed yet; all files are staged.
