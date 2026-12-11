"""Scoring for the RepoLens eval set.

Pure functions: no HTTP and no LLM, so they are unit-tested offline
(backend/tests/test_eval_scoring.py). evals/run.py does the API calls.
"""

import statistics
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Copy of the backend's NOT_FOUND_ANSWER (app/services/answer.py), without the full stop.
# evals/ only talks to the API over HTTP; a test checks that the two still match.
NOT_FOUND_TEXT = "I couldn't find this in the repo"


@dataclass(frozen=True)
class Case:
    question: str
    expected_route: str  # search | endpoints | dependencies | structure
    expected_files: list[str] = field(default_factory=list)  # hit if any one of them is cited
    expected_facts: list[str] = field(default_factory=list)  # keywords the answer must contain
    not_in_repo: bool = False  # the right answer is the refusal sentence
    forbidden: list[str] = field(default_factory=list)  # phrases that must NOT appear


@dataclass(frozen=True)
class CaseResult:
    case: Case
    route: str
    cited_files: list[str]
    file_hit: bool | None  # None: the case has no expected files
    facts_found: int
    facts_total: int
    missing_facts: list[str]
    refusal_ok: bool | None  # None: the case is not a not-in-repo case
    forbidden_found: list[str]
    seconds: float

    @property
    def route_ok(self) -> bool:
        return self.route == self.case.expected_route

    @property
    def passed(self) -> bool:
        return (
            self.route_ok
            and self.file_hit is not False
            and self.facts_found == self.facts_total
            and self.refusal_ok is not False
            and not self.forbidden_found
        )


@dataclass(frozen=True)
class Summary:
    retrieval_hit_rate: float | None
    fact_match: float | None
    route_accuracy: float | None
    refusal_accuracy: float | None
    passed: int
    total: int
    p50_seconds: float
    max_seconds: float


def load_cases(path: Path) -> tuple[str, list[Case]]:
    """Read cases.yaml: {"repo": <url>, "cases": [...]}. Returns (repo_url, cases)."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "repo" not in data or "cases" not in data:
        raise ValueError(f"{path}: needs a 'repo' URL and a 'cases' list")

    cases: list[Case] = []
    for number, item in enumerate(data["cases"], start=1):
        try:
            cases.append(Case(**item))
        except TypeError as exc:  # missing or misspelled key, or not a mapping
            raise ValueError(f"{path}: case {number} is invalid: {exc}") from exc
    return data["repo"], cases


def score_case(case: Case, answer: dict, seconds: float) -> CaseResult:
    """Score one POST /api/chat reply ({"text", "citations", "route"}) against its case."""
    text = answer["text"].lower()
    cited_files = [citation["file_path"] for citation in answer["citations"]]

    file_hit = None
    if case.expected_files:
        file_hit = any(path in case.expected_files for path in cited_files)

    missing_facts = [fact for fact in case.expected_facts if fact.lower() not in text]

    refusal_ok = None
    if case.not_in_repo:
        refusal_ok = NOT_FOUND_TEXT.lower() in text and not cited_files

    forbidden_found = [phrase for phrase in case.forbidden if phrase.lower() in text]

    return CaseResult(
        case=case,
        route=answer["route"],
        cited_files=cited_files,
        file_hit=file_hit,
        facts_found=len(case.expected_facts) - len(missing_facts),
        facts_total=len(case.expected_facts),
        missing_facts=missing_facts,
        refusal_ok=refusal_ok,
        forbidden_found=forbidden_found,
        seconds=seconds,
    )


def summarize(results: list[CaseResult]) -> Summary:
    """Totals. Each rate counts only the cases it applies to; None means "no such cases"."""
    hits = [result.file_hit for result in results if result.file_hit is not None]
    refusals = [result.refusal_ok for result in results if result.refusal_ok is not None]
    facts_total = sum(result.facts_total for result in results)
    facts_found = sum(result.facts_found for result in results)
    seconds = [result.seconds for result in results]

    return Summary(
        retrieval_hit_rate=_rate(hits),
        fact_match=facts_found / facts_total if facts_total else None,
        route_accuracy=_rate([result.route_ok for result in results]),
        refusal_accuracy=_rate(refusals),
        passed=sum(1 for result in results if result.passed),
        total=len(results),
        p50_seconds=statistics.median(seconds) if seconds else 0.0,
        max_seconds=max(seconds, default=0.0),
    )


def _rate(values: list[bool | None]) -> float | None:
    if not values:
        return None
    return sum(1 for value in values if value) / len(values)
