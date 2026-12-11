"""Save generation evidence and run the paper's eight PET cases."""

from collections.abc import Callable
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
from time import perf_counter
from typing import Any, TypedDict
from urllib.request import urlopen

from .export import Rendered, Status, render_generation
from .model import MODEL, Call, LanguageModel
from .pipeline import PROMPTS, Generation, complexity, generate

PET_COMMIT = "1eb6a13ae93e844783a5db9aaf940f5a0f587154"
PET_URL = (
    f"https://raw.githubusercontent.com/patriziobellan86/PETbaselines/{PET_COMMIT}/"
    "petdatasetgoldstandardbaselines.json"
)
PET_CASES = ("1.3", "3.2", "3.5", "3.6", "4.1", "5.4", "6.3", "6.4")
RATINGS = (
    "understandability",
    "correctness",
    "completeness",
    "relevance",
    "ease_of_updating",
)


class Report(TypedDict):
    """The contents of run.json."""

    status: Status
    diagram: str | None
    problems: list[str]
    model: str
    provider: str
    effort: str
    generation_seconds: float
    input_tokens: int
    output_tokens: int
    calls_with_token_usage: int
    complexity: dict[str, int] | None
    calls: list[Call]


def dump_json(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def prompts_digest() -> str:
    """Identify the prompt files, so a resumed evaluation uses the same prompts."""
    digest = hashlib.sha256()
    for path in sorted(PROMPTS.glob("*.md")):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def record_run(
    folder: Path,
    text: str,
    title: str,
    model: LanguageModel,
    edit: Callable[[str], str] = str,
) -> Report:
    folder.mkdir(parents=True)
    (folder / "description.txt").write_text(text, encoding="utf-8")
    started = perf_counter()
    calls_before = len(model.calls)
    result = generate(model, text, edit)
    return save_result(
        folder,
        title,
        result,
        model.effort,
        model.calls[calls_before:],
        perf_counter() - started,
    )


def save_result(
    folder: Path,
    title: str,
    result: Generation,
    effort: str,
    calls: list[Call],
    elapsed: float,
) -> Report:
    for name, value in (
        ("reformulated", result.reformulation),
        ("reviewed", result.reviewed_text),
    ):
        if value:
            (folder / f"{name}.txt").write_text(value + "\n", encoding="utf-8")
    rendered: Rendered = render_generation(result, title)
    diagram, xml = rendered["diagram"], rendered["xml"]
    if diagram and xml:
        (folder / diagram).write_text(xml, encoding="utf-8")
    usages = [call["usage"] for call in calls if "usage" in call]
    report: Report = {
        "status": rendered["status"],
        "diagram": diagram,
        "problems": rendered["problems"],
        "model": MODEL,
        "provider": "codex-cli",
        "effort": effort,
        "generation_seconds": round(elapsed, 3),
        "input_tokens": sum(usage["input_tokens"] for usage in usages),
        "output_tokens": sum(usage["output_tokens"] for usage in usages),
        "calls_with_token_usage": len(usages),
        "complexity": complexity(result.graph) if diagram else None,
        "calls": calls,
    }
    dump_json(folder / "run.json", report)
    return report


def load_cases(dataset: Path | None, cases: list[str]) -> dict[str, tuple[str, str]]:
    if dataset is None:
        with urlopen(PET_URL, timeout=30) as response:
            documents = json.load(response)["documents"]
    else:
        documents = json.loads(dataset.read_text(encoding="utf-8"))["documents"]
    result: dict[str, tuple[str, str]] = {}
    for case in cases:
        key = next((key for key in documents if key.startswith(f"{case} - ")), None)
        if key is None:
            raise ValueError(f"The PET dataset does not contain case {case}")
        document = documents[key]
        sentences = [
            " ".join(token["word"] for token in sentence["words"])
            for sentence in document["sentences"]
        ]
        text = " ".join(sentences)
        # The published JSON stores tokens rather than original spacing.
        text = re.sub(r"\s+([.,;:!?%)\]])", r"\1", text)
        text = re.sub(r"([(\[])\s+", r"\1", text)
        result[case] = (key.split(" - ", 1)[1], text.strip() + "\n")
    return result


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def evaluate(
    folder: Path,
    cases: dict[str, tuple[str, str]],
    model: LanguageModel,
    dataset: Path | None,
) -> None:
    settings = {
        "source": PET_URL if dataset is None else str(dataset.resolve()),
        "model": MODEL,
        "provider": "codex-cli",
        "effort": model.effort,
        "prompts": prompts_digest(),
        "runs_per_case": 2,
        "selection": "Lowest mean of the five complexity counts among successful runs. Ties use run order.",
    }
    # An existing folder resumes an interrupted evaluation with the same settings.
    settings_file = folder / "evaluation.json"
    if settings_file.is_file():
        if json.loads(settings_file.read_text(encoding="utf-8")) != settings:
            raise ValueError(
                f"{folder} holds an evaluation with different settings. "
                "Use a new output directory."
            )
    else:
        folder.mkdir(parents=True, exist_ok=True)
        dump_json(settings_file, settings)
    summaries: list[dict[str, Any]] = []
    review: list[dict[str, str]] = []
    for case, (title, text) in cases.items():
        candidates: list[tuple[int, Path, str]] = []
        for attempt in (1, 2):
            relative = Path(case) / f"run-{attempt}"
            run_file = folder / relative / "run.json"
            if run_file.is_file():
                report: Report = json.loads(run_file.read_text(encoding="utf-8"))
                print(f"{case} run {attempt}: {report['status']} (recorded)")
            else:
                # A folder without run.json was interrupted. Run it again.
                shutil.rmtree(folder / relative, ignore_errors=True)
                report = record_run(folder / relative, text, title, model)
                print(f"{case} run {attempt}: {report['status']}", flush=True)
            metrics = report["complexity"] or {}
            summaries.append(
                {
                    "case": case,
                    "title": title,
                    "run": attempt,
                    "status": report["status"],
                    "generation_seconds": report["generation_seconds"],
                    "input_tokens": report["input_tokens"],
                    "output_tokens": report["output_tokens"],
                    "token_usage_calls": report["calls_with_token_usage"],
                    "total_calls": len(report["calls"]),
                    "run_report": str(relative / "run.json"),
                    **metrics,
                }
            )
            if report["status"] == "success" and report["diagram"]:
                candidates.append((sum(metrics.values()), relative, report["diagram"]))
        if candidates:
            _, selected, diagram = min(candidates, key=lambda row: row[0])
            review.append(
                {
                    "case": case,
                    "title": title,
                    "description": str(selected / "description.txt"),
                    "diagram": str(selected / diagram),
                }
            )
        else:
            review.append(
                {
                    "case": case,
                    "title": title,
                    "description": str(Path(case) / "run-1" / "description.txt"),
                }
            )
    write_csv(
        folder / "runs.csv",
        [
            "case",
            "title",
            "run",
            "status",
            "generation_seconds",
            "input_tokens",
            "output_tokens",
            "token_usage_calls",
            "total_calls",
            "run_report",
            "activities",
            "sequence_flows",
            "gateways",
            "exclusive_gateways",
            "parallel_gateways",
        ],
        summaries,
    )
    write_csv(
        folder / "review.csv",
        ["case", "title", "description", "diagram", *RATINGS, "notes"],
        review,
    )
