"""Tree-charts over the skill hypergraph.

The skill hypergraph admits *many* trees, not one. A **chart** is a spanning
arborescence: choose a root and the relation-types that count as parent->child,
walk the matching edges, prune re-visits, and you get one navigable tree out of
the many the hypergraph holds. Different roots or different relation priorities
yield different charts — these are the "skill-tree options."

So the ladder is exact and combinatorial (no geometry needed):

    flat list   = the hypergraph with no chart taken (points, no traversal)
    tree        = ONE chart (a spanning arborescence) selected for a purpose
    hypergraph  = the whole object (all typed relations; all charts at once)

A ``skilltree`` is one chart materialized on the filesystem; this module is where
the chart is *chosen* from the graph.
"""
from __future__ import annotations

from .store import GraphStore

# the relations that, by default, read as parent -> child (a containment/IS-A chart)
DEFAULT_RELATIONS = ("contains", "specializes")


def chart(store: GraphStore, root: str, relations=DEFAULT_RELATIONS) -> dict[str, list[str]]:
    """One spanning tree ``{parent: [children]}`` rooted at ``root``, following only
    edges whose relation is in ``relations``. Re-visits are pruned, so the result is
    a genuine arborescence — a single chart out of the many the hypergraph admits.
    Change ``root`` or ``relations`` and you get a different valid chart (a different
    skill-tree option over the same skills)."""
    if root not in {n.name for n in store.nodes()}:
        raise ValueError(f"unknown root node: {root!r}")
    rels = set(relations)
    tree: dict[str, list[str]] = {}
    seen = {root}
    frontier = [root]
    while frontier:
        node = frontier.pop(0)
        children: list[str] = []
        for e in store.out_edges(node):           # edges with `node` among the tails
            if e.relation in rels and e.head not in seen:
                seen.add(e.head)
                children.append(e.head)
                frontier.append(e.head)
        tree[node] = sorted(children)
    return tree


def chart_options(store: GraphStore, root: str, policies: list[tuple[str, ...]]) -> dict[tuple[str, ...], dict[str, list[str]]]:
    """The different charts the hypergraph yields from one root under different
    relation policies — i.e. the menu of skill-tree options. Each value is one
    ``chart``; distinct values mean the same skills organize into genuinely
    different trees depending on which relations you traverse."""
    return {policy: chart(store, root, policy) for policy in policies}
