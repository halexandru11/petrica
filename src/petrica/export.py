"""BPMN 2.0 XML and diagram coordinates from Graphviz."""

from collections import defaultdict
import json
import shlex
import subprocess
from typing import Literal, TypedDict
from xml.etree import ElementTree as ET

from .builder import GATEWAYS, Edge, Graph
from .pipeline import Generation

NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
}
for prefix, namespace in NS.items():
    ET.register_namespace(prefix, namespace)


class ExportError(ValueError):
    pass


Bounds = tuple[float, float, float, float]
Point = tuple[float, float]
Status = Literal["success", "partial", "failed"]


class Rendered(TypedDict):
    status: Status
    diagram: str | None
    xml: str | None
    problems: list[str]


def dot_layout(graph: Graph) -> tuple[dict[str, Bounds], dict[Edge, list[Point]]]:
    dot = [
        "digraph Process {",
        "graph [rankdir=LR, ranksep=0.75, nodesep=0.6, splines=polyline];",
        'node [fixedsize=true, label=""];',
        "edge [arrowhead=none];",
    ]
    for node, data in graph.nodes(data=True):
        shape, width, height = {
            "task": ("box", 1.94, 0.9),
            "startEvent": ("circle", 0.5, 0.5),
            "endEvent": ("circle", 0.5, 0.5),
        }.get(data["kind"], ("diamond", 0.69, 0.69))
        dot.append(
            f"{json.dumps(node)} [shape={shape}, width={width}, height={height}];"
        )
    for source, target in graph.edges:
        dot.append(f"{json.dumps(source)} -> {json.dumps(target)};")
    dot.append("}")
    try:
        result = subprocess.run(
            ["dot", "-Tplain"],
            input="\n".join(dot),
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ExportError(
            f"Graphviz could not lay out the BPMN diagram: {error}"
        ) from error

    bounds: dict[str, Bounds] = {}
    routes: dict[Edge, list[Point]] = {}
    page_height = 0.0
    for line in result.stdout.splitlines():
        fields = shlex.split(line)
        if not fields:
            continue
        kind, *values = fields
        if kind == "graph":
            page_height = float(values[2]) * 72
        elif kind == "node":
            node, *coords = values[:5]
            x, y, width, height = (float(value) * 72 for value in coords)
            bounds[node] = (
                x - width / 2 + 40,
                page_height - y - height / 2 + 40,
                width,
                height,
            )
        elif kind == "edge":
            source, target, count, *coords = values
            points = [float(value) * 72 for value in coords[: 2 * int(count)]]
            routes[source, target] = [
                (x + 40, page_height - y + 40)
                for x, y in zip(points[::2], points[1::2])
            ]
    if set(bounds) != set(graph) or set(routes) != set(graph.edges):
        raise ExportError("Graphviz did not return coordinates for every BPMN element")
    return bounds, routes


def element(parent: ET.Element | None, tag: str, **attrs: str) -> ET.Element:
    prefix, name = tag.split(":")
    full_tag = f"{{{NS[prefix]}}}{name}"
    return (
        ET.Element(full_tag, attrs)
        if parent is None
        else ET.SubElement(parent, full_tag, attrs)
    )


def number(value: float) -> str:
    return f"{value:.2f}"


def bpmn_xml(graph: Graph, *, title: str, partial: bool = False) -> str:
    bounds, routes = dot_layout(graph)
    definitions = element(
        None, "bpmn:definitions", id="Definitions_1", targetNamespace="urn:petrica"
    )
    process = element(
        definitions, "bpmn:process", id="Process_1", name=title, isExecutable="false"
    )
    if partial:
        element(
            process, "bpmn:documentation"
        ).text = "Partial diagram: generation did not complete successfully."
    flow_ids = {
        edge: f"Flow_{index}" for index, edge in enumerate(graph.edges, start=1)
    }
    incoming: defaultdict[str, list[str]] = defaultdict(list)
    outgoing: defaultdict[str, list[str]] = defaultdict(list)
    for (source, target), flow_id in flow_ids.items():
        incoming[target].append(flow_id)
        outgoing[source].append(flow_id)
    for node, data in graph.nodes(data=True):
        kind = data["kind"]
        attrs: dict[str, str] = {"id": node}
        if name := data.get("name"):
            attrs["name"] = name
        if kind in GATEWAYS:
            splits = len(outgoing[node]) > 1
            joins = len(incoming[node]) > 1
            if splits and joins:
                attrs["gatewayDirection"] = "Mixed"
            elif splits:
                attrs["gatewayDirection"] = "Diverging"
            else:
                attrs["gatewayDirection"] = "Converging"
        current = element(process, f"bpmn:{kind}", **attrs)
        for flow_id in incoming[node]:
            element(current, "bpmn:incoming").text = flow_id
        for flow_id in outgoing[node]:
            element(current, "bpmn:outgoing").text = flow_id
    for (source, target), flow_id in flow_ids.items():
        element(
            process, "bpmn:sequenceFlow", id=flow_id, sourceRef=source, targetRef=target
        )

    diagram = element(definitions, "bpmndi:BPMNDiagram", id="Diagram_1")
    plane = element(diagram, "bpmndi:BPMNPlane", id="Plane_1", bpmnElement="Process_1")
    for node, coords in bounds.items():
        shape = element(plane, "bpmndi:BPMNShape", id=f"{node}_di", bpmnElement=node)
        if graph.nodes[node]["kind"] == "exclusiveGateway":
            shape.set("isMarkerVisible", "true")
        element(
            shape,
            "dc:Bounds",
            **dict(zip(("x", "y", "width", "height"), map(number, coords))),
        )
    for edge, points in routes.items():
        flow_id = flow_ids[edge]
        di_edge = element(
            plane, "bpmndi:BPMNEdge", id=f"{flow_id}_di", bpmnElement=flow_id
        )
        for x, y in points:
            element(di_edge, "di:waypoint", x=number(x), y=number(y))
    ET.indent(definitions)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        + ET.tostring(definitions, encoding="unicode")
        + "\n"
    )


def render_generation(result: Generation, title: str) -> Rendered:
    problems = list(result.problems)
    xml = None
    if result.graph.number_of_nodes():
        try:
            xml = bpmn_xml(result.graph, title=title, partial=bool(problems))
        except ExportError as error:
            problems.append(str(error))
    if xml is None:
        return {"status": "failed", "diagram": None, "xml": None, "problems": problems}
    status, diagram = (
        ("partial", "process.partial.bpmn") if problems else ("success", "process.bpmn")
    )
    return {"status": status, "diagram": diagram, "xml": xml, "problems": problems}
