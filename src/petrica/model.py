"""Structured generation through the locally signed-in Codex CLI."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any, NotRequired, TypedDict, TypeVar

from pydantic import BaseModel

MODEL = "gpt-6-luna"
EFFORTS = ("medium", "high", "xhigh")


class GenerationError(ValueError):
    pass


Output = TypeVar("Output", bound=BaseModel)


class Usage(TypedDict):
    input_tokens: int
    output_tokens: int


class Call(TypedDict):
    """The record of one model call, saved in run.json."""

    stage: str
    model: str
    usage: NotRequired[Usage]
    output: NotRequired[dict[str, Any]]
    error: NotRequired[str]
    seconds: NotRequired[float]


def run_codex(
    args: tuple[str, ...],
    *,
    cwd: Path | None = None,
    prompt: str | None = None,
    timeout: float = 180,
) -> subprocess.CompletedProcess[str]:
    # Without API keys in its environment, Codex uses the ChatGPT sign-in.
    environment = dict(os.environ)
    for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"):
        environment.pop(name, None)
    try:
        return subprocess.run(
            ["codex", *args],
            cwd=cwd,
            env=environment,
            input=prompt,
            stdin=subprocess.DEVNULL if prompt is None else None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise GenerationError(
            "Install the Codex CLI and make sure codex is on your path"
        ) from error
    except subprocess.TimeoutExpired as error:
        raise GenerationError("The Codex CLI timed out") from error
    except OSError as error:
        raise GenerationError(
            f"Could not run the Codex CLI: {error.strerror}"
        ) from error


def require_login() -> None:
    """Fail unless Codex is signed in with ChatGPT. Call once at startup."""
    status = run_codex(("login", "status"), timeout=15)
    output = (status.stdout + status.stderr).lower()
    if status.returncode or "logged in using chatgpt" not in output:
        raise GenerationError("Run codex login and sign in with ChatGPT")


class LanguageModel:
    def __init__(self, effort: str):
        self.effort = effort
        self.calls: list[Call] = []

    def ask(
        self,
        stage: str,
        instructions: str,
        data: dict[str, Any],
        schema: type[Output],
    ) -> Output:
        started = perf_counter()
        call: Call = {"stage": stage, "model": MODEL}
        self.calls.append(call)
        prompt = (
            f"{instructions}\n\nInput JSON:\n{json.dumps(data, ensure_ascii=False)}"
        )
        try:
            with TemporaryDirectory(prefix="petrica-codex-") as directory:
                work = Path(directory)
                schema_file = work / "schema.json"
                answer = work / "answer.json"
                schema_file.write_text(
                    json.dumps(schema.model_json_schema()), encoding="utf-8"
                )
                process = run_codex(
                    (
                        "exec",
                        "--ephemeral",
                        "--ignore-user-config",
                        "--ignore-rules",
                        "--skip-git-repo-check",
                        "--sandbox",
                        "read-only",
                        "--json",
                        "--model",
                        MODEL,
                        "--config",
                        f'model_reasoning_effort="{self.effort}"',
                        "--config",
                        'approval_policy="never"',
                        "--config",
                        'web_search="disabled"',
                        "--disable",
                        "shell_tool",
                        "--disable",
                        "unified_exec",
                        "--disable",
                        "apps",
                        "--disable",
                        "image_generation",
                        "--disable",
                        "multi_agent",
                        "--output-schema",
                        str(schema_file),
                        "--output-last-message",
                        str(answer),
                        "-",
                    ),
                    cwd=work,
                    prompt=prompt,
                )
                errors: list[str] = []
                for line in process.stdout.splitlines():
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if event["type"] == "turn.completed" and "usage" in event:
                        call["usage"] = event["usage"]
                    elif event["type"] == "turn.failed":
                        errors.append(
                            event.get("error", {}).get(
                                "message", "The Codex turn failed"
                            )
                        )
                if process.returncode or errors:
                    detail = (
                        errors[-1]
                        if errors
                        else f"Codex exited with status {process.returncode}"
                    )
                    raise GenerationError(detail)
                if not answer.is_file():
                    raise GenerationError("Codex did not return a structured answer")
                result = schema.model_validate_json(answer.read_text(encoding="utf-8"))
            call["output"] = result.model_dump()
            return result
        except (OSError, ValueError) as error:
            call["error"] = str(error)
            raise GenerationError(f"{stage}: {error}") from error
        finally:
            call["seconds"] = round(perf_counter() - started, 3)
