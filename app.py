import streamlit as st
from rules import load, score, accounts
from graph import chains, draw

st.set_page_config(page_title="TRACE Lite", page_icon="🔎", layout="wide")
st.title("🔎 TRACE Lite")
st.caption("Подсказка аналитику, а не обвинение. Решение принимает человек.")

file = st.file_uploader("Загрузите CSV с транзакциями", type="csv")
demo = st.toggle("Демо-данные", value=False)
if not file and not demo:
    st.stop()
try:
    res = score(load(file if file else "transactions.csv"))
except Exception as e:
    st.error(f"Не удалось прочитать файл. {e}")
    st.stop()
acc = accounts(res)
risk = dict(zip(acc.account, acc.risk_score))

c = st.columns(4)
c[0].metric("Транзакций", len(res))
c[1].metric("Счетов", len(acc))
c[2].metric("Сумма, ₸", f"{res.amount.sum():,.0f}".replace(",", " "))
c[3].metric("Высокий риск", int((res.risk_score >= 70).sum()))

t1, t2, t3 = st.tabs(["Данные", "Риски", "Граф"])
t1.dataframe(res.drop(columns=["risk_score","level","reasons"]), hide_index=True)

with t2:
    levels = st.multiselect("Уровень", ["высокий","средний","низкий"], default=["высокий","средний"])
    q = st.text_input("Поиск по счёту").strip().upper()
    v = res[res.level.isin(levels)]
    if q:
        v = v[v.sender_account.str.contains(q, regex=False) | v.receiver_account.str.contains(q, regex=False)]
    st.dataframe(v.sort_values("risk_score", ascending=False), hide_index=True)
    st.subheader("Счета")
    st.dataframe(acc, hide_index=True)
    st.download_button("Скачать results.csv", res.sort_values("transaction_id")[["transaction_id","risk_score"]].to_csv(index=False), "results.csv")

with t3:
    found = chains(res)
    if found:
        st.write("**Найденные цепочки посредников:**")
        for p in found[:5]:
            st.write(" → ".join(p))
    a = st.selectbox("Счёт", acc.account)
    steps = st.radio("Шагов", [1,2], horizontal=True)
    st.plotly_chart(draw(res, a, steps, risk))
    row = acc[acc.account == a].iloc[0]
    st.info(f"Риск {row.risk_score} ({row.level}): {row.reasons}")
    if st.button("Отметить для проверки"):
        st.session_state.setdefault("marked", set()).add(a)
    st.write("На проверке:", ", ".join(sorted(st.session_state.get("marked", []))) or "пока никого")
    rep = res[(res.sender_account == a) | (res.receiver_account == a)]
    st.download_button("Скачать отчёт по счёту", rep.to_csv(index=False).encode("utf-8-sig"), f"report_{a}.csv")
