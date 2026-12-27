from pathlib import Path
import pandas as pd

def export_results(scored: pd.DataFrame, destination: str | Path = "results.csv") -> Path:
    """Write the exact two-column file required by the organizers."""
    output = scored[["transaction_id", "risk_score"]].copy()
    output["risk_score"] = output["risk_score"].astype(int)
    path = Path(destination)
    output.to_csv(path, index=False, encoding="utf-8")
    return path
