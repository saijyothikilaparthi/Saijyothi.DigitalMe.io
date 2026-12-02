# SETUP_GUIDE.md — Digital Me

Tested on: Windows WSL2 (Linux 6.18), Python 3.12.3, uv, Ollama, CPU only.

## 1. Local brain ✅ (verified 2026-12-02)

### 1.1 Ollama
```bash
curl -fsSL https://ollama.com/install.sh | sh     # install
ollama pull llama3.2:3b                           # ~2 GB
curl -s localhost:11434/api/tags                  # check the server is running
```

### 1.2 Python environment
```bash
cd ~/Saijyothi.DigitalMe.io
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -c "import fastapi, uvicorn, chromadb, ollama, pydantic; print('ok')"
```

### 1.3 Smoke test the RAG brain
```bash
.venv/bin/python -m backend.app.brain.rag_engine "What skills do you have?"
```
- The **first run** downloads Chroma's embedding model (all-MiniLM-L6-v2, 79 MB) to `~/.cache/chroma/`. On a slow connection this took about 10 minutes. It only happens once.
- Expected output: the number of facts ingested, the retrieved facts with their distances, a streamed answer, and timings.
- To rebuild the vector store from scratch: `rm -rf data/chroma` and run the smoke test again.

### 1.4 Edit your persona
Replace every `TODO` in `data/persona.json`, then rerun the smoke test (ingestion updates existing facts by id, so it's safe to run repeatedly).

## 2. API server 📐 (Phase 1, Task 2)
`uvicorn backend.app.main:app --reload`. Not written yet.

## 3. Speech: STT and TTS 📐 (Phase 2)
Faster-Whisper (int8, CPU) and Kokoro-82M / F5-TTS. Not installed yet.

## 4. Avatar GPU on Colab 📐 (Phase 3)
Colab T4 notebook running MuseTalk 1.5, exposed through an ngrok WebSocket. Put the ngrok auth token in `.env` as `NGROK_AUTHTOKEN` and never commit it.

## 5. Frontend 📐 (Phase 4)
Next.js client. Not created yet.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `ConnectionError` to `localhost:11434` | Ollama isn't running: `ollama serve` |
| First query hangs for minutes | Embedding model is downloading (one-time) |
| First answer takes about 60 s | Cold model load; later queries are faster while Ollama keeps the model loaded (5 minutes by default) |
