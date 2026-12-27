from __future__ import annotations
from io import BytesIO
from pathlib import Path
from typing import BinaryIO
import pandas as pd

REQUIRED_COLUMNS = [
    "transaction_id", "timestamp", "sender_account", "receiver_account",
    "amount", "channel", "city", "sender_account_age_days",
]

class CSVValidationError(ValueError):
    pass

def load_transactions(source: str | Path | bytes | BinaryIO) -> pd.DataFrame:
    """Load and validate the TRACE Lite transaction CSV."""
    try:
        if isinstance(source, bytes):
            df = pd.read_csv(BytesIO(source))
        else:
            df = pd.read_csv(source)
    except Exception as exc:
        raise CSVValidationError(f"Could not read CSV: {exc}") from exc

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise CSVValidationError("Missing required columns: " + ", ".join(missing))
    if df.empty:
        raise CSVValidationError("CSV contains no transactions")

    df = df[REQUIRED_COLUMNS].copy()
    for col in ["transaction_id", "sender_account", "receiver_account", "channel", "city"]:
        df[col] = df[col].astype("string").str.strip()
        if df[col].isna().any() or (df[col] == "").any():
            raise CSVValidationError(f"Column '{col}' contains empty values")

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    if df["timestamp"].isna().any():
        raise CSVValidationError("Column 'timestamp' contains invalid dates")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["sender_account_age_days"] = pd.to_numeric(df["sender_account_age_days"], errors="coerce")
    if df[["amount", "sender_account_age_days"]].isna().any().any():
        raise CSVValidationError("Amount and account age must be numeric")
    if (df["amount"] <= 0).any():
        raise CSVValidationError("Transaction amounts must be greater than zero")
    if (df["sender_account_age_days"] < 0).any():
        raise CSVValidationError("Account age cannot be negative")
    if df["transaction_id"].duplicated().any():
        raise CSVValidationError("transaction_id values must be unique")

    df["amount"] = df["amount"].astype(float)
    df["sender_account_age_days"] = df["sender_account_age_days"].astype(int)
    return df.sort_values(["timestamp", "transaction_id"]).reset_index(drop=True)

def dataset_summary(df: pd.DataFrame) -> dict:
    accounts = pd.concat([df["sender_account"], df["receiver_account"]]).nunique()
    return {
        "total_transactions": int(len(df)),
        "total_accounts": int(accounts),
        "total_amount": float(df["amount"].sum()),
        "date_from": df["timestamp"].min().isoformat(),
        "date_to": df["timestamp"].max().isoformat(),
    }
