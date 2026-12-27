from __future__ import annotations
import pandas as pd
from .csv_processor import load_transactions, dataset_summary
from .risk_engine import analyze_transactions, analyze_accounts
from .graph_engine import build_transaction_graph, get_neighborhood, graph_summary
from .results_export import export_results

class TraceAnalyzer:
    """One-call interface for Streamlit and other Python modules."""
    def __init__(self, source):
        self.transactions = load_transactions(source)
        self.summary = dataset_summary(self.transactions)
        self.scored = analyze_transactions(self.transactions)
        self.accounts = analyze_accounts(self.scored)
        self.graph = build_transaction_graph(self.scored)

    def get_stats(self) -> dict:
        return {
            **self.summary,
            "high_risk_transactions": int((self.scored.risk_score >= 70).sum()),
            "medium_risk_transactions": int(self.scored.risk_level.eq("medium").sum()),
            "low_risk_transactions": int(self.scored.risk_level.eq("low").sum()),
            "high_risk_accounts": int((self.accounts.risk_score >= 70).sum()),
            "circular_return_transactions": int(self.scored.features.map(lambda f: bool(f.get("circular_return"))).sum()),
            "graph": graph_summary(self.graph),
        }

    def get_suspicious_transactions(self, min_score: int = 0) -> pd.DataFrame:
        return self.scored[self.scored.risk_score >= min_score].sort_values("risk_score", ascending=False).copy()

    def get_account(self, account_id: str) -> dict | None:
        rows = self.accounts[self.accounts.account_id == account_id]
        if rows.empty:
            return None
        return rows.iloc[0].to_dict()

    def get_graph(self, account_id: str, depth: int = 2) -> dict:
        return get_neighborhood(self.graph, account_id, depth)

    def save_results(self, destination="results.csv"):
        return export_results(self.scored, destination)
