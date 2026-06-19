"""Tests: the gate is 'it runs, or it's a lie.'"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from graph_skills import (
    Edge,
    GraphStore,
    Injection,
    Node,
    SkillMachine,
    chart,
    chart_options,
    from_skilltree,
    make_edge,
    skilltree_available,
)


# ---- fixtures ---------------------------------------------------------------

def make_store() -> GraphStore:
    s = GraphStore()
    s.add_node(Node("testing", "run the suite"))
    s.add_node(Node("unit-testing", "test one unit"))
    s.add_node(Node("build", "compile"))
    s.add_node(Node("deploy", "ship"))
    s.add_node(Node("logging", "emit logs"))
    s.add_edge(make_edge("specializes", "testing", "unit-testing"))
    s.add_edge(make_edge("must_follow", "build", "deploy"))
    s.add_edge(make_edge("contains", ["build", "deploy"], "logging"))
    return s


# ---- model ------------------------------------------------------------------

def test_node_requires_name():
    with pytest.raises(ValueError):
        Node("")


def test_edge_rejects_unknown_relation():
    with pytest.raises(ValueError):
        Edge(relation="links_to", tails=frozenset({"a"}), head="b")


def test_make_edge_single_and_multi_tail():
    e1 = make_edge("contains", "a", "b")
    assert e1.is_binary
    e2 = make_edge("contains", ["a", "b"], "c")
    assert not e2.is_binary
    assert e2.tails == frozenset({"a", "b"})


# ---- store round-trip (SQLite) ----------------------------------------------

def test_store_roundtrip_in_memory():
    s = make_store()
    names = {n.name for n in s.nodes()}
    assert names == {"testing", "unit-testing", "build", "deploy", "logging"}
    assert s.get_node("build").payload == "compile"
    assert len(s.edges()) == 3


def test_store_roundtrip_on_disk(tmp_path):
    db = tmp_path / "skills.db"
    s = make_store()
    # reopen a fresh store pointing at the same file: data must persist
    # (write to disk first)
    s2 = GraphStore(db)
    s2.add_node(Node("a", "payload-a"))
    s2.add_node(Node("b", "payload-b"))
    s2.add_edge(make_edge("contains", "a", "b"))
    s2.close()

    reopened = GraphStore(db)
    assert reopened.get_node("a").payload == "payload-a"
    edges = reopened.edges()
    assert len(edges) == 1
    assert edges[0].relation == "contains"
    assert edges[0].head == "b"
    reopened.close()


def test_add_edge_rejects_unknown_node():
    s = GraphStore()
    s.add_node(Node("a"))
    with pytest.raises(ValueError):
        s.add_edge(make_edge("contains", "a", "nonexistent"))


# ---- hypergraph view --------------------------------------------------------

def test_hyperedges_multinode():
    s = make_store()
    hs = s.hyperedges()
    assert len(hs) == 1                       # the one multi-tail (build, deploy)->logging edge
    assert all(len(e.tails) > 1 for e in hs)  # genuine >2-node hyperedge, no third-party lib
    # the (build, deploy) --contains--> logging edge spans 3 nodes -> a real hyperedge
    biggest = max(len(e.tails) + 1 for e in hs)   # tails + head
    assert biggest == 3


def test_chart_options_differ_by_policy():
    # the same skills organize into DIFFERENT trees depending on which relations
    # you traverse — the hypergraph holds many tree-options, a chart selects one.
    s = make_store()
    by_contains = chart(s, "build", ("contains",))
    by_sequence = chart(s, "build", ("must_follow",))
    assert by_contains["build"] == ["logging"]     # the containment chart
    assert by_sequence["build"] == ["deploy"]      # the sequence chart
    assert by_contains != by_sequence              # same skills, two valid trees

    options = chart_options(s, "build", [("contains",), ("must_follow",)])
    assert len(options) == 2
    assert options[("contains",)] != options[("must_follow",)]


def test_multiparent_node_reachable_under_two_parents():
    s = make_store()
    # logging is the head of an edge whose tails include both build and deploy
    multi = [e for e in s.edges() if e.head == "logging"]
    assert len(multi) == 1
    assert multi[0].tails == frozenset({"build", "deploy"})
    # and it is an out-edge of BOTH parents (the tree-impossible case)
    assert any(e.head == "logging" for e in s.out_edges("build"))
    assert any(e.head == "logging" for e in s.out_edges("deploy"))


# ---- state machine: admissible transitions ----------------------------------

def test_admissible_transitions_enumeration():
    s = make_store()
    m = SkillMachine(s, start="testing")
    adm = m.admissible_transitions()
    assert len(adm) == 1
    assert adm[0].head == "unit-testing"
    assert adm[0].relation == "specializes"


def test_gate_blocks_until_predecessors_visited():
    s = make_store()
    # logging's contains edge requires BOTH build and deploy visited.
    # starting at build alone, deploy unvisited -> logging not yet admissible.
    m = SkillMachine(s, start="build")
    heads = {e.head for e in m.admissible_transitions()}
    assert "deploy" in heads
    assert "logging" not in heads  # gate not satisfied yet


# ---- state machine: fire -> injection -> accumulation ------------------------

def test_fire_injects_and_accumulates_context():
    s = make_store()
    m = SkillMachine(s, start="build")
    assert m.context == ["compile"]  # initial injection

    deploy_edge = next(e for e in m.admissible_transitions() if e.head == "deploy")
    inj = m.fire(deploy_edge)
    assert isinstance(inj, Injection)
    assert inj.payload == "ship"
    assert m.current == "deploy"
    assert m.context == ["compile", "ship"]

    # now the multi-parent gate is satisfied -> fire into logging
    log_edge = next(e for e in m.admissible_transitions() if e.head == "logging")
    m.fire(log_edge)
    assert m.context == ["compile", "ship", "emit logs"]
    assert m.working_set == "compile\nship\nemit logs"
    assert len(m.history) == 2


def test_fire_rejects_inadmissible():
    s = make_store()
    m = SkillMachine(s, start="testing")
    bad = make_edge("contains", ["build", "deploy"], "logging")
    with pytest.raises(ValueError):
        m.fire(bad)


# ---- skilltree lift (degenerate tree case) ----------------------------------

@pytest.mark.skipif(not skilltree_available(), reason="skilltree not importable")
def test_from_skilltree_lifts_tree_into_graph():
    from skilltree.model import TreeNode

    tree = TreeNode(
        name="testing",
        kind="skill",
        description="run the suite",
        children=[
            TreeNode(name="unit-testing", description="test one unit"),
            TreeNode(name="integration-testing", description="test the seams"),
        ],
    )
    store = from_skilltree(tree)
    names = {n.name for n in store.nodes()}
    assert names == {"testing", "unit-testing", "integration-testing"}
    # every breadcrumb became a binary contains edge
    edges = store.edges()
    assert len(edges) == 2
    assert all(e.relation == "contains" and e.is_binary for e in edges)
    # and the lifted tree runs in the SAME machine
    m = SkillMachine(store, start="testing")
    adm = m.admissible_transitions()
    assert {e.head for e in adm} == {"unit-testing", "integration-testing"}
    m.fire(adm[0])
    assert len(m.context) == 2
