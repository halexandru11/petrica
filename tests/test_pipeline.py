import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from xml.etree import ElementTree as ET

from petrica.export import NS
from petrica.model import LanguageModel, Output
from petrica.pipeline import generate
from petrica.runs import evaluate, record_run


Script = list[tuple[str, dict[str, Any]]]


class ScriptedModel(LanguageModel):
    def __init__(self, outputs: Script):
        super().__init__("medium")
        self.outputs = iter(outputs)

    def ask(
        self,
        stage: str,
        instructions: str,
        data: dict[str, Any],
        schema: type[Output],
    ) -> Output:
        expected_stage, output = next(self.outputs)
        if expected_stage != stage:
            raise AssertionError(f"Expected {expected_stage}, got {stage}")
        self.calls.append({"stage": stage, "model": "scripted"})
        return schema.model_validate(output)


def entities(activity: str) -> dict[str, Any]:
    return {
        "start": "Request received",
        "activities": [{"name": activity, "precondition": None}],
        "ends": ["Request resolved"],
    }


def dependencies(activity: str) -> dict[str, Any]:
    return {
        "relations": [
            {"source": "Request received", "target": activity},
            {"source": activity, "target": "Request resolved"},
        ]
    }


INITIAL: Script = [
    ("reformulate", {"text": "The request is reviewed after it is received."}),
    ("entities", entities("Review request")),
    (
        "integrate_names",
        {"text": "Request received, then Review request, then Request resolved."},
    ),
]


class PipelineTests(unittest.TestCase):
    def test_review_edit_controls_extraction_and_the_exported_diagram(self):
        model = ScriptedModel(
            [
                *INITIAL,
                ("entities_after_edit", entities("Approve request")),
                ("dependencies", dependencies("Approve request")),
            ]
        )
        with TemporaryDirectory() as temp:
            path = Path(temp) / "edited"
            run = record_run(
                path,
                "Review the request.",
                "Request",
                model,
                lambda text: text.replace("Review request", "Approve request"),
            )
            self.assertEqual(run["status"], "success")
            assert run["diagram"] is not None
            diagram = ET.parse(path / run["diagram"])
            task = diagram.find(".//bpmn:task", NS)
            assert task is not None
            self.assertEqual(task.get("name"), "Approve request")
            self.assertEqual(len(diagram.findall(".//bpmndi:BPMNShape", NS)), 3)
            self.assertEqual(len(diagram.findall(".//bpmndi:BPMNEdge", NS)), 2)

    def test_a_dependency_repair_can_complete_a_run(self):
        model = ScriptedModel(
            [
                *INITIAL,
                (
                    "dependencies",
                    {"relations": dependencies("Review request")["relations"][:1]},
                ),
                ("repair_dependencies", dependencies("Review request")),
            ]
        )
        result = generate(model, "Review the request.")
        self.assertEqual(result.problems, [])
        self.assertEqual(len(result.graph.edges), 2)

    def test_evaluation_keeps_partial_run_but_selects_success_for_review(self):
        incomplete = {"relations": dependencies("Review request")["relations"][:1]}
        model = ScriptedModel(
            [
                *INITIAL,
                ("dependencies", incomplete),
                ("repair_dependencies", incomplete),
                ("repair_dependencies", incomplete),
                *INITIAL,
                ("dependencies", dependencies("Review request")),
            ]
        )
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "evaluation"
            evaluate(folder, {"1.3": ("Request", "Review the request.")}, model, None)
            partial = folder / "1.3" / "run-1" / "process.partial.bpmn"
            diagram = ET.parse(partial)
            self.assertIsNotNone(diagram.find(".//bpmn:documentation", NS))
            self.assertEqual(len(diagram.findall(".//bpmn:sequenceFlow", NS)), 1)
            with (folder / "runs.csv").open() as report:
                self.assertEqual(
                    [row["status"] for row in csv.DictReader(report)],
                    ["partial", "success"],
                )
            with (folder / "review.csv").open() as report:
                self.assertEqual(
                    next(csv.DictReader(report))["diagram"], "1.3/run-2/process.bpmn"
                )

    def test_evaluation_resumes_without_repeating_recorded_runs(self):
        cases = {"1.3": ("Request", "Review the request.")}
        complete_run = [*INITIAL, ("dependencies", dependencies("Review request"))]
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "evaluation"
            evaluate(folder, cases, ScriptedModel(complete_run * 2), None)
            # Simulate an interruption during the second run.
            (folder / "1.3" / "run-2" / "run.json").unlink()
            model = ScriptedModel(complete_run)
            evaluate(folder, cases, model, None)
            self.assertEqual(len(model.calls), len(complete_run))
            with (folder / "runs.csv").open() as report:
                rows = list(csv.DictReader(report))
            self.assertEqual([row["status"] for row in rows], ["success", "success"])

            model.effort = "high"
            with self.assertRaises(ValueError):
                evaluate(folder, cases, model, None)
