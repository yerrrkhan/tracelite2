
from __future__ import annotations
import networkx as nx
import pandas as pd

def detect_communities(scored: pd.DataFrame, seed: int = 42, resolution: float = 1.0):
    """Louvain on an undirected projection; original directed graph remains untouched."""
    directed = nx.DiGraph()
    for r in scored.itertuples(index=False):
        u, v = str(r.sender_account), str(r.receiver_account)
        if directed.has_edge(u, v):
            directed[u][v]["weight"] += float(r.amount)
            directed[u][v]["count"] += 1
        else:
            directed.add_edge(u, v, weight=float(r.amount), count=1)
    undirected = nx.Graph()
    for u, v, d in directed.edges(data=True):
        if undirected.has_edge(u, v):
            undirected[u][v]["weight"] += d["weight"]
        else:
            undirected.add_edge(u, v, weight=d["weight"])
    if not undirected:
        return pd.DataFrame(columns=["account_id", "community_id"]), pd.DataFrame(), directed
    groups = nx.community.louvain_communities(undirected, weight="weight", resolution=resolution, seed=seed)
    groups = sorted(groups, key=lambda g: min(map(str, g)))
    membership = {node: f"C{i+1:03d}" for i, group in enumerate(groups) for node in group}
    member_df = pd.DataFrame([{"account_id": str(n), "community_id": membership[n]} for n in undirected.nodes])
    account_scores = {}
    for row in scored.itertuples(index=False):
        for account in (str(row.sender_account), str(row.receiver_account)):
            account_scores[account] = max(account_scores.get(account, 0), int(row.risk_score))
    edges = []
    for u, v, d in directed.edges(data=True):
        edges.append({"source": str(u), "target": str(v), "weight": d["weight"], "count": d["count"],
                      "community_id": membership.get(str(u)) if membership.get(str(u)) == membership.get(str(v)) else "cross-community"})
    edge_df = pd.DataFrame(edges)
    stats = []
    for cid, group in zip([f"C{i+1:03d}" for i in range(len(groups))], groups):
        members = set(map(str, group))
        sub = scored[scored.sender_account.astype(str).isin(members) & scored.receiver_account.astype(str).isin(members)]
        scores = [account_scores[a] for a in members]
        levels = pd.Series(scores).map(lambda x: "HIGH" if x >= 70 else "MEDIUM" if x >= 40 else "LOW")
        stats.append({"community_id": cid, "account_count": len(members),
          "link_count": int(len(edge_df[(edge_df.source.isin(members)) & (edge_df.target.isin(members))])),
          "transaction_count": int(len(sub)), "transaction_volume": float(sub.amount.sum()),
          "low_count": int((levels=="LOW").sum()), "medium_count": int((levels=="MEDIUM").sum()),
          "high_count": int((levels=="HIGH").sum()), "average_risk_score": round(float(pd.Series(scores).mean()),2),
          "max_risk_score": int(max(scores)), "members": sorted(members)})
    return member_df, pd.DataFrame(stats), directed
