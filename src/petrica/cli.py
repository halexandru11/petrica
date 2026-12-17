"""Command line entry points for generation and evaluation."""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

from .model import EFFORTS, GenerationError, LanguageModel, require_login
from .runs import PET_CASES, evaluate, load_cases, record_run
from .web import serve


def edit_in_editor(text: str) -> str:
    editor = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "process.txt"
        path.write_text(text + "\n", encoding="utf-8")
        try:
            subprocess.run([*editor, str(path)], check=True)
            return path.read_text(encoding="utf-8")
        except (OSError, subprocess.SubprocessError) as error:
            raise GenerationError(
                f"Could not review the reformulation: {error}"
            ) from error


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate BPMN using the Nala2BPMN method"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="generate BPMN from a text file")
    generate.add_argument("description", type=Path)
    generate.add_argument(
        "--review", action="store_true", help="edit the reformulation before generation"
    )
    evaluation = commands.add_parser(
        "evaluate", help="run the Nala2BPMN PET evaluation"
    )
    evaluation.add_argument(
        "--cases", nargs="+", choices=PET_CASES, default=list(PET_CASES)
    )
    evaluation.add_argument(
        "--dataset", type=Path, help="use a local copy of the PET JSON"
    )
    web = commands.add_parser("serve", help="serve the API for the web frontend")
    web.add_argument("--port", type=int, default=8000)
    for command in (generate, evaluation):
        command.add_argument(
            "--output",
            type=Path,
            required=True,
            help="directory for diagrams and evidence. "
            "An existing evaluation directory is resumed.",
        )
    for command in (generate, evaluation, web):
        command.add_argument(
            "--effort",
            choices=EFFORTS,
            default="medium",
            help="GPT-6 Luna reasoning effort",
        )
    args = parser.parse_args()
    try:
        require_login()
        if args.command == "serve":
            serve(args.port, args.effort)
            return 0
        model = LanguageModel(args.effort)
        if args.command == "evaluate":
            cases = load_cases(args.dataset, args.cases)
            evaluate(args.output, cases, model, args.dataset)
            print(f"Evaluation written to {args.output}")
            return 0
        if args.output.exists():
            raise ValueError(f"Output directory already exists: {args.output}")
        text = args.description.read_text(encoding="utf-8")
        report = record_run(
            args.output,
            text,
            args.description.stem,
            model,
            edit_in_editor if args.review else str,
        )
        for problem in report["problems"]:
            print(problem, file=sys.stderr)
        if report["diagram"]:
            print(args.output / report["diagram"])
        if report["status"] != "success":
            print(
                f"Generation {report['status']}. Details: {args.output / 'run.json'}",
                file=sys.stderr,
            )
            return 1
        return 0
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
