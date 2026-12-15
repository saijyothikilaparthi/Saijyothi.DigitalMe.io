"""Entry point for Vercel, which looks for an `app` in a file named server.py at the root.

Locally, run the same app with:  .venv/bin/uvicorn backend.app.main:app --port 8765
"""

from backend.app.main import app

__all__ = ["app"]
