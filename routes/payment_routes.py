from flask import Blueprint, render_template, request, redirect, session
from utils import to_float, to_int
import uuid

payment_bp = Blueprint("payment", __name__)


# =========================================
# HELPER: GET ACTIVE USER CALC
# =========================================
def get_active_calc():
    username = session.get("active_user")
    if not username:
        return None, None, None

    users = session.get("users", {})
    calc = users.get(username)

    return username, users, calc


# =========================================
# DELETE PAYMENT
# =========================================
@payment_bp.route("/delete/<pid>")
def delete(pid):
    username, users, calc = get_active_calc()

    if not calc:
        return redirect("/")

    calc["payments"] = [p for p in calc["payments"] if p["id"] != pid]

    users[username] = calc
    session["users"] = users
    session.modified = True

    return redirect("/calculate?msg=deleted")


# =========================================
# ADD / EDIT PAYMENT
# =========================================
@payment_bp.route("/payment/<ptype>", methods=["GET", "POST"])
@payment_bp.route("/edit/<pid>", methods=["GET", "POST"])
def payment(ptype=None, pid=None):

    username, users, calc = get_active_calc()

    if not calc:
        return redirect("/")

    edit_mode = False
    payment_data = None

    # ---------------- EDIT MODE ----------------
    if pid:
        edit_mode = True
        for p in calc["payments"]:
            if p["id"] == pid:
                payment_data = p
                ptype = p["type"].lower()
                break

    # ================= CASH =================
    if ptype == "cash":

        notes = [2000, 500, 200, 100, 50, 20, 10]

        if request.method == "POST":
            denominations = []
            total = 0

            for n in notes:
                qty = to_int(request.form.get(f"note_{n}"))
                if qty > 0:
                    denominations.append({"note": n, "qty": qty})
                    total += n * qty

            if edit_mode:
                payment_data["denominations"] = denominations
                payment_data["amount"] = total
            else:
                calc["payments"].append({
                    "id": str(uuid.uuid4()),
                    "type": "Cash",
                    "denominations": denominations,
                    "amount": total
                })

            users[username] = calc
            session["users"] = users
            session.modified = True

            return redirect("/calculate")

        existing = {}
        existing_total = 0

        if edit_mode and payment_data:
            existing = {d["note"]: d["qty"] for d in payment_data.get("denominations", [])}
            existing_total = payment_data.get("amount", 0)

        return render_template(
            "cash.html",
            notes=notes,
            existing=existing,
            existing_total=existing_total
        )

    # ================= PHONEPAY / CARD =================
    if ptype in ["phonepay", "card"]:

        if request.method == "POST":

            amounts = request.form.getlist("amount")
            times = request.form.getlist("time")

            entries = []
            total = 0

            for a, t in zip(amounts, times):
                amt = to_float(a)
                if amt > 0:
                    entries.append({"amount": amt, "time": t})
                    total += amt

            if edit_mode:
                payment_data["entries"] = entries
                payment_data["amount"] = total
            else:
                calc["payments"].append({
                    "id": str(uuid.uuid4()),
                    "type": ptype.capitalize(),
                    "entries": entries,
                    "amount": total
                })

            users[username] = calc
            session["users"] = users
            session.modified = True

            return redirect("/calculate")

        existing_entries = []
        existing_total = 0

        if edit_mode and payment_data:
            existing_entries = payment_data.get("entries", [])
            existing_total = payment_data.get("amount", 0)

        if not existing_entries:
            existing_entries = [{"amount": "", "time": ""}]

        return render_template(
            "entries.html",
            ptype=ptype,
            existing_entries=existing_entries,
            existing_total=existing_total
        )

    # ================= MISC =================
    if ptype == "misc":

        if request.method == "POST":
            amount = to_float(request.form.get("amount"))
            reason = request.form.get("reason")

            if edit_mode:
                payment_data["amount"] = amount
                payment_data["reason"] = reason
            else:
                calc["payments"].append({
                    "id": str(uuid.uuid4()),
                    "type": "Misc",
                    "amount": amount,
                    "reason": reason
                })

            users[username] = calc
            session["users"] = users
            session.modified = True

            return redirect("/calculate")

        return render_template("misc.html", payment_data=payment_data)

    # ================= CREDIT =================
    if ptype == "credit":

        if request.method == "POST":
            name = request.form.get("name")
            bill = request.form.get("bill")
            amount = to_float(request.form.get("amount"))

            if edit_mode:
                payment_data["name"] = name
                payment_data["bill"] = bill
                payment_data["amount"] = amount
            else:
                calc["payments"].append({
                    "id": str(uuid.uuid4()),
                    "type": "Credit",
                    "name": name,
                    "bill": bill,
                    "amount": amount
                })

            users[username] = calc
            session["users"] = users
            session.modified = True

            return redirect("/calculate")

        return render_template("credit.html", payment_data=payment_data)
