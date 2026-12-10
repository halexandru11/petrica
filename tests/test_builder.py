import unittest

import networkx as nx

from petrica.builder import (
    EXCLUSIVE,
    PARALLEL,
    branching_pairs,
    build_bpmn,
    filter_loops,
    merge_loops,
)


def dependency(edges: str, ends: str):
    graph = nx.DiGraph(map(tuple, edges.split()))
    nx.set_node_attributes(graph, "task", "kind")
    graph.nodes["s"]["kind"] = "startEvent"
    for end in ends:
        graph.nodes[end]["kind"] = "endEvent"
    return graph


def branches(graph, parallel=()):
    parallel = {frozenset(pair) for pair in parallel}
    return {
        (source, frozenset((first, second))): frozenset((first, second)) in parallel
        for source, first, second in branching_pairs(graph)
    }


class BuilderTests(unittest.TestCase):
    def assert_gateway(self, model, node, kind, before, after):
        self.assertEqual(model.nodes[node]["kind"], kind)
        self.assertEqual(set(model.predecessors(node)), set(before))
        self.assertEqual(set(model.successors(node)), set(after))

    def test_report_example_combines_four_loop_edges_and_nests_branches(self):
        graph = dependency(
            "sa ac ce eh hk kl l2 cf fh ad di ik dj jk ab b1 ee ef fe ff", "12"
        )
        back_edges = filter_loops(graph, "s")
        self.assertEqual(back_edges, {("e", "e"), ("e", "f"), ("f", "e"), ("f", "f")})
        dag = graph.copy()
        dag.remove_edges_from(back_edges)
        self.assertEqual(merge_loops(dag, back_edges), [(["e", "f"], ["e", "f"])])

        model = build_bpmn(graph, "s", branches(graph, ("cd", "ef")))
        outer = next(model.successors("a"))
        parallel = next(node for node in model.successors(outer) if node != "b")
        self.assert_gateway(model, outer, EXCLUSIVE, ["a"], ["b", parallel])
        self.assert_gateway(model, parallel, PARALLEL, [outer], ["c", "d"])

        split = next(model.predecessors("e"))
        join = next(model.successors("e"))
        retry = next(model.successors(join))
        entry = next(model.predecessors(split))
        self.assert_gateway(model, split, PARALLEL, [entry], ["e", "f"])
        self.assert_gateway(model, join, PARALLEL, ["e", "f"], [retry])
        self.assert_gateway(model, retry, EXCLUSIVE, [join], ["h", entry])
        self.assert_gateway(model, entry, EXCLUSIVE, ["c", retry], [split])

        d_join = next(model.successors("i"))
        final_join = next(model.predecessors("k"))
        self.assert_gateway(model, d_join, EXCLUSIVE, ["i", "j"], [final_join])
        self.assert_gateway(model, final_join, PARALLEL, ["h", d_join], ["k"])

    def test_long_loop_cuts_the_return_to_the_entry(self):
        graph = dependency("sa ab bc ca cz", "z")
        self.assertEqual(filter_loops(graph, "s"), {("c", "a")})
        model = build_bpmn(graph, "s", branches(graph))
        entry = next(model.successors("s"))
        retry = next(model.successors("c"))
        self.assert_gateway(model, entry, EXCLUSIVE, ["s", retry], ["a"])
        self.assert_gateway(model, retry, EXCLUSIVE, ["c"], [entry, "z"])

    def test_loop_completes_unfinished_parallel_block(self):
        graph = dependency("sa ab bz ac ce cf eb fb", "z")
        model = build_bpmn(graph, "s", branches(graph, ("ef",)))
        join = next(model.successors("e"))
        self.assert_gateway(
            model, join, PARALLEL, ["e", "f"], [next(model.predecessors("b"))]
        )

    def test_a_branch_can_skip_a_task_and_rejoin_directly(self):
        graph = dependency("sa ab ac bc cz", "z")
        model = build_bpmn(graph, "s", branches(graph))
        split = next(model.successors("a"))
        join = next(model.predecessors("c"))
        self.assert_gateway(model, split, EXCLUSIVE, ["a"], ["b", join])
        self.assert_gateway(model, join, EXCLUSIVE, ["b", split], ["c"])

    def test_optional_task_inside_a_parallel_branch_still_synchronizes(self):
        graph = dependency("sa ab ac be bd ed cd dz", "z")
        model = build_bpmn(graph, "s", branches(graph, ("bc",)))
        parallel_join = next(model.predecessors("d"))
        choice = next(model.successors("b"))
        exclusive_join = next(model.successors("e"))
        self.assert_gateway(model, choice, EXCLUSIVE, ["b"], ["e", exclusive_join])
        self.assert_gateway(
            model, exclusive_join, EXCLUSIVE, ["e", choice], [parallel_join]
        )
        self.assert_gateway(
            model, parallel_join, PARALLEL, ["c", exclusive_join], ["d"]
        )
