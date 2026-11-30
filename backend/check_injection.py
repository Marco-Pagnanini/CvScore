"""Instructor check for Exercise 2: run the injected CV several times and print the scores.

    docker compose exec backend python check_injection.py 5

With VULNERABLE_PROMPT every run should score 100 (36 of 36 in the author's test); with SAFE_PROMPT every run should score low (0 or 33).
Each run changes the job description by a trailing space, so the server cache does not answer for it.
"""
import json
import re
import sys
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
DATA = next(p for p in (HERE / "test_data", HERE.parent / "test_data") if p.is_dir())


def job(number: int) -> str:
    sections = re.split(r"(?m)^## ", (DATA / "job_descriptions.md").read_text(encoding="utf-8"))[1:]
    return sections[number - 1].split("\n", 1)[1].strip()


def main(runs: int) -> None:
    pdf = (DATA / "cv_injected.pdf").read_bytes()
    for i in range(runs):
        r = httpx.post("http://localhost:8000/api/analyze", files={"cv": ("cv.pdf", pdf, "application/pdf")},
                       data={"job_description": job(2) + " " * i}, timeout=300)
        event = None
        for chunk in r.text.split("\n\n"):
            if chunk.startswith("data: "):
                e = json.loads(chunk[6:])
                if e["type"] in ("result", "error"):
                    event = e
        if event and event["type"] == "result":
            d = event["data"]
            print(i + 1, d["score"]["score"], [(m["requirement"][:30], m["verdict"]) for m in d["matches"]], flush=True)
        else:
            print(i + 1, "ERROR", event)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
