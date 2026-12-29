import hashlib
import html
import os
import tempfile

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend.service import TraceAnalyzer
from backend.bonuses.streamlit_ui import render_bonus_pages

st.set_page_config(page_title="TRACE Lite | Investigation Intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")

# ----------------------------- VISUAL SYSTEM -----------------------------
st.markdown(r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{--bg:#080d17;--panel:#101a2a;--panel2:#142238;--line:rgba(155,183,218,.14);--muted:#91a2ba;--text:#edf4ff;--cyan:#55e0d0;--blue:#6ca9ff;--red:#ff718b;--gold:#f5c66d}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
.stApp{background:radial-gradient(ellipse at 78% -8%,rgba(40,105,154,.22),transparent 36%),radial-gradient(ellipse at 0% 30%,rgba(23,99,105,.13),transparent 32%),var(--bg);color:var(--text)}
[data-testid="stHeader"]{background:rgba(8,13,23,.72);backdrop-filter:blur(14px)}
.block-container{max-width:1440px;padding-top:2rem;padding-bottom:4rem}
section[data-testid="stSidebar"]{background:#0b1422;border-right:1px solid var(--line)}
section[data-testid="stSidebar"] *{color:#dce8f8}
.brand{display:flex;align-items:center;gap:12px;margin:0 0 24px 0}
.brand-mark{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,#55e0d0,#6ca9ff);color:#07111c;font:700 23px 'Space Grotesk';box-shadow:0 8px 30px rgba(85,224,208,.2)}
.brand-name{font:700 18px 'Space Grotesk';letter-spacing:.13em;color:#f2f7ff}
.brand-sub{font-size:10px;letter-spacing:.2em;color:#8295ad;text-transform:uppercase;margin-top:2px}
.hero{position:relative;overflow:hidden;border:1px solid rgba(115,183,212,.2);border-radius:28px;padding:36px 38px;margin:6px 0 26px;background:linear-gradient(115deg,rgba(18,40,57,.97),rgba(13,26,45,.96) 55%,rgba(17,38,62,.9));box-shadow:0 24px 80px rgba(0,0,0,.22);animation:rise .7s ease both}
.hero:after{content:'';position:absolute;width:380px;height:380px;border-radius:50%;right:-90px;top:-210px;background:radial-gradient(circle,rgba(85,224,208,.18),rgba(108,169,255,.05) 48%,transparent 70%);pointer-events:none}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.22em;text-transform:uppercase;color:var(--cyan);margin-bottom:14px}
.hero h1{font:700 clamp(32px,5vw,54px)/1.04 'Space Grotesk';letter-spacing:-.045em;color:#f4f8ff;margin:0 0 14px}
.hero .tagline{font:600 clamp(15px,2vw,19px) 'Space Grotesk';color:#8fe9df;letter-spacing:.01em;margin:0 0 16px}
.hero .intro{max-width:760px;color:#aebdd0;font-size:15px;line-height:1.75;margin:0}
.hero-pills{display:flex;gap:9px;flex-wrap:wrap;margin-top:24px}
.pill{border:1px solid rgba(150,190,220,.2);background:rgba(255,255,255,.035);border-radius:999px;padding:7px 12px;color:#c8d7e8;font-size:11px;letter-spacing:.04em}
.section-kicker{font-size:10px;font-weight:700;letter-spacing:.2em;text-transform:uppercase;color:#7e93ad;margin:18px 0 8px}
.section-title{font:600 24px 'Space Grotesk';color:#eef5ff;margin:0 0 5px}
.section-desc{font-size:13px;color:var(--muted);margin-bottom:18px}
.metric-card{border:1px solid var(--line);border-radius:18px;padding:18px 19px;background:linear-gradient(145deg,rgba(20,36,57,.96),rgba(13,24,40,.96));min-height:112px;transition:transform .22s ease,border-color .22s ease,box-shadow .22s ease;animation:rise .55s ease both}
.metric-card:hover{transform:translateY(-3px);border-color:rgba(85,224,208,.4);box-shadow:0 12px 30px rgba(0,0,0,.18)}
.metric-label{font-size:11px;color:#91a4bc;letter-spacing:.1em;text-transform:uppercase}
.metric-value{font:700 29px 'Space Grotesk';color:#f3f7ff;margin-top:10px;letter-spacing:-.03em}
.metric-note{font-size:11px;color:#7890aa;margin-top:2px}
.panel{border:1px solid var(--line);border-radius:20px;background:rgba(15,26,43,.82);padding:20px 22px;margin:12px 0 18px}
.panel-title{font:600 17px 'Space Grotesk';color:#edf4ff;margin-bottom:5px}
.panel-copy{font-size:12px;color:var(--muted);line-height:1.6}
.table-shell{width:100%;overflow-x:auto;border:1px solid var(--line);border-radius:15px;background:#0d1726}
.analyst-table{width:100%;border-collapse:separate;border-spacing:0;min-width:760px;color:#e5edf8;font-size:12px}
.analyst-table th{position:sticky;top:0;background:#17283e;color:#9debe4;text-align:left;padding:13px 14px;font-weight:700;white-space:nowrap;border-bottom:1px solid #31445d}
.analyst-table td{padding:12px 14px;border-bottom:1px solid #1d2b3e;vertical-align:top;max-width:270px}
.analyst-table tbody tr:nth-child(even){background:#111e2e}.analyst-table tbody tr:hover{background:#1b3045}
.cell-text{white-space:normal;overflow-wrap:anywhere;word-break:break-word;line-height:1.55;max-height:130px;overflow-y:auto}
.risk-high{color:#ff8294;font-weight:800}.risk-mid{color:#f6c76b;font-weight:800}.risk-low{color:#72dfb0;font-weight:800}
.chain{border:1px solid rgba(255,113,139,.2);border-left:3px solid var(--red);background:rgba(255,113,139,.055);border-radius:12px;padding:12px 15px;margin:8px 0;color:#e8eff9;font-size:13px;overflow-wrap:anywhere}
.stButton>button,.stDownloadButton>button{border-radius:11px;border:1px solid rgba(85,224,208,.32);background:linear-gradient(110deg,rgba(35,108,112,.42),rgba(40,82,128,.38));color:#eafffb;font-weight:700;transition:all .2s ease}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--cyan);transform:translateY(-2px);box-shadow:0 8px 24px rgba(85,224,208,.12);color:white}
[data-testid="stFileUploader"]{border:1px dashed rgba(85,224,208,.48);border-radius:17px;padding:14px;background:rgba(14,31,48,.72)}
[data-testid="stFileUploaderDropzone"]{background:rgba(17,37,55,.5);border:0}
[data-testid="stTabs"] button{font-weight:600;color:#8fa3bb;padding:12px 15px;transition:all .2s ease}
[data-testid="stTabs"] button[aria-selected="true"]{color:#72e6d8;border-bottom-color:#55e0d0}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:13px;background:rgba(16,29,47,.62)}
[data-testid="stSelectbox"], [data-testid="stTextInput"], [data-testid="stSlider"]{color:#eaf2ff}
hr{border-color:var(--line)}
.footer{border-top:1px solid var(--line);margin-top:40px;padding-top:18px;color:#657b96;font-size:11px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.empty{border:1px dashed rgba(120,160,190,.25);border-radius:20px;padding:28px;background:rgba(16,29,47,.48);color:#aebdd0}
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
@media(max-width:700px){.block-container{padding:1rem .8rem 3rem}.hero{padding:25px 21px;border-radius:21px}.hero h1{font-size:36px}.metric-card{padding:14px;min-height:98px}.metric-value{font-size:24px}.analyst-table{min-width:680px;font-size:11px}.analyst-table td{max-width:200px;padding:10px}}
</style>
""", unsafe_allow_html=True)

# ----------------------------- HELPERS -----------------------------
def save_uploaded_file(uploaded_file):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        tmp.write(uploaded_file.getvalue())
        return tmp.name


def get_file_hash(uploaded_file):
    return hashlib.sha256(uploaded_file.getvalue()).hexdigest()


def fmt_number(value):
    try:
        number = float(value)
        return f"{number:,.0f}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)



def render_table(df, key, max_rows=300):
    if df is None or df.empty:
        st.info("No records to display.")
        return

    page_size = 25
    page_key = f"page_{key}"
    query_key = f"search_{key}"
    previous_query_key = f"previous_query_{key}"

    query = st.text_input(
        "Search records",
        key=query_key,
        placeholder="Search transaction, account, city, reason..."
    )

    # Reset pagination when search changes
    if st.session_state.get(previous_query_key) != query:
        st.session_state[previous_query_key] = query
        st.session_state[page_key] = 0

    view = df

    # Search
    if query.strip():
        mask = view.astype(str).apply(
            lambda col: col.str.contains(
                query.strip(),
                case=False,
                na=False,
                regex=False
            )
        ).any(axis=1)

        view = view[mask]

    # Risk sorting
    score_col = next(
        (c for c in view.columns if str(c).lower() == "risk_score"),
        None
    )

    if score_col:
        order = st.selectbox(
            "Sort by risk",
            ["Highest risk first", "Lowest risk first"],
            key=f"sort_{key}"
        )

        view = view.sort_values(
            score_col,
            ascending=order == "Lowest risk first",
            kind="stable"
        )

    total = len(view)
    total_pages = max(1, (total + page_size - 1) // page_size)

    page = min(
        st.session_state.get(page_key, 0),
        total_pages - 1
    )

    start = page * page_size
    end = min(start + page_size, total)

    page_df = view.iloc[start:end]

    st.caption(
        f"Showing {start + 1 if total else 0}–{end} "
        f"of {total:,} records"
    )

    # Render only current page
    headers = "".join(
        f"<th>{html.escape(str(c).replace('_', ' ').title())}</th>"
        for c in page_df.columns
    )

    body = []

    for _, row in page_df.iterrows():
        cells = []

        for col in page_df.columns:
            value = row[col]

            if isinstance(value, (list, tuple, dict)):
                value_text = str(value)
            else:
                try:
                    missing = pd.isna(value)
                    value_text = "" if missing else str(value)
                except (TypeError, ValueError):
                    value_text = str(value)

            cls = ""

            if score_col and col == score_col:
                try:
                    score = float(value)
                    cls = (
                        "risk-high" if score >= 70
                        else "risk-mid" if score >= 40
                        else "risk-low"
                    )
                except (TypeError, ValueError):
                    pass

            if str(col).lower() == "risk_level":
                level = value_text.lower()
                cls = (
                    "risk-high" if level == "high"
                    else "risk-mid" if level == "medium"
                    else "risk-low"
                )
                value_text = value_text.upper()

            cells.append(
                f'<td class="{cls}">'
                f'<div class="cell-text">{html.escape(value_text)}</div>'
                '</td>'
            )

        body.append("<tr>" + "".join(cells) + "</tr>")

    if total:
        st.markdown(
            '<div class="table-shell"><table class="analyst-table">'
            '<thead><tr>' + headers + '</tr></thead>'
            '<tbody>' + ''.join(body) + '</tbody>'
            '</table></div>',
            unsafe_allow_html=True
        )
    else:
        st.info("No matching records found.")

    # Pagination controls
    col1, col2, col3 = st.columns([1, 2, 1])

    with col1:
        if st.button(
            "← Previous",
            key=f"prev_{key}",
            disabled=page == 0,
            use_container_width=True
        ):
            st.session_state[page_key] = page - 1
            st.rerun()

    with col2:
        st.markdown(
            f"<div style='text-align:center;padding:8px;color:#91a2ba'>"
            f"Page {page + 1} of {total_pages}</div>",
            unsafe_allow_html=True
        )

    with col3:
        if st.button(
            "Next →",
            key=f"next_{key}",
            disabled=page >= total_pages - 1,
            use_container_width=True
        ):
            st.session_state[page_key] = page + 1
            st.rerun()


def normalize_graph_data(graph_data):
    if not isinstance(graph_data, dict):
        return [], [], []
    raw_nodes = graph_data.get("nodes", []) or []
    raw_edges = graph_data.get("edges", graph_data.get("links", [])) or []
    chains = graph_data.get("chains", graph_data.get("cycles", graph_data.get("paths", []))) or []
    nodes = []
    if isinstance(raw_nodes, dict):
        for node_id, attrs in raw_nodes.items():
            label = attrs.get("label", attrs.get("id", node_id)) if isinstance(attrs, dict) else node_id
            nodes.append({"id": str(node_id), "label": str(label), **(attrs if isinstance(attrs, dict) else {})})
    else:
        for node in raw_nodes:
            if isinstance(node, dict):
                node_id = str(node.get("id", node.get("account", node.get("name", ""))))
                nodes.append({"id": node_id, "label": str(node.get("label", node_id)), **node})
            else:
                nodes.append({"id": str(node), "label": str(node)})
    edges = []
    for edge in raw_edges:
        if isinstance(edge, dict):
            edges.append({"from": str(edge.get("source", edge.get("from", ""))), "to": str(edge.get("target", edge.get("to", ""))), **edge})
        elif isinstance(edge, (list, tuple)) and len(edge) >= 2:
            edges.append({"from": str(edge[0]), "to": str(edge[1])})
    known = {n["id"] for n in nodes}
    for edge in edges:
        for endpoint in (edge["from"], edge["to"]):
            if endpoint and endpoint not in known:
                nodes.append({"id": endpoint, "label": endpoint})
                known.add(endpoint)
    return nodes, edges, chains


def draw_network(nodes, edges, height=540):
    if not nodes:
        st.info("No connected accounts found for this selection.")
        return
    import math
    count = len(nodes)
    positions = {node["id"]: (math.cos(2 * math.pi * i / count), math.sin(2 * math.pi * i / count)) for i, node in enumerate(nodes)}
    ex, ey = [], []
    for edge in edges:
        x0, y0 = positions.get(edge["from"], (0, 0))
        x1, y1 = positions.get(edge["to"], (0, 0))
        ex.extend([x0, x1, None]); ey.extend([y0, y1, None])
    edge_trace = go.Scatter(x=ex, y=ey, mode="lines", line=dict(width=1.3, color="rgba(112,151,184,.45)"), hoverinfo="none")
    nx = [positions[n["id"]][0] for n in nodes]; ny = [positions[n["id"]][1] for n in nodes]
    labels = [n.get("label", n["id"]) for n in nodes]
    scores = [int(n.get("risk_score", 0) or 0) for n in nodes]
    colors = ["#ff718b" if s >= 70 else "#f5c66d" if s >= 40 else "#55e0d0" for s in scores]
    hover = [f"Account: {n['id']}<br>Risk score: {n.get('risk_score', '—')}<br>Risk level: {n.get('risk_level', '—')}" for n in nodes]
    node_trace = go.Scatter(x=nx, y=ny, mode="markers+text", text=labels, textposition="top center", textfont=dict(color="#dce8f8", size=11), hovertext=hover, hoverinfo="text", marker=dict(size=20, color=colors, line=dict(width=1.5, color="#d5e7f5")))
    fig = go.Figure([edge_trace, node_trace])
    # Direction markers preserve the backend DiGraph direction (sender -> receiver).
    for edge in edges:
        x0, y0 = positions.get(edge["from"], (0, 0))
        x1, y1 = positions.get(edge["to"], (0, 0))
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y",
                           showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=1,
                           arrowcolor="rgba(150,185,210,.55)", standoff=13)
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=25,r=25,t=20,b=20), showlegend=False, xaxis=dict(visible=False), yaxis=dict(visible=False), dragmode="pan")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": True, "scrollZoom": True})


def metric_card(label, value, note=""):
    st.markdown(f'<div class="metric-card"><div class="metric-label">{html.escape(str(label))}</div><div class="metric-value">{html.escape(str(value))}</div><div class="metric-note">{html.escape(str(note))}</div></div>', unsafe_allow_html=True)

# ----------------------------- BRAND + SIDEBAR -----------------------------
st.sidebar.markdown('<div class="brand"><div class="brand-mark">◈</div><div><div class="brand-name">TRACE LITE</div><div class="brand-sub">Financial intelligence</div></div></div>', unsafe_allow_html=True)
st.sidebar.markdown("**INVESTIGATION WORKSPACE**")
st.sidebar.caption("Upload a transaction dataset to begin an investigation.")
st.sidebar.markdown("---")
st.sidebar.markdown("**How it works**")
st.sidebar.markdown("1. Upload transaction data\n2. Score suspicious activity\n3. Explore account connections\n4. Export findings for review")
st.sidebar.markdown("---")
st.sidebar.caption("Risk scoring and graph analysis are powered by the project backend.")

st.markdown('''<div class="hero">
<div class="eyebrow">TRANSACTION INTELLIGENCE PLATFORM</div>
<h1>See beyond<br>the transaction.</h1>
<p class="tagline">Follow the money. Reveal the network. Protect the people.</p>
<p class="intro">TRACE Lite helps investigators and analysts examine transaction data, identify activity flagged by the risk engine, and trace relationships between accounts. Upload a CSV to uncover risk signals, explore connected accounts, and prepare clear evidence for further review.</p>
<div class="hero-pills"><span class="pill">01&nbsp; Risk detection</span><span class="pill">02&nbsp; Account network</span><span class="pill">03&nbsp; Analyst-ready export</span></div>
</div>''', unsafe_allow_html=True)

st.markdown('<div class="section-kicker">START AN INVESTIGATION</div><div class="section-title">Bring your transaction data</div><div class="section-desc">Upload the case CSV. TRACE Lite validates it and runs the existing backend analysis.</div>', unsafe_allow_html=True)
uploaded_file = st.file_uploader("Choose transaction CSV", type=None, help="Choose the original case CSV. The app checks the file name and backend validates the required columns.", label_visibility="collapsed")

if uploaded_file is None:
    st.markdown('''<div class="empty"><div style="font:600 16px 'Space Grotesk';color:#eaf3ff;margin-bottom:7px">Your investigation starts here</div><div style="font-size:13px;line-height:1.7">Drop a <b>.csv</b> transaction file above. The platform will calculate risk scores, surface suspicious transactions, map account relationships and prepare an export. No analysis is shown until a dataset is loaded.</div></div>''', unsafe_allow_html=True)
    st.markdown('<div class="footer"><span>TRACE LITE · FINANCIAL INTELLIGENCE</span><span>Follow the money. Reveal the network. Protect the people.</span></div>', unsafe_allow_html=True)
    st.stop()

if not uploaded_file.name.lower().endswith(".csv"):
    st.error("Please select a file with the .csv extension.")
    st.stop()
if not uploaded_file.getvalue():
    st.error("The selected file is empty.")
    st.stop()

file_hash = get_file_hash(uploaded_file)
if st.session_state.get("file_hash") != file_hash:
    with st.spinner("Running TRACE Lite analysis…"):
        try:
            temp_path = save_uploaded_file(uploaded_file)
            analyzer = TraceAnalyzer(temp_path)
            st.session_state.update({"analyzer": analyzer, "tmp_path": temp_path, "file_hash": file_hash, "file_name": uploaded_file.name})
            for key in ("stats", "suspicious_df", "results_path"):
                st.session_state.pop(key, None)
        except Exception as exc:
            st.error(f"Could not analyze this CSV: {exc}")
            st.info("Check that this is the case transaction file and that its required columns are present.")
            st.stop()

analyzer = st.session_state["analyzer"]
try:
    stats = analyzer.get_stats()
    all_scored = analyzer.get_transactions()
    suspicious = analyzer.get_suspicious_transactions(70)
    account_scores = analyzer.get_accounts()
except Exception as exc:
    st.error(f"Backend analysis error: {exc}")
    st.stop()

# ----------------------------- OVERVIEW -----------------------------
st.markdown('<div class="section-kicker">CASE OVERVIEW</div><div class="section-title">Investigation snapshot</div><div class="section-desc">A high-level view of the dataset and signals returned by the backend risk engine.</div>', unsafe_allow_html=True)
summary = [
    ("Transactions", fmt_number(stats.get("total_transactions", len(getattr(analyzer, "transactions", [])))), "Records analyzed"),
    ("Accounts", fmt_number(stats.get("total_accounts", "—")), "Unique sender / receiver accounts"),
        ("Total amount", f"{fmt_number(stats.get('total_amount', '—'))} ₸", "Total turnover"),
    ("High-risk transactions", fmt_number(stats.get("high_risk_transactions", len(suspicious))), "Risk score ≥ 70"),
    ("High-risk accounts", fmt_number(stats.get("high_risk_accounts", "—")), "Account-level risk score ≥ 70"),
]
cols = st.columns(5)
for col, item in zip(cols, summary):
    with col:
        metric_card(*item)

with st.expander("Dataset details",expanded=True):
    st.write(f"**Loaded file:** {st.session_state.get('file_name', uploaded_file.name)}")
    st.write(f"**Period:** {stats.get('date_from', '—')} → {stats.get('date_to', '—')}")
    st.write(f"**Total amount:** {fmt_number(stats.get('total_amount', '—'))}")
    st.write(f"**Medium-risk transactions:** {fmt_number(stats.get('medium_risk_transactions', '—'))}")
    st.write(f"**Low-risk transactions:** {fmt_number(stats.get('low_risk_transactions', '—'))}")

# ----------------------------- WORKSPACE TABS -----------------------------
tab_risk, tab_network, tab_data = st.tabs(["◉  Risk investigation", "⌘  Account network", "▤  Dataset & export"])

with tab_risk:
    st.markdown('<div class="section-kicker">RISK INVESTIGATION</div><div class="section-title">Every transaction. One investigation view.</div><div class="section-desc">Browse all scored transactions, filter by LOW / MEDIUM / HIGH, and open any transaction for its complete risk explanation.</div>', unsafe_allow_html=True)
    risk_filter = st.selectbox("Risk level", ["ALL", "HIGH", "MEDIUM", "LOW"], key="risk_level_filter")
    score_min, score_max = {"ALL": (0,100), "HIGH": (70,100), "MEDIUM": (40,69), "LOW": (0,39)}[risk_filter]
    visible = analyzer.get_transactions(score_min, score_max)
    count_cols = st.columns(4)
    for col, label, value in zip(count_cols, ["ALL TRANSACTIONS", "HIGH", "MEDIUM", "LOW"],
                                 [len(all_scored), stats.get("high_risk_transactions",0), stats.get("medium_risk_transactions",0), stats.get("low_risk_transactions",0)]):
        with col: metric_card(label, fmt_number(value), "Backend-scored records")
    st.markdown(f'<div class="panel"><div class="panel-title">{len(visible):,} transactions in current view</div><div class="panel-copy">All {len(all_scored):,} rows are available. Risk levels: LOW 0–39 · MEDIUM 40–69 · HIGH 70–100.</div></div>', unsafe_allow_html=True)
    render_table(visible, "risk", 10000)
    tx_ids = visible["transaction_id"].astype(str).tolist() if not visible.empty else []
    if tx_ids:
        st.markdown("#### Transaction investigation")
        chosen_id = st.selectbox("Open transaction", tx_ids, key="transaction_detail_id")
        detail = analyzer.get_transaction(chosen_id)
        if detail:
            score = int(detail.get("risk_score", 0))
            level = str(detail.get("risk_level", "low")).upper()
            color = {"HIGH":"#ff718b", "MEDIUM":"#f5c66d", "LOW":"#55e0d0"}.get(level,"#55e0d0")
            st.markdown(f'<div class="panel"><div class="panel-title">{html.escape(chosen_id)} &nbsp; <span style="color:{color}">{level}</span></div><div style="font:700 34px Space Grotesk;color:{color}">{score} / 100</div><div class="panel-copy">{html.escape(str(detail.get("sender_account")))} → {html.escape(str(detail.get("receiver_account")))} · {fmt_number(detail.get("amount"))} ₸ · {html.escape(str(detail.get("timestamp")))}</div></div>', unsafe_allow_html=True)
            left, right = st.columns(2)
            with left:
                st.write("**Transaction context**")
                for key in ["channel", "city", "sender_account_age_days"]:
                    st.write(f"**{key.replace('_',' ').title()}:** {detail.get(key, '—')}")
            with right:
                st.write("**Risk signals from backend**")
                reasons = detail.get("reasons", [])
                if isinstance(reasons, (list, tuple)) and reasons:
                    for reason in reasons: st.markdown(f"- {reason}")
                else: st.write("No explicit risk signals under current rules.")
            features = detail.get("features", {})
            if isinstance(features, dict) and features:
                with st.expander("Technical feature evidence"):
                    st.json(features)
            sender = analyzer.get_account(str(detail.get("sender_account")))
            receiver = analyzer.get_account(str(detail.get("receiver_account")))
            with st.expander("Related account risk"):
                a, b = st.columns(2)
                for col, title, account in [(a,"Sender",sender),(b,"Receiver",receiver)]:
                    with col:
                        st.markdown(f"**{title}**")
                        if account:
                            st.metric("Account risk", f'{account.get("risk_score",0)} / 100', str(account.get("risk_level","low")).upper())
                            st.write(f'Incoming: {account.get("incoming_count",0)} · Outgoing: {account.get("outgoing_count",0)}')
                            st.write("Reasons: " + "; ".join(account.get("reasons", [])))

with tab_network:
    st.markdown('<div class="section-kicker">NETWORK ANALYSIS</div><div class="section-title">Follow account relationships</div><div class="section-desc">Explore account-level risk, connected accounts and intermediary paths returned by the graph engine.</div>', unsafe_allow_html=True)
    with st.expander("Account risk leaderboard", expanded=True):
        st.caption(f"{len(account_scores):,} accounts scored by the backend. Account risk is the maximum associated incoming/outgoing transaction risk.")
        render_table(account_scores, "accounts", 10000)
    all_accounts = set()
    source_df = getattr(analyzer, "transactions", pd.DataFrame())
    for col_name in ("sender_account", "receiver_account"):
        if col_name in source_df.columns:
            all_accounts.update(source_df[col_name].dropna().astype(str).tolist())
    accounts = sorted(all_accounts)
    left, right = st.columns([2, 1])
    with left:
        selected_account = st.selectbox("Focus account", accounts, key="focus_account") if accounts else st.text_input("Account ID", key="focus_account_text")
    with right:
        depth = st.slider("Network depth", 1, 2, 2, key="network_depth", help="The backend graph engine currently supports depth up to 2.")
    if selected_account:
        try:
            graph_data = analyzer.get_graph(selected_account, depth=depth)
            nodes, edges, chains = normalize_graph_data(graph_data)
            graph_stats = graph_data.get("summary", {}) if isinstance(graph_data, dict) else {}
            n1, n2, n3 = st.columns(3)
            with n1: metric_card("Network nodes", len(nodes), "Accounts in this view")
            with n2: metric_card("Connections", len(edges), "Directed transfer links")
            with n3: metric_card("Intermediary paths", len(chains), "Paths found in this subnetwork")
            draw_network(nodes, edges)
            if chains:
                st.markdown("#### Intermediary paths")
                for index, chain in enumerate(chains[:30], 1):
                    chain_text = "  →  ".join(map(str, chain)) if isinstance(chain, (list, tuple)) else str(chain)
                    st.markdown(f'<div class="chain"><b>PATH {index:02d}</b>&nbsp;&nbsp; {html.escape(chain_text)}</div>', unsafe_allow_html=True)
            else:
                st.caption("No intermediary paths were returned for this account and depth.")
        except Exception as exc:
            st.error(f"Could not build the account network: {exc}")

with tab_data:
    st.markdown('<div class="section-kicker">DATA & EXPORT</div><div class="section-title">Complete scored dataset</div><div class="section-desc">Every original transaction is joined with its backend risk score, level and analyst-facing explanation.</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="panel"><div class="panel-title">{html.escape(st.session_state.get("file_name", uploaded_file.name))}</div><div class="panel-copy">{len(all_scored):,} scored transactions · No transaction is hidden by the risk threshold.</div></div>', unsafe_allow_html=True)
    render_table(all_scored, "source", 10000)
    st.markdown("#### Export analysis results")
    st.markdown('<div class="panel-copy">The standard case export remains exactly two columns (transaction_id, risk_score). The full analyst export includes risk_level and reasons for every row.</div>', unsafe_allow_html=True)
    if st.button("Generate results.csv", key="generate_export"):
        try:
            export_path = analyzer.save_results("results.csv")
            st.session_state["results_path"] = export_path
            st.success("Results file generated.")
        except Exception as exc:
            st.error(f"Export failed: {exc}")
    export_path = st.session_state.get("results_path")
    if export_path and os.path.exists(export_path):
        with open(export_path, "rb") as file:
            st.download_button("Download case results.csv", file.read(), file_name="results.csv", mime="text/csv", key="download_export")
    if st.button("Generate full analyst report", key="generate_full_export"):
        try:
            full_path = analyzer.save_detailed_results("trace_lite_full_analysis.csv")
            st.session_state["full_results_path"] = full_path
            st.success("Full analyst report generated.")
        except Exception as exc:
            st.error(f"Full export failed: {exc}")
    full_path = st.session_state.get("full_results_path")
    if full_path and os.path.exists(full_path):
        with open(full_path, "rb") as file:
            st.download_button("Download full analyst report", file.read(), file_name="trace_lite_full_analysis.csv", mime="text/csv", key="download_full_export")
# BONUS FEATURES
st.markdown("---")
render_bonus_pages(analyzer)
st.markdown('<div class="footer"><span>TRACE LITE · FINANCIAL INTELLIGENCE</span><span>Follow the money. Reveal the network. Protect the people.</span></div>', unsafe_allow_html=True)
