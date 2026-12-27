from pathlib import Path
import pandas as pd
from backend.service import TraceAnalyzer

if __name__ == "__main__":
    analyzer = TraceAnalyzer("data/transactions.csv")
    stats = analyzer.get_stats()
    print("STATS:", stats)
    print("TOP RISKS:")
    print(analyzer.get_suspicious_transactions(70)[[
        "transaction_id", "sender_account", "receiver_account", "amount", "risk_score", "reason_text"
    ]].head(20).to_string(index=False))

    circular = analyzer.scored[analyzer.scored.features.map(lambda f: bool(f.get("circular_return")))]
    print("CIRCULAR RETURN EXAMPLES:")
    print(circular[["transaction_id", "sender_account", "receiver_account", "amount", "risk_score", "reason_text"]].to_string(index=False))

    output = analyzer.save_results("results.csv")
    check = pd.read_csv(output)
    assert list(check.columns) == ["transaction_id", "risk_score"]
    assert len(check) == 1000
    assert check["transaction_id"].is_unique
    assert check["risk_score"].between(0, 100).all()
    print(f"Validated {len(check)} result rows in {Path(output)}")
