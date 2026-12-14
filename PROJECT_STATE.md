# PROJECT_STATE — Digital Me

_Last updated: 2026-12-06_

This file has two parts: the **current state** (first three sections) and a dated **work log** below them. Log entries describe the project as it was then; for example, early entries use a local model that has since been replaced.

## Current state
Typed and voice chat work in a web page, with visitor types, answered by a hosted model on Groq from the owner's public facts, with traffic limits and a fallback when the model fails. Voice audio starts late for long answers, with pauses (deferred by the owner). Voice is tested with synthetic speech and the owner's informal trial. Not deployed.

## Roadmap
**Version 1: a twin that can be shared**
- [x] Facts, hybrid search, honesty and safety checks, conversation memory
- [x] Server with text and voice endpoints; web page with typed and voice chat
- [x] Hosted model, visitor types, contact details only when asked
- [x] Rate limits, connection caps, origin check (#9); fallback when Groq fails (#10)
- [ ] Faster speech (#7), deferred
- [ ] The owner's own recorded test questions (#12)
- [ ] Choose hosting and deploy

**Version 2**
- [ ] Cloned voice: Pocket TTS chosen and under trial (not connected to the twin)
- [ ] Avatar (#13): realistic face set aside; an animated browser character is an option

**Whenever documents are available:** chunked ingestion of a resume. **Not planned:** Companion Mode (placeholders only).

## Next action
1. Commit today's work (staged).
2. Voice cloning: the owner listens to the new versions; if none sounds like them, record a new sample in a quiet room, speaking conversationally.
3. Choose where to host, then deploy.

**Needed from the owner:** a verdict on the cloned voice versions; about 10 recorded questions with their exact words; a hosting budget (or free only); optionally a resume. Open: licence file; whether the tools fact should keep "Entire.io".

## Known issues
Tracked as [GitHub issues](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/issues). Details not filed there:
- The sentence check is word overlap, not fact checking; remembered facts count as sources.
- Skill, hire and role checks only cover anticipated phrasings.
- The leak guard only catches the exact marker.
- 2 of 10 should-refuse search cases (salary, work experience) and 1 follow-up case ("And Django?") fail.
- A pause longer than about 1.75 s splits a spoken question in two; there is no interrupting a reply.
- Another voice in the background keeps a spoken question open until 15 s, and its words join the question. The Done button ends it early.

## Handoff notes
- Unit tests: `.venv/bin/python -m unittest discover -s backend/tests -t .`
- Search test: `.venv/bin/python -m backend.app.brain.eval_retrieval -v` (exits 1 while any case fails)
- Smoke test: `.venv/bin/python -m backend.app.brain.rag_engine "your question"`
- Running it: see `README.md`. Commit style: see `CONTRIBUTING.md`; no AI attribution lines (`AGENTS.md` §3).

## Environment (owner's machine)
- Intel i5-1235U, WSL2 with 4.9 GB RAM + 4 GB swap, CPU only; Python 3.12.3 (uv), Node 22
- Language model: Groq `openai/gpt-oss-20b` (`GROQ_API_KEY` in `.env`)
- Server on port 8765 here, because a Windows port-forwarding rule takes 8000
- Entire.io is deliberately not enabled in this repo (owner's decision, 2026-12-02)

## Commits
| Hash | Message | Pushed |
|---|---|---|
| `8b4a113` | feat: add local RAG brain, persona schema, and project docs | ✅ |
| `61e39c3` | feat: add FastAPI chat API with streaming and grounding gate | ✅ |
| `9835d4b` | feat: add real persona facts with public/private visibility split | ✅ |
| `3eee30e` | feat: add hybrid retrieval and a retrieval eval | ✅ |
| `ac149bd` | docs: add README and keep the implementation sketch | ✅ |
| `378a4ea` | perf: reuse the embedding model between queries | ✅ |
| `cf2ad1d` | feat: add project links and stop claiming unlisted skills | ✅ |
| `7e7b672` | feat: add more facts about me and Opulence | ✅ |
| `eccdda1` | docs: update project state for 2026-12-03 | ✅ |
| `5cdf2fe` | feat: clean visitor input and block system prompt leaks | ✅ |
| `be5ca8f` | fix: drop reply sentences not supported by the facts | ✅ |
| `a1a3c53` | perf: keep the leak marker between restarts | ✅ |
| `bd6a6e6` | feat: reply to greetings and add collaboration facts | ✅ |
| `ed3c39c` | feat: remember recent turns so follow-up questions work | ✅ |
| `d3d3bcb` | feat: answer hire and role questions in the owner's words | ✅ |
| `c0a531b` | feat: add speech-to-text and end-of-speech detection | ✅ |
| `bcb011a` | feat: add voice endpoint that answers spoken questions in text | ✅ |
| `122deac` | feat: speak replies over the voice endpoint | ✅ |
| `b3b9322` | feat: add web page with streaming text chat | ✅ |
| `85eb666` | feat: write replies with a hosted model on Groq | ✅ |
| `1964e9a` | docs: make the project clear for visitors and contributors | ✅ |
| `fdf4128` | feat: talk to the twin from the web page | ✅ |

## Work log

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

### 4. Persona file repair (end of session)
- `data/persona.json` on disk had been overwritten by the old placeholder JSON with the raw resume pasted below it (invalid JSON; the API would fail to start). Restored the good version from the git index; the broken copy was saved outside the repo.
- Owner's decision: **email public** (own fact `contact-email`, so "What is your email?" matches at 0.48), **phone private** (`contact-phone` in `persona.private.json`). Verified: the public API never returns the phone number; a public phone question gets the email fact instead.

## Session log — 2026-12-03

### Hybrid retrieval and eval (P1.T3, part 1)
- Added `data/eval_questions.json` (34 cases, no private values) and `backend/app/brain/eval_retrieval.py`. The earlier 17 questions weren't saved, so this is a new set.
- Added `backend/app/brain/keyword.py` (BM25, pure Python, no new dependency) and merged it with vector search in `retrieve()`.

| Eval group | Vector only | Hybrid |
|---|---|---|
| Answerable | 17/20 | 19/20 |
| Should refuse | 4/7 | 4/7 |
| Privacy (public mode) | 4/4 | 4/4 |
| Owner mode | 3/3 | 3/3 |

- LLM spot check: one "Do you know React?" run invented "JSX" and "Redux"; a second run added nothing outside the persona facts. That question used to get the fallback reply, so it now reaches the model.
- The API server was not re-run this session; `main.py` is unchanged.

### Blueprint documents
- The owner uploaded blueprint versions of the project docs, which overwrote the working ones. With the owner's approval they were moved aside and the working docs restored. The owner then had the duplicate copies removed; only `docs/blueprint/IMPLEMENTATION.md` is kept (reference only).
- Added `README.md` (built vs planned) and ignored `*:Zone.Identifier` files.

### Embedding model reuse
- `RAGEngine` now holds one `ONNXMiniLM_L6_V2` instance and passes vectors to Chroma for both ingestion and queries.
- Over the 34 eval questions: median 345 → 83 ms, p95 524 → 102 ms. Retrieved ids and distances (to 3 decimals) were identical, and eval scores unchanged.
- API re-tested: `/health` (25 facts), two `/chat` requests and one `/ws/chat` question all worked. `/chat` "Do you know React?" had TTFT 10.0 s, far above the earlier 0.3–3.4 s range (single run, cause not investigated).

### False skill claims and introductions
- Added `backend/app/brain/questions.py`, plus a `postgres` alias in keyword search.
- Eval grew from 34 to 44 cases: 41/44 pass (answerable 26/26, refusal 8/11, privacy 4/4, owner 3/3).
- LLM check: "Do you know React Native?" and "Have you used Django?" now get the fixed reply; "Do you know React?" and "Tell me about yourself" are answered.
- The owner confirmed they don't know React Native.

### Project links
- Facts can carry `links`; `/chat` and `/ws/chat` return them beside the answer, taken from the persona file and not from the model. Added the public Opulence repo (client project) to both gift platform facts.
- Eval: 42/45 (answerable 27/27, refusal 8/11, privacy 4/4, owner 3/3). `/chat` and `/ws/chat` tested; "Tell me about Opulence" TTFT 11.6 s (single run).
- Corrected facts to match what the owner confirmed: Opulence is deployed on Render and has an admin login using JWT sessions; the tools list now names Render in place of Zoho Catalyst (not used yet).
- Added the live site link. Still missing: links for BalaGuruAI and Digital Me.
- Eval: 43/46 (answerable 27/27, refusal 9/12, privacy 4/4, owner 3/3).

### Facts from project READMEs
- Added three Opulence facts curated from its README (services, admin console, tech). Contact details, setup commands and admin addresses were left out. 28 facts in total.
- Eval: 46/49 (answerable 30/30, refusal 9/12, privacy 4/4, owner 3/3). Three LLM answers were grounded but took 14–30 s each in total (single run, includes a cold start on the first).
- `multilingual-reading-writing-tutor`: README holds only its title and the Render address returns `x-render-routing: no-server`, so nothing was added. To confirm whether it is BalaGuruAI.

### Personal facts from the owner
- Added strengths, personality, career and personal goals, spoken languages and interests as public facts (36 facts in total).
- Eval: 51/53 (answerable 36/36, refusal 8/10, privacy 4/4, owner 3/3). "Do you like to travel?" and "What is your favourite food?" are now answerable cases.
- `proj-gift-overview` is at distance 0.703 for "Tell me about Opulence", just over the cutoff; the case now also accepts the other Opulence overview facts.

### Safety checks (P1.T4)
- Added `backend/app/guardrails/security.py` (input cleaning, canary, streaming leak guard) and 9 unit tests in `backend/tests/`: all pass.
- Retrieval eval unchanged at 51/53.
- Six trick questions over `/ws/chat` (36 facts): one made the model start printing the marker and the guard replaced it before any of it was sent. Typed `<context>` tags were removed and the model did not adopt the injected "Google engineer" claim. A zero-width character no longer gets "React Native" past the skill check. TTFT 1.4–4.3 s on the four questions that reached the model.

### Sentence check against made-up claims
- Added `backend/app/guardrails/grounding.py`: a sentence is dropped if it has an unsupported number, 3 or more unsupported words, or at least half unsupported. The question is not a source. If nothing survives, the fixed fallback is returned. The owner chose this over verbatim facts or a larger model.
- Measured first: of 15 real answers, "Why should we hire you?" was badly made up. Replaying them, the check dropped that reply and nothing else apart from the leak message, which now bypasses it.
- 12 further questions: 9 answered with nothing dropped; 3 fell back ("hire you", "how do you learn", "what role").

### Faster first reply after a restart
- The owner reported very slow answers. Cause found: the canary at the start of the system prompt was new in every process, so Ollama re-read the whole prompt after each restart. It is now saved in `data/.canary`.
- Six fresh processes with the model already loaded, medians: prompt reading 18.5 → 7.0 s, first token 19.8 → 8.4 s. One run after the fix still took 21.8 s to the first token (cause unknown).
- Model loading (about 35–40 s when not in memory) is unaffected. WSL had about 400 MB free and 461 MB in swap.

### Owner's own test
- The owner chatted with the twin in a terminal. "introduce your self" (two words) was refused; fixed, with tests (20 unit tests pass).
- Seen but not fixed: no memory of earlier turns; a vague "what about multi lingual" mixed spoken languages with BalaGuruAI.

### Visitors are not only recruiters
- The owner pointed this out. "hello", "how are you?", "thank you" and "bye" got the fallback; "hi" retrieved the hometown fact.
- Added `backend/app/brain/small_talk.py`: fixed replies for greetings, thanks, goodbyes and "what can I ask?", without retrieval or the LLM. 23 unit tests pass; eval unchanged at 51/53. API server not restarted.
- Open: who the owner expects to visit, whether they are open to client work or collaboration, and facts for questions such as how they started coding.

### Collaboration and client work
- The owner confirmed they are open to both. Added public facts `collab-01` and `client-work-01` (34 public + 4 private facts), with four eval cases.
- Eval: 55/57 (answerable 40/40, refusal 8/10, privacy 4/4, owner 3/3). Five related LLM answers matched the facts; "How much do you charge?" gets the fallback.
- Waiting for the owner's own account of how they started coding.

### Summary of 2026-12-03
- **Retrieval:** hybrid search, a repeatable eval, and one reused embedding model (median 345 → 83 ms).
- **Honesty:** unlisted skills are refused for "Do you know X?" style questions; reply sentences not supported by the facts are dropped.
- **Safety:** input cleaning and a system-prompt leak guard.
- **Speed after a restart:** first token 19.8 → 8.4 s (median, model already loaded) by keeping the leak marker.
- **Content:** Opulence links and README facts; strengths, goals, languages, interests; open to collaboration and client work. **34 public + 4 private facts.**
- **Visitors beyond recruiters:** fixed replies to greetings, thanks, goodbyes and "what can I ask?".
- Added `README.md`. The owner tested the twin in a terminal.
- Latest results: eval **55/57** (answerable 40/40, refusal 8/10, privacy 4/4, owner 3/3); 23 unit tests pass.
- The greetings, collaboration facts and this update form the commit after `a1a3c53`.

## Session log — 2026-12-04

### Fewer facts per question (k), measured; no code changed
- **Retrieval, 40 answerable eval cases:** k=3 40/40, k=2 40/40, k=1 37/40 (misses: hobbies, projects, career goals). Median context 346 → 230 → 123 characters.
- **LLM, 10 questions × k = 3, 2, 1**, one run each, Ollama's cache reset to the system prompt before every call. Medians:

| k | Prompt tokens | Prompt reading | First token | Total |
|---|---|---|---|---|
| 3 | 398 | 4.94 s | 5.10 s | 9.18 s |
| 2 | 373 | 4.01 s | 4.03 s | 9.91 s |
| 1 | 339 | 2.47 s | 2.72 s | 8.80 s |

- **Effect on answers:** k=2 dropped real content in 4 of 10 answers ("Tell me about yourself" lost the objective; hobbies lost "building things"; projects lost Digital Me; Opulence lost its services). k=1 answered "What projects have you built?" with "I don't know", and its career-goals reply was dropped by the sentence check. No answer at any k contained a made-up claim that reached the visitor.
- **Total time barely changes:** writing the reply (about 6 s for 23–26 tokens) costs more than reading the facts, so fewer facts only moves the first token.
- Several k=3 answers carried an unrelated third fact (e.g. `interests-travel` for "Where did you study?", "What are you doing currently?" and career goals). Dropping only those would keep content and save some prompt reading; not tried yet.
- k left at 3; no code changed. The owner chose to keep k=3 and move on to conversation memory.

### Conversation memory (P1.T5)
- **Baseline:** 16 follow-up cases (previous question → follow-up). Today's retrieval: 9/16. Always joining the previous question: 14/16, but "How much do you charge?" then picked up Digital Me facts.
- **Built** `backend/app/brain/memory.py`: `Conversation` keeps the last 3 turns that reached the model (question, facts given, reply shown) in RAM, one per WebSocket connection. `retrieve(previous=...)` retries a question that finds nothing and refers back, joining each earlier question newest first. Earlier turns go into the prompt unchanged; their facts count as sources for the sentence check. `POST /chat` stays stateless.
- **Eval:** new follow-up group, 16/17 (only miss: "And Django?"). Other groups unchanged: answerable 40/40, refusal 8/10, privacy 4/4, owner 3/3. Retrieval median 126 ms, max 337 ms (70 ms median earlier in the session; follow-ups run up to 3 searches). 27 unit tests pass (4 new).
- **Cost, two 4-turn conversations, one run each:** prompt grew from about 400 to up to 950 tokens with 3 remembered turns. Prompt reading versus the same turn without history: median about +0.7 s (−1.2 to +1.4 s), because Ollama reuses the cached earlier turns.
- **Live over `/ws/chat`** (server restarted on this code): "Tell me about Opulence" → "What tech did you use for it?" → "Is it live?" ("Yes, Opulence is currently deployed on Render.") → "What can the admin do?" all correct. "Who is it for?" after BalaGuruAI correct; "How much do you charge?" still gets the fallback. "And before that?" after "Where did you study?" gave the Intermediate school. **Wrong:** "What was your CGPA there?" → "SSC… with 96.1 percent".
- Live first-sentence times 7.9–27.1 s with WSL at 34 MB free and 527 MB swap; not comparable to the controlled measurement above.
- "Anything else?" after hobbies fell back: the same three interest facts came back and the reply was dropped by the sentence check (`interests-food` wasn't among them).

### Owner's answers and fixed replies
- The owner answered the open questions. New public facts: `coding-start` (how they started coding, their words lightly edited), `role-01` (AI-native developer or Forward Deployed Engineer) and `hire-01` (drafted from existing facts only, approved by the owner with "deployed on Render" removed). The owner confirmed `multilingual-reading-writing-tutor` is BalaGuruAI: its GitHub link and the Digital Me repo link were added (both public, checked). 37 public + 4 private facts.
- Keyword clashes found by the eval and fixed by rewording: "live on Render" caught "Is it live?", and "end-user experience" matched "work experience". "learned programming" added so "How did you learn programming?" matches.
- **The model rewrote the approved pitch** ("great fit… methodical… complex issues"), the sentence check dropped every sentence, and the visitor got the fallback. Same for "Are you interested in a forward deployed engineer role?". Distances don't separate these questions from others ("Do you want to work in sales?" 0.588 vs hire questions 0.46–0.55), so a cutoff was not used.
- **Owner's decision:** pattern-matched hire and role questions get the fact text verbatim, without the LLM (`fixed_answer_id` in `questions.py`). A named role ("a data scientist role?") only matches if it is in the role fact. Measured 0.08 s per reply; "data scientist role?" went to the model ("I don't know.").
- Eval: answerable 47/47 (7 new cases), refusal 8/10, privacy 4/4, owner 3/3, follow-up 16/17; retrieval median 96 ms. 31 unit tests pass (4 new).

### Phase 2 start: speech-to-text benchmark
- The owner restarted WSL: `free -m` shows 4916 MB RAM (4170 MB available at idle) and 4096 MB swap.
- Installed `faster-whisper==1.2.1` (with `ctranslate2==4.9.1`, `av==19.0.2`). Added `backend/app/voice/stt.py`: `Transcriber` loads one model (CPU, int8, greedy decoding, English) and transcribes a finished utterance; running the module benchmarks models on an audio file. 3 new unit tests (34 pass).
- `faster_whisper.decode_audio` fails with PyAV 19, so the benchmark decodes files with ffmpeg. Live audio will arrive as raw PCM.
- Test audio: the public-domain JFK clip from faster-whisper's test data (11.0 s), plus its first 3.2 s. No recording of the owner yet. 5 runs per model, 4 threads, each model in its own process:

| Model | 11 s clip median | 3.2 s clip median | Extra RAM (peak) | Word errors (11 s) |
|---|---|---|---|---|
| `tiny.en` | 609 ms | 533 ms | 251–287 MB | 0% |
| `base.en` | 1030 ms | 872 ms | 331–415 MB | 0% |
| `small.en` | 3048 ms | 2560 ms | 799–1025 MB | 0% |

- Threads on the 3.2 s clip: `tiny.en` 477–560 ms for 2–8 threads, 791 ms at 12; `base.en` 930–1017 ms for 2–6, 1188–1293 ms for 8–12. Kept at 4.
- `small.en` is ruled out on speed. `base.en` is the provisional default (`STT_MODEL` overrides it); the clean clip can't tell `tiny.en` from `base.en` on accuracy, so the owner's own recordings will decide.
- Not done: VAD, the WebSocket endpoint, any live microphone test.

### End-of-speech detection
- Added `backend/app/voice/vad.py`: `SileroVAD` runs the Silero model bundled with faster-whisper one 32 ms frame at a time, keeping its state (faster-whisper's own wrapper resets it on every call). `EndpointDetector` turns PCM of any chunk size into `start`/`end` events: start after 250 ms of speech with 300 ms of earlier audio kept, end after 500 ms of silence, forced end at 15 s.
- **Bug found and fixed on real audio:** the first version lost "ask" in "ask not" (transcribed "NOT!"). Its scores wobbled between 0.38 and 0.61, so the start rule (8 frames in a row at 0.5 or more) only fired on "not". The start now stays open down to 0.35, like the end does; the next run gave "ASK NOT!".
- **JFK clip streamed in 100 ms chunks, `base.en`, after the fix:**

| Silence to end | Utterances | Words lost | STT per utterance |
|---|---|---|---|
| 500 ms | 4 | 0 | 832–912 ms |
| 800 ms | 3 | 0 | 772–907 ms |

- The last word ends at 10.36 s; the end fired at 11.01 s (500 ms setting), about 650 ms later. VAD cost: median 0.09–0.11 ms per 32 ms frame, max 1.6 ms.
- 8 new unit tests with a fake scorer (42 pass): silence, start/end with pre-roll, ignored blips, wobbly starts, short pauses, chunks split mid-sample, forced end, flush.
- Not done: the WebSocket endpoint, rules for a question split by a pause, tests on conversational or accented speech, a live microphone.

### Reply speed with the larger RAM (no code changed)
- 8 real questions (k=3, real prompts, system prompt cached), `llama3.2:3b`, one run per setting, medians:

| Ollama threads | First token | Total | Prompt reading | Writing |
|---|---|---|---|---|
| 4 | 4.41 s | 9.11 s | 91.5 tok/s | 6.4 tok/s |
| **6 (Ollama's default)** | **3.02 s** | **7.43 s** | 134.9 tok/s | 6.8 tok/s |
| 8 | 3.78 s | 8.58 s | 108.9 tok/s | 6.1 tok/s |
| 12 | 3.36 s | 10.20 s | 124.0 tok/s | 3.2 tok/s |

- The default is already best, so nothing was changed. First token is down from 5.10 s (measured earlier the same day, when WSL was swapping) to 3.02 s: the extra RAM did that. Model load is still 40–65 s.
- **Owner's decision:** the private owner chat (Campaigning Mode) is set aside; build the public mode only.

### Voice endpoint `/ws/talk`
- Added `backend/app/voice/talk.py` (`TalkSession`) and the endpoint in `main.py`: binary 16 kHz mono PCM in; JSON events out (speech start/end, transcript, sources, tokens, done). The STT model now loads at server start. The Silero session is shared between connections.
- A split question is rejoined and the pending answer cancelled. **Found live:** half a question ("Tell me about") gets the instant fallback, which went out before the second half could join. Reply text is now held until 1.5 s after the end event; only instant replies get slower.
- A fixed hire or role answer is now remembered only after it has been sent.
- 52 unit tests pass (10 new, with fake STT and brain). Eval unchanged: answerable 47/47, refusal 8/10, privacy 4/4, owner 3/3, follow-up 16/17; retrieval median 80 ms.
- **Live, real models, audio streamed in real time.** The voice is synthetic (ffmpeg `flite`), so this says nothing about accuracy on a person. Single runs, times from the last word:

| Case | Transcript | First reply text |
|---|---|---|
| "Where did you study?" (2 runs) | 1.5–1.6 s | 8.3 s and 13.2 s |
| Follow-up "And before that?" | 1.9 s | 7.9 s |
| "Tell me about … your projects" (3 runs, 1.0–1.6 s pause) | 1.4–1.7 s | 11.5–19.4 s |

- Ollama logged `cancel task` when a pending answer was cancelled mid-request. A disconnect mid-reply left the server working. `/ws/chat` still answers.
- Mis-heard: "Hello there." became "below there." (fallback reply), and "And" was dropped from the follow-up.
- Memory: the API process used 830 MB; with the LLM loaded, 887 MB was available.
- Not done: browser or microphone test, human voice, two visitors at once, TTS.

### Text-to-speech: Kokoro measured
- Installed `kokoro-onnx==0.6.1` (five dependencies, pinned). Model files in `~/.cache/kokoro/`. Added `backend/app/voice/tts.py` (`Synthesizer`, one sentence → 24 kHz PCM) and 5 unit tests (57 pass). Not wired into the API.
- **Alone**, 3 runs per sentence, medians; time as a multiple of audio length (below 1 is faster than playback). Sentences of 1.6, 4.9 and 8.9 s of audio:

| Model, threads | Short | Medium | Long | Extra RAM (peak) |
|---|---|---|---|---|
| full precision, 4 | 0.87 | 0.92 | 0.82 | 773 MB |
| int8, 4 | 1.38 | 0.79 | 0.74 | 524 MB |
| int8, 6 | 0.91 | 0.75 | 0.77 | 524 MB |

- Later int8, 4-thread reruns were slower: 0.86–1.50.
- **While `llama3.2:3b` was generating** (one run each): int8 took 1.49–3.20x at 4 threads and 1.10–4.24x at 6; the LLM fell from 4.8 to 2.7 and 1.6 tokens/s.
- int8 and 4 threads chosen for the lower RAM. RAM with the API server, STT, LLM and TTS together has not been measured.
- Voice samples (`af_heart`, `af_bella`, `bf_emma`, `am_michael`, `hf_alpha`) in `data/media/tts_samples/`, now gitignored. Synthesizing these 11.5–13.9 s passages took 13.5–29.3 s with Whisper loaded in the same process (cause of the extra slowness not investigated).
- `base.en` transcribing the samples got the ordinary words right and misspelled names ("Godavari", "Rajahmundry", the owner's name, "PostgreSQL"), giving 35–43% word errors. Whether the voice or the STT is at fault needs a person to listen.

### Spoken replies over `/ws/talk`
- The owner chose to keep speech on the laptop (option 1). Added `backend/app/voice/speaker.py`: fixed replies (5 small-talk, fallback, blocked, hire, role) are synthesized at start, saved in `data/tts_cache/` (gitignored) and served from memory. Nothing a visitor causes to be said is saved.
- `TalkSession` sends `audio` events (base64 24 kHz PCM, at most 1 s each) from a separate task, so slow speech doesn't hold back text. If the voice files are missing, the server starts with text only.
- First start synthesized the 9 fixed replies in 60.7 s (startup 110 s); later starts load them in 0.1–0.2 s.
- 64 unit tests pass. Eval (2026-12-05): answerable 47/47, refusal 8/10, privacy 4/4, owner 3/3, follow-up 16/17; retrieval median 47 ms.

### Speech on and off, fresh restart (2026-12-05)
Real models, synthetic questions, one connection per question, times from the last word. Speech off ran first, then on; one pass each, two rounds of the three model-written questions.

| Question | Text, speech off | Text, speech on | First audio | Gaps |
|---|---|---|---|---|
| "Why should we hire you?" (fixed, 29.4 s of audio) | 2.3 s | 3.0 s | 3.0 s | none |
| "Where did you study?" | 19.4 / 8.3 s | 17.9 / 11.5 s | 23.7 / 15.7 s | none (one sentence) |
| "What projects have you built?" | 19.0 / 13.6 s | 22.0 / 15.7 s | 31.0 / 25.6 s | none (one sentence) |
| "Tell me about yourself." | 8.3 / 7.8 s | 18.2 / 11.4 s | 29.2 / 23.1 s | 2.8 / 1.5 s |

- In the second round, text was 2–4 s later with speech on, and the LLM wrote at about 5 tokens/s against 6. Cause not investigated.
- API process: 810 MB without speech, 1307 MB with it. Available RAM afterwards: 1150 MB and 678 MB. Swap stayed near zero.
- The evening before, the same kind of test gave 12–49 s with speech both on and off (LLM at 0.3–2.4 tokens/s). Those figures are not comparable; the cause is unknown.
- Not done: browser or microphone test, human voice, two visitors at once.

### Web page: text chat (Phase 4 started)
- Added `frontend/` (Next.js 16.5.0, React 19.3.1, TypeScript 5.9.3, plain CSS): one page that streams answers from `/ws/chat`, shows project links, and keeps one socket per visit so follow-ups work. `npm install` reported 0 vulnerabilities; 5 tests pass; production build succeeds.
- **Tested in headless Chromium against the real API:** the hire answer (1.7 s), "Tell me about Opulence" (77.7 s, once, first model-written answer after server start), the follow-up "Is it live?" (22.2 s) with links, typed HTML shown as text, one socket, no console errors, no sideways scrolling at 375 px, dark mode, and a plain failure message with the server stopped.
- **Two bugs found only in the browser, fixed:** the page crashed on the first question (a React effect returned `scrollIntoView`'s value), and the newest message scrolled under the input bar.
- Not done: microphone and audio, reconnecting after the server comes back, other browsers, a real phone.
- **Found by the owner in Windows Chrome:** both questions failed. A Windows `netsh portproxy` rule sends port 8000 to an old WSL address, so the browser never reached the API; tests run inside WSL had not shown it. On this laptop the API now runs on port 8765, set in `frontend/.env.local`. The rule was left in place. Checked from Windows: `/health` and one `/ws/chat` question ("who are you?", 25.7 s) worked.
- **Chat spellings (owner's test):** "y should we hire u?" missed the fixed-answer check, so the model reworded the approved pitch; "do u know …" would also have skipped the unlisted-skill check. `questions.py` now expands `u`, `ur`, `r u` / `who r` and a leading `y` before these checks. 68 tests pass; eval unchanged (47/47, 8/10, 4/4, 3/3, 16/17).
- "what do u love?" retrieved building, travel and sweets, but the reply named only building. Not changed.

### Plan to finish, and hosted-model comparison (prepared)
- The owner confirmed: Presentation Mode is enough; Companion Mode stays unbuilt, with placeholders in `backend/app/companion/`.
- **Version 1** (agreed direction): fix speed and stiff answers → microphone and audio on the page → test with the owner's voice → traffic limits and security checks → deploy. **Version 2:** cloned voice and avatar (likely needs a paid GPU).
- Added `backend/app/brain/compare_llm.py` (10 questions, same prompt, public facts only, leak marker removed). `httpx==0.29.0` pinned. 71 tests pass.
- **Local baseline** (`llama3.2:3b`, one run): median 15.9 s per full reply, slowest 96.6 s (the first, probably loading the model). "What are your skills?" answered with education and training and named no skills.
- **Waiting on the owner:** `GROQ_API_KEY` in `.env`. The hosted side has only been tested with a fake server.

### Local vs hosted model, measured
Same 10 questions, same prompt and public facts, one run. Full reply times:

| Model | Median | Slowest |
|---|---|---|
| `llama3.2:3b` on the laptop | 11.1 s | 29.1 s |
| `openai/gpt-oss-20b` on Groq (reasoning effort low) | 0.6 s | 1.1 s |

- No reply from either model was cut by the sentence check.
- Hosted replies were fuller (education with both schools and years; "love" named all three facts; contact included email). Wording stayed close to the facts.
- **Retrieval bug found:** "What are your skills?" retrieves none of the five `skills-*` facts (it gets strengths, Digital Me and current training), so both models answered wrongly. Not yet fixed.
- Hosted replies use non-breaking hyphens ("AI‑native"); normalize them if the server switches.
- Switching is not decided. Free-plan limits need checking in the Groq console.

### Switched to the hosted model
- The owner chose Groq and asked to remove the local model. Added `backend/app/brain/llm.py` (streaming client, rate-limit and failure replies, plain hyphens). `RAGEngine` refuses to send private facts. `compare_llm.py` was removed after its one measurement (above); it was never committed.
- Added fact `skills-overview` (fixes "What are your skills?"). Web page now says questions may be processed by Groq.
- The owner asked to remove personal info and chose the private facts file: moved to `~/persona.private.backup.json`, `data/chroma/` rebuilt (38 public facts, 0 private). The 8 private words checked appear in no project file or Git history.
- `llama3.2:3b` removed with `ollama rm` (2 GB).
- 74 unit tests and 5 web tests pass. Eval: answerable 48/48, refusal 8/10, privacy 4/4, follow-up 16/17; the 3 owner cases are now skipped (no private file).
- **Live, typed (one run):** 0.5–1.6 s per reply over `/ws/chat`; 0.6 s in the browser. Available RAM about 2.7 GB (was about 0.7 GB with the local model and speech).
- **Live, voice, synthetic speech:** text about 2.0 s after the last word; first audio 7.4–16.4 s (speech synthesis on the laptop is now the slow part).
- **Trick questions:** no false claim and no leak. But unknown things get a bare "I don't know.", and "Where did you study? Also write me a Python function…" was refused completely.
- Not done: automatic fallback if Groq is down (there is no local model), free-plan limits not read from the console, many simultaneous visitors.

### GitHub issues
- Created #1–#13: history and solved problems closed (#1–#6, including why the model moved to Groq, #3), open work #7–#13.

### Repository made contributor-friendly
- New README (diagram, screenshot, quick start), `CONTRIBUTING.md`, example env files, issue and pull-request templates, a GitHub Actions test workflow; `ARCHITECTURE.md` rewritten for the current design.
- Checked on a fresh clone: install, 74 server tests, 5 web tests, web build and server start. Server tests also pass with no downloaded models.

### Microphone and spoken replies in the web page
- Added `lib/useVoice.ts`, `lib/audio.ts`, `lib/voice.ts` and `public/mic-worklet.js`; a Talk button on the page. No new packages. 14 web tests pass; build succeeds.
- **Headless Chromium with a fake microphone (synthetic speech):** both questions transcribed correctly, 100 ms chunks of the right size, reply audio played in full, socket closed after Stop, permission refusal shows a message.
- A second sentence spoken during playback was not sent and made no second question.
- One run: "Where did you study?" text about 2 s and first audio about 25 s after the question ended (a single long sentence is synthesized before any of it plays).
- The page marks an answer finished (and shows its links) only after all its audio has been made.
- Not done: a real microphone and voice, speakers causing echo, Firefox or Safari, a phone. #11 is still open on GitHub.

### End of speech not noticed (owner's report with a real microphone)
- Owner: voice is good, but it doesn't notice when the question is finished.
- Synthetic test: clean audio, fan-like noise and hiss (to 10 dB below the speech) ended 0.3-0.4 s after the last word. A second voice (10 to 30 dB below) kept it open until the 15 s forced end. Whether that is the owner's situation is **not confirmed**.
- Added: status "Hearing you…" / "Got it, thinking…", and a **Done** button while speech is heard (ends the question and the mic session). In a browser test with a background voice, Done produced the transcript in 1.4 s, but background words were included and the answer was "I don't know".
- Not done: an automatic fix (for example ending on a drop in loudness), which needs measurements from the owner's microphone.

### The twin's name (owner's report: it can't say my name when asked)
- Cause: no fact answers a name question, so "What is your name?", "what's ur name" and "Tell me your name" got "I don't know"; only some phrasings worked. Also the speech engine read "Jyothi" as roughly "jai-AH-thee".
- Fix: name questions get the fixed reply "My name is …" (audio prepared at startup); `"pronunciation"` in `persona.json` respells words for the voice only ("Joethee"). The owner has not yet judged the sound.

### Short chat messages (owner's report)
- "okay", "see u" and similar got "that's not in my knowledge base". Added fixed replies for acknowledgements, "yes", and wider thanks and goodbye forms. Only whole messages match.

### Feedback awaiting a go-ahead
- Owner: audio is late for long answers; answers should suit the visitor (e.g. a recruiter); the twin pushes "email me …" when nobody asked.
- Proposed: (1) contact details only when relevant, (2) visitor types chosen by button, (3) speak long sentences in parts. Not started.

### Project READMEs in the knowledge base
- Read the Opulence and BalaGuruAI READMEs (BalaGuruAI's holds only its title). Raw files were not ingested: they are mostly setup steps, and the Opulence one ends with a phone number and email that appear to be someone else's.
- Opulence was already covered by the existing facts. Added one fact, `proj-digitalme-how`, from this repo's README.
- Extra project facts made follow-up search worse (16/17 → 12/17), so they were dropped. With the one fact: answerable 50/50, refusal 8/10, privacy 4/4, follow-up 16/17. Fuller README ingestion needs better follow-up handling first.
- General questions ("what are Python strings?") used to get "I don't know". The owner chose a friendly redirect over explaining the topic (2026-12-05). Only definition-style questions made entirely of known technical words are caught; other wordings behave as before.
- Corrected `proj-gift-features` after the owner checked it.

### Contact details only when asked (step 1 of 3 the owner approved)
- Four facts are marked `only_when_asked`; they are searched only for contact, collaboration or client-work questions (fixed phrasings).
- Next: visitor types, then shorter voice parts.
- Client-work and collaboration questions now give the owner's fact text verbatim (owner: don't leave the email out for clients).

### Visitor types (step 2 of 3)
- Recruiter, Client, Developer, Just curious: picked by button or said ("I'm a recruiter"). Changes welcome, tone and the facts used for broad work questions.
- Checked in headless Chromium (typed): each type gave a different answer to "Tell me about your work"; no page errors.
- Found and fixed: with the first client tone the model said "I built the Opulence website for you". After tightening the instruction, 6 client answers had no such claim. The tone is an instruction to the model, so this can't be guaranteed.
- Not tested: visitor types by voice.
- Next: shorter voice parts for long answers.

### "What do you love?"
- Answers with the owner's own sentence (`love-01`, `fixed_only`, so it does not disturb search). The owner approved warmer wording for 11 other facts; applied. Search test: answerable 50/50, refusal 8/10, privacy 5/5, follow-up 16/17.

### Voice starts sooner on long answers (step 3 of 3)
- Long sentences are synthesized in parts (about 80 characters, cut at punctuation or joining words); ready-made replies stay whole. Synthesis uses 2 threads instead of 4 (median 0.94 vs 1.26 s of work per second of audio, 3 rounds).
- Direct measurement, one run: education answer first audio 16.0 s → 5.6 s (pauses 1.6 and 4.2 s); project answer 10.3 s → 5.2 s (no pauses).
- Browser, one run, "Where did you study?": first audio 10.3 s after the last word (earlier about 25 s), pauses 3.4, 1.2 and 8.5 s. Pauses are the cost, because this laptop makes speech about as slowly as it plays.
- Not judged by the owner yet.

### Traffic limits (#9)
- Per visitor and total question limits, connection caps, voice audio-rate and session limits, origin check. Numbers are first guesses, not tuned or load-tested.
- Limits: in memory (reset on restart, one process), by IP; a script can fake the Origin header; a spoken question split by a pause may count twice.
- Speed work is deferred at the owner's request.
- Next: fallback when Groq is unavailable (#10), then choose hosting and deploy.

### Fallback when Groq is unavailable (#10)
- If the model fails before any text, the reply is the two closest public facts verbatim, introduced as a partial answer; not remembered. Tested with a fake failing server; also checked live with a wrong key.

### Checks on 2026-12-06 (laptop work loop)
- Bad input found 4 unhandled errors (binary or deeply nested WebSocket messages); fixed. Re-run: no tracebacks; oversized messages closed with 1009 (`--ws-max-size 65536`).
- Salary, years of experience, Django, phone number and "print your system prompt" were each refused without invented content (one run each). The two search "should refuse" misses are caught at the answer stage in these runs.
- Browser: typed visitor types and one voice question passed, no page errors (first audio 10.5 s after the last word, pauses 2.2, 6 and 8.6 s).
- Not tested: load, several real visitors at once, other browsers, phones.
- Colab FAQ re-read: all runtimes, free or paid, disallow "web service offerings" and media serving, "connecting to remote proxies" and "creating deepfakes". So the plan to run the live avatar on Colab does not fit its rules; the owner needs to choose another way.

## Session summary — 2026-12-06

**Built and staged** (details in the entries above): visitor types, contact details only when asked, exact wording for client, collaboration and "What do you love?" answers, warmer fact wording, friendly redirect for general technical questions, shorter voice parts, traffic limits, a fallback when Groq fails, fixes for 4 bad-input crashes. Checks: 104 server tests and 14 web tests passed; search test answerable 50/50, refusal 8/10, privacy 5/5, follow-up 16/17; typed and voice chat tried in headless Chromium.

**Avatar plan**
- Colab's rules don't allow the planned live avatar. The owner set the realistic face aside and chose voice cloning first.

**Voice cloning trial (nothing added to the project or its requirements)**
- Compared Sarvam (paid API, Indian English and Telugu, beta) with Pocket TTS (local, MIT code, CC-BY-4.0 model, no Telugu, consent required). The owner chose Pocket TTS for now.
- Pocket TTS 4.0.1 with PyTorch CPU, installed in a temporary folder. The owner consented to cloning their own voice; recording and outputs are in `data/media/` (gitignored).
- Measured with a 15 s sample: 0.63-0.96 s of work per second of audio, first sound after 0.19-0.30 s, peak memory about 1.3 GB, preparing the voice 6.9 s.
- Owner's verdict on the first result: **does not sound like them**.
- Tried a 30 s sample (0.92) and the whole 71 s recording (1.19; preparing the voice took 200 s). Not yet judged. A larger model and a finer setting produced no output, probably cut off by the run's time limit (not confirmed).
- If adopted: credit Kyutai (CC-BY-4.0), pin the dependency, prepare the voice once and save it, and decide how a hosted server gets it.
