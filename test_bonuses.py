
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.service import TraceAnalyzer
from backend.bonuses.communities import detect_communities
from backend.bonuses.analyst_report import account_report_data, build_pdf_report, transactions_csv
from backend.bonuses.timeline import account_timeline

DATA=Path(__file__).resolve().parents[1]/"data"/"transactions.csv"

def analyzer(): return TraceAnalyzer(DATA)

def test_report_exports_real_account_data():
    a=analyzer(); account=str(a.accounts.iloc[0].account_id)
    d=account_report_data(a,account)
    assert len(d["transactions"])>0
    assert build_pdf_report(a,account).startswith(b"%PDF")
    assert b"transaction_id" in transactions_csv(a,account)

def test_timeline_filters_and_directions():
    a=analyzer(); account=str(a.accounts.iloc[0].account_id)
    all_rows=account_timeline(a.scored,account)
    assert set(all_rows.direction).issubset({"INCOMING","OUTGOING"})
    high=account_timeline(a.scored,account,"HIGH")
    assert all(high.risk_level.str.lower()=="high")
    assert all_rows.timestamp.is_monotonic_increasing

def test_communities_cover_accounts_without_mutating_graph():
    a=analyzer(); before=[(u,v) for u,v in a.graph.edges()]
    members,stats,directed=detect_communities(a.scored)
    assert members.account_id.nunique()==a.graph.number_of_nodes()
    assert stats.account_count.sum()==a.graph.number_of_nodes()
    assert set(directed.edges())==set(before)
    assert {"average_risk_score","max_risk_score","transaction_volume"}.issubset(stats.columns)
