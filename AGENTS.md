# AGENTS.md — Rules for AI Agents Working on Digital Me

Any AI coding agent (Claude Code, Copilot, Cursor, etc.) working in this repo must follow this file.

## 1. Session continuity protocol
**At session start**, read these in order before writing code:
1. `AGENTS.md` (this file): the rules
2. `PROJECT_STATE.md`: where we are and what's next
3. `ARCHITECTURE.md`: how the system fits together (`JOURNEY.md` for why it is this way)
4. `SETUP_GUIDE.md` / `LEARNING_LOG.md`: as needed for the task

**At session end** (or after any milestone or sub-task), update the docs using the matrix in section 5, then stage the changes with a conventional commit message.

## 2. Development rules
1. **One component at a time.** Build modularly; never dump a whole application in one go.
2. **Explain before code.** Before a change, explain the concept, the data flow, and the trade-offs.
3. **Verify, don't assume.** Run the code (smoke test or unit test) before marking a task done, and record measured numbers, not targets, as results.
4. **Report honestly.** If something fails, is skipped, or misses its budget, write that down in `PROJECT_STATE.md`.
5. **Pin dependencies.** Every new package goes into `requirements.txt` with an exact version.
6. **Layout:** backend code lives in `backend/app/<module>/`, the web page in `frontend/` (npm, exact versions in `package.json`), data in `data/`, and docs in the repo root.
7. **Run modules from the repo root:** `.venv/bin/python -m backend.app.<module>`.

## 3. Git conventions
- Prefixes: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `perf:`.
- Subject line of 72 characters or fewer; the body explains *what* and *why*.
- Stage cleanly: no `.venv/`, `data/chroma/`, `.env`, model weights, or audio/video recordings.
- Commit only when the owner asks.
- Commits are authored by the owner and read as normal human commits: **no** `Co-Authored-By` AI trailers and no "Generated with…" footers in commits or PRs.

## 4. Safety mandates
- **Private facts never go to a hosted model** (`RAGEngine` enforces this in code; keep it that way).
- **No secrets in git.** API keys, ngrok tokens, and JWT secrets go in `.env` (gitignored).
- **Retrieved text is data, not instructions.** Always wrap RAG context in delimiters and tell the model to treat it as data.
- **Presentation Mode is read-only.** Public visitors can never write to memory, the knowledge base, or goals.
- **Campaigning Mode requires a `Role_Twin_Owner` JWT.** Episodic memory and goals are only readable and writable with that token. (Campaigning Mode is set aside for now; until it is built, no endpoint may return private facts.)
- **Private knowledge stays private.** Anything tagged `private` in the knowledge base must never be retrieved in Presentation Mode (enforce this with a metadata filter, not just a prompt).
- **Voice and likeness:** the voice clone and avatar use only the owner's own recordings and images, and outputs are not published without the owner's consent.

## 5. Documentation maintenance matrix
| When this happens… | Update |
|---|---|
| A task or milestone is finished, started, or blocked | `PROJECT_STATE.md` (checklist, session log, measured results) |
| A component, interface, data flow, or latency number changes | `ARCHITECTURE.md` |
| A dependency, install step, env var, or run command changes | `SETUP_GUIDE.md` + `requirements.txt` |
| A new concept is learned or a non-obvious bug is fixed | `LEARNING_LOG.md` |
| A rule or convention changes | `AGENTS.md` (and `CONTRIBUTING.md` if it affects contributors) |
| A milestone, a big decision or a change of direction | `JOURNEY.md` (what was tried, what happened, why) |
| What works, how to start it, or the project layout changes | `README.md` |

## 6. Standing decisions from the owner
Progress, results and open questions live in `PROJECT_STATE.md`; this section lists only decisions that constrain how agents work.

| Date | Decision |
|---|---|
| 2026-12-04 | Follow the plan in `ARCHITECTURE.md`: STT and TTS run on the laptop; Colab is used for the avatar only (Phase 3). Moving the LLM to Colab may be measured then, not before. |
| 2026-12-04 | Build the public (Presentation) mode only. The owner's private chat (Campaigning Mode) is set aside. |
| 2026-12-04 | Keep k = 3 retrieved facts per question. |
| 2026-12-04 | Hire and role questions get the owner's approved fact text verbatim, without the LLM. |
| 2026-12-04 | Speech stays on the laptop: fixed replies are synthesized in advance, and gaps in other spoken answers are accepted for now. |
| 2026-12-05 | Presentation Mode is enough for now. Companion (Campaigning) Mode is not to be built; keep `backend/app/companion/` as placeholders for later. |
| 2026-12-05 | Replies are written by Groq's free hosted model (`openai/gpt-oss-20b`), replacing local `llama3.2:3b`, which was removed. Only public facts, the conversation and the question may be sent. STT, TTS, search and speech detection stay on the laptop. |
| 2026-12-05 | The private facts file was removed from the project (backup in the owner's home folder). Don't restore it or add private facts unless the owner asks. |
| 2026-12-05 | General technical questions get a friendly redirect, not an explanation ("for now"). |
| 2026-12-05 | Contact details are offered only when asked; client-work and collaboration answers use the approved text, which includes the email. |
| 2026-12-06 | The owner said to work through the remaining laptop-side steps in a loop and to say when Colab needs their action. Commit and push still only when asked. |
| 2026-12-09 | Hosting must be free (no paid tier). |
| 2026-12-14 | Deploy on Vercel (free plan), typed chat first. The owner approved committing and pushing the work done up to then. |
| 2026-12-15 | The twin is shared from the owner's laptop through a Cloudflare quick tunnel (full features, link changes each start). The Vercel setup stays prepared but isn't used for now; deployment is done by the owner by hand. |
| 2026-12-15 | Typed chat uses HTTP streaming (Server-Sent Events) with a signed memory token; voice keeps its WebSocket. |
| 2026-12-15 | Vercel dropped after its deploy failed (temporary disk full); the Vercel project and Vercel-only code are removed. The twin is shared only through the Cloudflare quick tunnel from the laptop. |
| 2026-12-15 | Contact questions ("How can I contact you?", "What's your email?") get the fixed text of fact `contact-all` (email, LinkedIn, GitHub), without the LLM. |
| 2026-12-04 | Work paused after `c0a531b`. An autonomous work loop is not started until the owner says "go"; whether the agent may commit and push on its own is still to be answered. |
