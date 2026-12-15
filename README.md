# Digital Me

[![Tests](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/actions/workflows/tests.yml/badge.svg)](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/actions/workflows/tests.yml)

A personal "digital twin": visitors ask about my projects, skills and studies, by text or voice,
and it answers in the first person from a list of facts about me. The long-term goal is an avatar
that looks like me and speaks in my voice.

**Status: early development.** It runs on a laptop and is not deployed online yet.

![The chat page in its dark clay style: the heading, clay pictures of a laptop, a graduation cap, a robot and a rocket, visitor types and suggested questions](docs/images/chat.png)

## What works

| Feature | State |
|---|---|
| Text chat in a web page, with project links, follow-up questions, suggested questions and "Answered from" topics | ✅ Working |
| Answers only from my facts, and says so when it doesn't know | ✅ Working |
| Adapts to a recruiter, client or developer visitor | ✅ Working |
| Talk to it in the web page and hear the reply | 🚧 Works, but audio can start late; tested with synthetic speech only |
| Cloned voice and avatar | 📐 Not started |
| Online deployment | 📐 Not started (needs rate limits first) |

## How it works

```mermaid
flowchart LR
    V[Visitor] -- types --> W[Web page<br/>Next.js]
    W -- HTTP streaming --> S[Server<br/>FastAPI]
    W -. microphone, WebSocket .-> A[Speech to text] -.-> S
    S --> R[Search the facts<br/>ChromaDB + keywords]
    R -- nothing relevant --> F[Fixed reply]
    R -- up to 3 facts --> M[Language model<br/>Groq]
    M --> C[Safety and fact checks]
    C --> W
    C -.-> T[Text to speech] -.-> W
```

This is **retrieval-augmented generation (RAG)**: find the relevant facts first, then let a language
model write an answer from only those. Design details are in [ARCHITECTURE.md](ARCHITECTURE.md).

| Part | Tool | Runs |
|---|---|---|
| Web page | Next.js, React, TypeScript | In the browser |
| Server | Python, FastAPI | Your machine |
| Fact search | ChromaDB (all-MiniLM-L6-v2) and BM25 | Your machine |
| Language model | `openai/gpt-oss-20b` on [Groq](https://console.groq.com) (free tier) | Groq's servers |
| Speech | Silero VAD, Faster-Whisper; the owner's cloned voice with [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) by Kyutai (CC-BY-4.0 weights), or Kokoro-82M | Your machine |

## Quick start

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22 and a free
[Groq API key](https://console.groq.com/keys). It has been tested on Ubuntu under Windows (WSL2).

```bash
git clone https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io.git
cd Saijyothi.DigitalMe.io
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-voice.txt
cp .env.example .env            # then put your Groq key in .env
```

Start the server (the first start downloads the search and speech-to-text models):

```bash
.venv/bin/uvicorn backend.app.main:app --port 8000
```

Start the web page in a second terminal, then open http://localhost:3000:

```bash
cd frontend
npm install
npm run dev
```

To share a link from your laptop (voice included), see section 6 of [SETUP_GUIDE.md](SETUP_GUIDE.md).

Press **Talk** to ask by voice (the browser will ask for the microphone). Spoken replies need two
extra model files; without them the server answers in text.
See [SETUP_GUIDE.md](SETUP_GUIDE.md) for that and for troubleshooting.

## Make it your own twin

Replace the identity and `core_facts` in [`data/persona.json`](data/persona.json) with yours, and
change the name on the page (`frontend/app/page.tsx` and `layout.tsx`). Anything in that file is
public if you publish your copy. [SETUP_GUIDE.md](SETUP_GUIDE.md) explains how to write facts that
are found reliably.

## Project layout

```
backend/app/
  main.py          server: streamed HTTP chat, voice WebSocket, the built page
  brain/           fact search, prompt, language model, memory
  guardrails/      input cleaning, leak and fact checks
  voice/           end-of-speech detection, speech to text, text to speech
  companion/       placeholders for a private owner mode (not built)
backend/tests/     server tests
frontend/          web page
data/              facts (persona.json) and search test questions
docs/              screenshot and the first design sketch (old)
```

## Privacy and safety

- The language model runs on Groq. It receives the visitor's question, recent turns and the facts
  found for them. Don't type anything private.
- Facts marked private are never sent to it; the code raises an error if one would be.
- Visitors can't change what the twin knows.
- The checks reduce made-up claims but can't rule them out. This is an AI and it can be wrong.

## Known limitations

- Voice replies start late, because speech is generated on the CPU.
- Wording stays close to the stored facts, and unknown questions get a short "I don't know".
- Rate limits are basic: counted in memory by IP address, for a single server process. It hasn't been
  deployed or security-reviewed yet.

Open problems and finished ones, including why the project moved from a local model to Groq, are in
the [issues](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/issues?q=is%3Aissue).

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md). There is **no licence
file yet**, so please ask before reusing the code elsewhere.

## Documentation

| Document | What's in it |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to set up, change and submit code |
| [JOURNEY.md](JOURNEY.md) | How the project was built: what came first, what changed and why |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Design, API and measured speed |
| [SETUP_GUIDE.md](SETUP_GUIDE.md) | Full setup, editing facts, troubleshooting |
| [PROJECT_STATE.md](PROJECT_STATE.md) | Roadmap and the detailed work log |
| [LEARNING_LOG.md](LEARNING_LOG.md) | Concepts and lessons learned |
| [AGENTS.md](AGENTS.md) | Rules for AI coding agents |
