"""The whole /api/analyze flow with the agents replaced by a fake: the candidate name must reach the result."""
import json

from fastapi.testclient import TestClient

from app.api import analyze
from app.main import app
from make_cv import build_pdf

FAKE_REPLY = json.dumps({
    "candidate_name": "Test Candidate",
    "matches": [{"requirement": "Python", "kind": "must", "verdict": "yes", "evidence": "x"}],
    "score": {"score": 1, "must_met": 0, "must_total": 0, "nice_met": 0, "nice_total": 0},  # wrong on purpose
    "summary": "ok", "suggestions": [], "questions": ["Why Python?"],
})


def test_the_result_has_the_name_and_a_recomputed_score(monkeypatch):
    async def fake_run_agent(task: str) -> str:
        return FAKE_REPLY
    monkeypatch.setattr(analyze.orchestrator, "run_agent", fake_run_agent)
    analyze.CACHE.clear()
    client = TestClient(app)
    response = client.post("/api/analyze", files={"cv": ("cv.pdf", build_pdf("Test Candidate"), "application/pdf")},
                           data={"job_description": "We need a Python developer with FastAPI."})
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    result = events[-1]
    assert result["type"] == "result", result
    assert result["data"]["candidate_name"] == "Test Candidate"
    assert result["data"]["score"]["score"] == 100  # recomputed from the matches, not the 1 sent by the "model"
    assert result["data"]["questions"] == ["Why Python?"]


def test_a_text_file_is_not_accepted():
    client = TestClient(app)
    response = client.post("/api/analyze", files={"cv": ("cv.pdf", b"hello", "application/pdf")},
                           data={"job_description": "We need a Python developer with FastAPI."})
    assert response.status_code == 400
