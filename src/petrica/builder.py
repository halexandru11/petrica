"""Gateway discovery and loop reconstruction from a dependency graph.

This follows section 3 of the Nala2BPMN technical report:
https://github.com/NourEldin-Ali/NaLa2BPMN/blob/d5963d09db4d8ad4833a5c2ffae6dcda7e4b3c9e/Nala2BPMN___technical_report.pdf

build_bpmn runs its three steps: loop filtering (3.1), split and join
discovery (3.2, Algorithms 1-5), and loop construction (3.3, Algorithms 6-9).
Comments name the report's algorithm and line numbers where a function
implements them, and say where Petrica deviates.
"""

from collections import defaultdict
from collections.abc import Callable, Iterator
from itertools import combinations
from typing import TypeAlias

import networkx as nx

PARALLEL = "parallelGateway"
EXCLUSIVE = "exclusiveGateway"
GATEWAYS = {PARALLEL, EXCLUSIVE}

# The networkx stubs are generic, but the runtime class is not subscriptable.
Graph: TypeAlias = "nx.DiGraph[str]"
Edge = tuple[str, str]
Branches = dict[tuple[str, frozenset[str]], bool]
IsParallel = Callable[[str, str], bool]
Loop = tuple[list[str], list[str]]


class BuildError(ValueError):
    pass


def new_graph() -> Graph:
    return nx.DiGraph()


def branching_pairs(graph: Graph) -> Iterator[tuple[str, str, str]]:
    """Yield pairs of immediate successors needing a branching relation (Def. 4)."""
    for source in graph:
        for first, second in combinations(sorted(graph.successors(source)), 2):
            yield source, first, second


def filter_loops(graph: Graph, start: str) -> set[Edge]:
    """Return the looping edges (section 3.1, Definition 6).

    A cycle's looping edge is the edge into the vertex where a path from the
    start first enters the cycle, without visiting other cycle vertices.
    """
    back_edges: set[Edge] = set()
    for cycle in nx.simple_cycles(graph):
        for index, entry in enumerate(cycle):
            outside = graph.subgraph(set(graph) - (set(cycle) - {entry}))
            if start in outside and nx.has_path(outside, start, entry):
                back_edges.add((cycle[index - 1], entry))
    return back_edges


def longest_first_edges(graph: Graph, start: str) -> list[Edge]:
    """Order the edges of the acyclic graph as OrderedDF does (Algorithm 1, line 5).

    The report walks all paths from the start, longest first, and lists each
    edge on its first visit. That visit is on the longest path containing the
    edge. A longest prefix and suffix give that path without enumerating all
    paths. Ties use the lexical order of the paths.
    """
    order = list(nx.topological_sort(graph))
    prefixes: dict[str, tuple[str, ...]] = {start: (start,)}
    suffixes: dict[str, tuple[str, ...]] = {}

    def path_key(path: tuple[str, ...]) -> tuple[int, tuple[str, ...]]:
        return -len(path), path

    for node in order:
        if node == start:
            continue
        paths = (
            prefixes[p] + (node,) for p in graph.predecessors(node) if p in prefixes
        )
        prefix = min(paths, key=path_key, default=None)
        if prefix is not None:
            prefixes[node] = prefix
    for node in reversed(order):
        paths = ((node,) + suffixes[s] for s in graph.successors(node))
        suffixes[node] = min(paths, key=path_key, default=(node,))
    return sorted(
        graph.edges,
        key=lambda edge: path_key(prefixes[edge[0]] + suffixes[edge[1]])
        + (len(prefixes[edge[0]]),),
    )


def merge_loops(dag: Graph, back_edges: set[Edge]) -> list[Loop]:
    """Group looping edges into (sources, targets) blocks (Algorithms 6 and 7).

    Algorithm 6 merges edges with the same source whose targets have the same
    successors. Algorithm 7 then merges groups with the same targets whose
    sources have the same predecessors.
    """
    by_source: defaultdict[tuple[str, frozenset[str]], set[str]] = defaultdict(set)
    for source, target in sorted(back_edges):
        by_source[source, frozenset(dag.successors(target))].add(target)
    by_target: defaultdict[tuple[frozenset[str], frozenset[str]], set[str]] = (
        defaultdict(set)
    )
    for (source, _), targets in by_source.items():
        by_target[frozenset(targets), frozenset(dag.predecessors(source))].add(source)
    return [
        (sorted(sources), sorted(targets))
        for (targets, _), sources in by_target.items()
    ]


class GatewayBuilder:
    """The BPMN model M while Algorithms 1-5 and 8-9 add gateways to it.

    The model starts with the activities and events and no flows.
    """

    def __init__(self, dependency: Graph, branches: Branches):
        self.model: Graph = nx.create_empty_copy(dependency)
        self.branches = branches
        self.gateway_count = 0

    def gateway(self, kind: str) -> str:
        self.gateway_count += 1
        node = f"g{self.gateway_count}"
        while node in self.model:
            self.gateway_count += 1
            node = f"g{self.gateway_count}"
        self.model.add_node(node, kind=kind)
        return node

    def kind(self, node: str) -> str:
        return self.model.nodes[node]["kind"]

    def reaches_entities(self, node: str, *, reverse: bool = False) -> set[str]:
        """Return TSucc, or TPred with reverse (Definition 5), for a node of M."""
        if self.kind(node) not in GATEWAYS:
            return {node}
        neighbors = (
            self.model.predecessors(node) if reverse else self.model.successors(node)
        )
        return set[str]().union(
            *(self.reaches_entities(n, reverse=reverse) for n in neighbors)
        )

    def insert_split(
        self, parent: str, current: str, target: str, parallel: IsParallel
    ) -> str:
        """Add a split to target after parent, and return the split that gets it.

        current is the existing successor of parent. This implements
        AddSplitGateways (Algorithm 2) and AddRecursiveSplitGateway
        (Algorithm 3). When the activities reached through current all have
        the same branching relation to target, target joins current if current
        is a split of that type (Algorithm 3, lines 4-6). Otherwise a new
        gateway goes between parent and current (Algorithm 2, lines 3-7, and
        Algorithm 3, lines 7-18). When the relations differ, the split
        recurses into the one branch that differs (Algorithm 3, lines 19-24).

        Petrica deviation: when several branches differ, all of them with the
        opposite relation, they are first grouped under a new gateway of
        current's type. The report does not cover this case.
        """
        children = list(self.model.successors(current))
        is_split = self.kind(current) in GATEWAYS and len(children) > 1

        # A join can be a branch endpoint. Treat it as the first activity
        # reached through that join when looking up the branching relation.
        def relations(node: str) -> set[bool]:
            return {parallel(leaf, target) for leaf in self.reaches_entities(node)}

        current_relations = relations(current)
        if len(current_relations) == 1:
            kind = PARALLEL if True in current_relations else EXCLUSIVE
            if is_split and self.kind(current) == kind:
                self.model.add_edge(current, target)
                return current
            split = self.gateway(kind)
            self.model.remove_edge(parent, current)
            self.model.add_edges_from(
                [(parent, split), (split, current), (split, target)]
            )
            return split
        if not is_split:
            raise BuildError(
                f"Cannot represent the branching relations leading to {target}"
            )

        same_type = self.kind(current) == PARALLEL
        nested = [child for child in children if relations(child) != {same_type}]
        if len(nested) == 1:
            return self.insert_split(current, nested[0], target, parallel)
        if len(nested) < len(children) and all(
            relations(child) == {not same_type} for child in nested
        ):
            group = self.gateway(self.kind(current))
            self.model.remove_edges_from((current, child) for child in nested)
            self.model.add_edges_from((group, child) for child in nested)
            self.model.add_edge(current, group)
            return self.insert_split(current, group, target, parallel)
        raise BuildError(
            f"Incompatible parallel and exclusive relations leading to {target}"
        )

    def add_dependency(self, source: str, target: str) -> None:
        """Add one ordered dependency (Algorithm 1, lines 6-15).

        A source with no outgoing flow connects directly. Otherwise a split is
        added first. A target with no incoming flow connects directly.
        Otherwise a join is added.

        Petrica deviation: the report types a join after the last split added,
        its gateway reference GR. Petrica uses the nearest split that is an
        ancestor of the new branch and also reaches the target's existing
        predecessor.
        """
        previous = next(iter(self.model.predecessors(target)), None)
        current = next(iter(self.model.successors(source)), None)
        if current is None:
            new_source = source
        else:

            def parallel(first: str, second: str) -> bool:
                key = source, frozenset((first, second))
                if key not in self.branches:
                    raise BuildError(
                        f"Missing branching relation at {source}: {first}, {second}"
                    )
                return self.branches[key]

            new_source = self.insert_split(source, current, target, parallel)
            # Insert the join before connecting the new branch to the target.
            self.model.remove_edge(new_source, target)
        if previous is None:
            self.model.add_edge(new_source, target)
            return

        ancestors = nx.ancestors(self.model, new_source) | {new_source}
        for split in reversed(list(nx.topological_sort(self.model))):
            if split not in ancestors or self.kind(split) not in GATEWAYS:
                continue
            # The new outgoing branch is detached during join discovery.
            if self.model.out_degree(split) + (split == new_source) < 2:
                continue
            if nx.has_path(self.model, split, previous):
                self.insert_join(new_source, previous, target, split)
                return
        raise BuildError(f"No common split for the paths joining at {target}")

    def insert_join(self, source: str, current: str, target: str, split: str) -> None:
        """Join source with current before target, using split's gateway type.

        This implements AddJoinGateways (Algorithm 4) and
        AddNestingJoinGateway (Algorithm 5). If current is a join whose
        predecessors all come from split and it has split's type, source joins
        it (Algorithm 5, lines 3-5). If only some predecessors come from split,
        a new join gathers them (lines 16-22), or the join recurses into the
        single one (lines 23-32). Otherwise a new join goes between current
        and target (Algorithm 4, lines 3-7, and Algorithm 5, lines 6-15).
        """
        predecessors = list(self.model.predecessors(current))
        kind = self.kind(split)
        if self.kind(current) in GATEWAYS and len(predecessors) > 1:
            related = [
                node for node in predecessors if nx.has_path(self.model, split, node)
            ]
            if len(related) == len(predecessors) and self.kind(current) == kind:
                self.model.add_edge(source, current)
                return
            if 0 < len(related) < len(predecessors):
                if len(related) == 1:
                    self.insert_join(source, related[0], current, split)
                else:
                    join = self.gateway(kind)
                    self.model.remove_edges_from((node, current) for node in related)
                    self.model.add_edges_from(
                        (node, join) for node in [*related, source]
                    )
                    self.model.add_edge(join, current)
                return

        join = self.gateway(kind)
        self.model.remove_edge(current, target)
        self.model.add_edges_from([(current, join), (source, join), (join, target)])

    def add_loops(self, loops: list[Loop]) -> None:
        """Connect each loop's source block back to its target block (Algorithm 9).

        An exclusive gateway is added after the source block if it already has
        outgoing flows, and before the target block if it already has incoming
        flows. Loops sharing a source or target block reuse those gateways.
        """
        planned = [
            (self.loop_exit(sources), self.loop_entry(targets))
            for sources, targets in loops
        ]
        splits: dict[str, str] = {}
        joins: dict[str, str] = {}
        for source, target in planned:
            if source not in splits:
                existing = list(self.model.successors(source))
                splits[source] = self.gateway(EXCLUSIVE) if existing else source
                if existing:
                    split = splits[source]
                    self.model.remove_edges_from((source, node) for node in existing)
                    self.model.add_edges_from(
                        [(source, split), *((split, node) for node in existing)]
                    )
            if target not in joins:
                existing = list(self.model.predecessors(target))
                joins[target] = self.gateway(EXCLUSIVE) if existing else target
                if existing:
                    join = joins[target]
                    self.model.remove_edges_from((node, target) for node in existing)
                    self.model.add_edges_from(
                        [*((node, join) for node in existing), (join, target)]
                    )
            self.model.add_edge(splits[source], joins[target])

    def loop_exit(self, sources: list[str]) -> str:
        """Return the source block of a loop (Algorithm 9, line 3).

        Several sources need a common join. If none exists and the sources
        have no outgoing flows, the block is completed with a join of the same
        type as their lowest common split (Algorithm 8, lines 3-6).
        """
        if len(sources) == 1:
            return sources[0]
        members = set(sources)
        for node in self.model:
            if (
                self.kind(node) in GATEWAYS
                and self.reaches_entities(node, reverse=True) == members
            ):
                return node
        if any(self.model.out_degree(node) for node in sources):
            raise BuildError(
                f"Cannot find a common exit for the loop from {', '.join(sources)}"
            )
        common = set[str].intersection(*(nx.ancestors(self.model, node) for node in sources))
        for node in reversed(list(nx.topological_sort(self.model))):
            if (
                node in common
                and self.kind(node) in GATEWAYS
                and self.model.out_degree(node) > 1
            ):
                join = self.gateway(self.kind(node))
                self.model.add_edges_from((source, join) for source in sources)
                return join
        raise BuildError(f"Cannot complete the loop block from {', '.join(sources)}")

    def loop_entry(self, targets: list[str]) -> str:
        """Return the target block of a loop (Algorithm 9, line 4).

        Several targets need a common split. If none exists and the targets
        have no incoming flows, a temporary node splits to each target and is
        then removed (Algorithm 8, lines 7-11).
        """
        if len(targets) == 1:
            return targets[0]
        members = set(targets)
        for node in self.model:
            if self.kind(node) in GATEWAYS and self.reaches_entities(node) == members:
                return node
        if any(self.model.in_degree(node) for node in targets):
            raise BuildError(
                f"Cannot find a common entry for the loop to {', '.join(targets)}"
            )
        parallel_pairs = {
            pair for (_, pair), is_parallel in self.branches.items() if is_parallel
        }

        def parallel(first: str, second: str) -> bool:
            return frozenset((first, second)) in parallel_pairs

        anchor = self.gateway(EXCLUSIVE)
        self.model.add_edge(anchor, targets[0])
        for target in targets[1:]:
            self.insert_split(
                anchor, next(iter(self.model.successors(anchor))), target, parallel
            )
        entry = next(iter(self.model.successors(anchor)))
        self.model.remove_node(anchor)
        return entry


def build_bpmn(dependency: Graph, start: str, branches: Branches) -> Graph:
    """Build the BPMN model from a dependency graph and its branching relations."""
    back_edges = filter_loops(dependency, start)
    dag = dependency.copy()
    dag.remove_edges_from(back_edges)
    if not nx.is_directed_acyclic_graph(dag) or nx.descendants(dag, start) | {
        start
    } != set(dag):
        raise BuildError(
            "Loop filtering did not produce an acyclic graph reachable from the start"
        )
    builder = GatewayBuilder(dependency, branches)
    for source, target in longest_first_edges(dag, start):
        builder.add_dependency(source, target)
    builder.add_loops(merge_loops(dag, back_edges))
    # Petrica addition: check that the gateways preserve the dependency graph.
    # Following gateway-only paths from each node must reach exactly its
    # immediate successors in the dependency graph.
    for source in dependency:
        targets: set[str] = set()
        visited: set[str] = set()
        queue = list(builder.model.successors(source))
        while queue:
            target = queue.pop()
            if target in visited:
                continue
            visited.add(target)
            if target in dependency:
                targets.add(target)
            else:
                queue.extend(builder.model.successors(target))
        if targets != set(dependency.successors(source)):
            name = dependency.nodes[source].get("name", source)
            raise BuildError(
                f"Gateway construction changed the immediate successors of {name}"
            )
    return builder.model
