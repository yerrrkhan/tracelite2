from __future__ import annotations

import pandas as pd


def detect_impossible_travel(
    transactions: pd.DataFrame,
    max_gap_minutes: int = 60,
) -> pd.DataFrame:
    """Find consecutive transactions by one sender in different cities within a short interval.

    This is only a review signal: the transaction city is not proof of the
    account holder's physical location.
    """
    required = {"transaction_id", "timestamp", "sender_account", "city"}
    missing = required.difference(transactions.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    if max_gap_minutes <= 0:
        raise ValueError("max_gap_minutes must be positive")

    d = transactions[["transaction_id", "timestamp", "sender_account", "city"]].copy()
    d["timestamp"] = pd.to_datetime(d["timestamp"], errors="coerce")
    d = d.dropna(subset=["timestamp", "sender_account", "city"])
    d = d.sort_values(["sender_account", "timestamp", "transaction_id"])
    d["previous_city"] = d.groupby("sender_account")["city"].shift(1)
    d["previous_timestamp"] = d.groupby("sender_account")["timestamp"].shift(1)
    d["gap_minutes"] = (
        d["timestamp"] - d["previous_timestamp"]
    ).dt.total_seconds() / 60

    alerts = d[
        d["previous_city"].notna()
        & d["city"].ne(d["previous_city"])
        & d["gap_minutes"].gt(0)
        & d["gap_minutes"].le(max_gap_minutes)
    ].copy()

    alerts["reason"] = alerts.apply(
        lambda r: (
            f"Последовательные операции одного счёта указаны в городах "
            f"{r['previous_city']} и {r['city']} с интервалом "
            f"{r['gap_minutes']:.1f} мин."
        ),
        axis=1,
    )
    return alerts[
        ["transaction_id", "previous_city", "city", "gap_minutes", "reason"]
    ].reset_index(drop=True)
