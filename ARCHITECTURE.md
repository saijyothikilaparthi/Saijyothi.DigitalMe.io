# ARCHITECTURE.md — Digital Me

Status key: ✅ built and tested · 🚧 partly built · 📐 designed, not built

## 1. What it is
A digital twin that answers questions about its owner from a personal knowledge base, by text or
voice. The goal is a lip-synced avatar speaking in the owner's cloned voice (📐).

## 2. Overview

```mermaid
flowchart TB
    subgraph Browser
      P[Chat page ✅]
      Mic[Microphone and playback ✅]
    end
    subgraph Laptop[Your machine]
      API[FastAPI ✅]
      V[Silero VAD + Faster-Whisper ✅]
      E[RAGEngine ✅]
      DB[(ChromaDB ✅)]
      G[Guardrails ✅]
      T[Kokoro TTS ✅]
    end
    L[Groq language model ✅]
    Av[Avatar renderer 📐]
    P <-->|/ws/chat| API
    Mic -.->|/ws/talk| API
    API --> V --> E
    API --> E
    E <--> DB
    E <--> L
    E --> G --> T
    T -.-> Av
```

## 3. How a question is answered

1. **Voice only:** the page (`useVoice.ts`) resamples the microphone to 16 kHz mono 16-bit PCM and
   sends 100 ms pieces to `/ws/talk`. While reply audio plays it sends silence, so the twin doesn't
   hear itself. `vad.py` scores 32 ms frames;
   an utterance starts after 250 ms of speech (keeping 300 ms before it) and ends after 500 ms of
   silence (forced at 15 s). `stt.py` then transcribes the whole utterance once, with the hard names from `speech_hints` in `persona.json` passed to Whisper as hotwords. `talk.py` rejoins a
   question split by a short pause, holding reply text for up to 1.5 s so it can.
2. **Cleaning** (`security.py`): Unicode normalization; invisible characters and typed `<context>`
   tags removed.
3. **Code checks** (`small_talk.py`, `questions.py`): the name, greetings, "how's your day", "nice to meet you", thanks, compliments and short chat messages get fixed replies; general technical questions get a fixed redirect; a skill
   question naming something no fact mentions retrieves nothing; hire and role questions get the
   owner's approved text, word for word; introductions return the "about" facts.
4. **Search** (`rag_engine.py`): a fact qualifies by cosine distance ≤ 0.7 (`MAX_DISTANCE`,
   provisional) or a BM25 keyword match on a distinctive word. Results are merged by reciprocal rank
   fusion and the top 3 kept. A follow-up ("Is it live?", `memory.py`) that finds nothing, or nothing closer than
   0.35 (`FOLLOW_UP_STRONG`), is searched again with each earlier question joined on; a strong
   joined match wins at once, otherwise the closest joined result is used.
   Facts marked `only_when_asked` (contact details and invitations to get in touch) are left out
   unless the question asks about contact, collaboration or client work.
   A visitor type (picked on the page or said, never guessed; `audience.py`) sets the welcome, a
   tone line added to the prompt, and which facts answer broad questions about the work
   (`audiences` in `persona.json`). It never changes the facts.
   Each answer names what its facts were about (`topics_for`): a project fact's `topic`
   ("AI Varta"), otherwise its category ("Skills"). They are sent after the reply, as a `topics`
   event: fixed replies retrieve nothing, and replies that end up using no facts (the sentence
   check kept nothing, a blocked leak, the model unavailable) name none.
5. **Gate:** if no fact qualifies, a fixed reply is returned and no model is called. A message that
   reads as a question or request (`looks_like_a_question`: a "?", a question word or verb at the
   start, or "you/your") gets "I haven't shared that here yet, so I'd rather not guess…" with topics to ask
   about; anything else (often background speech turned into words) gets "Sorry, I didn't quite
   catch that. Could you say it again…?"
6. **Model** (`llm.py`): a static system prompt, the last turns, the facts inside `<context>`, then
   the question go to Groq, which streams the reply. On a rate limit or failure the two closest public
   facts are given as written, introduced as such. There is no local model any more; without `GROQ_API_KEY` the server refuses to start.
7. **Checks on the reply:** `LeakGuard` blocks the secret marker from the system prompt, even split
   across pieces. `SentenceFilter` releases whole sentences and drops those with material not in the
   facts. It compares words, not meaning.
8. **Speech** (`tts.py`, `speaker.py`): each released piece is synthesized in a separate task, long
   sentences in parts of about 80 characters so playback can start sooner. Fixed
   replies are synthesized when the server starts and served from memory.
9. **Avatar** 📐: where it will run is undecided (see the issues).

## 4. Facts, memory and privacy

| Layer | Holds | Where | Status |
|---|---|---|---|
| Working memory | Last 3 turns that reached the model | RAM, one per WebSocket connection | ✅ |
| Facts | Skills, projects, education, interests | ChromaDB `knowledge_base`, from `data/persona.json` | ✅ |
| Identity and tone | Name, title, rules | `data/persona.json` → system prompt | ✅ |
| Episodic memory and goals | The owner's private mode | `backend/app/companion/` (placeholders) | 📐 |

- Facts carry `visibility: public` or `private`. `retrieve()` filters to public **inside the database
  query** unless `include_private=True`, which no endpoint uses.
- A private facts file (`data/persona.private.json`, gitignored) is optional and supported.
- `RAGEngine` raises an error rather than send a private fact to a hosted model.
- What goes to Groq: the instructions, public facts, recent turns and the visitor's question.

## 5. API (`backend/app/main.py`)

| Endpoint | Request | Response |
|---|---|---|
| `GET /health` | — | `{"status","model","facts"}` |
| `POST /chat` | `{"question": str(1–500), "k": int(1–5)=3, "audience"?: recruiter\|client\|developer\|visitor}` | `{"answer","sources":[{id,category,distance}],"links":[{label,url}],"topics":[str],"ttft_ms","total_ms"}`; invalid input returns 422. No memory |
| `WS /ws/chat` | `{"question","k"}`, repeatable on one socket | `sources` (with `links`) → `token`… → `topics` → `done{ttft_ms,total_ms}`; invalid input returns `{"type":"error"}` and the socket stays open |
| `WS /ws/talk` | optional `?audience=`; binary PCM messages (≤ 64,000 bytes each); `{"type":"stop"}` when the mic closes | `ready`; per turn `speech_start`, `speech_end`, `transcript`, `sources`, `token`…, `topics`, `audio{sample_rate,pcm}`… (base64 16-bit mono, ≤ 1 s each), `done{stt_ms,ttft_ms,total_ms,audio_ms}` or `no_speech`; `idle` after stop; `error`. Events carry `turn`; a repeated turn number replaces what was shown |

**Limits** (`guardrails/limits.py`): 10 questions a minute and 100 an hour per visitor (IP), 800 a day
in total; 5 chat and 2 voice connections per visitor (20 and 3 in total); voice audio no faster than a
microphone and sessions up to 10 minutes. WebSockets from other websites' pages are refused
(`ALLOWED_ORIGINS`). An over-limit question gets a polite reply (429 on `POST /chat`).

At startup the server loads the facts, the speech-to-text model and, if present, the voice. One
transcription runs at a time. Chroma and speech work run off the event loop.

## 6. Speed

Target: under 630 ms from end of speech to the first avatar frame. It is far from that.

| Stage | Budget | Measured (i5-1235U laptop, no GPU) |
|---|---|---|
| End-of-speech detection | — | about 650 ms after the last word |
| Speech to text | 150 ms | median 0.87 s (`base.en`), 0.53 s (`tiny.en`) |
| Search | 30 ms | median 47–96 ms in recent runs |
| First sentence from the model | 200 ms | 0.46–1.57 s on Groq (12 questions) |
| Spoken reply starts, from the last word | — | 7.4–16.4 s for model-written replies before sentences were split; 10.3 s in one run for a long answer after, with pauses; about 3 s for fixed ones |
| Avatar frame | 80 ms | not built |

Speech synthesis is the slowest stage. Measurements of the earlier local model are in
[PROJECT_STATE.md](PROJECT_STATE.md).

## 7. Code map

| Path | Purpose |
|---|---|
| `backend/app/main.py` | FastAPI app and endpoints |
| `backend/app/brain/rag_engine.py` | `RAGEngine`: load facts, search, gate, prompt, generate |
| `backend/app/brain/llm.py` | Groq client (streaming) |
| `backend/app/brain/keyword.py` | BM25 keyword search |
| `backend/app/brain/memory.py` | Recent turns and follow-up detection |
| `backend/app/brain/audience.py` | Visitor types and broad work questions |
| `backend/app/brain/questions.py` | Skill, introduction, hire and role checks |
| `backend/app/brain/small_talk.py` | Fixed replies to greetings and the like |
| `backend/app/brain/eval_retrieval.py` | Search test over `data/eval_questions.json` |
| `backend/app/guardrails/security.py` | Input cleaning, secret marker, leak guard |
| `backend/app/guardrails/grounding.py` | Sentence check |
| `backend/app/guardrails/limits.py` | Rate limits, connection caps, allowed origins |
| `backend/app/voice/vad.py` | End-of-speech detection |
| `backend/app/voice/stt.py` | Speech to text, and a benchmark |
| `backend/app/voice/tts.py` | Text to speech |
| `backend/app/voice/speaker.py` | Cached audio for fixed replies |
| `backend/app/voice/talk.py` | One voice conversation |
| `backend/app/companion/` | Placeholders, empty on purpose |
| `frontend/app/page.tsx` | Chat page |
| `frontend/lib/useVoice.ts` | Microphone, voice socket and playback |
| `frontend/lib/audio.ts` | Resampling and audio decoding |
| `frontend/lib/voice.ts` | Voice events → what the page shows |
| `frontend/public/mic-worklet.js` | Reads microphone samples on the audio thread |
| `frontend/lib/chat.ts` | Server events → what the page shows |
| `data/persona.json` | Identity and public facts |
| `docs/blueprint/` | First design sketch; **not** what is built |

Generated and never committed: `data/chroma/` (search database), `data/.canary` (secret marker),
`data/tts_cache/`, `data/media/`.
