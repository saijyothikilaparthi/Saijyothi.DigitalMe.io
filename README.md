# Digital Me

A personal digital twin that answers questions about my skills and projects. The goal is a
real-time avatar that speaks in my cloned voice, built on open-weight models with no paid services (replies are written on Groq's free tier).

**Status: early development.** The local text brain works. Voice in and voice out work through the API with a stock voice, but model-written spoken answers are slow on this laptop. A text chat web page works locally; the avatar is not built yet.

## Built
- Retrieval-augmented answers with a local LLM (Groq's hosted `openai/gpt-oss-20b`) and ChromaDB
- Hybrid retrieval: vector search plus BM25 keyword search
- Public/private fact split, filtered inside the database query
- A fixed reply, without calling the LLM, when nothing relevant is found
- Instant fixed replies to greetings, thanks, goodbyes and "what can I ask?"
- A code check against claiming unlisted skills (common phrasings only)
- Project links returned beside answers, taken from the facts and not from the model
- A word-overlap check that drops reply sentences not supported by the facts
- Input cleaning and a check that blocks replies leaking the hidden instructions' marker
- FastAPI server: `GET /health`, `POST /chat`, `WS /ws/chat` (token streaming)
- Speech-to-text (Faster-Whisper, CPU int8) and end-of-speech detection (Silero VAD), behind `WS /ws/talk`; tested with synthetic speech only
- Spoken replies (Kokoro-82M, stock voice), with fixed replies synthesized in advance
- Next.js text chat page (`frontend/`)

## Planned
- Voice cloning (F5-TTS)
- Lip-synced avatar (MuseTalk 1.5) on a Google Colab T4 GPU over an ngrok tunnel
- Voice in the web page (microphone and playback); an owner-only Campaigning Mode is set aside for now
- Stronger prompt-injection guardrails and rate limiting

## Known limitations
- The model can overstate skills that are close to a listed one, or add details.
- On a laptop CPU, responses are well short of the 630 ms real-time target.

## Quick start
Needs Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22 and a free API key from [Groq](https://console.groq.com).

```bash
git clone https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io.git
cd Saijyothi.DigitalMe.io
echo 'GROQ_API_KEY=your-key-here' > .env    # gitignored
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/uvicorn backend.app.main:app --port 8000
```
Web page, in a second terminal (see [SETUP_GUIDE.md](SETUP_GUIDE.md) if the port differs):
```bash
cd frontend && npm install && npm run dev
```

## Documentation
- [SETUP_GUIDE.md](SETUP_GUIDE.md): setup, persona editing, troubleshooting
- [ARCHITECTURE.md](ARCHITECTURE.md): design and measured latency
- [PROJECT_STATE.md](PROJECT_STATE.md): roadmap and known issues
- [LEARNING_LOG.md](LEARNING_LOG.md): concepts and lessons
- [AGENTS.md](AGENTS.md): rules for AI coding agents
