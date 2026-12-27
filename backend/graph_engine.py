from __future__ import annotations
import networkx as nx
import pandas as pd

def build_transaction_graph(scored: pd.DataFrame) -> nx.DiGraph:
    """Build directed account graph; edge attributes aggregate transfers."""
    graph = nx.DiGraph()
    account_scores = {}
    for _, r in scored.iterrows():
        account_scores[r["sender_account"]] = max(account_scores.get(r["sender_account"], 0), int(r["risk_score"]))
        account_scores[r["receiver_account"]] = max(account_scores.get(r["receiver_account"], 0), int(r["risk_score"]))
        u, v = r["sender_account"], r["receiver_account"]
        if graph.has_edge(u, v):
            graph[u][v]["count"] += 1
            graph[u][v]["total_amount"] += float(r["amount"])
            graph[u][v]["max_risk"] = max(graph[u][v]["max_risk"], int(r["risk_score"]))
            graph[u][v]["transaction_ids"].append(str(r["transaction_id"]))
        else:
            graph.add_edge(u, v, count=1, total_amount=float(r["amount"]),
                           max_risk=int(r["risk_score"]), transaction_ids=[str(r["transaction_id"])])
    for node in graph.nodes:
        score = account_scores.get(node, 0)
        graph.nodes[node]["risk_score"] = score
        graph.nodes[node]["risk_level"] = "high" if score >= 70 else "medium" if score >= 40 else "low"
    return graph

def get_neighborhood(graph: nx.DiGraph, account_id: str, depth: int = 2) -> dict:
    if account_id not in graph:
        return {"nodes": [], "edges": [], "chains": []}
    depth = max(1, min(int(depth), 2))
    undirected = graph.to_undirected()
    selected = set(nx.single_source_shortest_path_length(undirected, account_id, cutoff=depth))
    sub = graph.subgraph(selected)
    nodes = [{"id": n, **graph.nodes[n]} for n in sub.nodes]
    edges = [{"source": u, "target": v, **data} for u, v, data in sub.edges(data=True)]
    chains = find_intermediary_chains(sub, max_length=4)
    return {"nodes": nodes, "edges": edges, "chains": chains}

def find_intermediary_chains(graph: nx.DiGraph, max_length: int = 4) -> list[list[str]]:
    """Find directed paths containing at least one intermediary account."""
    chains = []
    seen = set()
    max_edges = max(2, int(max_length))
    for source in graph.nodes:
        stack = [(source, [source])]
        while stack:
            current, path = stack.pop()
            if len(path) - 1 >= max_edges:
                continue
            for nxt in graph.successors(current):
                if nxt in path:
                    continue
                candidate = path + [nxt]
                if len(candidate) >= 3:
                    key = tuple(candidate)
                    if key not in seen:
                        seen.add(key)
                        chains.append(candidate)
                        if len(chains) >= 30:
                            return chains
                stack.append((nxt, candidate))
    return chains

def graph_summary(graph: nx.DiGraph) -> dict:
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "high_risk_nodes": sum(1 for _, d in graph.nodes(data=True) if d.get("risk_score", 0) >= 70),
        "weakly_connected_components": nx.number_weakly_connected_components(graph) if graph else 0,
    }
