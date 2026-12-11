import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from petrica.model import LanguageModel, require_login
from petrica.pipeline import Description


class CodexModelTests(unittest.TestCase):
    def test_signed_in_codex_uses_no_api_key_and_reports_turn_usage(self):
        with TemporaryDirectory() as directory:
            executable = Path(directory) / "codex"
            executable.write_text(
                f"#!{sys.executable}\n"
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "assert 'OPENAI_API_KEY' not in os.environ\n"
                "assert 'CODEX_API_KEY' not in os.environ\n"
                "assert 'CODEX_ACCESS_TOKEN' not in os.environ\n"
                "if sys.argv[1:] == ['login', 'status']:\n"
                "    print('Logged in using ChatGPT')\n"
                "    sys.exit(0)\n"
                "assert 'Start after submission.' in sys.stdin.read()\n"
                "answer = Path(sys.argv[sys.argv.index('--output-last-message') + 1])\n"
                "answer.write_text(json.dumps({'text': 'Request submitted'}))\n"
                "print(json.dumps({'type': 'turn.completed', 'usage': "
                "{'input_tokens': 100, 'output_tokens': 8}}))\n",
                encoding="utf-8",
            )
            executable.chmod(0o700)
            with patch.dict(
                os.environ,
                {
                    "PATH": directory + os.pathsep + os.environ["PATH"],
                    "OPENAI_API_KEY": "unused",
                    "CODEX_API_KEY": "unused",
                    "CODEX_ACCESS_TOKEN": "unused",
                },
            ):
                require_login()
                model = LanguageModel("medium")
                output = model.ask(
                    "reformulate",
                    "Rephrase the process.",
                    {"description": "Start after submission."},
                    Description,
                )
        self.assertEqual(output.text, "Request submitted")
        self.assertEqual(
            model.calls[0].get("usage"), {"input_tokens": 100, "output_tokens": 8}
        )
