import asyncio
import hashlib
import json

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.agents import orchestrator
from app.agents.runner import EVENTS
from app.models.cv import Report, RequirementMatch
from app.services import cv as cv_service
from app.services import score as score_service

router = APIRouter(prefix="/api")


class BadReply(ValueError):
    """The AI answered, but not with a usable result."""


def parse_report(text: str) -> dict:
    """Turn the Orchestrator reply into a validated report, with the score recomputed in code."""
    start = text.find("{")
    if start < 0:
        raise BadReply("The AI did not return a JSON result.")
    try:
        data, _ = json.JSONDecoder().raw_decode(text[start:])  # the first JSON object, even if the model adds prose, a markdown fence or a repetition
    except json.JSONDecodeError as e:
        raise BadReply(f"The AI returned a result that is not valid JSON (error at character {e.pos}).") from e
    try:
        # LLMs garble numbers when relaying them: recompute the score from the matches, deterministically.
        matches = [RequirementMatch.model_validate(m) for m in data["matches"]]  # validate each verdict (yes, no, partial)
        data["score"] = score_service.compute_score(matches).model_dump()
        return Report.model_validate(data).model_dump()
    except (KeyError, TypeError, ValueError) as e:
        field = ".".join(map(str, e.errors()[0]["loc"])) if isinstance(e, ValidationError) else f"'{e}'"
        raise BadReply(f"The AI returned a result with a missing or wrong field ({field}).") from e


def explain(e: BaseException) -> str:
    """Show the real cause, in plain words: errors raised inside the agents arrive wrapped in an ExceptionGroup."""
    while isinstance(e, BaseExceptionGroup) and e.exceptions:
        e = e.exceptions[0]
    text = str(e) or type(e).__name__
    kind, low = type(e).__name__, text.lower()
    if isinstance(e, BadReply):
        return f"{text} It happens now and then with AI models: press Analyze again."
    if kind == "AuthenticationError" or "authentication" in low or "api key" in low:
        return "Authentication error: write a valid ANTHROPIC_API_KEY in .env, then run: docker compose up -d --force-recreate backend"
    if "credit balance" in low:
        return "Your Anthropic account has no credit left: add credit in the Anthropic Console (Plans & Billing), then try again."
    if kind in ("RateLimitError", "OverloadedError") or "overloaded" in low or "rate limit" in low:
        return "The Anthropic API is busy or you reached its rate limit: wait a few seconds and press Analyze again."
    if kind in ("APIConnectionError", "APITimeoutError", "ConnectError", "ReadTimeout"):
        return "Cannot reach the Anthropic API: check your internet connection and press Analyze again."
    if "too many turns" in low:
        return "An agent got stuck in a loop and was stopped: press Analyze again."
    return text


MAX_PDF = 5 * 1024 * 1024 # 5 MB upload limit
running: set[asyncio.Task] = set()  # keep task references so they are not garbage collected
# An LLM may answer differently each time (temperature cannot be set on this model), so the same CV + same job
# description must always return the same report: we compute it once and reuse it. Lost on restart.
CACHE: dict[str, dict] = {}


@router.post("/analyze")
async def analyze(cv: UploadFile, job_description: str = Form(min_length=20, max_length=10000)):
    data = await cv.read()
    if not data.startswith(b"%PDF") or len(data) > MAX_PDF:
        raise HTTPException(400, "A PDF of at most 5 MB is required")
    cv_id = cv_service.save_cv(data)
    queue: asyncio.Queue = asyncio.Queue() # channel through which the agents send events to frontend
    key = hashlib.sha256(data + job_description.encode()).hexdigest() # cache key

    async def work():
        EVENTS.set(queue)
        try:
            if key not in CACHE:
                for attempt in (1, 2):  # the model sometimes writes a broken JSON: ask once more before giving up
                    try:
                        text = await orchestrator.run_agent(f"cv_id: {cv_id}\n\nJob description:\n{job_description}")  # trigger for the agents
                        CACHE[key] = parse_report(text)
                        break
                    except BadReply:
                        if attempt == 2:
                            raise
            await queue.put({"type": "result", "data": CACHE[key]})
        except Exception as e:
            await queue.put({"type": "error", "message": explain(e)})
        finally:
            cv_service.delete_cv(cv_id) # deletion of the cv from the storage
            await queue.put(None)

    task = asyncio.create_task(work())
    running.add(task) # reference to the task
    task.add_done_callback(running.discard) # discard the task reference when it's done

    async def events():
        while (event := await queue.get()) is not None:
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
