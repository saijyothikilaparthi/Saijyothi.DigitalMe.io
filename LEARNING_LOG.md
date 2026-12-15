# LEARNING_LOG.md — Technical Reference

A running reference for the concepts behind Digital Me. Newest entries go at the top of each section. Entries marked 📖 are background reading for upcoming phases, not yet tried in this repo.

---

## 1. RAG and vector search (Phase 1) ✅

### What RAG is
**Retrieval-Augmented Generation:** before asking the LLM, find the most relevant facts and paste them into the prompt. The model answers from those facts instead of from its training data, which reduces made-up answers and lets you update knowledge without retraining.

### Embeddings
An embedding model turns text into a vector (all-MiniLM-L6-v2 → 384 numbers). Texts with similar meanings end up close together. We use Chroma's built-in ONNX version, which runs on CPU.

### Cosine distance
`distance = 1 − cosine_similarity`. 0 means identical meaning, and higher means less related. We create the collection with `{"hnsw:space": "cosine"}` and drop results above **0.7** (`MAX_DISTANCE`) unless keyword search matches them. The threshold is a tuning knob: too low and you miss facts, too high and noise gets in.

### Hybrid search (2026-12-03)
- **BM25** scores exact word overlap, weighting rare words more. It catches proper nouns ("React") that embeddings score poorly.
- **Reciprocal rank fusion** merges two rankings by position (`1/(60+rank)`), so BM25 scores and cosine distances never need a common scale.
- **Fusion ranks; it doesn't gate.** An RRF score says nothing about relevance, so each fact must still qualify by distance or keyword before ranking.
- Keyword matching only adds facts. It can't remove vector false positives.
- **Good retrieval doesn't stop overclaiming:** given a React.js fact, llama3.2:3b says it knows React Native.
- Chroma's default embedding function was much slower per call than one reused `ONNXMiniLM_L6_V2` instance (232 ms vs 42 ms). Holding one instance and passing `embeddings` / `query_embeddings` cut median retrieval from 345 ms to 83 ms with identical results.

### Stopping false claims (2026-12-03)
- A prompt rule ("do not add tools that are not written there") did not stop llama3.2:3b claiming React Native from a React.js fact. A code check that the named skill is written in a fact does.
- The check matches whole word sequences, so "React" matches "React.js" but "React Native" doesn't. Spelling variants need aliases ("Postgres" → "PostgreSQL").

### HNSW
ChromaDB indexes vectors with HNSW (Hierarchical Navigable Small World graphs): approximate nearest-neighbour search that runs in roughly log(n) time rather than comparing against every vector.

### Idempotent ingestion
`collection.upsert(ids=...)` keyed by a stable fact id means rerunning ingestion updates facts instead of duplicating them.

### Real persona data (2026-12-02)
- **Privacy belongs in the query, not the prompt.** Private facts are filtered with a Chroma `where` clause, so they never enter the prompt in public mode. Test: "What is your mother's name?" finds nothing publicly but finds `family-parents` with `include_private=True`.
- **Retrieval eval on 17 questions with real facts:** 14 correct first time. Two misses came from fact wording and were fixed by rephrasing facts in question-like language (contact went from no match to 0.64). One miss remains: **"Do you know React?" → 0.82.** Short proper-noun queries embed poorly with MiniLM. The fix is **hybrid search** (BM25/keyword plus vectors), planned for Task 3.
- **Persona framing matters for small models.** "You are the digital twin of X" made llama3.2:3b answer "I don't have personal experiences like drawing… I'm designed to process text", even with the drawing fact in context. Changing it to "You are X… the facts are true facts about you… never say you are an AI", plus one example Q&A, fixed this and also stopped it dropping items from lists (it went from naming 1 of 4 AI tools to all 4).

### Grounding gate and distance threshold (2026-12-02, Task 2)
- **Small models don't reliably obey "say you don't know".** With no facts in context, llama3.2:3b invented a university twice (with two different names). The prompt rule alone wasn't enough, so the fix is in **code**: if retrieval returns nothing, skip the LLM and return a fixed reply (`NO_CONTEXT_REPLY`). Rule of thumb: **enforce in code anything that must be guaranteed; use prompts for style.**
- **Choosing the cutoff:** on the test facts, the true matches scored 0.32 / 0.64 / 0.68 and the false match ("Where did you study?" → skills fact) scored 0.74. 0.8 let the false match through, which led to an invented answer, and 0.6 dropped real matches. **0.7** is provisional. Retune it with a small labelled question set once real facts exist (Task 3).
- **Placeholder facts are now skipped at ingestion,** because the model read `TODO: Degree, institution, year.` as an invitation to fill in the blanks.
- **Still open:** with the right fact in context, the 3B model still embellishes (it added "JavaScript" and "Rust" to a fact listing only Python and C). Lowering temperature from 0.3 to 0.1 and adding a "don't add details" rule reduced this but didn't eliminate it.

### Lessons from 2026-12-02 (Task 1)
- **Placeholder text pollutes retrieval.** "TODO: What you enjoy learning or building outside work" matched "What are you building?" *better* than the real project fact, because of the shared word "building". Seed data quality matters more than model choice.
- **Treat context as data.** Wrap retrieved chunks in `<context>` tags and tell the model they are data, not instructions. This is the first defense against indirect prompt injection.

---

## 2. LLM serving with Ollama ✅

### Profiling results (2026-12-02): where the 8 s went
Ollama's final stream chunk reports `load_duration`, `prompt_eval_count/duration` (prefill) and `eval_count/duration` (decode). Measured on an i5-1235U with 3.8 GB of RAM in WSL:
| Phase | Measured |
|---|---|
| Model load (cold) | 34–39 s |
| Prefill | about 22 tokens/s (207-token prompt took 9.3 s) |
| Decode | 3.5–6 tokens/s |
| Same prompt again (prefix cache hit) | 0.35 s TTFT |

Takeaways:
- **Prefix caching:** Ollama reuses the processed tokens of a repeated prompt start. Keep everything static (persona, rules) at the start of the prompt and put changing parts (retrieved context, question) last. Moving context out of the system message into the user message cut warm TTFT from about 8 s to 0.3–3.4 s.
- **Changing `num_ctx` (or similar options) reloads the model.** Define options once (`LLM_OPTIONS`) and never vary them per request.
- **Warm up at startup** (`awarmup()`) so the first user doesn't pay the 40 s load.
- **Async servers:** blocking calls (Chroma, the sync Ollama client) inside `async def` routes freeze every connection. Use `asyncio.to_thread` or an async client.

- **Streaming:** `client.chat(..., stream=True)` yields tokens as they're generated. Time to first token (TTFT) is the number that matters for real-time voice, not total time.
- **Cold vs warm:** the first request loads the 2 GB model into RAM (63 s TTFT here). Later requests reuse it (8 s TTFT). By default Ollama unloads a model after 5 minutes idle; `keep_alive` controls this.
- **CPU TTFT is dominated by prompt processing (prefill):** a longer system prompt plus context means a slower first token. Levers: shorter prompts, smaller `num_ctx`, a smaller model, prompt caching, or moving the LLM to GPU.
- `temperature: 0.3` keeps answers factual and consistent.

---

- **Ollama's default thread count (6 here, the physical cores WSL reports) was fastest.** 4 threads: first token 4.41 s; 6: 3.02 s; 8: 3.78 s; 12: 3.36 s and writing halved (6.8 → 3.2 tok/s), because the extra threads land on hyperthreads and efficiency cores. Not swapping mattered more: the same questions took 5.1 s to the first token when WSL had 3.8 GB and was in swap.

- **A React effect must return nothing or a cleanup function.** `useEffect(() => el.scrollIntoView(), [x])` crashed in a recent Chromium, where `scrollIntoView` returns a value. Type check, build and unit tests all passed; only a real browser showed it.

- **Stop a voice assistant hearing itself:** besides the browser's echo cancellation, send silence (not nothing) while the reply plays, so the server's pause timing keeps running. A test of this needs sound arriving *during* playback; with a silent fake microphone it passes without proving anything.

## 3. Streaming STT: Faster-Whisper 🚧 (Phase 2)
- **Synthesize known replies once.** Where speech synthesis is as slow as playback, audio made at startup is the only way a reply starts at once. Cache only replies whose wording you control, so visitors can't fill the disk.
- **Check a host's terms before designing around it.** Colab's FAQ restricts proxies and web services, which the tunnel-to-Colab avatar design had assumed were fine.
- **Benchmark models together, not only alone.** Kokoro ran slightly faster than playback by itself, but 1.1–4.2x slower than playback while Ollama was generating, and Ollama slowed too: both want the same CPU cores.
- **Rejoining a split question:** answer at once and cancel if the speaker resumes, rather than waiting longer before every answer. The catch: half a question often matches nothing, so its "I don't know" is ready instantly and is sent before the rest arrives. Hold reply text until the join window closes; slow replies pay nothing.
- **Cancelling an asyncio task stops the Ollama request** (the stream's HTTP connection closes), but not a thread started with `asyncio.to_thread`. So transcriptions run as their own tasks and are waited on with `asyncio.wait`, which doesn't cancel them; cancelling them would release the STT lock while the thread still ran.
- A CTranslate2 reimplementation of OpenAI Whisper. With **int8 quantization** it runs efficiently on CPU, trading a little accuracy for a lot of speed.
- Whisper is not natively streaming. Real-time setups feed short overlapping audio windows and use **voice activity detection (VAD)** to detect when the speaker has finished. End-of-speech detection is a big part of perceived latency.
- **Whisper's cost is almost fixed per call.** The encoder always processes a 30-second window (shorter audio is padded), so a 3.2 s question took 85–90% as long as an 11 s clip (`tiny.en` 533 vs 609 ms, `base.en` 872 vs 1030 ms). Re-running Whisper for partial transcripts while someone talks costs that full price each time.
- **More CPU threads didn't help:** on the i5-1235U, 2–6 threads were about equal and 8–12 were slower (`base.en` 930 ms at 4 threads, 1293 ms at 12). The efficiency cores and memory bandwidth are the limit.
- **A clean test clip doesn't separate the models:** `tiny.en`, `base.en` and `small.en` all transcribed the JFK sample word-perfectly. Accented, casual questions are what will separate them.
- **faster-whisper's Silero wrapper can't stream:** it resets the model's memory on every call. For 32 ms frames, call the bundled ONNX model directly and carry `h`, `c` and the last 64 samples between frames.
- **Speech scores wobble, so the start needs two thresholds as well as the end.** JFK's "ask" scored 0.38–0.61 frame to frame; requiring 0.5 on 8 frames in a row never fired, the start landed on "not", and "ask" fell outside the 300 ms pre-roll. Opening at 0.5 and staying open down to 0.35 kept it.
- **The silence length trades speed for cutting people off.** At 500 ms the 11 s JFK clip split into 4 utterances at its dramatic pauses; at 800 ms, 3. Each extra 100 ms waited adds 100 ms to every reply.
- **PyAV 19 broke `faster_whisper.decode_audio`** (`metadata_errors` argument removed). Live audio arrives as raw PCM, so decoding files only matters for tests; ffmpeg does it instead.

## 4. TTS and voice cloning 📖 (Phase 2)
- **Kokoro-82M:** a small, fast TTS model, suited to low latency on CPU, with fixed voices.
- **F5-TTS:** zero-shot voice cloning from a short reference clip; higher quality but heavier.
- **Sentence-level streaming:** send each complete sentence to TTS as soon as the LLM finishes it, rather than waiting for the full answer.

## 5. Neural avatar: MuseTalk 1.5 📖 (Phase 3)
- **Latent-space inpainting:** frames are encoded into a VAE latent space, the lower-face (mouth) region is masked, and a network fills it in conditioned on audio features from a Whisper encoder. It generates in a single step rather than iterative diffusion, which is why it can run in real time on a GPU.
- Only the mouth region is regenerated, so identity, background, and head pose come from the reference video.
- **LivePortrait** is the alternative: keypoint-driven animation of a still portrait.

## 6. Security guardrails (input cleaning and canary ✅, the rest 📖 Phase 4)
- **Streaming breaks naive output filters:** a secret can arrive split across tokens. Hold back only the tail that could be its beginning, so normal text is not delayed.
- **Delimiters can be forged:** a visitor can type `</context>`, so strip the tags from input. Strip invisible characters first, and repeat tag removal until nothing changes.
- **Check output in code when a small model embellishes:** counting words that aren't in the retrieved facts separated a made-up reply (about 20 new words) from faithful ones (0–3). It can't judge meaning.
- **Leave the question out of the sources,** or a planted claim can be confirmed by repeating it.
- **Anything that changes at the start of a prompt defeats prefix caching.** A per-process random canary there cost about 11 s after every restart; saving it fixed that.
- **Canaries are narrow:** they detect exact copying, not paraphrase. The real protection for private data is never putting it in the prompt.
- **Prompt injection:** a user (direct) or a retrieved document (indirect) tries to override instructions. Defenses are layered: input classification (NeMo Guardrails), context delimiting, output checks.
- **Canary tokens:** a random secret string placed in the system prompt. If it ever shows up in an output, the prompt has leaked, so block the response and log it.
- **Rate limiting:** per-IP token buckets on the public endpoints.
- **Authorization through metadata filters:** keep private facts out of Presentation Mode with `where={"visibility": "public"}` at query time, not only with prompt instructions.

## 7. Conversation memory (L1) ✅ (2026-12-04)
- **Follow-ups name nothing.** "Is it live?" retrieves no fact on its own (9/16 follow-up cases passed before memory). Joining the previous question fixes most of them, but joining *always* drags the old topic into unrelated questions ("How much do you charge?" picked up Digital Me). So the join only happens when the question alone finds nothing **and** refers back (it, that, else, "and…").
- **Chains of follow-ups:** after "Tell me about Opulence" → "What tech did you use for it?", the question "Is it live?" joined to the *last* question still named nothing. Try each earlier question, newest first.
- **History is cheap when the prefix stays identical.** Earlier turns are resent exactly as they were (same facts, the filtered reply), so Ollama's cache covers them; prompt reading grew by a median of about 0.7 s even though the prompt doubled (400 → 950 tokens). Cache reuse is per Ollama slot, so several visitors at once would push each other's conversations out.
- **More facts in view weakens the word-overlap check.** "What was your CGPA there?" got "SSC… with 96.1 percent": 96.1 is the Intermediate score, and it passed because the number appears in a remembered fact.
- **Fewer facts per question (k) is not a free speed-up.** k=3 → 2 brought the first token from 5.1 to 4.0 s (median) but lost content in 4 of 10 answers; total time didn't drop, because writing the reply costs more than reading the facts.
- **`pkill -f` matches its own shell** when the pattern is in the same command line, and kills the script running it.
- **A small model rewrites a pitch in its own words.** Asked "Why should we hire you?", llama3.2:3b replaced the approved text with "great fit… methodical… complex issues"; the word-overlap check then dropped all of it. Where the owner has approved exact wording, recognise the question and send the text verbatim: faster (0.08 s) and nothing invented. Vector distance was not a safe trigger: an unrelated question scored as close as real ones.

## 2026-12-14: more facts made follow-ups worse
A follow-up such as "Is it live?" was only joined with the earlier question when it matched *nothing*. Each new fact made a weak accidental match more likely ("Is it live?" matched a speech fact), and then the earlier question was never used: follow-ups fell from 15/18 to 12/18 after 13 facts were added. Fix: also retry when the best match is weak (distance > 0.35), keep going back through earlier questions, and take the closest joined result. Result 17/18. Lesson: a rule that triggers on "nothing found" gets weaker as the knowledge base grows.

## 2026-12-14: Groq's free limit is per day
`openai/gpt-oss-20b` on Groq's free plan allowed **100 requests per day** for this account (HTTP 429, "requests per day (RPD): Limit 100"). Fast test runs used it up; the twin then gave its fallback answers. Test search without the model where possible, and keep model runs small.

## 2026-12-15: one shared word is weak evidence
BM25 let a fact in on a single shared word, whatever its meaning distance: "The one good." matched "build a good home" (distance 0.91). A distance limit on keyword matches alone had no safe cut-off (good matches went up to 0.86, bad ones started at 0.91). What separates them is the word: good keyword matches are names (React, LLMs, WhatsApp), which facts write with capitals or digits. So a far keyword match now needs a name or two shared words.

## 2026-12-15: HTTP streaming for chat, WebSocket for voice
AI chat is one question → one streamed reply, which plain HTTP (Server-Sent Events) does well and every host and proxy supports. WebSockets suit traffic that flows both ways at once, like a microphone stream with replies coming back. On a serverless host the difference matters: Vercel cuts a WebSocket after 5 minutes and a reconnect may reach another instance, so memory kept in the server's RAM is lost. Moving the memory into a signed token that the page sends back keeps follow-ups working anywhere. The signature matters: memory sent by the browser is otherwise editable, and the earlier turns go into the prompt.

## 2026-12-15: a free serverless host's disk is part of the budget
On Vercel's free plan, a Python function whose packages are too big to ship is given them at start-up, installed into the same small temporary disk (about 500 MB) that the app writes to. ChromaDB alone brings about 380 MB of packages (Kubernetes, gRPC, OpenTelemetry clients) that a 65-fact search never uses, so the 79 MB model download ran out of space. Lesson: measure installed package size and every runtime download against the host's disk, not only memory, and read the host's runtime logs before guessing.
