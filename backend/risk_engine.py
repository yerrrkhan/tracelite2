from __future__ import annotations
import numpy as np
import pandas as pd
from .impossible_travel import detect_impossible_travel

# Transparent, deterministic rule weights. These are initial heuristic weights,
# not trained probabilities and not a substitute for the organizer's hidden labels.
WEIGHTS = {
    "amount_outlier": 25,
    "night_activity": 10,
    "new_sender_account": 15,
    "rapid_burst": 20,
    "rapid_pass_through": 30,
    "structured_fanout": 25,  # Patterned distribution to several recipients.
    "circular_return": 30,  # Funds return to their original sender through an account chain.
    "high_absolute_amount": 10,
    "multi_hop_relay": 15,
    "impossible_travel": 20,
}

def _level(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "medium"
    return "low"

def analyze_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Return transaction rows enriched with 0-100 risk scores and explanations."""
    d = df.copy().sort_values(["timestamp", "transaction_id"]).reset_index(drop=True)
    d["timestamp"] = pd.to_datetime(d["timestamp"])
    d["risk_score"] = 0
    d["reasons"] = [[] for _ in range(len(d))]
    d["features"] = [{} for _ in range(len(d))]

    def add(mask: pd.Series, key: str, reason: str):
        indices = np.flatnonzero(mask.to_numpy())
        for i in indices:
            d.at[i, "risk_score"] += WEIGHTS[key]
            d.at[i, "reasons"] = d.at[i, "reasons"] + [reason]
            d.at[i, "features"] = {**d.at[i, "features"], key: True}

    # Team-added signal: consecutive transactions from the same sender
    # recorded in different cities within 60 minutes.
    travel_alerts = detect_impossible_travel(d, max_gap_minutes=60)
    travel_by_id = travel_alerts.set_index("transaction_id").to_dict("index")
    travel_mask = d["transaction_id"].isin(travel_by_id)
    add(travel_mask, "impossible_travel", "Смена города между последовательными операциями менее чем за 60 минут")
    for tx_id, details in travel_by_id.items():
        row_index = d.index[d["transaction_id"].eq(tx_id)]
        if len(row_index):
            i = row_index[0]
            d.at[i, "reasons"][-1] = details["reason"]
            d.at[i, "features"] = {
                **d.at[i, "features"],
                "impossible_travel": {
                    "previous_city": details["previous_city"],
                    "city": details["city"],
                    "gap_minutes": round(float(details["gap_minutes"]), 1),
                },
            }

    # 1) Amount anomaly against the sender's own median, with a minimum sample size.
    sender_median = d.groupby("sender_account")["amount"].transform("median")
    sender_count = d.groupby("sender_account")["amount"].transform("size")
    ratio = d["amount"] / sender_median.replace(0, np.nan)
    amount_mask = (sender_count >= 3) & (ratio >= 8) & (d["amount"] >= 50_000)
    add(amount_mask, "amount_outlier", "Сумма минимум в 8 раз выше медианной для этого отправителя")

    # 2) Night activity: contextual signal only, never enough by itself for high risk.
    hour = d["timestamp"].dt.hour
    add((hour >= 0) & (hour < 5), "night_activity", "Операция выполнена ночью (00:00–04:59)")

    # 3) Young sender account.
    add(d["sender_account_age_days"] <= 30, "new_sender_account", "Счёт отправителя существует не более 30 дней")

    # 4) Repeated outgoing activity in a rolling 10-minute window.
    burst_counts = pd.Series(0, index=d.index, dtype=int)
    for _, idx in d.groupby("sender_account", sort=False).groups.items():
        times = d.loc[list(idx), "timestamp"].sort_values()
        left = 0
        vals = []
        arr = times.to_numpy()
        for right in range(len(arr)):
            while arr[right] - arr[left] > np.timedelta64(10, "m"):
                left += 1
            vals.append(right - left + 1)
        burst_counts.loc[times.index] = vals
    d["outgoing_count_10m"] = burst_counts
    add(burst_counts >= 4, "rapid_burst", "Отправитель совершил минимум 4 перевода за 10 минут")

    # 5) Pass-through: receiver sends >=80% of an incoming amount onward within 60 min.
    # Each incoming transaction is examined against later outgoing transactions.
    outgoing = {acc: g.sort_values("timestamp") for acc, g in d.groupby("sender_account", sort=False)}
    pass_mask = pd.Series(False, index=d.index)
    pass_details = {}
    for i, row in d.iterrows():
        outs = outgoing.get(row["receiver_account"])
        if outs is None:
            continue
        later = outs[(outs["timestamp"] >= row["timestamp"]) &
                     (outs["timestamp"] <= row["timestamp"] + pd.Timedelta(minutes=60))]
        forwarded = float(later["amount"].sum())
        if forwarded >= 0.80 * float(row["amount"]) and not later.empty:
            pass_mask.at[i] = True
            mins = (later["timestamp"].min() - row["timestamp"]).total_seconds() / 60
            pass_details[i] = (forwarded, mins)
    add(pass_mask, "rapid_pass_through", "Получатель быстро переслал не менее 80% поступившей суммы")
    for i, (forwarded, mins) in pass_details.items():
        d.at[i, "features"] = {**d.at[i, "features"], "forwarded_amount_60m": round(forwarded, 2), "forward_delay_minutes": round(mins, 1)}

    # 6) Multi-hop relay: incoming funds are forwarded by the receiver, and
    # the next account forwards again within a further 60 minutes. This is a
    # network-context signal and is deliberately separate from one-hop transit.
    multi_hop_mask = pd.Series(False, index=d.index)
    outgoing_by_account = {acc: g.sort_values("timestamp") for acc, g in d.groupby("sender_account", sort=False)}
    for i, row in d.iterrows():
        first_hop = outgoing_by_account.get(row["receiver_account"])
        if first_hop is None:
            continue
        first_hop = first_hop[(first_hop["timestamp"] >= row["timestamp"]) &
                              (first_hop["timestamp"] <= row["timestamp"] + pd.Timedelta(minutes=60))]
        found_second_hop = False
        for _, hop in first_hop.iterrows():
            second_hop = outgoing_by_account.get(hop["receiver_account"])
            if second_hop is None:
                continue
            second_hop = second_hop[(second_hop["timestamp"] >= hop["timestamp"]) &
                                    (second_hop["timestamp"] <= hop["timestamp"] + pd.Timedelta(minutes=60))]
            if not second_hop.empty:
                found_second_hop = True
                break
        if found_second_hop:
            multi_hop_mask.at[i] = True
    add(multi_hop_mask, "multi_hop_relay", "После получения средств прослеживается дальнейшая цепочка переводов через посредника")

    # 7) Team-designed feature: structured fan-out. In a rolling 60m window,
    # sender pays >=3 distinct recipients with tightly clustered amounts (CV <= 0.15).
    # This is distinct from merely having many transfers in a short time.
    fanout_mask = pd.Series(False, index=d.index)
    for _, idx in d.groupby("sender_account", sort=False).groups.items():
        g = d.loc[list(idx)].sort_values("timestamp")
        for pos, (row_idx, row) in enumerate(g.iterrows()):
            window = g[(g["timestamp"] >= row["timestamp"] - pd.Timedelta(minutes=60)) &
                       (g["timestamp"] <= row["timestamp"])]
            if len(window) >= 3 and window["receiver_account"].nunique() >= 3:
                mean = window["amount"].mean()
                cv = (window["amount"].std(ddof=0) / mean) if mean else 1.0
                if cv <= 0.15:
                    fanout_mask.at[row_idx] = True
    add(fanout_mask, "structured_fanout", "Серия переводов близких сумм минимум трём разным получателям за час")

    # 8) Circular return: funds move through 2-4 transfers and return to the
    # original sender within 24 hours. The closing transfer must be 70%-130%
    # of the initial amount. This is a graph/time pattern, not proof of crime.
    circular_mask = pd.Series(False, index=d.index)
    circular_paths = {}
    outgoing_rows = {
        acc: list(g.sort_values("timestamp").iterrows())
        for acc, g in d.groupby("sender_account", sort=False)
    }
    max_duration = pd.Timedelta(hours=24)
    max_edges = 4
    for start_idx, start_row in d.iterrows():
        origin = start_row["sender_account"]
        first_receiver = start_row["receiver_account"]
        initial_amount = float(start_row["amount"])
        start_time = start_row["timestamp"]
        if first_receiver == origin:
            continue

        # Search only short, time-ordered paths. Do not revisit an account
        # except when the final transfer closes the loop at the origin.
        stack = [(first_receiver, [origin, first_receiver], [start_idx], start_time)]
        found_path = None
        while stack and found_path is None:
            current, account_path, tx_path, previous_time = stack.pop()
            if len(tx_path) >= max_edges:
                continue
            for next_idx, next_row in outgoing_rows.get(current, []):
                next_time = next_row["timestamp"]
                if next_time < previous_time or next_time - start_time > max_duration:
                    continue
                next_account = next_row["receiver_account"]
                candidate_path = tx_path + [next_idx]

                if next_account == origin and len(candidate_path) >= 2:
                    returned_amount = float(next_row["amount"])
                    ratio = returned_amount / initial_amount if initial_amount else 0
                    if 0.70 <= ratio <= 1.30:
                        found_path = candidate_path
                        break
                    continue

                if next_account in account_path:
                    continue
                stack.append((next_account, account_path + [next_account], candidate_path, next_time))

        if found_path:
            path_accounts = [str(d.at[found_path[0], "sender_account"])]
            path_accounts.extend(str(d.at[idx, "receiver_account"]) for idx in found_path)
            for tx_idx in found_path:
                circular_mask.at[tx_idx] = True
                circular_paths[tx_idx] = path_accounts

    add(circular_mask, "circular_return", "Средства вернулись исходному отправителю через цепочку счетов")
    for tx_idx, path_accounts in circular_paths.items():
        d.at[tx_idx, "features"] = {
            **d.at[tx_idx, "features"],
            "circular_return_path": path_accounts,
        }

    # 9) Large absolute value is only a weak contextual signal.
    add(d["amount"] >= 500_000, "high_absolute_amount", "Сумма перевода превышает 500 000 ₸")

    d["risk_score"] = d["risk_score"].clip(0, 100).astype(int)
    d["risk_level"] = d["risk_score"].map(_level)
    d["reasons"] = d["reasons"].map(lambda x: x[:3])
    d["reason_text"] = d["reasons"].map(lambda x: "; ".join(x) if x else "Нет выраженных признаков по текущим правилам")
    return d

def analyze_accounts(scored: pd.DataFrame) -> pd.DataFrame:
    """Build account-level scores from transaction evidence, without demographic inference."""
    sent = scored.groupby("sender_account").agg(
        outgoing_count=("transaction_id", "count"),
        outgoing_amount=("amount", "sum"),
        max_outgoing_risk=("risk_score", "max"),
        mean_outgoing_risk=("risk_score", "mean"),
    ).rename_axis("account_id")
    recv = scored.groupby("receiver_account").agg(
        incoming_count=("transaction_id", "count"),
        incoming_amount=("amount", "sum"),
        max_incoming_risk=("risk_score", "max"),
    ).rename_axis("account_id")
    accounts = sent.join(recv, how="outer").fillna(0)
    accounts["risk_score"] = accounts[["max_outgoing_risk", "max_incoming_risk"]].max(axis=1).astype(int)
    accounts["risk_level"] = accounts["risk_score"].map(_level)
    accounts["reasons"] = accounts.apply(_account_reasons, axis=1)
    return accounts.reset_index().sort_values("risk_score", ascending=False).reset_index(drop=True)

def _account_reasons(row) -> list[str]:
    reasons = []
    if row.get("max_outgoing_risk", 0) >= 70 or row.get("max_incoming_risk", 0) >= 70:
        reasons.append("Связан с операцией высокого риска")
    if row.get("incoming_count", 0) >= 5:
        reasons.append("Получает переводы от большого числа операций")
    if row.get("outgoing_count", 0) >= 5:
        reasons.append("Имеет повышенную исходящую активность")
    return reasons[:3] or ["Недостаточно признаков для повышенного внимания"]
