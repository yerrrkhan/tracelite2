import re
import pandas as pd

COLS = ["transaction_id","timestamp","sender_account","receiver_account","amount","channel","city","sender_account_age_days"]
H = lambda n: pd.Timedelta(hours=n)

def load(src):
    df = pd.read_csv(src)
    miss = [c for c in COLS if c not in df.columns]
    if miss:
        raise ValueError("Нет колонок: " + ", ".join(miss))
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    if df.empty or df[COLS].isna().any().any():
        raise ValueError("Файл пустой или в нём есть пустые/неверные значения")
    return df.sort_values("timestamp").reset_index(drop=True)

def score(df):
    hits = {i: {} for i in df.index}
    def add(ids, pts, why):
        key = why.split(":")[0].split(" в ")[0].split(" (")[0]
        num = lambda t: int("".join(c for c in t.split(":")[-1] if c.isdigit()) or 0)
        for i in ids:
            old = hits[i].get(key)
            if not old or num(why) > num(old[1]):
                hits[i][key] = (pts, why)
    out = {a: g for a, g in df.groupby("sender_account")}
    inc = {a: g for a, g in df.groupby("receiver_account")}

    # Транзит: крупная сумма пришла и за 3 часа ушла дальше
    for i, r in df[df.amount >= 100000].iterrows():
        g = out.get(r.receiver_account)
        if g is None:
            continue
        nxt = g[(g.timestamp > r.timestamp) & (g.timestamp <= r.timestamp + H(3))]
        if nxt.amount.sum() >= 0.8 * r.amount:
            add([i, *nxt.index], 75, "транзит: деньги за 3 часа ушли дальше")

    # Много отправителей на один счёт, затем вывод
    for acc, g in inc.items():
        for t in g.timestamp:
            w = g[(g.timestamp >= t - H(24)) & (g.timestamp <= t)]
            if w.sender_account.nunique() >= 8 and w.amount.sum() >= 100000:
                add(w.index, 75, f"сбор денег за сутки: отправителей {w.sender_account.nunique()}")
                o = out.get(acc)
                if o is not None:
                    o = o[(o.timestamp > t) & (o.timestamp <= t + H(24)) & (o.amount >= 0.8 * w.amount.sum())]
                    add(o.index, 80, "вывод собранных от многих людей денег")

    for acc, g in out.items():
        for i, r in g.iterrows():
            day = g[(g.timestamp >= r.timestamp) & (g.timestamp <= r.timestamp + H(24))]
            for limit in (50000, 100000):
                near = day[(day.amount >= 0.95 * limit) & (day.amount < limit)]
                if len(near) >= 3:
                    add(near.index, 75, f"дробление: {len(near)} переводов чуть ниже {limit} за сутки")
            half = g[(g.timestamp >= r.timestamp) & (g.timestamp <= r.timestamp + H(0.5))]
            night = half[half.timestamp.dt.hour < 6]
            if len(night) >= 4:
                add(night.index, 75, f"ночная серия: {len(night)} перевода(ов) за 30 минут")
            hour = g[(g.timestamp >= r.timestamp) & (g.timestamp <= r.timestamp + H(1))]
            big = hour[hour.amount >= 100000]
            if big.receiver_account.nunique() >= 3:
                add(big.index, 30, "несколько крупных переводов разным людям за час")

            old = g[g.timestamp < r.timestamp]
            if len(old) >= 3 and r.amount >= 100000 and r.amount >= 8 * old.amount.median():
                add([i], 45, f"сумма в {r.amount / old.amount.median():.0f} раз выше обычной для счёта")
            if r.amount >= 100000:
                if r.sender_account_age_days < 30:
                    add([i], 20, f"новый счёт ({r.sender_account_age_days} дн.) отправляет крупную сумму")
                if r.receiver_account not in set(old.receiver_account):
                    add([i], 10, "крупный перевод новому получателю")
            if r.timestamp.hour < 6 and r.amount >= 20000:
                add([i], 10, f"перевод ночью в {r.timestamp:%H:%M}")

    # СВОЙ ПРИЗНАК 1: разделили на 3+ посредников и снова собрали на одном счёте
    big = df[df.amount >= 100000]
    two = big.reset_index().merge(big.reset_index(), left_on="receiver_account", right_on="sender_account", suffixes=("1","2"))
    two = two[(two.timestamp2 > two.timestamp1) & (two.timestamp2 <= two.timestamp1 + H(3))]
    for _, g in two.groupby(["sender_account1","receiver_account2"]):
        if g.receiver_account1.nunique() >= 3:
            add([*g.index1, *g.index2], 85, "свой признак: сумму разделили и снова собрали на одном счёте")

    # СВОЙ ПРИЗНАК 2: деньги по кругу вернулись отправителю за 72 часа
    def walk(path):
        first, last = df.loc[path[0]], df.loc[path[-1]]
        if len(path) > 1 and last.receiver_account == first.sender_account:
            add(path, 80, "свой признак: деньги вернулись отправителю по кругу")
            return
        g = out.get(last.receiver_account)
        if len(path) < 4 and g is not None:
            g = g[(g.timestamp > last.timestamp) & (g.timestamp <= first.timestamp + H(72))
                  & (g.amount >= 0.7 * first.amount) & (g.amount <= 1.1 * first.amount)]
            for j in g.index:
                walk(path + [j])
    for i in big.index:
        walk([i])

    res = df.copy()
    res["risk_score"] = [min(100, sum(p for p, _ in hits[i].values())) for i in df.index]
    res["level"] = pd.cut(res.risk_score, [-1,39,69,100], labels=["низкий","средний","высокий"]).astype(str)
    res["reasons"] = ["; ".join(w for _, w in sorted(hits[i].values(), reverse=True)[:3]) or "признаков риска нет" for i in df.index]
    return res

def accounts(res):
    a = pd.concat([res.assign(account=res.sender_account), res.assign(account=res.receiver_account)])
    a = a.sort_values("risk_score", ascending=False).drop_duplicates("account")
    return a[["account","risk_score","level","reasons"]].reset_index(drop=True)

if __name__ == "__main__":
    r = score(load("transactions.csv"))
    r.sort_values("transaction_id")[["transaction_id","risk_score"]].to_csv("results.csv", index=False)
