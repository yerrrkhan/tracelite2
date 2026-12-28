import streamlit as st
import pandas as pd
import tempfile
import os
import json
import hashlib
import html
import streamlit.components.v1 as components
import plotly.graph_objects as go


# Импорт backend Ерхана
from backend.service import TraceAnalyzer

st.set_page_config(
    page_title="TraceLite — анализ транзакций",
    page_icon="🔍",
    layout="wide"
)

st.markdown("""
<style>
    .main-title { font-size: 2.2rem; font-weight: 800; margin-bottom: 0; }
    .sub-title { color: #94a3b8; margin-top: 0; margin-bottom: 1.5rem; }
    .chain-box {
        background: #1e293b;
        border-left: 4px solid #ef4444;
        padding: 10px 14px;
        border-radius: 6px;
        margin-bottom: 8px;
        font-family: monospace;
        color: #f8fafc;
        overflow-wrap: anywhere;
    }
    .table-shell { width:100%; overflow-x:auto; border:1px solid #263449; border-radius:14px; background:#0d1726; }
    .analyst-table { width:100%; border-collapse:separate; border-spacing:0; min-width:720px; color:#e5edf8; font-size:13px; }
    .analyst-table th { position:sticky; top:0; background:#17263a; color:#9debe4; text-align:left; padding:13px 14px; font-weight:700; white-space:nowrap; border-bottom:1px solid #31445d; }
    .analyst-table td { padding:12px 14px; border-bottom:1px solid #1d2b3e; vertical-align:top; max-width:280px; }
    .analyst-table tbody tr:nth-child(even) { background:#111e2e; }
    .analyst-table tbody tr:hover { background:#1b3045; }
    .cell-text { white-space:normal; overflow-wrap:anywhere; word-break:break-word; line-height:1.5; max-height:150px; overflow-y:auto; }
    .risk-high { color:#ff8294; font-weight:800; }
    .risk-mid { color:#f6c76b; font-weight:800; }
    .risk-low { color:#72dfb0; font-weight:800; }
    div[data-testid="stFileUploader"] { border:1px dashed #43d9cf; border-radius:14px; padding:12px; background:#101c2c; }
    .stButton>button, .stDownloadButton>button { border-radius:10px; font-weight:700; transition:all .18s ease; }
    .stButton>button:hover, .stDownloadButton>button:hover { transform:translateY(-1px); }
    @media (max-width:700px) { .analyst-table { min-width:640px; font-size:12px; } .analyst-table td { padding:10px; max-width:210px; } }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="main-title">🔍 TraceLite</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Система выявления подозрительных транзакций (Risk Engine — backend)</p>', unsafe_allow_html=True)


def render_analyst_table(df: pd.DataFrame, key: str, max_rows: int = 300):
    """Readable table: search, risk sorting, wrapped text and horizontal scroll."""
    if df is None or df.empty:
        st.info("Нет данных для отображения.")
        return

    search = st.text_input("Поиск по таблице", key=f"search_{key}", placeholder="ID транзакции, счёт, причина...")
    view = df.copy()
    if search.strip():
        mask = view.astype(str).apply(lambda col: col.str.contains(search.strip(), case=False, na=False)).any(axis=1)
        view = view[mask]

    score_col = next((c for c in view.columns if str(c).lower() in ("risk_score", "risk score")), None)
    if score_col:
        sort_order = st.selectbox("Сортировка по риску", ["Сначала высокий риск", "Сначала низкий риск"], key=f"sort_{key}")
        view = view.sort_values(score_col, ascending=(sort_order == "Сначала низкий риск"), kind="stable")

    st.caption(f"Показано {min(len(view), max_rows)} из {len(view)} записей")
    view = view.head(max_rows)
    cols = list(view.columns)
    head = "".join(f"<th>{html.escape(str(c).replace('_', ' ').title())}</th>" for c in cols)
    rows = []
    for _, row in view.iterrows():
        cells = []
        for col in cols:
            value = row[col]
            try:
                missing = pd.isna(value)
                if not isinstance(missing, (bool, type(True))) or missing:
                    text_value = ""
                else:
                    text_value = str(value)
            except (TypeError, ValueError):
                text_value = str(value)
            css_class = ""
            if score_col and col == score_col:
                try:
                    score = float(value)
                    css_class = "risk-high" if score >= 70 else ("risk-mid" if score >= 40 else "risk-low")
                except (TypeError, ValueError):
                    pass
            cells.append(f'<td class="{css_class}"><div class="cell-text">{html.escape(text_value)}</div></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")

    table_html = '<div class="table-shell"><table class="analyst-table"><thead><tr>' + head + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>'
    st.markdown(table_html, unsafe_allow_html=True)


def save_uploaded_file(uploaded_file) -> str:
    """Сохраняет загруженный файл во временный CSV и возвращает путь."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        tmp.write(uploaded_file.getvalue())
        return tmp.name


def get_file_hash(uploaded_file) -> str:
    """Хэш файла, чтобы понимать, что загружен новый CSV."""
    return hashlib.md5(uploaded_file.getvalue()).hexdigest()


def normalize_graph_data(graph_data):
    """Приводит ответ get_graph() к единому формату nodes/edges/chains."""
    if not isinstance(graph_data, dict):
        return [], [], []

    raw_nodes = graph_data.get("nodes", []) or []
    raw_edges = graph_data.get("edges", graph_data.get("links", [])) or []
    chains = graph_data.get("chains", graph_data.get("cycles", graph_data.get("paths", []))) or []

    nodes = []
    if isinstance(raw_nodes, dict):
        for node_id, attrs in raw_nodes.items():
            label = str(node_id)
            if isinstance(attrs, dict):
                label = str(attrs.get("label", attrs.get("id", node_id)))
            nodes.append({"id": str(node_id), "label": label})
    else:
        for n in raw_nodes:
            if isinstance(n, dict):
                node_id = str(n.get("id", n.get("account", n.get("name", ""))))
                label = str(n.get("label", node_id))
                nodes.append({"id": node_id, "label": label})
            else:
                nodes.append({"id": str(n), "label": str(n)})

    edges = []
    for e in raw_edges:
        if isinstance(e, dict):
            src = e.get("source", e.get("from", e.get("u", "")))
            dst = e.get("target", e.get("to", e.get("v", "")))
            amount = e.get("amount", e.get("weight", ""))
            label = e.get("label", str(amount) if amount != "" else "")
            edges.append({"from": str(src), "to": str(dst), "label": str(label)})
        elif isinstance(e, (list, tuple)) and len(e) >= 2:
            edges.append({"from": str(e[0]), "to": str(e[1]), "label": str(e[2]) if len(e) > 2 else ""})

    existing_ids = {n["id"] for n in nodes}
    for e in edges:
        if e["from"] not in existing_ids:
            nodes.append({"id": e["from"], "label": e["from"]})
            existing_ids.add(e["from"])
        if e["to"] not in existing_ids:
            nodes.append({"id": e["to"], "label": e["to"]})
            existing_ids.add(e["to"])

    return nodes, edges, chains

def render_graph_html(nodes, edges, height=520):
    """Рисует граф через Plotly — работает без внешних CDN."""
    if not nodes:
        return

    import math
    n = len(nodes)
    pos = {}
    for i, node in enumerate(nodes):
        angle = 2 * math.pi * i / max(n, 1)
        pos[node["id"]] = (math.cos(angle), math.sin(angle))

    edge_x, edge_y = [], []
    for e in edges:
        x0, y0 = pos.get(e["from"], (0, 0))
        x1, y1 = pos.get(e["to"], (0, 0))
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]

    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=1.5, color="#64748b"),
        hoverinfo="none",
        mode="lines"
    )

    node_x = [pos[n["id"]][0] for n in nodes]
    node_y = [pos[n["id"]][1] for n in nodes]
    node_text = [n["label"] for n in nodes]

    node_trace = go.Scatter(
        x=node_x, y=node_y,
        mode="markers+text",
        text=node_text,
        textposition="top center",
        textfont=dict(color="#e2e8f0", size=12),
        hoverinfo="text",
        marker=dict(size=22, color="#38bdf8", line=dict(width=2, color="#0ea5e9"))
    )

    fig = go.Figure(data=[edge_trace, node_trace],
                    layout=go.Layout(
                        height=height,
                        paper_bgcolor="#0f172a",
                        plot_bgcolor="#0f172a",
                        showlegend=False,
                        margin=dict(l=20, r=20, t=20, b=20),
                        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                    ))
    st.plotly_chart(fig, use_container_width=True)
uploaded_file = st.file_uploader("Загрузите CSV с транзакциями", type=None, help="После выбора приложение проверит расширение и содержимое CSV.")

if uploaded_file is None:
    st.info("⬆️ Загрузите CSV-файл (например, из папки `data/`), чтобы запустить анализ.")
    st.stop()

if not uploaded_file.name.lower().endswith(".csv"):
    st.error("Выбранный файл не имеет расширения .csv. Выберите CSV-файл транзакций.")
    st.stop()
if not uploaded_file.getvalue():
    st.error("Выбранный файл пустой.")
    st.stop()

current_hash = get_file_hash(uploaded_file)

# Автоматический пересчёт при новом файле
if st.session_state.get("file_hash") != current_hash:
    with st.spinner("Анализируем транзакции через backend..."):
        try:
            tmp_path = save_uploaded_file(uploaded_file)
            analyzer = TraceAnalyzer(tmp_path)
            st.session_state["analyzer"] = analyzer
            st.session_state["tmp_path"] = tmp_path
            st.session_state["file_hash"] = current_hash
            st.session_state["file_name"] = uploaded_file.name
            st.session_state.pop("suspicious_df", None)
            st.session_state.pop("stats", None)
            st.session_state.pop("results_path", None)
        except Exception as e:
            st.error(f"Ошибка при запуске TraceAnalyzer: {e}")
            st.stop()

analyzer: TraceAnalyzer = st.session_state["analyzer"]

# --- Статистика и подозрительные ---
try:
    stats = st.session_state.get("stats")
    if stats is None:
        stats = analyzer.get_stats()
        st.session_state["stats"] = stats
except Exception as e:
    st.error(f"Ошибка get_stats(): {e}")
    stats = {}

try:
    suspicious_df = st.session_state.get("suspicious_df")
    if suspicious_df is None:
        suspicious_df = analyzer.get_suspicious_transactions(70)
        st.session_state["suspicious_df"] = suspicious_df
except Exception as e:
    st.error(f"Ошибка get_suspicious_transactions(70): {e}")
    suspicious_df = pd.DataFrame()

# --- KPI ---
st.subheader("📊 Общая статистика")
if isinstance(stats, dict) and stats:
    metric_items = list(stats.items())
    cols = st.columns(min(4, len(metric_items)))
    for i, (k, v) in enumerate(metric_items[:4]):
        with cols[i % len(cols)]:
            st.metric(label=str(k), value=str(v))
    with st.expander("Показать все показатели статистики"):
        st.json(stats)
else:
    st.warning("Статистика пуста или имеет неожиданный формат.")

# --- Вкладки ---
tab1, tab2, tab3 = st.tabs([
    "🚨 Подозрительные транзакции",
    "🕸️ Граф связей и цепочки",
    "📁 Данные и экспорт"
])

# --- Вкладка 1 ---
with tab1:
    st.subheader("Подозрительные транзакции (Risk Score ≥ 70)")
    if isinstance(suspicious_df, pd.DataFrame) and not suspicious_df.empty:
        st.caption(f"Найдено записей: **{len(suspicious_df)}**. Все оценки рассчитаны backend.")
        render_analyst_table(suspicious_df, "suspicious", max_rows=300)

        reason_col = None
        for c in suspicious_df.columns:
            if "reason" in c.lower() or "причин" in c.lower():
                reason_col = c
                break

        if reason_col:
            st.markdown("### Причины по транзакциям")
            for _, row in suspicious_df.iterrows():
                tx_id = row.get("transaction_id", row.name)
                with st.expander(f"Транзакция {tx_id} — Risk Score: {row.get('risk_score', '—')}"):
                    reasons = row.get(reason_col)
                    if isinstance(reasons, (list, tuple)):
                        for r in reasons:
                            st.write(f"- {r}")
                    else:
                        st.write(reasons)
    elif isinstance(suspicious_df, pd.DataFrame):
        st.success("Подозрительных транзакций с порогом ≥ 70 не найдено.")
    else:
        st.warning("Backend вернул неожиданный формат данных.")

# --- Вкладка 2 ---
with tab2:
    st.subheader("Граф связей между счетами")

    account_candidates = set()
    if isinstance(suspicious_df, pd.DataFrame):
        for col in ("sender_account", "receiver_account", "account_id", "source", "target"):
            if col in suspicious_df.columns:
                account_candidates.update(suspicious_df[col].dropna().astype(str).tolist())

    if not account_candidates and os.path.exists(st.session_state.get("tmp_path", "")):
        try:
            raw_df = pd.read_csv(st.session_state["tmp_path"])
            for col in ("sender_account", "receiver_account"):
                if col in raw_df.columns:
                    account_candidates.update(raw_df[col].dropna().astype(str).tolist())
        except Exception:
            pass

    accounts_sorted = sorted(account_candidates)

    col_a, col_b = st.columns([2, 1])
    with col_a:
        if accounts_sorted:
            account_id = st.selectbox("Выберите счёт", accounts_sorted)
        else:
            account_id = st.text_input("Введите ID счёта (например, ACC0145)", value="ACC0145")
    with col_b:
        depth = st.slider("Глубина связей", min_value=1, max_value=4, value=2)

    if account_id:
        try:
            graph_data = analyzer.get_graph(account_id, depth=depth)
            nodes, edges, chains = normalize_graph_data(graph_data)

            if nodes:
                st.caption(f"Узлов: {len(nodes)}, связей: {len(edges)}")
                render_graph_html(nodes, edges)
            else:
                st.warning("Граф пуст для выбранного счёта. Попробуйте другой счёт или глубину.")

            if chains:
                st.markdown("### Обнаруженные цепочки / циклы")
                for idx, chain in enumerate(chains, 1):
                    if isinstance(chain, (list, tuple)):
                        chain_str = " → ".join(map(str, chain))
                    else:
                          chain_str = str(chain)
                    st.markdown(f'<div class="chain-box">#{idx}: {chain_str}</div>', unsafe_allow_html=True)

            with st.expander("Показать сырой ответ get_graph() для отладки"):
                st.json(graph_data if isinstance(graph_data, (dict, list)) else str(graph_data))

        except Exception as e:
            st.error(f"Ошибка get_graph({account_id}, depth={depth}): {e}")

# --- Вкладка 3 ---
with tab3:
    st.subheader("Исходные транзакции и экспорт результатов")

    try:
        raw_df = pd.read_csv(st.session_state["tmp_path"])
        st.caption(f"Файл: **{st.session_state.get('file_name', 'CSV')}**, строк: **{len(raw_df)}**")
        render_analyst_table(raw_df, "source", max_rows=200)
        if len(raw_df) > 200:
            st.info("Показаны первые 200 строк для предпросмотра.")
    except Exception as e:
        st.warning(f"Не удалось прочитать исходный CSV: {e}")

    st.markdown("### Экспорт `results.csv`")
    if st.button("Сформировать results.csv"):
        try:
            with st.spinner("Сохраняем результаты..."):
                result_path = analyzer.save_results("results.csv")
                st.session_state["results_path"] = result_path
                st.success(f"Файл сформирован: `{result_path}`")
        except Exception as e:
            st.error(f"Ошибка save_results(): {e}")

    results_path = st.session_state.get("results_path")
    if results_path and os.path.exists(results_path):
        with open(results_path, "rb") as f:
            st.download_button(
                label="⬇️ Скачать results.csv",
                data=f.read(),
                file_name="results.csv",
                mime="text/csv"
            )
