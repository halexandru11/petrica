"""Gateway discovery and loop reconstruction from a dependency graph."""

from collections import defaultdict
from collections.abc import Callable
from itertools import combinations

import networkx as nx

PARALLEL = "parallelGateway"
EXCLUSIVE = "exclusiveGateway"
GATEWAYS = {PARALLEL, EXCLUSIVE}

Edge = tuple[str, str]
Branches = dict[tuple[str, frozenset[str]], bool]
IsParallel = Callable[[str, str], bool]


class BuildError(ValueError):
    pass


def branching_pairs(graph: nx.DiGraph):
    for source in graph:
        for first, second in combinations(sorted(graph.successors(source)), 2):
            yield source, first, second


def filter_loops(graph: nx.DiGraph, start: str) -> set[Edge]:
    """Cut the edge returning to each cycle entry reachable from outside the cycle."""
    back_edges = set()
    for cycle in nx.simple_cycles(graph):
        for index, entry in enumerate(cycle):
            outside = graph.subgraph(set(graph) - (set(cycle) - {entry}))
            if start in outside and nx.has_path(outside, start, entry):
                back_edges.add((cycle[index - 1], entry))
    return back_edges


def longest_first_edges(graph: nx.DiGraph, start: str) -> list[Edge]:
    # The first visit to an edge is on the longest path that contains it.
    # A longest prefix and suffix give that path without enumerating all paths.
    order = list(nx.topological_sort(graph))
    prefixes = {start: (start,)}
    suffixes = {}

    def path_key(path):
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


def merge_loops(dag: nx.DiGraph, back_edges: set[Edge]):
    by_source = defaultdict(set)
    for source, target in sorted(back_edges):
        by_source[source, frozenset(dag.successors(target))].add(target)
    by_target = defaultdict(set)
    for (source, _), targets in by_source.items():
        by_target[frozenset(targets), frozenset(dag.predecessors(source))].add(source)
    return [
        (sorted(sources), sorted(targets))
        for (targets, _), sources in by_target.items()
    ]


class GatewayBuilder:
    def __init__(self, dependency: nx.DiGraph, branches: Branches):
        self.model = nx.create_empty_copy(dependency)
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
        if self.kind(node) not in GATEWAYS:
            return {node}
        neighbors = (
            self.model.predecessors(node) if reverse else self.model.successors(node)
        )
        return set().union(
            *(self.reaches_entities(n, reverse=reverse) for n in neighbors)
        )

    def insert_split(
        self, parent: str, current: str, target: str, parallel: IsParallel
    ) -> str:
        children = list(self.model.successors(current))
        is_split = self.kind(current) in GATEWAYS and len(children) > 1

        # A join can be a branch endpoint. Treat it as the first activity
        # reached through that join when looking up the branching relation.
        def relations(node):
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
        previous = next(iter(self.model.predecessors(target)), None)
        current = next(iter(self.model.successors(source)), None)
        if current is None:
            new_source = source
        else:

            def parallel(first, second):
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

    def add_loops(self, loops) -> None:
        planned = [
            (self.loop_exit(sources), self.loop_entry(targets))
            for sources, targets in loops
        ]
        splits, joins = {}, {}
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
        common = set.intersection(*(nx.ancestors(self.model, node) for node in sources))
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

        def parallel(first, second):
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


def build_bpmn(dependency: nx.DiGraph, start: str, branches: Branches) -> nx.DiGraph:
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
    # Collapsing gateway-only paths must yield the original immediate dependencies.
    for source in dependency:
        targets = set()
        visited = set()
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
