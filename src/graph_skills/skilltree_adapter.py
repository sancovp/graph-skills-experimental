"""Adapter: lift a ``skilltree`` tree into the graph (the degenerate case).

``skilltree`` (MIT, github.com/sancovp/skilltree) is a coordinate-addressed
*tree* over flat skill dirs: nodes with single-parent ``contains``-style links.
That tree is exactly the degenerate case of this package's hypergraph -- only
``contains`` edges, every edge binary, acyclic, single parent.

``from_skilltree`` makes that demonstrable: each tree dir-node becomes a graph
:class:`Node`; each parent->child breadcrumb becomes a binary ``contains``
:class:`Edge`. The result loads into a :class:`GraphStore` and runs in the same
:class:`SkillMachine` as any richer graph -- so the graph version is a provable
superset of the tree version.

Importing the whole ``skilltree`` package pulls optional deps; we only need its
``model`` module (``TreeNode``), which imports cleanly on its own. We add the
standalone repo's ``src/`` to ``sys.path`` if ``skilltree`` is not already
importable, preferring the standalone repo over any vendored copy.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

from .model import Node, make_edge
from .store import GraphStore


def _load_treenode():
    """Import ``skilltree.model.TreeNode``, adding the standalone repo src/ if needed."""
    try:
        return importlib.import_module("skilltree.model").TreeNode
    except Exception:
        pass
    # Fall back to the standalone repo checkout. Prefer it over a vendored copy.
    candidate = Path.home() / "claude_code" / "skilltree" / "src"
    if candidate.is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
    return importlib.import_module("skilltree.model").TreeNode


def skilltree_available() -> bool:
    try:
        _load_treenode()
        return True
    except Exception:
        return False


def from_skilltree(tree, store: GraphStore | None = None) -> GraphStore:
    """Lift a skilltree ``TreeNode`` tree into a :class:`GraphStore`.

    Each dir-node -> a graph :class:`Node` (payload = its description, if any).
    Each parent->child breadcrumb -> a binary ``contains`` :class:`Edge`.

    Note the input shape: skilltree's ``TreeNode`` links **down** via
    ``children=[...]`` — there is **no** ``parent`` kwarg. Build it like::

        from skilltree.model import TreeNode
        tree = TreeNode(name="testing", description="run the suite",
                        children=[TreeNode(name="unit-testing",
                                           description="test one unit")])
        store = from_skilltree(tree)
    """
    if store is None:
        store = GraphStore()
    # nodes first (so edge endpoints exist)
    for n in tree.walk():
        payload = getattr(n, "description", None) or f"skill: {n.name}"
        store.add_node(Node(name=n.name, payload=payload))
    # breadcrumbs -> contains edges
    for parent, child in tree.edges():
        store.add_edge(make_edge("contains", parent, child))
    return store
