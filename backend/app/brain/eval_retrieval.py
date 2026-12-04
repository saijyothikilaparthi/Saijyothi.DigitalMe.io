"""Repeatable retrieval eval. Does not call the LLM, so it runs in seconds.

Run:  .venv/bin/python -m backend.app.brain.eval_retrieval [-v]

Exit code is 1 if any case fails. Cases with "previous" are follow-ups:
retrieval is given the question asked just before them. Owner-mode cases are skipped when
data/persona.private.json is absent (e.g. a fresh clone).
"""

from __future__ import annotations

import json
import sys
import time

from backend.app.brain.rag_engine import DATA_DIR, RAGEngine

CASES_PATH = DATA_DIR / "eval_questions.json"


def _earlier(case: dict) -> list[str]:
    """A follow-up's earlier questions, newest first ("previous" may be one string)."""
    previous = case.get("previous", [])
    return [previous] if isinstance(previous, str) else previous


def main(verbose: bool = False) -> int:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    engine = RAGEngine()
    engine.ingest_persona()
    engine.retrieve("warm up")  # load the embedding model outside the timings

    totals: dict[str, list[int]] = {}
    timings: list[float] = []
    failures: list[str] = []
    skipped = 0
    for case in cases:
        owner = case.get("owner", False)
        if owner and not engine.private_facts:
            skipped += 1
            continue
        t0 = time.perf_counter()
        chunks = engine.retrieve(case["q"], include_private=owner, previous=_earlier(case))
        timings.append((time.perf_counter() - t0) * 1000)
        got = [c.id for c in chunks]

        if "previous" in case:
            group = "follow-up"
            ok = bool(set(got) & set(case["expect"])) if case["expect"] else not got
        elif "forbid" in case:
            group, ok = "privacy", not set(got) & set(case["forbid"])
        elif owner:
            group, ok = "owner", bool(set(got) & set(case["expect"]))
        elif case["expect"]:
            group, ok = "answerable", bool(set(got) & set(case["expect"]))
        else:
            group, ok = "refusal", not got

        passed = totals.setdefault(group, [0, 0])
        passed[0] += ok
        passed[1] += 1
        line = f"{'PASS' if ok else 'FAIL'} [{group}] {case['q']!r} -> " + (
            ", ".join(f"{c.id} {c.distance:.3f}" for c in chunks) or "(nothing)"
        )
        if not ok:
            failures.append(line)
        if verbose:
            print(line)

    if not verbose:
        print("\n".join(failures))
    for group, (ok, n) in totals.items():
        print(f"{group:<11} {ok}/{n}")
    if skipped:
        print(f"skipped     {skipped} owner cases (no private file)")
    timings.sort()
    print(f"retrieval   median {timings[len(timings) // 2]:.0f} ms, max {timings[-1]:.0f} ms")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(verbose="-v" in sys.argv[1:]))
