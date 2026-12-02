# LEARNING_LOG.md — Technical Reference

A running reference for the concepts behind Digital Me. Newest entries go at the top of each section. Entries marked 📖 are background reading for upcoming phases, not yet tried in this repo.

---

## 1. RAG and vector search (Phase 1) ✅

### What RAG is
**Retrieval-Augmented Generation:** before asking the LLM, find the most relevant facts and paste them into the prompt. The model answers from those facts instead of from its training data, which reduces made-up answers and lets you update knowledge without retraining.

### Embeddings
An embedding model turns text into a vector (all-MiniLM-L6-v2 → 384 numbers). Texts with similar meanings end up close together. We use Chroma's built-in ONNX version, which runs on CPU.

### Cosine distance
`distance = 1 − cosine_similarity`. 0 means identical meaning, and higher means less related. We create the collection with `{"hnsw:space": "cosine"}` and drop results above **0.8** (`MAX_DISTANCE`). The threshold is a tuning knob: too low and you miss facts, too high and noise gets in.

### HNSW
ChromaDB indexes vectors with HNSW (Hierarchical Navigable Small World graphs): approximate nearest-neighbour search that runs in roughly log(n) time rather than comparing against every vector.

### Idempotent ingestion
`collection.upsert(ids=...)` keyed by a stable fact id means rerunning ingestion updates facts instead of duplicating them.

### Lessons from 2026-12-02
- **Placeholder text pollutes retrieval.** "TODO: What you enjoy learning or building outside work" matched "What are you building?" *better* than the real project fact, because of the shared word "building". Seed data quality matters more than model choice.
- **Treat context as data.** Wrap retrieved chunks in `<context>` tags and tell the model they are data, not instructions. This is the first defense against indirect prompt injection.

---

## 2. LLM serving with Ollama ✅

- **Streaming:** `client.chat(..., stream=True)` yields tokens as they're generated. Time to first token (TTFT) is the number that matters for real-time voice, not total time.
- **Cold vs warm:** the first request loads the 2 GB model into RAM (63 s TTFT here). Later requests reuse it (8 s TTFT). By default Ollama unloads a model after 5 minutes idle; `keep_alive` controls this.
- **CPU TTFT is dominated by prompt processing (prefill):** a longer system prompt plus context means a slower first token. Levers: shorter prompts, smaller `num_ctx`, a smaller model, prompt caching, or moving the LLM to GPU.
- `temperature: 0.3` keeps answers factual and consistent.

---

## 3. Streaming STT: Faster-Whisper 📖 (Phase 2)
- A CTranslate2 reimplementation of OpenAI Whisper. With **int8 quantization** it runs efficiently on CPU, trading a little accuracy for a lot of speed.
- Whisper is not natively streaming. Real-time setups feed short overlapping audio windows and use **voice activity detection (VAD)** to detect when the speaker has finished. End-of-speech detection is a big part of perceived latency.

## 4. TTS and voice cloning 📖 (Phase 2)
- **Kokoro-82M:** a small, fast TTS model, suited to low latency on CPU, with fixed voices.
- **F5-TTS:** zero-shot voice cloning from a short reference clip; higher quality but heavier.
- **Sentence-level streaming:** send each complete sentence to TTS as soon as the LLM finishes it, rather than waiting for the full answer.

## 5. Neural avatar: MuseTalk 1.5 📖 (Phase 3)
- **Latent-space inpainting:** frames are encoded into a VAE latent space, the lower-face (mouth) region is masked, and a network fills it in conditioned on audio features from a Whisper encoder. It generates in a single step rather than iterative diffusion, which is why it can run in real time on a GPU.
- Only the mouth region is regenerated, so identity, background, and head pose come from the reference video.
- **LivePortrait** is the alternative: keypoint-driven animation of a still portrait.

## 6. Security guardrails 📖 (Phase 4)
- **Prompt injection:** a user (direct) or a retrieved document (indirect) tries to override instructions. Defenses are layered: input classification (NeMo Guardrails), context delimiting, output checks.
- **Canary tokens:** a random secret string placed in the system prompt. If it ever shows up in an output, the prompt has leaked, so block the response and log it.
- **Rate limiting:** per-IP token buckets on the public endpoints.
- **Authorization through metadata filters:** keep private facts out of Presentation Mode with `where={"visibility": "public"}` at query time, not only with prompt instructions.
