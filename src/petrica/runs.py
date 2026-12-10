"""Save generation evidence and run the paper's eight PET cases."""

from collections.abc import Callable
import csv
import json
from pathlib import Path
import re
from time import perf_counter
from urllib.request import urlopen

from .export import render_generation
from .model import MODEL, LanguageModel
from .pipeline import Generation, complexity, generate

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


def dump_json(path: Path, data) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def record_run(
    folder: Path,
    text: str,
    title: str,
    model: LanguageModel,
    edit: Callable[[str], str] = str,
) -> dict:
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
    folder: Path, title: str, result: Generation, effort: str, calls, elapsed: float
) -> dict:
    for name, value in (
        ("reformulated", result.reformulation),
        ("reviewed", result.reviewed_text),
    ):
        if value:
            (folder / f"{name}.txt").write_text(value + "\n", encoding="utf-8")
    rendered = render_generation(result, title)
    xml = rendered.pop("xml")
    diagram = rendered["diagram"]
    if diagram:
        (folder / diagram).write_text(xml, encoding="utf-8")
    usages = [call["usage"] for call in calls if "usage" in call]
    report = {
        **rendered,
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
    result = {}
    for case in cases:
        key, document = next(
            (
                (key, doc)
                for key, doc in documents.items()
                if key.startswith(f"{case} - ")
            ),
            (None, None),
        )
        if document is None:
            raise ValueError(f"The PET dataset does not contain case {case}")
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


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def evaluate(
    folder: Path,
    cases: dict[str, tuple[str, str]],
    model: LanguageModel,
    dataset: Path | None,
):
    folder.mkdir(parents=True)
    dump_json(
        folder / "evaluation.json",
        {
            "source": PET_URL if dataset is None else str(dataset.resolve()),
            "cases": list(cases),
            "model": MODEL,
            "provider": "codex-cli",
            "effort": model.effort,
            "runs_per_case": 2,
            "selection": "Lowest mean of the five complexity counts among successful runs. Ties use run order.",
        },
    )
    summaries, review = [], []
    for case, (title, text) in cases.items():
        candidates = []
        for attempt in (1, 2):
            relative = Path(case) / f"run-{attempt}"
            report = record_run(folder / relative, text, title, model)
            print(f"{case} run {attempt}: {report['status']}", flush=True)
            metrics = report["complexity"] or {}
            summaries.append(
                {
                    "case": case,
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
            if report["status"] == "success":
                candidates.append((sum(metrics.values()), relative, report["diagram"]))
        if candidates:
            _, selected, diagram = min(candidates, key=lambda row: row[0])
            review.append(
                {
                    "case": case,
                    "description": str(selected / "description.txt"),
                    "diagram": str(selected / diagram),
                }
            )
        else:
            review.append(
                {
                    "case": case,
                    "description": str(Path(case) / "run-1" / "description.txt"),
                }
            )
    write_csv(
        folder / "runs.csv",
        [
            "case",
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
        ["case", "description", "diagram", *RATINGS, "notes"],
        review,
    )
