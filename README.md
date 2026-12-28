# TRACE Lite v4

Financial transaction investigation dashboard built with Streamlit and the TRACE Lite backend.

## Features

- Scores every uploaded transaction through the backend risk engine.
- Risk levels are backend-defined: LOW (0-39), MEDIUM (40-69), HIGH (70-100).
- Search, sort and filter the full scored transaction dataset.
- Open any transaction by its transaction ID and inspect its score, risk level, reasons, technical feature evidence, and both related accounts.
- Account-level risk leaderboard for all accounts.
- Directed account network with sender-to-receiver arrows and risk-colored nodes.
- Standard case export remains exactly `transaction_id,risk_score`.
- Full analyst export includes all transactions, risk levels and explanations.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy

Set the app entry point to `app.py`. Keep the `backend/` folder next to `app.py`; do not upload only the frontend file. Use the included `transactions.csv` for a demo, or upload the original case CSV through the dashboard.

## Verify backend

```bash
python test_backend.py
```

Risk levels are heuristic flags from the project's deterministic rules, not calibrated probabilities and not proof of wrongdoing. Human review is required.
