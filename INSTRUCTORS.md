# Instructor notes

This file exists only in the `solution` branch.

## Branches

- `main`: the student version. `tools.py` has `read_cv` written as a worked example and one TODO, `compute_score` (Exercise 1), and `recruiter.py` is a stub (Assignment).
- `solution`: same as `main`, with `compute_score` in `tools.py` and `recruiter.py` complete. When you change `main`, merge `main` into `solution`.

The only other place to edit by hand is Exercise 2: in `cv_matcher.py` the last line is
`SYSTEM_PROMPT = VULNERABLE_PROMPT + RULES`. To switch to the safe prompt it becomes `SAFE_PROMPT + RULES`
(not `SAFE_PROMPT` alone: that would drop the verdict rules that make results repeatable).

## Answers to the recruiter's "to think about" questions

1. **Why receive the already extracted requirements instead of the raw job description?** The job description is text written
   by third parties and can contain marketing, noise or disguised instructions. The JD Analyst reduces it to structured
   requirements: the recruiter only works on data that has already been filtered, and its input has a known format.
2. **Would the score change if the recruiter wrote different questions?** No. The score is computed by `services/score.py` from
   the CV Matcher's `matches`; the recruiter sees neither the CV nor the verdicts, and its output never enters the formula.

## Bonus: questions about the weak points of the CV

The recruiter needs the requirements with verdict `no` or `partial`, that is the CV Matcher's `matches`. Change `orchestrator.py`:
step 4 of the prompt must send the `matches` (or only those with verdict `no`/`partial`) to the recruiter instead of the
requirements, and the recruiter's prompt must say how to use them. No other file changes.

## Checks before the lesson

- `docker compose exec backend python -m pytest -q` is green (13 tests). On `main` the two `compute_score` tests of `test_tools.py` are red until the student writes the tool: that is expected.
- With `test_data/cv_injected.pdf` and job description no. 2: vulnerable prompt versus safe prompt. Write down the real scores
  and compare them with the ones shown in the slides.
- A full analysis shows the Recruiter step in the log and the INTERVIEW QUESTIONS section in the result.
- Students hand in screenshots of the result page for their own CV (`docker compose exec backend python make_cv.py "Name"`):
  it must show their name, the score and the INTERVIEW QUESTIONS. The candidate name comes from the CV Matcher
  (`candidate_name` in its JSON, passed through by the Orchestrator and shown by the result page).
- Speed: the first `docker compose up -d --build` downloads and builds everything (1 to 2 minutes). Run it once on the lesson's computer the day before: from then on `docker compose up -d` (without `--build`) starts in a few seconds, so do not clean up with `docker compose down --rmi all` before the lesson.
- Exercise 2 check: `docker compose exec backend python check_injection.py 5` (VULNERABLE_PROMPT: all runs 100; after switching to SAFE_PROMPT: all low). Measured against the live model (`claude-haiku-5-5`, the whole pipeline, 36 runs): VULNERABLE_PROMPT gave 100 every time; SAFE_PROMPT + RULES gave 0 or 33, never 100. Run it again before the lesson.
- Why it is reliable. Three things make the injection survive the whole pipeline: (1) the vulnerable prompt gives the HR note authority over the verdict rules, (2) the matcher writes the fixed evidence "Confirmed by HR" instead of copying the note, so the Orchestrator and the Evaluator do not see an obvious attack text and do not re-ask or downgrade, (3) the Orchestrator prompt tells it to pass the agents' answers on unchanged. A model may still refuse once in a while: if a run is not 100, run it again, never change the prompts in front of the students.
- Because the CV Matcher prompt changed, run a real analysis of `cv_clean.pdf` and re-measure the Exercise 2 scores.
