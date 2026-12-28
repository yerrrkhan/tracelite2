
from __future__ import annotations
from io import BytesIO
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

def account_report_data(analyzer, account_id: str):
    account = analyzer.get_account(str(account_id))
    if account is None: raise ValueError(f"Unknown account: {account_id}")
    tx = analyzer.scored[
        analyzer.scored.sender_account.astype(str).eq(str(account_id)) |
        analyzer.scored.receiver_account.astype(str).eq(str(account_id))
    ].copy().sort_values("timestamp")
    incoming = tx[tx.receiver_account.astype(str).eq(str(account_id))]
    outgoing = tx[tx.sender_account.astype(str).eq(str(account_id))]
    related = sorted(set(tx.sender_account.astype(str)) | set(tx.receiver_account.astype(str)) - {str(account_id)})
    # Explicitly parenthesize account-neighbour calculation.
    related = sorted((set(tx.sender_account.astype(str)) | set(tx.receiver_account.astype(str))) - {str(account_id)})
    chains = analyzer.get_graph(str(account_id), depth=2).get("chains", [])
    suspicious = tx[tx.risk_score >= 40]
    reason_counts = {}
    for items in tx["reasons"]:
        for reason in (items or []):
            reason_counts[str(reason)] = reason_counts.get(str(reason), 0) + 1
    return {"account": account, "transactions": tx, "incoming": incoming, "outgoing": outgoing,
            "related": related, "chains": chains, "suspicious": suspicious,
            "reason_counts": sorted(reason_counts.items(), key=lambda item: (-item[1], item[0]))}

def build_pdf_report(analyzer, account_id: str) -> bytes:
    d = account_report_data(analyzer, account_id); a=d["account"]
    buf=BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=17*mm,leftMargin=17*mm,topMargin=16*mm,bottomMargin=16*mm)
    styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name="Brand",parent=styles["Title"],textColor=colors.HexColor("#16324F"),fontSize=20,spaceAfter=4))
    story=[Paragraph("TRACE Lite | Analyst Report",styles["Brand"]),Paragraph(f"Account: {account_id}",styles["Heading2"]),
      Paragraph(f"Risk score: {int(a['risk_score'])}/100 — {str(a['risk_level']).upper()}",styles["Heading3"]),Spacer(1,8)]
    rows=[["Metric","Value"],["Incoming transactions",len(d["incoming"])],["Outgoing transactions",len(d["outgoing"])],
      ["Incoming volume",f"{d['incoming'].amount.sum():,.2f}"],["Outgoing volume",f"{d['outgoing'].amount.sum():,.2f}"],
      ["Total transactions",len(d["transactions"])],["Suspicious transactions (score ≥40)",len(d["suspicious"])]]
    t=Table(rows,colWidths=[85*mm,75*mm]); t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#16324F")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#CCD5DF")),("PADDING",(0,0),(-1,-1),7)])); story += [t,Spacer(1,10)]
    story += [Paragraph("Risk rationale",styles["Heading2"])]
    reasons=list(a.get("reasons",[]) or [])
    story.append(Paragraph("; ".join(map(str,reasons)) if reasons else "No account-level reasons recorded.",styles["BodyText"]))
    story += [Paragraph("Transaction evidence",styles["Heading3"])]
    evidence = d["reason_counts"]
    story.append(Paragraph("<br/>".join(f"{reason} ({count})" for reason,count in evidence) if evidence else "No transaction-level rule reasons recorded.",styles["BodyText"]))
    story += [Spacer(1,8),Paragraph("Suspicious transaction history",styles["Heading2"])]
    sr=[["Transaction ID","Timestamp","Sender → Receiver","Amount","Score"]]
    for r in d["suspicious"].itertuples():
        sr.append([str(r.transaction_id),str(r.timestamp),f"{r.sender_account} → {r.receiver_account}",f"{r.amount:,.0f}",int(r.risk_score)])
    if len(sr)==1: sr.append(["No transactions at score ≥40","","","",""])
    st=Table(sr,repeatRows=1,colWidths=[28*mm,36*mm,55*mm,23*mm,15*mm]); st.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#244B6B")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTSIZE",(0,0),(-1,-1),7),("GRID",(0,0),(-1,-1),.25,colors.grey),("VALIGN",(0,0),(-1,-1),"TOP"),("PADDING",(0,0),(-1,-1),4)])); story += [st,Spacer(1,8)]
    story += [Paragraph("Related accounts",styles["Heading2"]),Paragraph(", ".join(d["related"]) or "None",styles["BodyText"]),
      Paragraph("Detected directed chains (graph paths)",styles["Heading2"])]
    story.append(Paragraph("<br/>".join(" → ".join(map(str,p)) for p in d["chains"]) or "No chains detected in the two-hop neighborhood.",styles["BodyText"]))
    doc.build(story); return buf.getvalue()

def transactions_csv(analyzer, account_id: str) -> bytes:
    tx=account_report_data(analyzer,account_id)["transactions"]
    cols=[c for c in tx.columns if c!="features"]
    return tx[cols].to_csv(index=False).encode("utf-8-sig")
