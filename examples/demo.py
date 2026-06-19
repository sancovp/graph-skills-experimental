"""Runnable demo: an edge is a state transition that injects context.

Builds a tiny skill graph, then traverses it -- printing the context injected at
each transition. The output makes the load-bearing claim observable: firing a
typed edge moves the agent and pulls the target skill's payload into an
accumulating working set.

The graph here is NOT a tree:
  * ``unit-testing`` *specializes* ``testing``;
  * ``deploy`` *must_follow* ``build`` (a gated transition);
  * ``logging`` is *contained* under TWO parents (``build`` and ``deploy``) --
    a multi-parent / hyperedge case a tree cannot express.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from graph_skills import GraphStore, Node, SkillMachine, make_edge


def build_graph() -> GraphStore:
    store = GraphStore()  # in-memory SQLite

    store.add_node(Node("testing", "Run the test suite; assert behavior before merge."))
    store.add_node(Node("unit-testing", "Test one unit in isolation; mock its collaborators."))
    store.add_node(Node("build", "Compile sources and produce the deployable artifact."))
    store.add_node(Node("deploy", "Ship the artifact to the target environment."))
    store.add_node(Node("logging", "Emit structured logs around the operation for observability."))

    # specialization: unit-testing is a more specific testing
    store.add_edge(make_edge("specializes", "testing", "unit-testing"))
    # gated transition: you may only deploy AFTER build
    store.add_edge(make_edge("must_follow", "build", "deploy"))
    # multi-parent containment: logging lives under BOTH build and deploy.
    # one typed hyperedge with two tails -> a node reachable under two parents.
    store.add_edge(make_edge("contains", ["build", "deploy"], "logging"))

    return store


def show_transition(machine: SkillMachine, edge) -> None:
    inj = machine.fire(edge)
    print(f"  FIRE {edge}")
    print(f"       injected context  ->  {inj.payload!r}")
    print(f"       working set now    ->  {machine.visited}")
    print()


def main() -> None:
    store = build_graph()

    print("=" * 72)
    print("graph-skills-experimental demo")
    print("an edge is a STATE TRANSITION that INJECTS context (not a hyperlink)")
    print("=" * 72)

    print(f"\ngraph: {len(store.nodes())} nodes, {len(store.edges())} typed edges, "
          f"{len(store.hyperedges())} multi-parent hyperedge(s) — stdlib only\n")

    # --- traversal 1: specialize from testing -------------------------------
    print("-" * 72)
    print("traversal A: start at 'testing'")
    print("-" * 72)
    m = SkillMachine(store, start="testing")
    print(f"  start at {m.current!r}; initial context injected -> "
          f"{store.get_node('testing').payload!r}\n")
    print(f"  admissible transitions: {[str(e) for e in m.admissible_transitions()]}\n")
    for e in m.admissible_transitions():
        show_transition(m, e)

    # --- traversal 2: the gate (must_follow) and the multi-parent node ------
    print("-" * 72)
    print("traversal B: start at 'build' -> deploy (gated) -> logging (multi-parent)")
    print("-" * 72)
    m2 = SkillMachine(store, start="build")
    print(f"  start at {m2.current!r}; initial context injected -> "
          f"{store.get_node('build').payload!r}\n")

    # from build, deploy is admissible (build is visited -> gate satisfied)
    print(f"  admissible from 'build': {[str(e) for e in m2.admissible_transitions()]}\n")
    deploy_edge = next(e for e in m2.admissible_transitions() if e.head == "deploy")
    show_transition(m2, deploy_edge)

    # now logging is reachable via the multi-parent contains edge
    print(f"  admissible from 'deploy': {[str(e) for e in m2.admissible_transitions()]}\n")
    log_edge = next(e for e in m2.admissible_transitions() if e.head == "logging")
    show_transition(m2, log_edge)

    print("-" * 72)
    print("final accumulated working set (the context the flow assembled):")
    print("-" * 72)
    print(m2.working_set)
    print()

    # --- the object itself: ONE hypergraph, MANY tree-charts ----------------
    print("-" * 72)
    print("a hypergraph of skill-tree OPTIONS: one graph, many trees (charts)")
    print("-" * 72)
    from graph_skills import chart
    print(f"  root='build', containment policy -> {chart(store, 'build', ('contains',))}")
    print(f"  root='build', sequence    policy -> {chart(store, 'build', ('must_follow',))}")
    print("  (same skills, different valid trees — a chart selects one option;")
    print("   flat list = no chart; tree = one chart; hypergraph = all of them.)\n")


if __name__ == "__main__":
    main()
