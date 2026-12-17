from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from threading import Thread
from typing import Any
import unittest

from petrica.web import HOST, handler_for


class WebRequestTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer((HOST, 0), handler_for("medium"))
        Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def post(self, path: str, payload: object) -> tuple[int, Any]:
        connection = HTTPConnection(HOST, self.server.server_port)
        connection.request(
            "POST",
            path,
            json.dumps(payload),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        body = json.loads(response.read())
        connection.close()
        return response.status, body

    def test_reformulate_rejects_a_body_without_text(self):
        status, body = self.post("/reformulate", {"description": "Start"})
        self.assertEqual(status, 400)
        self.assertIn("text: Field required", body["problems"])

    def test_generate_validates_the_nested_review(self):
        review: dict[str, Any] = {
            "text": "Start",
            "entities": {"start": "Start", "activities": []},
        }
        status, body = self.post("/generate", {"text": "Start", "review": review})
        self.assertEqual(status, 400)
        self.assertEqual(body["problems"], ["review.entities.ends: Field required"])


if __name__ == "__main__":
    unittest.main()
