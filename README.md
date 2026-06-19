# graph-skills-experimental

An experimental graph-native substrate for agent skills: **skills as nodes,
typed relations as edges, context injection on traversal**. It is the general
(graph) case of a skill *tree* — where an edge is a **state transition** rather
than a reference.

## The mechanism

A **skill** is a node carrying a context payload — its procedural knowledge, the
prompt text an agent would load to perform it. Skills relate through a small,
fixed vocabulary of **typed edges**, the relations meaning is actually made of:

| relation       | meaning                                                     |
| -------------- | ----------------------------------------------------------- |
| `specializes`  | the head is a more specific case of the tail                |
| `delegates_to` | doing the tail may hand off to the head                     |
| `must_follow`  | the tail is a precondition; the head is admissible only after it |
| `contains`     | the head is a part / sub-skill reachable under the tail     |

The structure is a **hypergraph**: a single typed edge may connect more than two
nodes — a skill reachable under several parents (`contains` with multiple tails),
or a transition gated on several predecessors (`must_follow` over a set). This is
the general case a tree cannot express. It is modeled directly in the standard
library (a multi-tail `Edge` is already a hyperedge; `store.hyperedges()` returns
them) and persists in **SQLite** (stdlib `sqlite3`). The package has **no
third-party runtime dependency** — no graph database, no graph library.

### An edge is a state transition, not a hyperlink

There is a small **state machine over the hypergraph**:

- the agent is *at* a node;
- its **admissible transitions** are that node's typed out-edges (a `must_follow`
  edge is a real gate — admissible only once all its predecessors are visited);
- **firing** a transition moves the agent to the edge's head and **injects the
  head node's context payload** into an accumulating working set.

Traversal therefore *executes a flow*, and the flow controls exactly which
information enters context. That is the difference from a flat list (which names
no relations) and from a plain tree (single-parent containment, no transition
semantics).

## Relationship to skill trees

A skill *tree* is the **degenerate case** of this hypergraph: only `contains` /
`specializes`, every edge binary, acyclic, single parent. The
`from_skilltree(tree)` adapter lifts a [`skilltree`](https://github.com/sancovp/skilltree)
tree into the graph (each dir-node → a graph node, each breadcrumb → a `contains`
edge), so the graph version is a demonstrable superset — the same lifted tree
runs in the same state machine as any richer graph. `skilltree` is optional; if
it is not importable, the adapter is simply skipped.

```python
from skilltree.model import TreeNode          # links DOWN via children=[...]; no parent= kwarg
from graph_skills import from_skilltree
tree  = TreeNode(name="testing", description="run the suite",
                 children=[TreeNode(name="unit-testing", description="test one unit")])
store = from_skilltree(tree)                  # the tree, lifted into the hypergraph
```

## Install & run

```bash
python -m pip install -e .              # pure stdlib — no third-party deps
python examples/demo.py                 # prints the context injected at each transition
python -m pytest tests/ -v              # passing tests
```

## API

```python
from graph_skills import GraphStore, Node, SkillMachine, make_edge

store = GraphStore()                                  # in-memory SQLite (or pass a path)
store.add_node(Node("build", "compile the artifact"))
store.add_node(Node("deploy", "ship the artifact"))
store.add_edge(make_edge("must_follow", "build", "deploy"))

m = SkillMachine(store, start="build")
for edge in m.admissible_transitions():
    inj = m.fire(edge)              # moves to edge.head, injects its payload
    print(inj.payload)             # observable: the context that just entered
print(m.working_set)               # the full accumulated context
```

`store.hyperedges()` returns the multi-tail edges — the >2-node relations a tree
cannot express — straight from the stdlib model.

## License

MIT — see [LICENSE](LICENSE).
