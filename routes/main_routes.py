from flask import Blueprint, render_template, request, session, redirect, send_file
from utils import to_float, to_int, calculate_total
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors, pagesizes
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from datetime import datetime
from email.message import EmailMessage
import smtplib
import io

main_bp = Blueprint("main", __name__)

# =========================================
# HOME
# =========================================
@main_bp.route("/")
def home():
    return render_template("landing.html")


# =========================================
# START SESSION
# =========================================
@main_bp.route("/start", methods=["POST"])
def start():
    username = request.form.get("username")

    if not username:
        return redirect("/")

    if "users" not in session:
        session["users"] = {}

    if username not in session["users"]:
        session["users"][username] = {
            "ms_price": 0,
            "hsd_price": 0,
            "pumps": 1,
            "readings": [],
            "initial_total": 0,
            "payments": []
        }

    session["active_user"] = username
    session.modified = True
    return redirect("/calculate")


# =========================================
# RESET SESSION
# =========================================
@main_bp.route("/reset")
def reset():
    username = session.get("active_user")

    if username and "users" in session:
        session["users"][username] = {
            "ms_price": 0,
            "hsd_price": 0,
            "pumps": 1,
            "readings": [],
            "initial_total": 0,
            "payments": []
        }
        session.modified = True

    return redirect("/calculate")


# =========================================
# CALCULATE
# =========================================
@main_bp.route("/calculate", methods=["GET", "POST"])
def calculate():

    username = session.get("active_user")
    if not username:
        return redirect("/")

    users = session.get("users", {})
    calc = users.get(username)
    if not calc:
        return redirect("/")

    if request.method == "POST":
        calc["pumps"] = to_int(request.form.get("pumps"))
        calc["ms_price"] = to_float(request.form.get("ms_price"))
        calc["hsd_price"] = to_float(request.form.get("hsd_price"))

        readings = []
        for i in range(calc["pumps"]):
            readings.append({
                "ms_start": to_float(request.form.get(f"ms_start_{i}")),
                "ms_close": to_float(request.form.get(f"ms_close_{i}")),
                "hsd_start": to_float(request.form.get(f"hsd_start_{i}")),
                "hsd_close": to_float(request.form.get(f"hsd_close_{i}"))
            })

        calc["readings"] = readings
        calculate_total(calc)

        users[username] = calc
        session["users"] = users
        session.modified = True

    while len(calc["readings"]) < calc["pumps"]:
        calc["readings"].append({
            "ms_start": 0,
            "ms_close": 0,
            "hsd_start": 0,
            "hsd_close": 0
        })

    current_total = calc.get("initial_total", 0)
    for p in calc.get("payments", []):
        current_total -= float(p.get("amount", 0))

    return render_template(
        "calculate.html",
        calc=calc,
        username=username,
        current_total=round(current_total, 2)
    )


# =========================================
# SUMMARY PAGE
# =========================================
@main_bp.route("/summary")
def summary():

    username = session.get("active_user")
    if not username:
        return redirect("/")

    users = session.get("users", {})
    calc = users.get(username)
    if not calc:
        return redirect("/")

    current_total = calc.get("initial_total", 0)
    for p in calc.get("payments", []):
        current_total -= float(p.get("amount", 0))

    today_date = datetime.now().strftime("%d %B %Y")

    return render_template(
        "summary.html",
        calc=calc,
        username=username,
        current_total=round(current_total, 2),
        today_date=today_date
    )


# =========================================
# SEND SUMMARY (FULL UPDATED PDF)
# =========================================
@main_bp.route("/send-summary", methods=["POST"])
def send_summary():

    username = session.get("active_user")
    if not username:
        return redirect("/")

    email_to = request.form.get("email")

    users = session.get("users", {})
    calc = users.get(username)
    if not calc:
        return redirect("/")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=pagesizes.A4)
    elements = []
    styles = getSampleStyleSheet()

    # HEADER
    elements.append(Paragraph("<b>Fuel Station Daily Summary</b>", styles["Title"]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"Pump Boy: <b>{username}</b>", styles["Normal"]))
    elements.append(Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", styles["Normal"]))
    elements.append(Spacer(1, 20))

    # ================= PUMP DETAILS =================
    elements.append(Paragraph("<b>Pump Details</b>", styles["Heading2"]))
    elements.append(Spacer(1, 10))

    for i in range(calc["pumps"]):
        r = calc["readings"][i]

        ms_open = r["ms_start"]
        ms_close = r["ms_close"]
        hsd_open = r["hsd_start"]
        hsd_close = r["hsd_close"]

        ms_diff = ms_close - ms_open
        hsd_diff = hsd_close - hsd_open

        ms_sale = ms_diff * calc["ms_price"]
        hsd_sale = hsd_diff * calc["hsd_price"]
        pump_total = ms_sale + hsd_sale

        data = [
            [f"Pump {i+1}", "", ""],
            ["Fuel", "Opening", "Closing"],
            ["MS", ms_open, ms_close],
            ["HSD", hsd_open, hsd_close],
            ["", "", ""],
            ["Sale Type", "Calculation", "Amount"],
            ["MS Sale", f"{ms_diff} × {calc['ms_price']}", f"₹ {round(ms_sale,2)}"],
            ["HSD Sale", f"{hsd_diff} × {calc['hsd_price']}", f"₹ {round(hsd_sale,2)}"],
            ["Pump Total", "", f"₹ {round(pump_total,2)}"]
        ]

        table = Table(data, colWidths=[2*inch, 2*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
            ("BACKGROUND", (0,0), (-1,0), colors.lightblue),
            ("SPAN", (0,0), (-1,0)),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("ALIGN", (0,0), (-1,0), "CENTER"),
            ("BACKGROUND", (0,1), (-1,1), colors.whitesmoke),
            ("FONTNAME", (0,1), (-1,1), "Helvetica-Bold"),
            ("BACKGROUND", (0,5), (-1,5), colors.lightgrey),
            ("FONTNAME", (0,5), (-1,5), "Helvetica-Bold"),
            ("BACKGROUND", (0,8), (-1,8), colors.lightgreen),
            ("FONTNAME", (0,8), (-1,8), "Helvetica-Bold"),
            ("ALIGN", (2,0), (2,-1), "RIGHT"),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 20))

    # ================= PAYMENT DETAILS =================
    elements.append(Paragraph("<b>Payment Details</b>", styles["Heading2"]))
    elements.append(Spacer(1, 10))

    payments = calc.get("payments", [])

    def add_table(title, header, rows, total):
        if not rows:
            return

        elements.append(Paragraph(f"<b>{title}</b>", styles["Heading3"]))
        elements.append(Spacer(1, 6))

        table = Table([header] + rows, repeatRows=1)
        table.setStyle(TableStyle([
            ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
            ("BACKGROUND", (0,0), (-1,0), colors.lightblue),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("ALIGN", (1,1), (-1,-1), "RIGHT"),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 6))

        total_row = Table([[f"Total {title}", f"₹ {round(total,2)}"]],
                          colWidths=[4*inch, 1.5*inch])
        total_row.setStyle(TableStyle([
            ("GRID", (0,0), (-1,-1), 0.5, colors.black),
            ("BACKGROUND", (0,0), (-1,-1), colors.lightgrey),
            ("FONTNAME", (0,0), (-1,-1), "Helvetica-Bold"),
            ("ALIGN", (1,0), (1,0), "RIGHT"),
        ]))

        elements.append(total_row)
        elements.append(Spacer(1, 15))

    # CASH
    cash_rows, cash_total = [], 0
    for p in payments:
        if p["type"] == "Cash":
            for d in p.get("denominations", []):
                total = d["note"] * d["qty"]
                cash_rows.append([f"₹ {d['note']}", d["qty"], f"₹ {total}"])
                cash_total += total
    add_table("Cash", ["Denomination","Qty","Total"], cash_rows, cash_total)

    # PHONEPAY
    phone_rows, phone_total = [], 0
    for p in payments:
        if p["type"] == "Phonepay":
            for e in p.get("entries", []):
                phone_rows.append([f"₹ {e['amount']}", e["time"]])
                phone_total += e["amount"]
    add_table("PhonePay", ["Amount","Time"], phone_rows, phone_total)

    # CARD
    card_rows, card_total = [], 0
    for p in payments:
        if p["type"] == "Card":
            for e in p.get("entries", []):
                card_rows.append([f"₹ {e['amount']}", e["time"]])
                card_total += e["amount"]
    add_table("Card", ["Amount","Time"], card_rows, card_total)

    # CREDIT
    credit_rows, credit_total = [], 0
    for p in payments:
        if p["type"] == "Credit":
            credit_rows.append([p["name"], p["bill"], f"₹ {p['amount']}"])
            credit_total += p["amount"]
    add_table("Credit", ["Name","Bill","Amount"], credit_rows, credit_total)

    # MISC
    misc_rows, misc_total = [], 0
    for p in payments:
        if p["type"] == "Misc":
            misc_rows.append([p["reason"], f"₹ {p['amount']}"])
            misc_total += p["amount"]
    add_table("Misc", ["Reason","Amount"], misc_rows, misc_total)

    # ================= FINAL SUMMARY =================
    initial_total = calc["initial_total"]
    total_paid = sum(p["amount"] for p in payments)
    remaining_total = initial_total - total_paid

    elements.append(Paragraph("<b>Final Financial Summary</b>", styles["Heading2"]))
    elements.append(Spacer(1, 10))

    summary_table = Table([
        ["Initial Total", f"₹ {round(initial_total,2)}"],
        ["Total Paid", f"₹ {round(total_paid,2)}"],
        ["Remaining Balance", f"₹ {round(remaining_total,2)}"]
    ], colWidths=[4*inch, 1.5*inch])

    summary_table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 1, colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.whitesmoke),
        ("BACKGROUND", (0,1), (-1,1), colors.lightgreen),
        ("BACKGROUND", (0,2), (-1,2), colors.lightcoral),
        ("TEXTCOLOR", (0,2), (-1,2), colors.white),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 12),
        ("ALIGN", (1,0), (1,-1), "RIGHT"),
    ]))

    elements.append(summary_table)

    doc.build(elements)
    buffer.seek(0)

    # EMAIL (UNCHANGED)
    if email_to:
        msg = EmailMessage()
        msg["Subject"] = "Fuel Station Daily Summary"
        msg["From"] = "diwakarjilakara@gmail.com"
        msg["To"] = email_to
        msg.set_content("Attached is the daily summary.")

        msg.add_attachment(buffer.getvalue(),
                           maintype="application",
                           subtype="pdf",
                           filename="Daily_Summary.pdf")

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login("diwakarjilakara@gmail.com", "fqepjfghiwjyvawc")
            smtp.send_message(msg)

        return redirect("/summary")

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Daily_Summary.pdf",
        mimetype="application/pdf"
    )
