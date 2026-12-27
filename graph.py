import networkx as nx
import plotly.graph_objects as go

def chains(res):
    """Цепочки посредников: крупные подозрительные переводы, идущие друг за другом."""
    bad = res[(res.risk_score >= 70) & (res.amount >= 100000)].sort_values("timestamp")
    best = {}
    for i, r in bad.iterrows():
        prev = [p for j, p in best.items()
                if bad.receiver_account[j] == r.sender_account
                and 0 < (r.timestamp - bad.timestamp[j]).total_seconds() <= 10800]
        best[i] = max(prev, key=len, default=[r.sender_account]) + [r.receiver_account]
    found = []
    for p in sorted(best.values(), key=len, reverse=True):
        if len(p) >= 4 and not any(set(p) <= set(q) for q in found):
            found.append(p)
    return found

def draw(res, acc, steps, risk):
    G = nx.DiGraph()
    for r in res.itertuples():
        e = G.get_edge_data(r.sender_account, r.receiver_account, {"total":0, "risk":0})
        G.add_edge(r.sender_account, r.receiver_account, total=e["total"]+r.amount, risk=max(e["risk"], r.risk_score))
    H = nx.ego_graph(G, acc, radius=steps, undirected=True)
    pos = nx.spring_layout(H, seed=1, k=1.2)
    fig = go.Figure()
    for a, b, e in H.edges(data=True):
        color = "#e5484d" if e["risk"] >= 70 else "#bbbbbb"
        fig.add_annotation(x=pos[b][0], y=pos[b][1], ax=pos[a][0], ay=pos[a][1], xref="x", yref="y",
                           axref="x", ayref="y", showarrow=True, arrowhead=3, arrowcolor=color, standoff=9)
    colors = ["#e5484d" if risk.get(n,0) >= 70 else "#f5a623" if risk.get(n,0) >= 40 else "#30a46c" for n in H]
    fig.add_scatter(x=[pos[n][0] for n in H], y=[pos[n][1] for n in H], mode="markers+text",
                    text=[n if risk.get(n,0) >= 40 or n == acc else "" for n in H], textposition="top center",
                    hovertext=[f"{n}: риск {risk.get(n,0)}" for n in H], hoverinfo="text",
                    marker=dict(size=[24 if n == acc else 14 for n in H], color=colors))
    fig.update_layout(height=550, showlegend=False, xaxis_visible=False, yaxis_visible=False, margin=dict(l=0,r=0,t=0,b=0))
    return fig
