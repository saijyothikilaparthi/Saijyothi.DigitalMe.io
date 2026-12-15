# SETUP_GUIDE.md — Digital Me

Tested on: Windows WSL2 (Linux 6.18), Python 3.12.3, uv, Node 22, CPU only. Commands run from the repo root.

## 1. Brain ✅

### 1.1 Language model (Groq)
Create a free API key at console.groq.com and put it in `.env` in the repo root (gitignored; never paste it into a chat):
```bash
cp .env.example .env      # then add your key after GROQ_API_KEY=
```
`GROQ_MODEL` overrides the model (default `openai/gpt-oss-20b`). If the key expires or the free limit is reached, visitors get a "try again" reply. The free plan for this model allows **100 requests a day** on the owner's account, so keep test runs that call the model small. The server won't start without a key; search and its eval work without one.

### 1.2 Python environment
```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-voice.txt
.venv/bin/python -c "import fastapi, uvicorn, chromadb, pydantic; print('ok')"
```

### 1.3 Smoke test the RAG brain
```bash
.venv/bin/python -m backend.app.brain.rag_engine "What skills do you have?"
```
- The **first run** downloads Chroma's embedding model (all-MiniLM-L6-v2, 79 MB) to `~/.cache/chroma/`. On a slow connection this took about 10 minutes. It only happens once.
- Expected output: the number of facts ingested, the retrieved facts with their distances, a streamed answer, and timings.
- To rebuild the vector store from scratch: `rm -rf data/chroma` and run the smoke test again.

### 1.4 Retrieval eval
```bash
.venv/bin/python -m backend.app.brain.eval_retrieval -v
```
Checks which facts each question in `data/eval_questions.json` retrieves, without calling the LLM. It exits 1 if any case fails. Run it after editing facts or retrieval code.

### 1.5 Unit tests
```bash
.venv/bin/python -m unittest discover -s backend/tests -t .
```
The leak-detection marker is generated once and saved to `data/.canary` (gitignored), so it stays the same across restarts; nothing to configure. Delete the file to get a new one, or export `CANARY_TOKEN` to override it (a `.env` file is not read automatically).

### 1.6 Edit your persona
- **Public facts** go in `data/persona.json`. This file is committed to the public repo, so only put things here that anyone may read.
- **Private facts** (family, exact address, anything personal) go in `data/persona.private.json`. It's gitignored, so it isn't in a fresh clone and you need to recreate it on a new machine. Format:
  ```json
  {"core_facts": [{"id": "family-parents", "category": "family", "text": "My mother's name is ..."}]}
  ```
- **Writing facts that retrieve well:** one topic per fact, first person, and use the words people actually ask with ("You can contact me on LinkedIn at…" matches "How can I contact you?" better than "My LinkedIn is…").
- **Watch for keyword clashes:** a distinctive word can pull a fact into unrelated questions ("live on Render" matched "Is it live?"; "end-user experience" matched "work experience"). Run the retrieval eval after every edit.
- `hire-01` and `role-01` are given verbatim for hire and role questions, so edit their text exactly as you want it said.
- A fact may carry `"links": [{"label": "...", "url": "..."}]`. They are returned beside the answer whenever that fact is retrieved.
- Rerun the smoke test or restart the API after editing. Ingestion updates facts by id and removes deleted ones, so it's safe to run repeatedly.

## 2. API server ✅ (verified 2026-12-02)
```bash
.venv/bin/uvicorn backend.app.main:app --port 8000 --ws-max-size 65536
```
Startup loads the search and speech models (the first start downloads them). Wait for `Application startup complete`.

```bash
curl localhost:8000/health
curl -N localhost:8000/chat -H 'content-type: application/json' -d '{"question":"What skills do you have?"}'
```
`/chat` streams Server-Sent Events (`data: {...}` lines: sources, tokens, topics, done); `-N` shows them as they arrive. Interactive docs: http://localhost:8000/docs

Follow-ups: the `done` event carries a `memory` token; send it back as `"memory"` with the next question (`"Is it live?"`). The server signs it, so an edited token is ignored. The web page does this for you.

To stop a background server, don't use `pkill -f "uvicorn ..."` from a script whose own command line contains that text: it kills the script's shell too. Stop it with Ctrl+C or by its process id.

Voice test: `/ws/talk` takes 16 kHz mono 16-bit PCM. This speaks a question with ffmpeg's built-in synthetic voice and streams it:
```bash
ffmpeg -y -loglevel error -f lavfi -i "flite=text='Where did you study?':voice=slt" -ar 16000 -ac 1 -f s16le /tmp/q.pcm
.venv/bin/python -c "
import asyncio, json, websockets
async def main():
    async with websockets.connect('ws://localhost:8000/ws/talk') as ws:
        pcm = open('/tmp/q.pcm', 'rb').read()
        for i in range(0, len(pcm), 3200):
            await ws.send(pcm[i:i+3200])
        await ws.send(json.dumps({'type': 'stop'}))
        while (m := json.loads(await ws.recv()))['type'] != 'idle':
            print(m)
asyncio.run(main())"
```
Server start also loads the STT model (downloaded on first use, see 3.1).

Facts whose text starts with `TODO` are **not** loaded. With only placeholders, `/health` shows `"facts": 0` and every answer is the "I don't have that in my knowledge base yet" fallback. That's expected.

## 3. Speech: STT and TTS (Phase 2)
### 3.1 STT benchmark 🚧 (verified 2026-12-04)
Faster-Whisper is in `requirements.txt`. `ffmpeg` must be installed (`sudo apt install ffmpeg`): the benchmark uses it to decode audio files.
```bash
.venv/bin/python -m backend.app.voice.stt path/to/clip.wav --models tiny.en base.en --runs 5 --reference "expected words"
```
- The first run of each model downloads it from Hugging Face to `~/.cache/huggingface/` (`tiny.en` 75 MB, `base.en` 141 MB, `small.en` 464 MB).
- `STT_MODEL` sets the default model (`base.en`).
- Don't upgrade or downgrade `av` on its own: `faster_whisper.decode_audio` fails with PyAV 19 (`unexpected keyword argument 'metadata_errors'`), which is why the benchmark decodes with ffmpeg.

End-of-speech detection on a file, streamed in 100 ms chunks like a browser would send (uses the Silero model bundled with faster-whisper; nothing to download):
```bash
.venv/bin/python -m backend.app.voice.vad path/to/clip.wav --transcribe --end-silence-ms 500
```
It prints when each utterance starts and ends, and with `--transcribe` the text and STT time.

### 3.2 TTS 🚧 (verified 2026-12-04)
`kokoro-onnx` is in `requirements.txt`. Download the model files once (about 115 MB):
```bash
mkdir -p ~/.cache/kokoro && cd ~/.cache/kokoro
B=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
curl -fLO $B/kokoro-v1.0.int8.onnx -O $B/voices-v1.0.bin
cd -
.venv/bin/python -m backend.app.voice.tts "Hello there." --out hello.wav --voice af_heart
```
- Optional settings: `TTS_MODEL_DIR`, `TTS_MODEL` (`kokoro-v1.0.onnx` is the 326 MB full-precision file), `TTS_VOICE` (default `af_heart`).
- The API server speaks if these files are present, and otherwise answers in text only. The first start also synthesizes the fixed replies (about a minute) into `data/tts_cache/`; they are remade when their wording, the voice or the model changes.
- Pronunciation uses `phonemizer` (GPL-3) with eSpeak NG.

### 3.3 Cloned voice (optional, verified 2026-12-14)
The twin speaks in the owner's own voice when Pocket TTS (Kyutai) is installed and a prepared voice exists; otherwise it uses Kokoro. Only clone a voice with that person's consent.
```bash
uv pip install --python .venv/bin/python -r requirements-cloned-voice.txt --index-strategy unsafe-best-match
# once, from a clean 15 s recording (the model, about 1.1 GB, downloads on first use):
.venv/bin/python -m backend.app.voice.cloned_tts prepare data/media/voice_clip_original.wav
.venv/bin/python -m backend.app.voice.cloned_tts say "Hello there." --out hello.wav
```
- The voice is saved to `data/media/my_voice.safetensors` (gitignored; `CLONED_VOICE_FILE` overrides). Preparing took 11.5 s; loading it at start takes about 4 s.
- `TTS_ENGINE=kokoro` forces the stock voice. Respellings for the cloned voice go in `"pronunciation_cloned"` in `data/persona.json` (Kokoro's `"pronunciation"` is not used for it).
- Speed on the owner's i5-1235U: 0.66-0.72 s of work per second of speech with 2 threads; peak memory about 1 GB.
- Licences: Pocket TTS code MIT, model weights CC-BY-4.0 (credit Kyutai).

**Names said wrongly:** add them to `"pronunciation"` in `data/persona.json`, for example `{"Jyothi": "Joethee"}`, and restart the server. Only the audio changes, not the text.

**Contact details:** a fact with `"only_when_asked": true` is used only when someone asks about contact, collaboration or client work. Questions that ask how to get in touch get the text of `contact-all` word for word (no model call), so edit that fact to change the reply.

**Visitor types:** `"audiences"` in `data/persona.json` holds each type's welcome, tone and the fact ids that answer "tell me about your work". If you use this project for yourself, change these too.

**Traffic limits:** the numbers are the defaults in `backend/app/guardrails/limits.py`. If the page is served from anywhere other than `localhost:3000`, set `ALLOWED_ORIGINS` (comma-separated, e.g. `https://your-site.example`) before starting the server. Behind a proxy, add `--proxy-headers --forwarded-allow-ips <proxy address>`, or all visitors share one limit. When deploying, also pass `--ws-max-size 65536`.

## 4. Avatar 📐
Not built. Where it will run is undecided; see the GitHub issues.

## 5. Frontend 🚧 (Phase 4, verified 2026-12-05)
Needs Node 22 (tested with 22.23.1). Start the API server (section 2), then:
```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
npm test           # event handling
npm run build && npm start   # production build
```
**Voice:** press Talk and allow the microphone. Browsers allow it only on `localhost` or an `https` page. Headphones are recommended. Use a quiet room: other voices (people, TV) keep a question open; press **Done** to end it. Typed and spoken chat keep separate follow-up memory.

`NEXT_PUBLIC_BRAIN_URL` sets the API address (default `ws://localhost:8000`). It is fixed at build time. A page served over HTTPS needs a `wss://` address.

## 6. Share a link from the laptop (Cloudflare quick tunnel) 🚧 (prepared 2026-12-15)
Everything runs on the laptop, voice included; Cloudflare gives it a public `https://….trycloudflare.com` address. No account is needed. The link works only while the laptop, the server and the tunnel are running, and **it changes every time the tunnel starts**.

Once: install `cloudflared` (official build, no sudo):
```bash
mkdir -p ~/.local/bin
curl -fsSL -o ~/.local/bin/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x ~/.local/bin/cloudflared
```
Each time (three terminals, from the repo root):
```bash
cd frontend && npm run build:share && cd ..       # 1. page as plain files in frontend/out (again after page changes)
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --ws-max-size 65536   # 2. server: also serves the page
~/.local/bin/cloudflared tunnel --url http://localhost:8765                               # 3. prints the link to share
```
- The page connects back to the address it was opened from, so nothing is rebuilt when the link changes. The server accepts its own page whatever the address, and still refuses other websites.
- Visitors are told apart by Cloudflare's `CF-Connecting-IP` (trusted only from this machine; keep `--host 127.0.0.1`).
- `npm run dev` on port 3000 still works for development; `frontend/.env.local` points it at the server.
- Stop sharing: Ctrl+C in the tunnel terminal. Quick tunnels are meant for testing and have no uptime guarantee.

## 7. Deploy on Vercel (manual, typed chat) 🚧 (prepared 2026-12-15)
The page and the server are two Vercel projects made from the same GitHub repo. The hosted server is text-only: `requirements.txt` holds only the server's packages (382 MB installed; Vercel's Python limit is 500 MB), and speech turns itself off when `requirements-voice.txt` isn't installed. Vercel deploys what is pushed to GitHub, so commit and push first.

**Project 1, the server** (vercel.com → Add New → Project → import the repo):
- Root Directory: the repo root. Framework Preset: FastAPI (or Other). Vercel finds `server.py`, reads `.python-version` (3.12) and installs `requirements.txt`; `vercel.json` leaves the page, docs and tests out of the bundle.
- Environment variables: `GROQ_API_KEY`; `CANARY_TOKEN` (any random text, e.g. from `python3 -c "import secrets; print('CNRY-' + secrets.token_hex(8))"`); `ALLOWED_ORIGINS` (the page's address, added after project 2 exists, e.g. `https://your-page.vercel.app`; redeploy after changing it).
- Check: `https://<server>.vercel.app/health` shows `"facts": 65`. The first request after a quiet spell downloads the search model (79 MB) and builds the index, so it is slow.

**Project 2, the page** (import the same repo again):
- Root Directory: `frontend`. Framework Preset: Next.js.
- Environment variables: `NEXT_PUBLIC_BRAIN_URL=https://<server>.vercel.app` and `NEXT_PUBLIC_VOICE=off` (hides Talk). Both are fixed at build time, so redeploy after changing them.

**On Vercel:** files can only be written to `/tmp` (the server uses it when `VERCEL` is set); typed chat is streamed over HTTP (no 5-minute WebSocket limit applies) and its memory travels with the page; rate limits are counted per server instance; visitors are told apart by `X-Forwarded-For`.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| Server fails at startup with "No GROQ_API_KEY was found" | Add `GROQ_API_KEY` to `.env` |
| Answers start "I can't write a full answer right now" | Groq refused or is unreachable. The server log shows the reason (`401` means a wrong or expired key) |
| The same, only at busy times | Groq's free-plan limit: per minute, and 100 requests a day for this model. The log shows which ("requests per day") |
| First start hangs for minutes | Models are downloading (one-time) |
| Every answer is "I don't have that in my knowledge base yet" | No facts were loaded (all still `TODO`) or nothing matched closely enough (`MAX_DISTANCE`) |
| Web page opens but every answer is "Sorry, I couldn't answer that" | The browser can't reach the server. If something else holds port 8000 (on Windows, check `netsh interface portproxy show all`), run the server with `--port 8765`, set `NEXT_PUBLIC_BRAIN_URL=ws://localhost:8765` in `frontend/.env.local`, and restart `npm run dev` |
| Hosted page: every answer is "Sorry, I couldn't answer that" | `NEXT_PUBLIC_BRAIN_URL` is wrong (must be the server's `https://` address, no slash at the end) or the server refuses the page: `ALLOWED_ORIGINS` must be the page's exact address, then redeploy the server |
| Port 8000 already in use | An old server is still running: `ps -eo pid,args \| grep "[u]vicorn"` and stop that process |
