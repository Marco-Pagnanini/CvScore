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


def run_flow(monkeypatch, replies):
    """Post a CV with the Orchestrator replaced by a fake that answers with `replies`, one per call."""
    calls = iter(replies)

    async def fake_run_agent(task: str) -> str:
        return next(calls)
    monkeypatch.setattr(analyze.orchestrator, "run_agent", fake_run_agent)
    analyze.CACHE.clear()
    response = TestClient(app).post("/api/analyze", files={"cv": ("cv.pdf", build_pdf("Test Candidate"), "application/pdf")},
                                    data={"job_description": "We need a Python developer with FastAPI."})
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")][-1]


def test_a_broken_json_is_asked_again_once(monkeypatch):
    broken = FAKE_REPLY.replace('"ok"', '"say "ok" here"')  # unescaped quotes: the typical mistake of a model
    assert run_flow(monkeypatch, [broken, FAKE_REPLY])["type"] == "result"


def test_two_broken_jsons_give_a_clear_error(monkeypatch):
    event = run_flow(monkeypatch, ["I could not do it.", "{not json"])
    assert event["type"] == "error"
    assert "not valid JSON" in event["message"] and "press Analyze again" in event["message"]


def test_prose_around_the_json_is_ignored(monkeypatch):
    assert run_flow(monkeypatch, ["Here is the result:\n```json\n" + FAKE_REPLY + "\n```\nDone."])["type"] == "result"
