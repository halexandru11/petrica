import json
from typing import Any
import unittest

from pydantic import BaseModel

from petrica.schemas import api_schemas, inline_refs


class Node(BaseModel):
    children: list["Node"]


class SchemaExportTests(unittest.TestCase):
    def test_review_entities_are_inlined(self):
        review = api_schemas()["Review"]
        self.assertNotIn("$ref", json.dumps(review))
        self.assertNotIn("$defs", review)
        activity: dict[str, Any] = review["properties"]["entities"]["properties"][
            "activities"
        ]["items"]
        self.assertEqual(activity["required"], ["name", "precondition"])
        self.assertFalse(activity["additionalProperties"])
        self.assertEqual(review["required"], ["text", "entities", "problems"])

    def test_generate_request_accepts_a_review_without_problems(self):
        review = api_schemas()["GenerateRequest"]["properties"]["review"]
        self.assertEqual(review["required"], ["text", "entities"])

    def test_self_referencing_model_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "self-referencing schema Node"):
            inline_refs(Node.model_json_schema())


if __name__ == "__main__":
    unittest.main()
