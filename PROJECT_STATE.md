# PROJECT_STATE — Digital Me

_Last updated: 2026-12-02_

## Current phase
**Phase 1 — Local Brain & RAG Backend.** Tasks 1, 2 and 2b done; Task 3 next.

## Roadmap
- [x] **P1.T1** Python venv + baseline deps, persona schema, `RAGEngine` (ChromaDB + Ollama)
- [x] **P1.T1b** Project docs: `AGENTS.md`, `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `LEARNING_LOG.md`, `PROJECT_STATE.md`
- [x] **P1.T2** FastAPI app: `/health`, `POST /chat`, `WS /ws/chat`; latency profiling + prompt caching; grounding gate
- [x] **P1.T2b** Real persona data with a public/private split, enforced in the retrieval query
- [ ] **P1.T3** Hybrid (keyword + vector) retrieval; ingestion of longer documents (resume, project READMEs) with chunking; repeatable eval script built from the 17-question check
- [ ] **Phase 2** Streaming STT (Faster-Whisper int8) + TTS (Kokoro-82M / F5-TTS)
- [ ] **Phase 3** Colab T4 avatar renderer (MuseTalk 1.5) over an ngrok WebSocket
- [ ] **Phase 4** Presentation vs Campaigning modes, guardrails, JWT auth, Next.js frontend

## Next action
Start **P1.T3** with hybrid retrieval, since it fixes the one known retrieval miss ("Do you know React?"). The owner will share more personal details later: public facts go in `data/persona.json`, private ones in `data/persona.private.json`.

## Environment
- Machine: Intel i5-1235U, WSL2 with 3.8 GB of RAM, CPU only
- Python 3.12.3, venv at `.venv/` (uv); pinned deps in `requirements.txt`
- Ollama at `localhost:11434`, model `llama3.2:3b`, options fixed in `LLM_OPTIONS` (temp 0.1, num_ctx 2048), `keep_alive` 30m
- ChromaDB at `data/chroma/` (gitignored), collection `knowledge_base`, cosine distance, `MAX_DISTANCE = 0.7`
- Embeddings: Chroma default all-MiniLM-L6-v2 (ONNX, CPU), cached in `~/.cache/chroma/`
- Entire.io CLI is installed but deliberately **not enabled** in this repo (owner's decision, 2026-12-02)

## Commits
| Hash | Message | Pushed |
|---|---|---|
| `8b4a113` | feat: add local RAG brain, persona schema, and project docs | ✅ |
| `61e39c3` | feat: add FastAPI chat API with streaming and grounding gate | ✅ |
| _staged_ | feat: add real persona facts with public/private visibility split | ❌ |

## Session log — 2026-12-02

### 1. Foundation (P1.T1, P1.T1b)
- The repo started empty. Created `.venv` and pinned fastapi 0.165.0, uvicorn 0.55.0, chromadb 1.5.9, ollama 0.6.4, pydantic 2.14.4.
- Built `RAGEngine`: idempotent fact ingestion, cosine top-k retrieval with a distance cutoff, blocking and streaming generation.
- Wrote all five project docs. The smoke test passed, but warm time to first token (TTFT) was **8.0 s** (63 s cold).

### 2. API, speed and honesty (P1.T2)
- **Profiling** showed prefill (about 22 tokens/s) as the bottleneck, not decoding. Changing `num_ctx` reloads the model (35–39 s), and a repeated prompt start is cached (0.35 s TTFT).
- **Fix:** a static system prompt (cached by Ollama), context and question in the user message, fixed model options, warmup at server start.
- **Added `backend/app/main.py`:** REST + WebSocket streaming with Pydantic validation and a non-blocking async engine.
- **Found invented answers** (two made-up universities). Fixed with: `TODO` facts skipped, a code-level gate (no relevant facts means a fixed reply and no LLM call), cutoff 0.8 → 0.7, temperature 0.3 → 0.1.

| Metric (warm) | Before | After |
|---|---|---|
| LLM time to first token | 8.0 s | 0.3–3.4 s |
| Question with no matching fact | 2–9 s plus an invented answer | 1–14 ms, honest fallback |

### 3. Real persona + privacy (P1.T2b)
- `data/persona.json` now holds **21 public facts** from the owner's resume: objective, AI Karyashala training, skills, B.Tech / Intermediate / SSC, certifications, gift platform, BalaGuruAI, Digital Me, drawing, email, GitHub/LinkedIn, district-level hometown.
- New gitignored `data/persona.private.json` holds **4 private facts** (village, parents, brother, phone number). `retrieve()` filters `visibility: public` inside the Chroma query unless `include_private=True`, so private facts never reach the prompt in public mode. All API endpoints are public-only.
- **Retrieval check, 17 questions:** 16 behave as intended (after rewording the contact and frontend facts). Privacy was verified both ways: public mode can't find the mother's name, owner mode can.
- **Prompt reframe:** "digital twin of X" made the model break character ("I don't have personal experiences like drawing"). Changing it to "You are X… never say you are an AI", plus one example, fixed it and stopped it dropping list items (from naming 1 of 4 AI tools to all 4).
- Rechecked 5 answers after the reframe: all correct and in character, nothing invented, 3.6–6.1 s total each.

## Known issues
- **Single-keyword questions miss:** "Do you know React?" scores 0.82, above the 0.7 cutoff. Fix: hybrid search (P1.T3).
- **Embellishment:** much reduced after the reframe, but the 3B model can still add details not in context (seen earlier: "JavaScript", "Rust"). Options: a post-check for words not in the context, more examples, or a larger model on the Colab GPU.
- **`MAX_DISTANCE = 0.7` is provisional:** it holds on the 17 real questions, but true and false matches sit close together (about 0.64–0.71). Retune with the P1.T3 eval script.
- **Slower than the budget:** TTFT 0.3–3.4 s against a 200 ms LLM share; decoding at 3.5–6 tokens/s is borderline for speech.

## Handoff notes
- `data/persona.private.json` exists **only on this laptop**. Back it up separately; it isn't on GitHub.
- Smoke test: `.venv/bin/python -m backend.app.brain.rag_engine "your question"`
- API: `.venv/bin/uvicorn backend.app.main:app --port 8000` (see `SETUP_GUIDE.md` §2)
- Commit style: conventional commits authored by the owner, with no AI attribution lines (`AGENTS.md` §3).

### 4. Persona file repair (end of session)
- `data/persona.json` on disk had been overwritten by the old placeholder JSON with the raw resume pasted below it (invalid JSON; the API would fail to start). Restored the good version from the git index; the broken copy was saved outside the repo.
- Owner's decision: **email public** (own fact `contact-email`, so "What is your email?" matches at 0.48), **phone private** (`contact-phone` in `persona.private.json`). Verified: the public API never returns the phone number; a public phone question gets the email fact instead.
