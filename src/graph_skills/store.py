"""Persistence — pure standard library.

Nodes, typed edges and payloads persist in SQLite (stdlib ``sqlite3``); the store
and the state machine depend on nothing else. A multi-tail edge is already a
hyperedge in the model (``Edge.tails`` is a set), so the general (graph) case
needs no third-party graph library — ``hyperedges()`` returns the multi-tail
relations a tree cannot express.

The SQLite schema is deliberately tiny:

    nodes(name PK, payload)
    edges(id PK, relation, head)
    edge_tails(edge_id, tail)         -- one row per tail; >1 row => a hyperedge
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .model import Edge, Node


_SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    name    TEXT PRIMARY KEY,
    payload TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS edges (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    relation TEXT NOT NULL,
    head     TEXT NOT NULL,
    FOREIGN KEY (head) REFERENCES nodes(name)
);
CREATE TABLE IF NOT EXISTS edge_tails (
    edge_id INTEGER NOT NULL,
    tail    TEXT NOT NULL,
    FOREIGN KEY (edge_id) REFERENCES edges(id),
    FOREIGN KEY (tail) REFERENCES nodes(name)
);
"""


class GraphStore:
    """A SQLite-backed store of skill nodes and typed edges (pure stdlib)."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # ---- writes -------------------------------------------------------------

    def add_node(self, node: Node) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO nodes(name, payload) VALUES (?, ?)",
            (node.name, node.payload),
        )
        self._conn.commit()

    def add_edge(self, edge: Edge) -> int:
        known = {r["name"] for r in self._conn.execute("SELECT name FROM nodes")}
        missing = ({edge.head} | set(edge.tails)) - known
        if missing:
            raise ValueError(f"edge references unknown nodes: {sorted(missing)}")
        cur = self._conn.execute(
            "INSERT INTO edges(relation, head) VALUES (?, ?)",
            (edge.relation, edge.head),
        )
        edge_id = cur.lastrowid
        self._conn.executemany(
            "INSERT INTO edge_tails(edge_id, tail) VALUES (?, ?)",
            [(edge_id, t) for t in edge.tails],
        )
        self._conn.commit()
        return edge_id

    # ---- reads --------------------------------------------------------------

    def get_node(self, name: str) -> Node:
        row = self._conn.execute(
            "SELECT name, payload FROM nodes WHERE name = ?", (name,)
        ).fetchone()
        if row is None:
            raise KeyError(name)
        return Node(name=row["name"], payload=row["payload"])

    def nodes(self) -> list[Node]:
        return [
            Node(name=r["name"], payload=r["payload"])
            for r in self._conn.execute("SELECT name, payload FROM nodes ORDER BY name")
        ]

    def edges(self) -> list[Edge]:
        out: list[Edge] = []
        for er in self._conn.execute(
            "SELECT id, relation, head FROM edges ORDER BY id"
        ):
            tails = [
                t["tail"]
                for t in self._conn.execute(
                    "SELECT tail FROM edge_tails WHERE edge_id = ?", (er["id"],)
                )
            ]
            out.append(Edge(relation=er["relation"], tails=frozenset(tails), head=er["head"]))
        return out

    def out_edges(self, name: str) -> list[Edge]:
        """Edges that have ``name`` among their tails (the admissible moves from it)."""
        return [e for e in self.edges() if name in e.tails]

    def hyperedges(self) -> list[Edge]:
        """The multi-tail edges — the >2-node relations a tree cannot express."""
        return [e for e in self.edges() if len(e.tails) > 1]

    def close(self) -> None:
        self._conn.close()
