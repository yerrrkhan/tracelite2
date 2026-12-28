
"""Optional Streamlit pages for TRACE Lite Bonus 1, 2 and 4.

Integration in the existing app.py, after `analyzer = TraceAnalyzer(...)`:
    from backend.bonuses.streamlit_ui import render_bonus_pages
    render_bonus_pages(analyzer)

The module does not modify or replace the existing application entrypoint.
"""
import streamlit as st
import pandas as pd
import networkx as nx
import plotly.graph_objects as go

from .analyst_report import build_pdf_report, transactions_csv
from .communities import detect_communities
from .timeline import account_timeline


def render_bonus_pages(analyzer):
    """Render bonus navigation and the selected page using an existing TraceAnalyzer."""
    page = st.sidebar.radio(
        "TRACE Lite — Bonus features",
        ["Analyst Report", "Community Detection", "Transaction Timeline"],
        key="trace_bonus_navigation",
    )
    if page == "Analyst Report":
        render_analyst_report(analyzer)
    elif page == "Community Detection":
        render_communities(analyzer)
    else:
        render_timeline(analyzer)


def _account_ids(analyzer):
    return sorted(analyzer.accounts.account_id.astype(str).unique().tolist())


def render_analyst_report(analyzer):
    """Show a compact report-download page for the selected account."""
    st.header("Analyst Report Generator")
    account_id = st.selectbox("Account", _account_ids(analyzer), key="trace_report_account")

    account = analyzer.get_account(account_id)
    if account is None:
        st.warning("Account not found.")
        return

    st.caption("Download the analyst report and transaction data for the selected account.")
    left, right = st.columns(2)
    left.download_button(
        "📄 Download PDF report",
        data=build_pdf_report(analyzer, account_id),
        file_name=f"TRACE_{account_id}_report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )
    right.download_button(
        "📊 Download detailed CSV",
        data=transactions_csv(analyzer, account_id),
        file_name=f"TRACE_{account_id}_transactions.csv",
        mime="text/csv",
        use_container_width=True,
    )


def render_communities(analyzer):
    st.header("Community Detection")
    st.caption(
        "Louvain is run on an undirected weighted projection for membership only. "
        "The original transaction graph remains directed. Community membership does not add risk."
    )
    with st.spinner("Detecting communities…"):
        members, stats, directed = detect_communities(analyzer.scored)
    if stats.empty:
        st.info("No transaction network available.")
        return
    st.metric("Communities detected", len(stats))
    display = stats.drop(columns=["members"])
    st.dataframe(display, use_container_width=True, hide_index=True)
    selected = st.selectbox("Community", stats.community_id.tolist(), key="trace_community")
    info = stats[stats.community_id == selected].iloc[0]
    st.write("**Members:** " + ", ".join(info.members))
    st.write(
        f"Accounts: {info.account_count} · Links: {info.link_count} · "
        f"Transactions: {info.transaction_count} · Volume: {info.transaction_volume:,.2f}"
    )
    st.write(
        f"Risk distribution — LOW {info.low_count} · MEDIUM {info.medium_count} · "
        f"HIGH {info.high_count} · Average {info.average_risk_score:.1f} · "
        f"Maximum {info.max_risk_score}"
    )

    # Plot original directed edges and color nodes by Louvain community.
    pos = nx.spring_layout(directed, seed=13, weight="weight")
    membership = dict(zip(members.account_id.astype(str), members.community_id))
    fig = go.Figure()
    for source, target in directed.edges():
        x0, y0 = pos[source]
        x1, y1 = pos[target]
        fig.add_annotation(
            x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=2, arrowsize=0.7, arrowwidth=1,
            arrowcolor="#8292a2",
        )
        fig.add_trace(go.Scatter(
            x=[x0, x1], y=[y0, y1], mode="lines",
            line={"width": 0.7, "color": "#9aa8b5"},
            hoverinfo="skip", showlegend=False,
        ))
    color_map = {
        cid: f"hsl({(i * 137) % 360}, 62%, 48%)"
        for i, cid in enumerate(stats.community_id.tolist())
    }
    for cid in stats.community_id:
        nodes = [n for n in directed.nodes if membership.get(str(n)) == cid]
        if nodes:
            fig.add_trace(go.Scatter(
                x=[pos[n][0] for n in nodes], y=[pos[n][1] for n in nodes],
                mode="markers+text", text=list(map(str, nodes)), textposition="top center",
                name=cid, marker={"size": 10, "color": color_map[cid]},
                hovertemplate="%{text}<extra>" + cid + "</extra>",
            ))
    fig.update_layout(
        height=620, margin={"l": 5, "r": 5, "t": 15, "b": 5},
        xaxis={"visible": False}, yaxis={"visible": False},
    )
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("Community membership")
    st.dataframe(
        members.sort_values(["community_id", "account_id"]),
        use_container_width=True, hide_index=True,
    )


def render_timeline(analyzer):
    st.header("Transaction Timeline")
    account_id = st.selectbox("Account", _account_ids(analyzer), key="trace_timeline_account")
    all_rows = account_timeline(analyzer.scored, account_id)
    if all_rows.empty:
        st.info("No transactions for this account.")
        return
    min_date, max_date = all_rows.timestamp.min().date(), all_rows.timestamp.max().date()
    c = st.columns(3)
    level = c[0].selectbox("Risk level", ["ALL", "LOW", "MEDIUM", "HIGH"], key="trace_timeline_level")
    start = c[1].date_input("From", value=min_date, min_value=min_date, max_value=max_date,
                            key="trace_timeline_from")
    end = c[2].date_input("To", value=max_date, min_value=min_date, max_value=max_date,
                          key="trace_timeline_to")
    if start > end:
        st.error("Start date must not be after end date.")
        return
    rows = account_timeline(analyzer.scored, account_id, level, start, end)
    incoming, outgoing = rows[rows.direction == "INCOMING"], rows[rows.direction == "OUTGOING"]
    c = st.columns(4)
    c[0].metric("Incoming", len(incoming))
    c[1].metric("Outgoing", len(outgoing))
    c[2].metric("Incoming volume", f"{incoming.amount.sum():,.2f}")
    c[3].metric("Outgoing volume", f"{outgoing.amount.sum():,.2f}")
    fig = go.Figure()
    for direction in ["INCOMING", "OUTGOING"]:
        subset = rows[rows.direction == direction]
        fig.add_trace(go.Scatter(
            x=subset.timestamp, y=subset.amount, mode="markers", name=direction,
            customdata=subset[["transaction_id", "sender_account", "receiver_account",
                               "risk_score", "risk_level"]],
            hovertemplate=(
                "ID %{customdata[0]}<br>%{x}<br>%{customdata[1]} → %{customdata[2]}"
                "<br>Amount %{y:,.2f}<br>Risk %{customdata[3]} (%{customdata[4]})<extra></extra>"
            ),
        ))
    fig.update_layout(height=400, xaxis_title="Timestamp", yaxis_title="Amount")
    st.plotly_chart(fig, use_container_width=True)
    columns = ["transaction_id", "timestamp", "direction", "sender_account", "receiver_account",
               "amount", "risk_score", "risk_level", "reason_text"]
    st.dataframe(rows[columns], use_container_width=True, hide_index=True)
    st.download_button(
        "Export filtered timeline CSV",
        rows.drop(columns=["features"], errors="ignore").to_csv(index=False).encode("utf-8-sig"),
        file_name=f"TRACE_{account_id}_timeline.csv", mime="text/csv",
    )
