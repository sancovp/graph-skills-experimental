"""graph-skills-experimental: a graph-native substrate for agent skills.

Skills are nodes carrying context payloads; typed relations are edges; traversal
injects context. An edge is a *state transition*, not a reference. A skill tree
is the degenerate case of this hypergraph.

Public API:

    Node, Edge, make_edge, RELATIONS   -- the model
    GraphStore                          -- SQLite-backed store (pure stdlib)
    SkillMachine, Injection             -- the state machine over the hypergraph
    from_skilltree, skilltree_available -- lift a skilltree tree into the graph
"""
from .charts import chart, chart_options
from .machine import Injection, SkillMachine
from .model import RELATIONS, Edge, Node, make_edge
from .skilltree_adapter import from_skilltree, skilltree_available
from .store import GraphStore

__all__ = [
    "Node",
    "Edge",
    "make_edge",
    "RELATIONS",
    "GraphStore",
    "SkillMachine",
    "Injection",
    "chart",
    "chart_options",
    "from_skilltree",
    "skilltree_available",
]

__version__ = "0.1.0"
