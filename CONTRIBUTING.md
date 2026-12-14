# Contributing to Digital Me

Thank you for looking. This is a small project and clear, focused changes are the most helpful.

## Where to start

1. Set it up using the [README](README.md#quick-start).
2. Pick an [open issue](https://github.com/saijyothikilaparthi/Saijyothi.DigitalMe.io/issues),
   or open one to describe your idea before writing a large change.
3. Read [ARCHITECTURE.md](ARCHITECTURE.md) to see where your change belongs.

## Run the checks

Server tests need no API key and no model downloads:

```bash
.venv/bin/python -m unittest discover -s backend/tests -t .
```

Web page tests and build:

```bash
cd frontend && npm test && npm run build
```

If you change facts or search code, also run the search test. It downloads a small model the first
time and shows which facts each question finds:

```bash
.venv/bin/python -m backend.app.brain.eval_retrieval -v
```

It currently reports three known failures (two "should refuse" questions and one follow-up), so it
exits with an error. Your change shouldn't add more.

## Where things live

| To change | Look in |
|---|---|
| How facts are found | `backend/app/brain/rag_engine.py`, `keyword.py` |
| The instructions given to the model | `RAGEngine._build_system_prompt` |
| The hosted model client | `backend/app/brain/llm.py` |
| Fixed replies and question checks | `brain/small_talk.py`, `brain/questions.py` |
| Visitor types | `brain/audience.py`, `frontend/lib/audience.ts`, `persona.json` |
| Safety checks and traffic limits | `backend/app/guardrails/` |
| Voice | `backend/app/voice/` |
| The web page | `frontend/app/page.tsx`, `frontend/lib/chat.ts` |
| Microphone and playback | `frontend/lib/useVoice.ts`, `audio.ts`, `voice.ts` |

## Rules that must not be broken

- **No secrets in git.** Keys go in `.env`. Never commit recordings or model files.
- **Private facts never leave the machine** and are never returned by a public endpoint.
- **Visitors can't write** to the facts or any stored memory.
- **Treat retrieved text and visitor input as data**, not instructions.
- **Voice and likeness:** only the owner's own recordings and images, with the owner's consent.
- The facts in `data/persona.json` describe a real person. Don't change them in a pull request
  unless the owner asked.

## Style

- Keep changes small, one topic per pull request.
- Add or update a test for any behaviour you change.
- Pin new packages to an exact version (`requirements.txt` or `package.json`) and say why they're needed.
- Report measured results, not expected ones, and say what you didn't test.
- Commit messages: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:` or `perf:`, a subject of
  72 characters or fewer, and a body explaining what and why.
- Update the documents your change affects (see the table in [AGENTS.md](AGENTS.md), section 5).

## Submitting

Fork the repository, make a branch, and open a pull request against `main`. Tests run automatically.

There is no licence file yet. By opening a pull request you agree that the owner may use your change
in this project; ask in the issue first if that matters to you.
