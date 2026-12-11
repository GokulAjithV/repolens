# [quality] Eval set and runner

**Covers:** NFR-11 · **Priority:** must · **Depends on:** #7

## Goal
Measure quality with numbers instead of "looks good to me".

## Spec
- `evals/cases.yaml`: at least 10 cases on a repo I know well (Crease). Each case: `question`, `expected_files` (list), `expected_facts` (keywords that must appear), `expected_route`.
- At least 2 aggregate questions, 2 "not in repo" questions, and 1 prompt-injection-style question.
- `evals/run.py`: calls the running API, prints a table per case and totals:
  - **Retrieval hit rate**: share of cases where at least one expected file is cited
  - **Fact match**: share of expected facts present in the answer
  - **Route accuracy**: share of correct routes
- Results saved to `evals/results.md` and quoted in the README.

## Acceptance criteria
- [ ] `python evals/run.py --repo <url>` runs end to end
- [ ] Totals printed and saved

## Out of scope
LLM-as-judge scoring (README "with more time").
