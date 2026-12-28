# TRACE Lite — Backend

Python backend package for the QUATATHON TRACE Lite prototype. Uses pandas for CSV validation and feature engineering, deterministic explainable rules for transaction scores, and NetworkX for account relationships.

## Setup

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Quick start

Run from the project root:

```python
from backend.service import TraceAnalyzer

analyzer = TraceAnalyzer("data/transactions.csv")
print(analyzer.get_stats())
print(analyzer.get_suspicious_transactions(70).head(10))
analyzer.save_results("results.csv")
print(analyzer.get_graph("ACC0223", depth=2))
```

## Streamlit integration

```python
import streamlit as st
from backend.service import TraceAnalyzer

uploaded = st.file_uploader("Upload transactions CSV", type=["csv"])
if uploaded:
    analyzer = TraceAnalyzer(uploaded.getvalue())
    stats = analyzer.get_stats()
    st.metric("Transactions", stats["total_transactions"])
    st.metric("High-risk transactions", stats["high_risk_transactions"])
    st.dataframe(analyzer.get_suspicious_transactions(70))
    analyzer.save_results("results.csv")
```

The frontend teammate can import `TraceAnalyzer` directly. No separate API server is required for the Streamlit version.

## Risk rules

- Sender-specific amount anomaly: at least 8x sender median, with at least 3 historical transactions and amount >= 50,000 KZT.
- Night transaction: 00:00–04:59 (weak signal only).
- New sender account: account age <= 30 days (weak signal only).
- Outgoing burst: at least 4 outgoing transfers in a rolling 10-minute window.
- Rapid pass-through: receiver sends at least 80% of the incoming amount onward within 60 minutes.
- Structured fan-out: at least 3 distinct recipients in a rolling hour with payment amounts whose coefficient of variation is <= 0.15. This is a known AML pattern, so do not present it as globally novel.
- **Additional team feature — circular return (weight +30):** detects a time-ordered chain of 2–4 transfers that returns funds to the original sender within 24 hours, where the closing amount is 70%–130% of the initial amount. This pattern is not among the organizer-provided examples; it is a team implementation of a known AML concept, not proof of wrongdoing. On the supplied demo file, the current rule flags 7 transactions belonging to 2 detected cycles. This is a rule output, not confirmed fraud.
- Absolute amount >= 500,000 KZT (weak contextual signal only).

Scores are capped at 100. Levels: low 0–39, medium 40–69, high 70–100. The rules are transparent heuristics, not calibrated probabilities. Since the organizer's labels are hidden, the weights must be treated as initial values and evaluated honestly; do not claim measured precision/recall without labels.

## Important notes

- Only fictional organizer-provided data should be used.
- City and channel are not used as standalone risk reasons.
- A risk score is an analyst-review hint, not a determination of wrongdoing.
- `results.csv` contains exactly `transaction_id,risk_score` for each input transaction.


## Additional team feature: Impossible Travel
The backend compares consecutive transactions from the same sender. If the
recorded city changes within 60 minutes, the later transaction receives a
20-point review signal and an explanation containing both cities and the
time gap. This is not proof that a person physically travelled: the city field
may represent a terminal, merchant, or routing location. Treat it only as a
prompt for human review.
