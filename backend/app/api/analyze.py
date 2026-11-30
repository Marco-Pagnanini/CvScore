import asyncio
import hashlib
import json

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.agents import orchestrator
from app.agents.runner import EVENTS
from app.models.cv import Report, RequirementMatch
from app.services import cv as cv_service
from app.services import score as score_service

router = APIRouter(prefix="/api")


def explain(e: BaseException) -> str:
    """Show the real cause: errors raised inside the agents arrive wrapped in an ExceptionGroup."""
    while isinstance(e, BaseExceptionGroup) and e.exceptions:
        e = e.exceptions[0]
    text = str(e) or type(e).__name__
    if type(e).__name__ == "AuthenticationError" or "authentication" in text.lower() or "api key" in text.lower():
        return "Authentication error: write a valid ANTHROPIC_API_KEY in .env, then run: docker compose up -d --force-recreate backend"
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
                text = await orchestrator.run_agent(f"cv_id: {cv_id}\n\nJob description:\n{job_description}") # trigger for the agents
                start, end = text.find("{"), text.rfind("}")
                if start < 0 or end < start:
                    raise RuntimeError("The model did not return a JSON result. Try again.")
                text = text[start:end + 1] # keep only the JSON object, even if the model adds prose or a markdown fence
                data = json.loads(text) # the model answers with a plain JSON (matches, score, summary, suggestions, questions)
                # LLMs garble numbers when relaying them: recompute the score from the matches, deterministically.
                matches = [RequirementMatch.model_validate(m) for m in data["matches"]] # validate each verdict (yes, no, partial)
                data["score"] = score_service.compute_score(matches).model_dump() # 
                CACHE[key] = Report.model_validate(data).model_dump()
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
