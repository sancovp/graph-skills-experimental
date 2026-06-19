"""Data model: a skill is a node carrying a context payload; relations are typed edges.

A *skill* is a node whose payload is its procedural knowledge (the prompt text /
instructions an agent would load to perform it). Skills relate through *typed
edges* drawn from a small fixed vocabulary of the relations meaning is actually
made of:

    specializes   B specializes A  -> B is a more specific case of A
    delegates_to  A delegates_to B -> doing A may hand off to B
    must_follow   B must_follow A  -> A is a precondition; B is only admissible after A
    contains      A contains B     -> B is a part/sub-skill reachable under A

The structure is a *hypergraph*: a single typed edge may connect more than two
nodes. Two important general (non-tree) cases this buys us:

  * one target reachable under several parents (a `contains` edge with multiple
    tails) -- a child with more than one parent, which a tree cannot express;
  * a transition gated on several predecessors (a `must_follow` edge whose tail
    is a *set* of prerequisite nodes), i.e. "C is admissible only once A and B
    both hold".

A plain tree is the degenerate case of this model: only `contains` /
`specializes`, every edge binary, single parent, acyclic.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

# The fixed relation vocabulary. Closed and small on purpose.
RELATIONS = ("specializes", "delegates_to", "must_follow", "contains")


@dataclass(frozen=True)
class Node:
    """A skill: an identity plus the context payload it injects when entered."""

    name: str
    payload: str = ""  # procedural knowledge / prompt text injected on entry

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Node.name must be non-empty")


@dataclass(frozen=True)
class Edge:
    """A typed, directed hyperedge: ``tails`` --relation--> ``head``.

    ``tails`` is the set of source nodes. For an ordinary binary edge it holds a
    single node. For a multi-predecessor gate (``must_follow``) or a multi-parent
    containment it holds several. ``head`` is the single target node whose context
    gets injected when the edge fires.
    """

    relation: str
    tails: frozenset[str]
    head: str

    def __post_init__(self) -> None:
        if self.relation not in RELATIONS:
            raise ValueError(
                f"unknown relation {self.relation!r}; must be one of {RELATIONS}"
            )
        if not self.tails:
            raise ValueError("Edge.tails must be non-empty")
        if not self.head:
            raise ValueError("Edge.head must be non-empty")

    @property
    def is_binary(self) -> bool:
        return len(self.tails) == 1

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        srcs = ", ".join(sorted(self.tails))
        return f"({srcs}) --{self.relation}--> {self.head}"


def make_edge(relation: str, tails: str | Iterable[str], head: str) -> Edge:
    """Convenience constructor accepting a single tail name or an iterable of them."""
    if isinstance(tails, str):
        tails = [tails]
    return Edge(relation=relation, tails=frozenset(tails), head=head)
