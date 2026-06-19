"""The state machine over the hypergraph.

This is the load-bearing claim of the package: **a skill-to-skill edge is not a
hyperlink, it is a state transition.** The agent is *at* a node. Its admissible
moves are that node's typed out-edges. *Firing* an edge moves the agent to the
edge's head and -- the whole point -- **injects the head node's context payload**
into an accumulating working set. Traversal therefore executes a flow, and the
flow controls exactly which information enters context.

A ``must_follow`` edge is a real gate: it is admissible only once *all* of its
tail nodes have already been visited. That is what distinguishes this from a flat
list (which names no relations) and from a plain tree (single-parent containment
with no transition semantics).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import Edge
from .store import GraphStore


@dataclass
class Injection:
    """The record of one transition firing: which edge, and what context it injected."""

    edge: Edge
    head: str
    payload: str

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return f"[{self.edge.relation}] entered {self.head!r}, injected: {self.payload!r}"


class SkillMachine:
    """An agent positioned on the skill hypergraph with an accumulating context buffer."""

    def __init__(self, store: GraphStore, start: str) -> None:
        self.store = store
        store.get_node(start)  # validate existence
        self.current: str = start
        self.visited: list[str] = [start]
        # the accumulating working set: ordered list of injected payloads
        self.context: list[str] = [store.get_node(start).payload]
        self.history: list[Injection] = []

    # ---- transitions --------------------------------------------------------

    def admissible_transitions(self) -> list[Edge]:
        """The typed out-edges fireable from the current position.

        An edge is admissible when ``current`` is one of its tails AND -- for a
        multi-tail gate -- every other tail has already been visited (the
        precondition is satisfied). This is the state-machine guard.
        """
        out: list[Edge] = []
        visited = set(self.visited)
        for e in self.store.out_edges(self.current):
            # gate: all tails must already be satisfied (visited)
            if e.tails <= (visited | {self.current}):
                out.append(e)
        return out

    def fire(self, edge: Edge) -> Injection:
        """Fire a transition: move to ``edge.head`` and inject its context.

        Returns the :class:`Injection` so the injected context is observable. The
        injected payload is appended to the accumulating context buffer -- the
        flow is what decides which information enters context.
        """
        if edge not in self.admissible_transitions():
            raise ValueError(f"transition not admissible from {self.current!r}: {edge}")
        head_node = self.store.get_node(edge.head)
        inj = Injection(edge=edge, head=edge.head, payload=head_node.payload)
        self.current = edge.head
        if edge.head not in self.visited:
            self.visited.append(edge.head)
        self.context.append(head_node.payload)
        self.history.append(inj)
        return inj

    # ---- accessors ----------------------------------------------------------

    @property
    def working_set(self) -> str:
        """The full accumulated context, in injection order."""
        return "\n".join(self.context)
