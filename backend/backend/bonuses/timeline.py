
from __future__ import annotations
import pandas as pd

def account_timeline(scored: pd.DataFrame, account_id: str, risk_level="ALL", start=None, end=None):
    d=scored[(scored.sender_account.astype(str)==str(account_id)) | (scored.receiver_account.astype(str)==str(account_id))].copy()
    d["direction"]=d.sender_account.astype(str).eq(str(account_id)).map({True:"OUTGOING",False:"INCOMING"})
    if risk_level and risk_level.upper()!="ALL": d=d[d.risk_level.str.upper()==risk_level.upper()]
    if start is not None: d=d[d.timestamp>=pd.Timestamp(start)]
    if end is not None: d=d[d.timestamp<pd.Timestamp(end)+pd.Timedelta(days=1)]
    return d.sort_values(["timestamp","transaction_id"]).reset_index(drop=True)
