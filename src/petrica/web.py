"""A loopback-only browser interface for the same workflow as the CLI."""

from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
import json
from pathlib import Path
from typing import cast

from pydantic import BaseModel, ConfigDict, ValidationError

from .export import render_generation
from .model import LanguageModel
from .pipeline import Review, complete, prepare

HOST = "127.0.0.1"
PAGE = Path(__file__).with_name("index.html")


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReformulateRequest(Request):
    text: str


class GenerateRequest(Request):
    text: str
    review: Review


class Problems(BaseModel):
    """The body of every error response."""

    problems: list[str]


def validation_problems(error: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(part) for part in item['loc']) or 'request'}: {item['msg']}"
        for item in error.errors()
    ]


def handler_for(effort: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def send_body(self, body: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, payload: object, status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_body(body, "application/json; charset=utf-8", status)

        def send_problems(self, problems: list[str], status: int) -> None:
            self.send_json(Problems(problems=problems).model_dump(), status)

        def local_request(self) -> bool:
            port = cast(HTTPServer, self.server).server_port
            address = f"{HOST}:{port}"
            if (
                self.headers.get("Host") != address
                or self.headers.get("Origin", f"http://{address}")
                != f"http://{address}"
            ):
                self.send_problems(["Open Petrica at its local address"], 403)
                return False
            return True

        def do_GET(self) -> None:
            if not self.local_request():
                return
            if self.path != "/":
                self.send_error(404)
                return
            self.send_body(PAGE.read_bytes(), "text/html; charset=utf-8")

        def do_POST(self) -> None:
            if not self.local_request():
                return
            if self.path not in ("/reformulate", "/generate"):
                self.send_error(404)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_problems(["Expected a JSON request"], 415)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 100_000:
                    raise ValueError("The request is empty or too large")
                body = self.rfile.read(size)
                response: object
                if self.path == "/reformulate":
                    request = ReformulateRequest.model_validate_json(body)
                    response = prepare(LanguageModel(effort), request.text).model_dump()
                else:
                    request = GenerateRequest.model_validate_json(body)
                    result = complete(LanguageModel(effort), request.review, request.text)
                    response = render_generation(result, title="Petrica process")
            except ValidationError as error:
                self.send_problems(validation_problems(error), 400)
                return
            except (ValueError, OSError) as error:
                self.send_problems([str(error)], 400)
                return
            self.send_json(response)

    return Handler


def serve(port: int, effort: str) -> None:
    with ThreadingHTTPServer((HOST, port), handler_for(effort)) as server:
        print(f"Petrica is available at http://{HOST}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
