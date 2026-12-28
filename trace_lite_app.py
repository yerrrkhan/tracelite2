import hashlib
import math
import os
import tempfile
from io import BytesIO

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend.service import TraceAnalyzer


st.set_page_config(
    page_title="TRACE Lite | Transaction Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ----------------------------- THEME -----------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
    :root {
      --bg: #080d18; --panel: #101827; --panel2: #131f31;
      --line: rgba(148,163,184,.15); --muted: #91a0b7;
      --text: #edf4ff; --cyan: #43d9cf; --blue: #6c8cff;
      --red: #ff647c; --amber: #f6bd60;
    }
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp { background: radial-gradient(ellipse at 15% 0%, #15243a 0%, #080d18 48%); color: var(--text); }
    [data-testid="stHeader"] { background: rgba(8,13,24,.78); }
    [data-testid="stSidebar"] { background: #0b1321; border-right: 1px solid var(--line); }
    [data-testid="stSidebar"] > div { padding-top: 1.4rem; }
    .block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px; }
    h1,h2,h3 { font-family: 'Space Grotesk', sans-serif !important; color: var(--text) !important; letter-spacing: -.03em; }
    p, label, span { color: inherit; }
    .brand { display:flex; align-items:center; gap:12px; margin-bottom:26px; }
    .brand-mark { width:42px; height:42px; display:grid; place-items:center; border-radius:14px;
      background:linear-gradient(135deg,#43d9cf,#6c8cff); color:#07111e; font-size:23px; font-weight:900;
      box-shadow:0 8px 30px rgba(67,217,207,.2); }
    .brand-name { font:700 20px 'Space Grotesk'; color:#f4f8ff; letter-spacing:-.04em; }
    .brand-sub { color:#8292aa; font-size:11px; letter-spacing:.13em; text-transform:uppercase; }
    .eyebrow { color:var(--cyan); text-transform:uppercase; letter-spacing:.16em; font-size:11px; font-weight:700; }
    .hero-title { font:700 clamp(28px,4vw,42px) 'Space Grotesk'; letter-spacing:-.05em; margin:5px 0 3px; color:#f3f7ff; }
    .hero-copy { color:var(--muted); font-size:14px; margin-bottom:22px; }
    .top-pill { display:inline-flex; align-items:center; gap:7px; padding:7px 11px; border:1px solid rgba(67,217,207,.25);
      border-radius:30px; background:rgba(67,217,207,.08); color:#8ff4e9; font-size:11px; font-weight:700; }
    .panel { background:linear-gradient(145deg,rgba(19,31,49,.96),rgba(13,22,36,.96)); border:1px solid var(--line);
      border-radius:18px; padding:18px 20px; box-shadow:0 12px 35px rgba(0,0,0,.12); }
    .metric-label { color:#8fa0b8; font-size:12px; font-weight:600; letter-spacing:.02em; }
    .metric-value { color:#f3f7ff; font:700 27px 'Space Grotesk'; margin-top:7px; }
    .metric-foot { color:#71829c; font-size:11px; margin-top:3px; }
    .section-head { font:600 20px 'Space Grotesk'; color:#eef4ff; margin:8px 0 4px; }
    .section-sub { color:#8fa0b8; font-size:12px; margin-bottom:15px; }
    .status-dot { display:inline-block; width:7px; height:7px; border-radius:50%; background:#43d9cf; margin-right:6px; box-shadow:0 0 12px #43d9cf; }
    div[data-testid="stTabs"] button { color:#93a3ba; border-radius:10px 10px 0 0; font-weight:600; }
    div[data-testid="stTabs"] button[aria-selected="true"] { color:#65e5dc; border-bottom:2px solid #43d9cf; }
    .stButton > button, .stDownloadButton > button { border:1px solid rgba(67,217,207,.28); border-radius:11px;
      background:linear-gradient(135deg,rgba(67,217,207,.16),rgba(108,140,255,.13)); color:#eafcff;
      font-weight:700; transition:all .18s ease; min-height:42px; }
    .stButton > button:hover, .stDownloadButton > button:hover { border-color:#43d9cf; transform:translateY(-1px); box-shadow:0 8px 22px rgba(67,217,207,.12); color:white; }
    .stTextInput input, .stSelectbox [data-baseweb="select"], .stNumberInput input { background:#0c1727; border-color:var(--line); border-radius:10px; }
    [data-testid="stFileUploader"] { background:rgba(16,24,39,.7); border:1px dashed rgba(67,217,207,.35); border-radius:16px; padding:12px; }
    [data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:12px; overflow:hidden; }
    div[data-testid="stAlert"] { border-radius:12px; }
    .hint { color:#8495ad; font-size:11px; line-height:1.5; }
    .chain { background:#111e30; border:1px solid rgba(255,100,124,.2); border-left:3px solid #ff647c;
      border-radius:10px; padding:10px 13px; margin:7px 0; color:#dbe6f6; font-family:monospace; font-size:12px; }
    hr { border-color:var(--line) !important; }
    @media (prefers-reduced-motion: no-preference) {
      .panel { animation: rise .35s ease both; }
      @keyframes rise { from { opacity:0; transform:translateY(7px); } to { opacity:1; transform:translateY(0); } }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

REQUIRED_COLUMNS = {
    "transaction_id", "timestamp", "sender_account", "receiver_account",
    "amount", "channel", "city", "sender_account_age_days",
}


def save_uploaded_file(raw_bytes: bytes) -> str:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        tmp.write(raw_bytes)
        return tmp.name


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
            nodes.append({"id": str(node_id), "label": str(label)})
    else:
        for node in raw_nodes:
            if isinstance(node, dict):
                node_id = node.get("id", node.get("account", node.get("name", "")))
                nodes.append({"id": str(node_id), "label": str(node.get("label", node_id))})
            else:
                nodes.append({"id": str(node), "label": str(node)})
    edges = []
    for edge in raw_edges:
        if isinstance(edge, dict):
            src = edge.get("source", edge.get("from", edge.get("u", "")))
            dst = edge.get("target", edge.get("to", edge.get("v", "")))
            amount = edge.get("amount", edge.get("weight", ""))
            edges.append({"from": str(src), "to": str(dst), "label": str(edge.get("label", amount))})
        elif isinstance(edge, (list, tuple)) and len(edge) >= 2:
            edges.append({"from": str(edge[0]), "to": str(edge[1]), "label": str(edge[2]) if len(edge) > 2 else ""})
    ids = {n["id"] for n in nodes}
    for edge in edges:
        for key in ("from", "to"):
            if edge[key] not in ids:
                nodes.append({"id": edge[key], "label": edge[key]})
                ids.add(edge[key])
    return nodes, edges, chains


def render_graph(nodes, edges):
    if not nodes:
        st.info("Для выбранного счёта связи не найдены.")
        return
    positions = {}
    count = len(nodes)
    for i, node in enumerate(nodes):
        angle = 2 * math.pi * i / max(count, 1)
        positions[node["id"]] = (math.cos(angle), math.sin(angle))
    edge_x, edge_y = [], []
    for edge in edges:
        x0, y0 = positions.get(edge["from"], (0, 0))
        x1, y1 = positions.get(edge["to"], (0, 0))
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=edge_x, y=edge_y, mode="lines", line=dict(width=1.4, color="rgba(125,151,190,.45)"), hoverinfo="none"))
    fig.add_trace(go.Scatter(
        x=[positions[n["id"]][0] for n in nodes], y=[positions[n["id"]][1] for n in nodes],
        mode="markers+text", text=[n["label"] for n in nodes], textposition="top center",
        textfont=dict(color="#dce9fa", size=10), hovertext=[n["id"] for n in nodes], hoverinfo="text",
        marker=dict(size=19, color="#43d9cf", line=dict(width=2, color="#0b2534"),
                    shadow=None),
    ))
    fig.update_layout(
        height=510, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=15, r=15, t=20, b=15), showlegend=False,
        xaxis=dict(visible=False), yaxis=dict(visible=False, scaleanchor="x", scaleratio=1),
        hoverlabel=dict(bgcolor="#101827", font_color="#edf4ff"),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": True, "scrollZoom": True})


def metric_card(label, value, foot=""):
    st.markdown(
        f'<div class="panel"><div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}</div><div class="metric-foot">{foot}</div></div>',
        unsafe_allow_html=True,
    )


# ----------------------------- SIDEBAR ---------------------------------------
with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-mark">◈</div><div><div class="brand-name">TRACE Lite</div>'
        '<div class="brand-sub">Transaction intelligence</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="eyebrow">WORKSPACE</div>', unsafe_allow_html=True)
    st.markdown("**Transaction analysis**")
    st.caption("Risk detection · Account graph · Investigation")
    st.divider()
    st.markdown('<span class="status-dot"></span>Backend connection', unsafe_allow_html=True)
    st.caption("TraceAnalyzer · Python engine")
    st.divider()
    st.markdown("**How to use**")
    st.markdown("1. Upload a transaction CSV\n2. Review risk indicators\n3. Explore account connections\n4. Export the results")
    st.markdown("<div class='hint'>TRACE Lite is an analytical support tool. Risk signals should be reviewed by an analyst.</div>", unsafe_allow_html=True)

# ----------------------------- HEADER ----------------------------------------
st.markdown('<div class="eyebrow">FINANCIAL CRIME ANALYTICS / OVERVIEW</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-title">Transaction intelligence</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-copy">Explore transaction patterns, identify unusual activity and investigate account relationships.</div>', unsafe_allow_html=True)

# Important: no Streamlit extension filter here. Android document providers often
# label CSV files inconsistently; letting the picker show all files avoids hiding
# a valid .csv before the app can inspect it. Content is validated immediately below.
uploaded_file = st.file_uploader(
    "Upload transaction dataset",
    type=None,
    help="Choose the original CSV file. The app checks its extension, structure and required columns after selection.",
    label_visibility="visible",
)

if uploaded_file is None:
    st.markdown(
        '<div class="panel"><div class="section-head">Start an investigation</div>'
        '<div class="section-sub">Upload a CSV dataset to generate risk indicators and account-network insights.</div>'
        '<div class="hint">CSV upload is intentionally not restricted by the phone file-picker MIME filter. '
        'The file is validated by its actual contents after selection.</div></div>',
        unsafe_allow_html=True,
    )
    st.stop()

# ----------------------------- FILE VALIDATION -------------------------------
raw_bytes = uploaded_file.getvalue()
file_name = uploaded_file.name or "uploaded_file"
if not file_name.lower().endswith(".csv"):
    st.error(f"'{file_name}' does not have a .csv extension. Select the transaction CSV file.")
    st.stop()
if not raw_bytes:
    st.error("The selected file is empty.")
    st.stop()

try:
    preview_df = pd.read_csv(BytesIO(raw_bytes), encoding="utf-8-sig")
except UnicodeDecodeError:
    try:
        preview_df = pd.read_csv(BytesIO(raw_bytes), encoding="cp1251")
    except Exception as exc:
        st.error(f"Could not decode this CSV file: {exc}")
        st.stop()
except Exception as exc:
    st.error(f"Could not read this CSV file: {exc}")
    st.stop()

missing_columns = REQUIRED_COLUMNS - set(preview_df.columns)
if missing_columns:
    st.error("This CSV does not match the TRACE Lite dataset format.")
    st.write("Missing columns:", ", ".join(sorted(missing_columns)))
    st.caption("Expected columns: " + ", ".join(sorted(REQUIRED_COLUMNS)))
    st.stop()
if preview_df.empty:
    st.error("The CSV contains column headers but no transaction rows.")
    st.stop()

file_hash = hashlib.sha256(raw_bytes).hexdigest()
if st.session_state.get("file_hash") != file_hash:
    old_tmp = st.session_state.get("tmp_path")
    if old_tmp and os.path.exists(old_tmp):
        try:
            os.remove(old_tmp)
        except OSError:
            pass
    with st.spinner("Running transaction analysis…"):
        try:
            tmp_path = save_uploaded_file(raw_bytes)
            analyzer = TraceAnalyzer(tmp_path)
            st.session_state.update({
                "analyzer": analyzer, "tmp_path": tmp_path, "file_hash": file_hash,
                "file_name": file_name, "raw_df": preview_df,
            })
            for key in ("stats", "suspicious_df", "results_path"):
                st.session_state.pop(key, None)
        except Exception as exc:
            st.error(f"Backend analysis failed: {exc}")
            st.stop()

analyzer: TraceAnalyzer = st.session_state["analyzer"]
raw_df = st.session_state.get("raw_df", preview_df)
st.markdown(
    f'<div class="top-pill"><span class="status-dot"></span> DATASET READY &nbsp;·&nbsp; {len(raw_df):,} TRANSACTIONS &nbsp;·&nbsp; {file_name}</div>',
    unsafe_allow_html=True,
)

# ----------------------------- BACKEND DATA ----------------------------------
try:
    stats = st.session_state.get("stats")
    if stats is None:
        stats = analyzer.get_stats()
        st.session_state["stats"] = stats
except Exception as exc:
    stats = {}
    st.error(f"Could not load statistics: {exc}")

try:
    suspicious_df = st.session_state.get("suspicious_df")
    if suspicious_df is None:
        suspicious_df = analyzer.get_suspicious_transactions(70)
        if not isinstance(suspicious_df, pd.DataFrame):
            suspicious_df = pd.DataFrame(suspicious_df)
        st.session_state["suspicious_df"] = suspicious_df
except Exception as exc:
    suspicious_df = pd.DataFrame()
    st.error(f"Could not load suspicious transactions: {exc}")

# ----------------------------- KPI STRIP -------------------------------------
st.markdown('<div class="section-head">Risk overview</div>', unsafe_allow_html=True)
st.markdown('<div class="section-sub">A high-level snapshot generated by the TRACE Lite backend.</div>', unsafe_allow_html=True)

# Stats are kept dynamic because backend versions may expose different metric names.
stat_items = list(stats.items()) if isinstance(stats, dict) else []
if stat_items:
    cols = st.columns(min(4, len(stat_items)))
    for idx, (key, value) in enumerate(stat_items[:4]):
        with cols[idx]:
            metric_card(str(key).replace("_", " ").title(), value)
else:
    cols = st.columns(3)
    with cols[0]: metric_card("Transactions", f"{len(raw_df):,}", "Rows in uploaded dataset")
    with cols[1]: metric_card("High-risk transactions", f"{len(suspicious_df):,}", "Risk score ≥ 70")
    with cols[2]: metric_card("Accounts", f"{raw_df['sender_account'].nunique() + raw_df['receiver_account'].nunique():,}", "Sender + receiver appearances")

# Add a clear high-risk count even when it is not among the first four backend stats.
if stat_items:
    with st.expander("View complete backend statistics"):
        st.json(stats)

st.divider()
tab_overview, tab_network, tab_data = st.tabs(["◉  Risk investigation", "⌘  Account network", "▤  Dataset & export"])

with tab_overview:
    st.markdown('<div class="section-head">High-risk transactions</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Transactions with a backend risk score of 70 or above. Review the reasons before drawing conclusions.</div>', unsafe_allow_html=True)
    if not suspicious_df.empty:
        st.caption(f"{len(suspicious_df):,} flagged transaction(s)")
        st.dataframe(suspicious_df, use_container_width=True, height=430, hide_index=True)
        reason_col = next((c for c in suspicious_df.columns if "reason" in c.lower() or "причин" in c.lower()), None)
        if reason_col:
            st.markdown("**Signal details**")
            for _, row in suspicious_df.iterrows():
                tx_id = row.get("transaction_id", row.name)
                score = row.get("risk_score", "—")
                with st.expander(f"Transaction {tx_id}  ·  Risk score: {score}"):
                    reasons = row.get(reason_col)
                    if isinstance(reasons, (list, tuple)):
                        for reason in reasons:
                            st.write(f"• {reason}")
                    else:
                        st.write(reasons if pd.notna(reasons) else "No reason details returned by backend.")
    else:
        st.success("No transactions met the current high-risk threshold (70+).")

with tab_network:
    st.markdown('<div class="section-head">Account relationship graph</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Explore transfers connected to a selected account. Increase depth to expand the network.</div>', unsafe_allow_html=True)
    account_candidates = set(raw_df["sender_account"].dropna().astype(str)) | set(raw_df["receiver_account"].dropna().astype(str))
    accounts_sorted = sorted(account_candidates)
    left, right = st.columns([3, 1])
    with left:
        account_id = st.selectbox("Account", accounts_sorted, key="selected_account") if accounts_sorted else ""
    with right:
        depth = st.slider("Network depth", 1, 4, 2)
    if account_id:
        try:
            graph_data = analyzer.get_graph(account_id, depth=depth)
            nodes, edges, chains = normalize_graph_data(graph_data)
            a, b = st.columns(2)
            with a: metric_card("Network nodes", len(nodes))
            with b: metric_card("Connections", len(edges))
            render_graph(nodes, edges)
            if chains:
                st.markdown("**Detected chains / cycles**")
                for index, chain in enumerate(chains, 1):
                    chain_text = " → ".join(map(str, chain)) if isinstance(chain, (list, tuple)) else str(chain)
                    st.markdown(f'<div class="chain">#{index} &nbsp; {chain_text}</div>', unsafe_allow_html=True)
            with st.expander("Developer details"):
                st.json(graph_data if isinstance(graph_data, (dict, list)) else str(graph_data))
        except Exception as exc:
            st.error(f"Could not build account graph: {exc}")

with tab_data:
    st.markdown('<div class="section-head">Source dataset</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="section-sub">{file_name} · {len(raw_df):,} rows · {len(raw_df.columns)} columns</div>', unsafe_allow_html=True)
    st.dataframe(raw_df.head(300), use_container_width=True, height=390, hide_index=True)
    if len(raw_df) > 300:
        st.caption("Preview limited to the first 300 rows. The backend analyzes the uploaded dataset.")
    st.divider()
    st.markdown('<div class="section-head">Export analysis</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-sub">Generate the backend results file and download it for further review.</div>', unsafe_allow_html=True)
    if st.button("Generate results.csv", use_container_width=False):
        try:
            with st.spinner("Preparing export…"):
                result_path = analyzer.save_results("results.csv")
                st.session_state["results_path"] = result_path
            st.success("Export generated successfully.")
        except Exception as exc:
            st.error(f"Could not generate export: {exc}")
    result_path = st.session_state.get("results_path")
    if result_path and os.path.exists(result_path):
        with open(result_path, "rb") as result_file:
            st.download_button(
                "Download results.csv", data=result_file.read(), file_name="results.csv",
                mime="text/csv", use_container_width=False,
            )

st.markdown("<div style='text-align:center;color:#60718b;font-size:11px;padding:28px 0 4px'>TRACE Lite · Transaction Intelligence · Analyst review required</div>", unsafe_allow_html=True)
