"""The five language-model stages described in the Nala2BPMN paper."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field

from .builder import Branches, BuildError, branching_pairs, build_bpmn

from .model import GenerationError, LanguageModel

REPAIR_ATTEMPTS = 2


class StructuredOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Description(StructuredOutput):
    text: str


class Activity(StructuredOutput):
    name: str
    precondition: str | None


class Entities(StructuredOutput):
    start: str
    activities: list[Activity]
    ends: list[str]


class Dependency(StructuredOutput):
    source: str
    target: str


class Dependencies(StructuredOutput):
    relations: list[Dependency]


class Classification(StructuredOutput):
    source: str
    first: str
    second: str
    parallel: bool


class Classifications(StructuredOutput):
    pairs: list[Classification]


class Review(StructuredOutput):
    text: str
    entities: Entities
    problems: list[str] = Field(default_factory=list)


@dataclass
class Generation:
    graph: nx.DiGraph = field(default_factory=nx.DiGraph)
    problems: list[str] = field(default_factory=list)
    reformulation: str = ""
    reviewed_text: str = ""


def extract_entities(
    model: LanguageModel, text: str, *, reviewed: bool = False
) -> Entities:
    return model.ask(
        "entities_after_edit" if reviewed else "entities",
        "Extract exactly one start event, each distinct activity, and all end events. "
        "Events name states or triggers, not work. Give each activity one concise verb-led name. "
        "Use a null precondition where none is stated. Keep the labels unique and use the same "
        "activity for repeated execution."
        + (
            " Preserve the user's explicit activity and event names and edits."
            if reviewed
            else ""
        ),
        {"description": text},
        Entities,
    )


def prepare(model: LanguageModel, description: str) -> Review:
    if not description.strip():
        raise GenerationError("Enter a process description with at least one step")
    rewritten = model.ask(
        "reformulate",
        "Reformulate the possibly incomplete description as concise, readable process prose. "
        "Make the single start trigger, order of steps, decisions, independent parallel work, "
        "repetition and all termination points explicit. Preserve facts and distinguish parallel "
        "work from alternatives. Fill only missing information needed for a coherent process. "
        "Keep the scope to one instance, such as one order or one report. Delays caused by work "
        "on another instance do not restart this instance. For optional work within a parallel "
        "branch, identify the step that determines whether to do it and describe both the path "
        "that does the work and the path that skips it. "
        "For example, 'review the order and ship it if accepted' can end with an order rejected "
        "outcome when the review fails. Return the resulting prose as text.",
        {"description": description},
        Description,
    ).text
    if not rewritten:
        raise GenerationError("The reformulated description was empty")
    entities = extract_entities(model, rewritten)
    try:
        integrated = model.ask(
            "integrate_names",
            "Revise the description to incorporate the official names of every activity and start "
            "and end event exactly as given. Use the names in the prose where those actions and states "
            "occur, retaining order, branch conditions, repetition and termination. "
            "Introduce no new activities. Return readable text for user review.",
            {"description": rewritten, "entities": entities.model_dump()},
            Description,
        ).text
        if not integrated:
            raise GenerationError("The description with integrated names was empty")
    except GenerationError as error:
        return Review(text=rewritten, entities=entities, problems=[str(error)])
    return Review(text=integrated, entities=entities)


def dependency_graph(
    entities: Entities,
) -> tuple[nx.DiGraph, dict[str, str], list[str]]:
    graph = nx.DiGraph()
    names = {}
    problems = []
    items = [
        ("startEvent", entities.start),
        *(("task", activity.name) for activity in entities.activities),
        *(("endEvent", name) for name in entities.ends),
    ]
    for index, (kind, name) in enumerate(items, start=1):
        if not name or name in names:
            problems.append(f"Extracted an empty or duplicate {kind} name: {name!r}")
            continue
        node = f"n{index}"
        names[name] = node
        graph.add_node(node, kind=kind, name=name)
    if not entities.activities:
        problems.append("No activities were extracted")
    if not entities.ends:
        problems.append("No end events were extracted")
    return graph, names, problems


def apply_dependencies(
    graph: nx.DiGraph, names: dict[str, str], output: Dependencies
) -> list[str]:
    graph.clear_edges()
    problems = []
    for edge in output.relations:
        source, target = names.get(edge.source), names.get(edge.target)
        if source is None or target is None:
            problems.append(
                f"Unknown entity in dependency: {edge.source} → {edge.target}"
            )
        elif (
            graph.nodes[source]["kind"] == "endEvent"
            or graph.nodes[target]["kind"] == "startEvent"
        ):
            problems.append(f"Invalid event dependency: {edge.source} → {edge.target}")
        else:
            graph.add_edge(source, target)
    starts = [node for node, kind in graph.nodes(data="kind") if kind == "startEvent"]
    ends = [node for node, kind in graph.nodes(data="kind") if kind == "endEvent"]
    if len(starts) == 1 and ends:
        reachable = nx.descendants(graph, starts[0]) | set(starts)
        can_finish = set(ends).union(*(nx.ancestors(graph, node) for node in ends))
        for node in graph:
            if node not in reachable:
                problems.append(
                    f"Unreachable from the start: {graph.nodes[node]['name']}"
                )
            elif node not in can_finish:
                problems.append(f"No path to an end event: {graph.nodes[node]['name']}")
    return problems


def extract_dependencies(
    model: LanguageModel, description, entities, graph, names
) -> list[str]:
    payload = {"description": description, "entities": entities.model_dump()}
    rules = (
        "Extract all immediate dependencies using the exact names provided. A relation A → B "
        "means B can execute immediately after A finishes, without an intervening activity on that "
        "path. Include first tasks after the start, every branch and end, and feedback edges for "
        "repetition within the same process instance. Preserve actor handoffs and do not invent "
        "dependencies between independent branches. Use neither gateways nor transitive shortcuts. "
        "A start can only be a source and an end can only be a target. Every activity must be on "
        "a path from start to an end. If A is followed by B and C in parallel, and D follows both, "
        "use A→B, A→C, B→D, C→D. If B can then be followed by optional work E before D, "
        "include B→E, E→D and the skip edge B→D. Do not remove C→D."
    )
    best_edges = []
    best_problems = None
    for attempt in range(REPAIR_ATTEMPTS + 1):
        try:
            output = model.ask(
                "dependencies" if attempt == 0 else "repair_dependencies",
                rules
                if attempt == 0
                else (
                    rules
                    + " Address the validation problems. Return the entire corrected list."
                ),
                payload,
                Dependencies,
            )
        except GenerationError as error:
            graph.clear_edges()
            graph.add_edges_from(best_edges)
            return [*(best_problems or []), str(error)]
        problems = apply_dependencies(graph, names, output)
        if not problems:
            return []
        if best_problems is None or (len(problems), -len(graph.edges)) < (
            len(best_problems),
            -len(best_edges),
        ):
            best_problems = problems
            best_edges = list(graph.edges)
        payload = {
            "description": description,
            "entities": entities.model_dump(),
            "previous_output": output.model_dump(),
            "validation_problems": problems,
        }
    graph.clear_edges()
    graph.add_edges_from(best_edges)
    return best_problems or []


def classify_branches(model: LanguageModel, graph: nx.DiGraph, text: str) -> Branches:
    def label(node):
        return graph.nodes[node]["name"]

    pairs = {
        (label(source), frozenset((label(first), label(second)))): (
            source,
            frozenset((first, second)),
        )
        for source, first, second in branching_pairs(graph)
    }
    if not pairs:
        return {}
    output = model.ask(
        "classify_branches",
        "Classify each supplied pair of immediate successors in the context of its common source. "
        "Return true when both successor branches may run independently in the same instance. "
        "Return false for mutually exclusive alternatives, including doing or skipping work "
        "after a decision, or repeating versus continuing. Optional work in one branch does "
        "not make it exclusive with work that still occurs on an independent branch. Return "
        "every supplied pair exactly once, with its source and exact names.",
        {
            "description": text,
            "pairs": [
                {"source": source, "first": first, "second": second}
                for source, targets in pairs
                for first, second in [sorted(targets)]
            ],
        },
        Classifications,
    )
    result = {}
    for pair in output.pairs:
        key = pairs.get((pair.source, frozenset((pair.first, pair.second))))
        if key is None or key in result:
            raise GenerationError(
                "Branch classification returned an unknown or duplicate pair"
            )
        result[key] = pair.parallel
    if len(result) != len(pairs):
        raise GenerationError(
            f"Branch classification omitted {len(pairs) - len(result)} pair(s)"
        )
    return result


def complete(model: LanguageModel, review: Review, edited_text: str) -> Generation:
    result = Generation(
        reformulation=review.text,
        reviewed_text=edited_text.strip(),
        problems=list(review.problems),
    )
    entities = review.entities
    graph, names, problems = dependency_graph(entities)
    result.graph = graph
    try:
        if not result.reviewed_text:
            raise GenerationError("The reviewed description was empty")
        if result.reviewed_text != review.text:
            entities = extract_entities(model, result.reviewed_text, reviewed=True)
            graph, names, problems = dependency_graph(entities)
            result.graph = graph
        problems.extend(
            extract_dependencies(model, result.reviewed_text, entities, graph, names)
        )
        result.problems.extend(problems)
        if not problems:
            branches = classify_branches(model, graph, result.reviewed_text)
            result.graph = build_bpmn(graph, names[entities.start], branches)
    except (GenerationError, BuildError) as error:
        result.problems.append(str(error))
    return result


def generate(
    model: LanguageModel, text: str, edit: Callable[[str], str] = str
) -> Generation:
    try:
        reviewed = prepare(model, text)
    except GenerationError as error:
        return Generation(problems=[str(error)])
    try:
        edited_text = edit(reviewed.text)
    except GenerationError as error:
        graph, _, problems = dependency_graph(reviewed.entities)
        return Generation(
            graph, [*reviewed.problems, *problems, str(error)], reviewed.text
        )
    return complete(model, reviewed, edited_text)


def complexity(graph: nx.DiGraph) -> dict[str, int]:
    counts = Counter(kind for _, kind in graph.nodes(data="kind"))
    return {
        "activities": counts["task"],
        "sequence_flows": len(graph.edges),
        "gateways": counts["exclusiveGateway"] + counts["parallelGateway"],
        "exclusive_gateways": counts["exclusiveGateway"],
        "parallel_gateways": counts["parallelGateway"],
    }
