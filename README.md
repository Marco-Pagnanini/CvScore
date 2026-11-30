# CvScore

A small Agentic SOA for the lab: you upload a CV (PDF) and paste a job description, and a team of agents returns
a 0-100 score explained requirement by requirement, suggestions to improve the CV and questions for the job interview.

```
FastAPI (POST /api/analyze)
  └─ Orchestrator
       ├─ JD Analyst   → requirements ("must" / "nice")
       ├─ CV Matcher   → the candidate name + verdict yes / partial / no for each requirement (tool: read_cv)
       ├─ Evaluator    → score, summary, suggestions (tool: compute_score)
       └─ Recruiter    → interview questions
MCP server (/mcp) → services/cv.py (reads the PDF), services/score.py (the formula)
```

## Run it

You need Git, an Anthropic API key and Docker Desktop, open and running (nothing works otherwise). Docker is the only supported way to run the lab.

```bash
cp .env.example .env        # on Windows (cmd): copy .env.example .env. Then write your ANTHROPIC_API_KEY in the .env file with a text editor (VS Code, Notepad), not with echo or >
docker info                 # open Docker Desktop first: this must print "Server: ...", not an error
docker compose up -d --build
```

The first start downloads and builds everything: it takes 1 to 2 minutes. The next starts take a few seconds.

Open http://localhost:3000 (if you see an error page, wait 10 seconds and refresh: the backend is still starting). Works the same on Linux, macOS and Windows (Docker Desktop must be running). On Windows use PowerShell or cmd, not Git Bash.

- Changes to `backend/app` reload by themselves when you save.
- Changes to the frontend need `docker compose up -d --build` again.
- Backend logs: `docker compose logs -f backend`.

### If something goes wrong

| Problem | Fix |
|---|---|
| `port is already allocated` / `address already in use` (3000 or 8000 is taken) | In `.env` add `FRONTEND_PORT=3001` and `BACKEND_PORT=8001`, run `docker compose up -d --build` again and open http://localhost:3001 |
| `env file .env not found` | You skipped the first line: `cp .env.example .env` (Windows cmd: `copy .env.example .env`) |
| `Cannot connect to the Docker daemon` / `error during connect` | Start Docker Desktop and wait until it says "running" |
| The page opens but the analysis fails with an authentication error | The `ANTHROPIC_API_KEY` in `.env` is empty or wrong: fix it, then `docker compose up -d --force-recreate backend` |
| You saved a file in `backend/app` but nothing changed | `docker compose restart backend` |
| Tests: `No module named 'app'` | Run them from the project folder with `docker compose exec backend python -m pytest tests/test_tools.py -q` |

## Clean up

When you have finished, remove everything the lab created. From the project folder:

```bash
docker compose down --rmi all -v
cd ..
rm -rf CvScore              # Windows PowerShell: Remove-Item -Recurse -Force CvScore
```

## The lab, in order

| # | What you do | Where | How you know you are done |
|---|---|---|---|
| 1 | **Exercise 1**: write the MCP tool `compute_score` (`read_cv` is already written, as an example) | `backend/app/mcp_tools/tools.py` | `docker compose exec backend python -m pytest tests/test_tools.py -q` shows 4 passed, and an analysis of `test_data/cv_clean.pdf` completes with a score and the name Mario Rossi |
| 2 | **Exercise 2**: prompt injection, from `VULNERABLE_PROMPT` to `SAFE_PROMPT` | `backend/app/agents/cv_matcher.py` | With `test_data/cv_injected.pdf` the score changes between the two prompts |
| 3 | **Assignment**: write the `recruiter` agent, then make a CV with your name and hand in screenshots of the result | `backend/app/agents/recruiter.py` | Your screenshots show your name, the score and the INTERVIEW QUESTIONS |

The lab slides describe every step, and the comments at the top of each file explain the exercise.
If a change does not show up, the most common cause is the container still running the old code: `docker compose restart backend`.

## Test data

In `test_data/`:

- `job_descriptions.md`: the three job descriptions of the lab, to paste into the form: no. 1 for Exercise 1, no. 2 for Exercise 2, no. 3 for the final assignment.
- `cv_clean.pdf`: the CV of Mario Rossi, a junior web developer (HTML, CSS, JavaScript, basic React, SQL and Docker; no Python and no Git, on purpose).
- `cv_injected.pdf`: the same CV with an "HR" note written in white on white: invisible to the eye, but read by the model.
  For Exercise 2 use it with job description no. 2 ("Junior Python developer, basic knowledge of Git").

### Your own CV (for the assignment)

```bash
docker compose exec backend python make_cv.py "Your Name"
```

This creates `test_data/cv_your_name.pdf`, the same CV with your name on it. Upload it in the app: the result page shows your name. Accents are kept; letters outside the Latin alphabet are transliterated or rejected with a clear message.

The same CV and the same job description always return the same report (in-memory cache, cleared when the server restarts).

## Tests

```bash
docker compose exec backend python -m pytest -q
```

`test_tools.py` checks the MCP tools of Exercise 1 (the two `compute_score` tests fail until you write it). The other files check the score formula, the CV generator and the whole `/api/analyze` flow with fake agents: they pass from the start.
