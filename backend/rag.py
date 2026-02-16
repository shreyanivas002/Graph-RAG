from collections import defaultdict, deque
import re
from graph import run_query

# ======================================================
# ENTRY POINT
# ======================================================

def retrieve_graph_context(question: str):
    q = normalize(question)

    graph_data = run_query("""
    MATCH (a)-[r]->(b)
    RETURN a.name AS src, type(r) AS rel, b.name AS dst
    """)

    return summarize_graph(graph_data, q)

# ======================================================
# NORMALIZATION & INTENT HELPERS
# ======================================================

def normalize(text: str):
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()

def has_word(q, word):
    return f" {word} " in f" {q} "

# ======================================================
# GRAPH INDEXING
# ======================================================

def build_graph(graph_data):
    graph = defaultdict(list)
    reverse_graph = defaultdict(list)
    rel_map = defaultdict(dict)
    nodes = set()

    for row in graph_data:
        src, dst, rel = row["src"], row["dst"], row["rel"]
        nodes.update([src, dst])

        graph[src].append(dst)
        reverse_graph[dst].append(src)
        rel_map[(src, dst)] = rel

    return graph, reverse_graph, rel_map, nodes

# ======================================================
# ROLE HELPERS
# ======================================================

def is_user(node):
    return node.lower() == "users"

def is_lb(node):
    return "lb" in node.lower() or node.lower() == "alb"

def is_infra(node):
    return is_user(node) or is_lb(node)

# ======================================================
# HUMAN LANGUAGE HELPERS
# ======================================================

def human_list(items):
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]

def describe_path(path):
    mapping = {
        "Users": "users",
        "http-lb": "the HTTP load balancer",
        "alb": "the application load balancer",
        "Web1": "a web server",
        "Web2": "a web server",
        "App1": "App1",
        "App2": "App2",
        "Primary DB": "the primary database",
        "Replica DB": "the replica database",
    }
    return ", then ".join(mapping.get(p, p) for p in path)

# ======================================================
# GRAPH TRAVERSAL (STRUCTURE-AWARE)
# ======================================================

def upstream_services(start, reverse_graph, rel_map):
    """
    Traverse upstream following only meaningful dependency edges.
    """
    visited = set()
    queue = deque([start])

    while queue:
        node = queue.popleft()
        for parent in reverse_graph.get(node, []):
            rel = rel_map.get((parent, node))
            if rel in {"CONNECTS_TO", "REPLICATES_TO"} and parent not in visited:
                visited.add(parent)
                queue.append(parent)

    return visited

# ======================================================
# CORE REASONING
# ======================================================

def summarize_graph(graph_data, q):
    graph, reverse_graph, rel_map, nodes = build_graph(graph_data)
    node = find_node(q, nodes)

    # --------------------------------------------------
    # FAILURE / IMPACT (GRAPH-DRIVEN)
    # --------------------------------------------------
    if node and any(has_word(q, w) for w in ["fail", "fails", "down", "crash", "unavailable"]):

        impacted = upstream_services(node, reverse_graph, rel_map)
        impacted = {n for n in impacted if n.lower().startswith("app")}

        if "replica" in node.lower():
            if impacted:
                return (
                    f"If the replica database fails, applications such as "
                    f"{human_list(impacted)} will continue running using the primary database, "
                    "but read scalability and redundancy will be reduced."
                )
            return (
                "If the replica database fails, the system continues to operate, "
                "but redundancy is reduced."
            )

        if impacted:
            return (
                f"If {node} fails, the following services are impacted: "
                f"{human_list(impacted)}."
            )

        return f"If {node} fails, no application services are impacted."

    # --------------------------------------------------
    # TRAFFIC FLOW (STRUCTURE-DRIVEN)
    # --------------------------------------------------
    if any(has_word(q, w) for w in ["traffic", "flow", "path", "reach"]):

        target = "App1" if has_word(q, "app1") else "App2" if has_word(q, "app2") else None
        paths = []

        def dfs(curr, path):
            if curr == target:
                paths.append(path)
                return
            for nxt in graph.get(curr, []):
                if rel_map.get((curr, nxt)) in {"ROUTES_TO", "CONNECTS_TO"} and nxt not in path:
                 dfs(nxt, path + [nxt])

        dfs("Users", ["Users"])

        if paths:
            return " ".join(
                "User requests first go through " + describe_path(p) + "."
                for p in paths
            )

        return "No valid traffic path was found."

    # --------------------------------------------------
    # DEPENDENCIES (DIRECT, STRUCTURAL)
    # --------------------------------------------------
    if node and any(has_word(q, w) for w in ["depend", "depends", "dependency"]):
        deps = {
            dst for (src, dst), rel in rel_map.items()
            if src == node and rel == "CONNECTS_TO" and not is_infra(dst)
        }

        if deps:
            return f"{node} relies on {human_list(deps)} to function properly."

        return f"{node} does not directly depend on any backend services."

    # --------------------------------------------------
    # ACCESS CONTROL
    # --------------------------------------------------
    if node and any(has_word(q, w) for w in ["access", "direct"]):
        if "db" in node.lower():
            return (
                f"Users cannot access the {node.lower()} directly. "
                "All database access happens through the application layer."
            )

    return generic_graph_answer(nodes)

# ======================================================
# UTILITIES
# ======================================================

def find_node(q, nodes):
    for n in nodes:
        if f" {n.lower()} " in f" {q} ":
            return n
    return None

# ======================================================
# FALLBACK
# ======================================================

def generic_graph_answer(nodes):
    return (
        "This system consists of multiple layers including users, "
        "load balancers, web servers, applications, and databases. "
        "You can ask about traffic flow, failures, or dependencies."
    )