# JOURNEY.md — How Digital Me was built

The story of the project from the first commit: what was tried first, what happened, and why
each big decision was made. Numbers are measured ones, from the dated work log in
[PROJECT_STATE.md](PROJECT_STATE.md). Lessons in more depth are in [LEARNING_LOG.md](LEARNING_LOG.md),
and the closed [GitHub issues](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/issues?q=is%3Aissue)
hold the longer write-ups (#1 first design, #2 invented facts, #3 the move to Groq).

## The idea

A "digital twin": a page where anyone (a recruiter, a client, a developer, a curious visitor)
can ask about my projects, skills and studies, by typing or by voice, and get answers in the
first person from facts I have approved. The long-term goal is a twin that also looks like me
and speaks in my voice.

From the start there were three rules: **answer only from my facts** (never invent), **keep private
things private**, and **spend nothing** (free tools and free hosting only).

## Timeline at a glance

| Date | Stage | Biggest change |
|---|---|---|
| 2026-12-02 | Foundation | Local RAG brain with Ollama (`llama3.2:3b`), FastAPI, first facts and docs |
| 2026-12-03 | Making it honest | Hybrid search, a test set, safety checks, sentence-level fact check |
| 2026-12-04 | Memory and voice | Follow-up questions, fixed approved answers, speech-to-text, speech detection, text-to-speech |
| 2026-12-05 | Web page and Groq | Next.js page, **switch from the local model to Groq**, microphone in the page, visitor types, limits |
| 2026-12-06 | Checks and avatar plan | Bad-input fixes, avatar set aside (Colab rules), voice-cloning trial |
| 2026-12-09 | Hosting search | Hugging Face too costly, Oracle chosen (sign-up later failed) |
| 2026-12-14 | Resume and cloned voice | 48 facts from the resume, demo features, my cloned voice connected, Vercel chosen |
| 2026-12-15 | Polish and sharing | Search fixes from my browser test, clay design, chat over HTTP streaming, Vercel tried and dropped, laptop sharing link |

## 1. Foundation (2 December): everything on the laptop

**What I started with:** a local language model, `llama3.2:3b`, run by Ollama on my laptop (Intel
i5-1235U under WSL2, no GPU), with ChromaDB and the `all-MiniLM-L6-v2` embedding model for fact
search and FastAPI for the server.

**Why local first:** no paid APIs, and nothing leaves my machine. For a project holding facts about
a person, keeping everything local felt like the safe default.

**How it went:**
- The first smoke test worked, but the first word of a reply took **8.0 s** warm and 63 s cold.
- Profiling showed the slow part was the model *reading* the prompt (about 22 tokens per second),
  not writing. Keeping the system prompt identical on every request let Ollama reuse its cache:
  first word **8.0 s → 0.3–3.4 s**.
- **The model invented things**, including two made-up universities. Fixes: placeholder facts are
  never loaded, a question that matches no fact gets a fixed reply **without calling the model**
  (1–14 ms instead of 2–9 s plus an invented answer), a stricter relevance cutoff (0.8 → 0.7) and a
  lower temperature (0.3 → 0.1).
- **Privacy split:** 21 public facts from my resume, plus a separate private file (village, parents,
  phone). Private facts are filtered out *inside the database query*, not just by the prompt.
- **Staying in character:** "You are a digital twin of…" made the model say "I don't have personal
  experiences". Changing it to "You are Sai Jyothi… never say you are an AI" fixed that.

## 2. Making it honest (3 December)

- **Hybrid search:** meaning-based search alone missed questions that use exact words ("Do you know
  PostgreSQL?"). Adding BM25 keyword search and merging both rankings raised correct matches from
  **17 to 19 of 20**. A repeatable test set (`data/eval_questions.json`) was started so every later
  change could be measured instead of guessed.
- **Speed:** loading the embedding model once instead of per question: search **345 → 83 ms**.
- **No false skills:** "Do you know React Native?" used to get a confident yes. Questions naming a
  skill that no fact lists now get a fixed "I don't list that" reply.
- **Safety:** visitor input is cleaned (hidden characters, fake `<context>` tags), and a secret
  marker in the system prompt catches the model reciting its instructions.
- **Sentence check:** every sentence of a reply is compared with the facts; unsupported sentences
  are dropped before the visitor sees them. It stopped a badly made-up "Why should we hire you?".
- **Restarts were slow** because the secret marker changed every start, so the model re-read the
  whole prompt. Saving it: first word after a restart **19.8 → 8.4 s**.
- **Not only recruiters visit:** "hello" and "thank you" got "I don't know". Fixed replies for
  greetings, thanks and goodbyes were added.

## 3. Memory and voice (4 December)

- **How many facts per question (k):** measured k = 3, 2, 1. Fewer facts made the first word
  sooner but lost real content in 4 of 10 answers, and total time hardly changed. Decision: keep 3.
- **Follow-up questions:** "Tell me about Opulence" → "Is it live?" failed because "it" names
  nothing. A memory of the last 3 turns was added; a follow-up is searched again with the earlier
  question joined on. Follow-ups went from **9/16 to 16/17**.
- **The model rewrote my approved pitch** for "Why should we hire you?", the sentence check then
  dropped it all, and visitors got a fallback. Decision: hire and role questions get my approved
  text **word for word, without the model** (0.08 s).
- **Speech-to-text:** compared Faster-Whisper `tiny.en`, `base.en` and `small.en`. `small.en` was
  too slow (about 3 s); `base.en` (about 1 s) became the default.
- **End of speech:** a Silero voice detector decides when a question is finished. A real bug: the
  first version lost "ask" in "ask not"; loosening the start rule fixed it.
- **Voice endpoint and text-to-speech:** Kokoro-82M speaks the replies; fixed replies are
  synthesized once at start and cached.

## 4. The web page and the switch to Groq (5 December)

- **Web page** in Next.js, streaming answers. Two bugs appeared only in a real browser: a crash on
  the first question, and (found by me in Windows Chrome) every question failing because Windows
  forwarded port 8000 to an old address. The server moved to port **8765**.

### Why I moved from Ollama to Groq
The local model stayed the weak point:
- replies took **8–30 s** (one took 78 s in the page), and read like stored sentences;
- with speech running too, only about **0.7 GB** of RAM was free.

Same 10 questions, same prompt and facts:

| Model | Median full reply | Slowest |
|---|---|---|
| `llama3.2:3b` on the laptop | 11.1 s | 29.1 s |
| `openai/gpt-oss-20b` on Groq (free tier) | **0.6 s** | 1.1 s |

**Decision:** use Groq's free tier and remove the local model (`ollama rm`, 2 GB freed). Typed
replies dropped to **0.5–1.6 s**, and free RAM rose to about 2.7 GB.
**Trade-offs accepted:** questions and public facts now go to Groq (the page says so), private facts
are blocked from being sent *in code*, and the project depends on an outside service and its limits.
I also removed the private facts file from the project entirely (kept as a backup outside it).

### The rest of that day
- Microphone and spoken replies in the page; a **Done** button for when background noise keeps a
  question open.
- **Visitor types** (Recruiter, Client, Developer, Just curious) change the welcome, tone and which
  facts answer "tell me about your work".
- **Contact details only when asked**, so the twin doesn't push "email me" on everyone.
- Long sentences spoken in parts: first audio **16.0 → 5.6 s** on a long answer.
- **Traffic limits** (questions per visitor and in total, connection caps, an origin check) and a
  fallback when Groq fails (the two closest facts, word for word).

## 5. Checks and the avatar plan (6 December)

- A bad-input test found 4 crashes (odd WebSocket messages); fixed.
- **Avatar set aside:** the plan was to run the talking face on Google Colab, but Colab's rules
  forbid web services and deepfakes on every plan.
- **Voice cloning trial:** compared Sarvam (paid) with Pocket TTS by Kyutai (local, free). Chose
  Pocket TTS. My first verdict: "doesn't sound like me" (it later turned out I had been hearing the
  stock voice, not the clone).

## 6. Looking for free hosting (9 and 14 December)

| Option | Why not (or why) |
|---|---|
| Hugging Face Docker Spaces | Docker now needs a paid plan |
| Render / Koyeb / Google free plans | 0.5–1 GB of memory: too little for the speech models |
| Oracle Cloud Always Free | Chosen first (4 cores, 24 GB); a Dockerfile was written, but the account sign-up failed |
| Vercel (free) | Chosen on 14 December for the typed chat; tried on 15 December and dropped (see below) |

The Dockerfile and the Ollama code were removed in the 14 December clean-up.

## 7. Resume facts, demo features and my cloned voice (14 December)

- Facts went from 40 to **48**, written by hand from my resume (AI Varta, databases, deployment…).
- **Suggested questions** per visitor type, and **"Answered from: …"** under each answer.
- A 73-question visitor test through Groq found that asking quickly hits Groq's **per-minute** limit,
  and later that the free plan allows **100 requests a day** for this model.
- **My cloned voice connected:** Pocket TTS with a 15 s recording of me (with my consent). It needs
  about 0.7 s of computing per second of speech and about 1 GB of memory, so it runs on the laptop.

## 8. Polish and sharing (15 December)

**From my own browser test:**
- Every answer failed: the page pointed at port 8765 while the server ran on 8000.
- "Can you explain in simple terms?" jumped topics: it now counts as a follow-up.
- "The one good." pulled in my dream-home fact through the single word "good". A word match on a
  fact far in meaning now needs a *name* (React, LLMs) or two shared words.
- "So, we will start." got "I haven't shared that": conversation starters got friendly replies.
- "How can I contact you?" sometimes lost its whole answer to the sentence check: contact
  questions now get my approved contact text word for word (email, LinkedIn, GitHub).

**Design:** the page was restyled in claymorphism (soft pastel clay cards and shadows) with small
cartoon clay pictures (laptop, graduation cap, rocket, robot…) beside each answer by topic. Dark
mode is black.

**Hosting, measured:** typed chat peaked at 760 MB (all from embedding 65 facts at once at start);
embedding 8 at a time: 375 MB. Speech adds about 330 MB and my cloned voice about 1 GB more.
- Render's free plan (512 MB) could only fit the typed chat.
- Vercel's free plan (2 GB) fits the typed chat, but not PyTorch (776 MB) and the 1.1 GB voice model
  under its 500 MB package limit. So **the cloned voice can't be hosted for free**.
- **Decision:** share a link from my laptop through a free **Cloudflare quick tunnel** (everything
  works, voice included, but only while the laptop is on, and the link changes each start). The
  Vercel setup stays prepared for an always-on typed demo for the resume.

**WebSockets or HTTP streaming?** AI chatbots usually stream replies over HTTP (Server-Sent
Events); WebSockets suit two-way, continuous traffic such as voice. On Vercel a WebSocket is cut
after 5 minutes and the server's memory of the conversation was lost with it.
**Decision:** typed chat moved to **HTTP streaming**, and voice keeps its **WebSocket**. The typed
chat's memory now travels with the page as a **signed token** (the server signs it, so a visitor
can't edit it, and facts are looked up again by id), so follow-ups work on any server instance.
The clean-up removed the duplicate synchronous answer path and merged the answer code that chat
and voice had each copied.

### Trying Vercel, and why I dropped it
I deployed on Vercel's free plan as one project (the page and the server together). The page loaded,
but every question failed. Vercel's logs showed why: the server's packages (about 380 MB, mostly
ChromaDB and the large libraries it brings along) were installed onto a temporary disk of about
500 MB at every start, and downloading the 79 MB search model then filled it: `No space left on
device`. It worked on my laptop because the laptop has gigabytes free.

Replacing ChromaDB with a small search of our own (65 facts fit in about 100 KB of memory) would have
fixed it, but the hosted twin would still have had no voice. **Decision:** remove the Vercel project
and its code, and share the full twin, voice included, from my laptop through a Cloudflare tunnel.

## Decisions and why

| Decision | Why |
|---|---|
| Local model first (Ollama) | Free and private |
| Then Groq (`openai/gpt-oss-20b`) | 11.1 s → 0.6 s median reply, better answers, RAM freed for speech |
| Only public facts go to Groq | Privacy rule, enforced in code |
| Hybrid search (vectors + BM25) | Exact words like "PostgreSQL" were missed by meaning alone (17 → 19 of 20) |
| Approved answers verbatim (hire, role, client work, contact) | The model reworded them and the fact check then dropped them |
| k = 3 facts per question | Fewer lost content without saving total time |
| Speech on the laptop | Free; hosted options were paid or too small |
| Companion (private) mode set aside | Public mode is enough for now |
| Cloned voice with Pocket TTS | Free and local; Sarvam was paid |
| Laptop + Cloudflare tunnel to share | The only free way to include the cloned voice; Vercel's free disk was too small even for typed chat |
| HTTP streaming for chat, WebSocket for voice | Each fits its traffic; chat memory survives hosting limits |

## What I learned (short version)

- **Measure before and after.** Several "obvious" fixes (fewer facts, more facts) made things worse
  when measured.
- **Small local models invent things.** Code-level gates (no facts → no model call) and a sentence
  check helped more than prompt wording.
- **A rule that triggers on "nothing found" weakens as the knowledge base grows** (more facts made
  follow-ups worse until the rule changed).
- **One shared word is weak evidence**; names are strong evidence.
- **Free tiers shape the design:** Groq's 100 requests a day, Vercel's 500 MB and 5 minutes,
  Render's 512 MB.
- **Test in the real browser and on the real machine:** the Windows port forward and the page crash
  only showed up there.

## Where it stands

- Works on the laptop: typed and voice chat, my cloned voice, visitor types, clay design.
- Shared from the laptop through a Cloudflare tunnel (works while the laptop is on; the link changes each start).
- Open: an always-on link, a fact saying Opulence is live (so "Is it live?" can answer), the avatar,
  and Groq's daily limit for many visitors. Details in [PROJECT_STATE.md](PROJECT_STATE.md).
