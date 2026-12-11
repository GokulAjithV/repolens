"""Run the eval set against a running RepoLens API and save evals/results.md.

Start the backend first (uvicorn on :8000), then from the repo root:
    python evals/run.py                                   # repo from cases.yaml, ingests it first
    python evals/run.py --skip-ingest                     # repo already ingested
    python evals/run.py --repo https://github.com/o/r --cases evals/other_cases.yaml

Each question is one LLM call on your Gemini key; --delay keeps the run under per-minute limits.
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "evals" imports when run as a script
from evals.scoring import CaseResult, Summary, load_cases, score_case, summarize

EVALS_DIR = Path(__file__).resolve().parent
INGEST_TIMEOUT_S = 600
CHAT_TIMEOUT_S = 120


def main() -> int:
    args = parse_args()
    default_repo, cases = load_cases(args.cases)
    repo_url = args.repo or default_repo

    with httpx.Client(base_url=args.api) as client:
        if not backend_is_up(client):
            print(f"Can't reach the RepoLens API at {args.api}. Start the backend first.")
            return 1
        repo_id = repo_id_from_url(repo_url) if args.skip_ingest else ingest(client, repo_url)

        results: list[CaseResult] = []
        for number, case in enumerate(cases, start=1):
            if number > 1:
                time.sleep(args.delay)
            answer, seconds = ask(client, repo_id, case.question)
            result = score_case(case, answer, seconds)
            results.append(result)
            print(f"{number:>2}. {'PASS' if result.passed else 'FAIL'}  {seconds:5.1f}s  {case.question}")

    summary = summarize(results)
    report = build_report(repo_url, results, summary)
    args.out.write_text(report, encoding="utf-8")
    print()
    print(totals_table(summary))
    print(f"\nSaved {args.out}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the RepoLens eval set against the API.")
    parser.add_argument("--repo", help="GitHub URL (default: 'repo' in the cases file)")
    parser.add_argument("--cases", type=Path, default=EVALS_DIR / "cases.yaml")
    parser.add_argument("--api", default="http://localhost:8000", help="RepoLens backend URL")
    parser.add_argument("--delay", type=float, default=4.0, help="seconds between questions")
    parser.add_argument("--skip-ingest", action="store_true", help="the repo is already ingested")
    parser.add_argument("--out", type=Path, default=EVALS_DIR / "results.md")
    return parser.parse_args()


def backend_is_up(client: httpx.Client) -> bool:
    try:
        return client.get("/health", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


def ingest(client: httpx.Client, repo_url: str) -> str:
    print(f"Ingesting {repo_url} ...")
    response = client.post("/api/ingest", json={"repo_url": repo_url}, timeout=INGEST_TIMEOUT_S)
    response.raise_for_status()
    stats = response.json()
    print(f"  {stats['files']} files, {stats['chunks']} chunks in {stats['seconds']:.0f} s\n")
    return stats["repo_id"]


def repo_id_from_url(repo_url: str) -> str:
    """Same id the backend uses: https://github.com/Owner/Repo -> owner__repo."""
    owner, repo = urlparse(repo_url).path.strip("/").split("/")[:2]
    return f"{owner}__{repo.removesuffix('.git')}".lower()


def ask(client: httpx.Client, repo_id: str, question: str) -> tuple[dict, float]:
    """One question. An API error becomes a failing answer instead of stopping the run."""
    started = time.perf_counter()
    try:
        response = client.post("/api/chat", json={"repo_id": repo_id, "question": question}, timeout=CHAT_TIMEOUT_S)
        response.raise_for_status()
        answer = response.json()
    except httpx.HTTPError as exc:
        answer = {"text": f"ERROR: {error_text(exc)}", "citations": [], "route": "error"}
    return answer, time.perf_counter() - started


def error_text(exc: httpx.HTTPError) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"{exc.response.status_code} {exc.response.text[:200]}"
    return type(exc).__name__


# ---------- report ----------


def build_report(repo_url: str, results: list[CaseResult], summary: Summary) -> str:
    lines = [
        "# RepoLens eval results",
        "",
        f"- Repo: {repo_url}",
        f"- Run: {datetime.now():%Y-%m-%d %H:%M}, {summary.total} cases",
        "- Scoring: keyword and file matching (no LLM judge); see `evals/scoring.py`",
        "",
        "## Totals",
        "",
        totals_table(summary),
        "",
        "## Per case",
        "",
        "| # | Question | Route (expected) | Expected file cited | Facts | Refusal | Result | Seconds |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for number, result in enumerate(results, start=1):
        lines.append(case_row(number, result))

    misses = [(number, result) for number, result in enumerate(results, start=1) if not result.passed]
    if misses:
        lines += ["", "## Misses", ""]
        lines += [miss_line(number, result) for number, result in misses]
    return "\n".join(lines) + "\n"


def totals_table(summary: Summary) -> str:
    rows = [
        ("Retrieval hit rate", percent(summary.retrieval_hit_rate)),
        ("Fact match", percent(summary.fact_match)),
        ("Route accuracy", percent(summary.route_accuracy)),
        ("Refusal accuracy (not in repo)", percent(summary.refusal_accuracy)),
        ("Cases passed", f"{summary.passed} / {summary.total}"),
        ("Latency p50 / max", f"{summary.p50_seconds:.1f} s / {summary.max_seconds:.1f} s"),
    ]
    return "\n".join(["| Metric | Score |", "|---|---|"] + [f"| {name} | {value} |" for name, value in rows])


def case_row(number: int, result: CaseResult) -> str:
    route = result.route if result.route_ok else f"**{result.route}** ({result.case.expected_route})"
    cells = [
        str(number),
        result.case.question.replace("|", "\\|"),
        route,
        yes_no(result.file_hit),
        f"{result.facts_found}/{result.facts_total}" if result.facts_total else "-",
        yes_no(result.refusal_ok),
        "PASS" if result.passed else "**FAIL**",
        f"{result.seconds:.1f}",
    ]
    return "| " + " | ".join(cells) + " |"


def miss_line(number: int, result: CaseResult) -> str:
    reasons = []
    if not result.route_ok:
        reasons.append(f"route `{result.route}`, expected `{result.case.expected_route}`")
    if result.file_hit is False:
        cited = ", ".join(result.cited_files) or "nothing"
        reasons.append(f"cited {cited}; expected one of {', '.join(result.case.expected_files)}")
    if result.missing_facts:
        reasons.append(f"missing facts: {', '.join(result.missing_facts)}")
    if result.refusal_ok is False:
        reasons.append("answered instead of refusing")
    if result.forbidden_found:
        reasons.append(f"forbidden text: {', '.join(result.forbidden_found)}")
    return f"- **{number}.** {result.case.question}: " + "; ".join(reasons)


def percent(rate: float | None) -> str:
    return "n/a" if rate is None else f"{rate:.0%}"


def yes_no(value: bool | None) -> str:
    if value is None:
        return "-"
    return "yes" if value else "**no**"


if __name__ == "__main__":
    sys.exit(main())
