from pathlib import Path
import pandas as pd
from backend.service import TraceAnalyzer


def main():
    analyzer = TraceAnalyzer(Path(__file__).parent / "transactions.csv")
    scored = analyzer.get_transactions()
    assert len(scored) == 1000
    assert scored["transaction_id"].is_unique
    assert scored["risk_score"].between(0, 100).all()
    assert set(scored["risk_level"].unique()) <= {"low", "medium", "high"}
    assert len(analyzer.get_transactions(risk_level="low")) == 970
    assert len(analyzer.get_transactions(risk_level="medium")) == 19
    assert len(analyzer.get_transactions(risk_level="high")) == 11
    assert len(analyzer.get_accounts()) == 205
    first_id = str(scored.iloc[0]["transaction_id"])
    assert analyzer.get_transaction(first_id)["transaction_id"] == first_id

    # The official case export schema remains unchanged.
    case_file = Path(__file__).parent / "_test_results.csv"
    analyzer.save_results(case_file)
    case = pd.read_csv(case_file)
    assert list(case.columns) == ["transaction_id", "risk_score"]
    assert len(case) == 1000
    case_file.unlink()

    # The analyst export contains all records plus level and explanation.
    full_file = Path(__file__).parent / "_test_full.csv"
    analyzer.save_detailed_results(full_file)
    full = pd.read_csv(full_file)
    assert len(full) == 1000
    assert {"risk_score", "risk_level", "reason_text"}.issubset(full.columns)
    full_file.unlink()

    print("PASS: 1,000 transactions, 205 accounts, 3 risk levels, transaction lookup, both exports.")
    print("Risk distribution:", scored["risk_level"].value_counts().to_dict())


if __name__ == "__main__":
    main()
