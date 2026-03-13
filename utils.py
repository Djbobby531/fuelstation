from flask import session

def to_float(val):
    try:
        return float(val)
    except:
        return 0.0

def to_int(val):
    try:
        return int(val)
    except:
        return 0

def init_session():
    if "calc" not in session:
        session["calc"] = {
            "ms_price": 0,
            "hsd_price": 0,
            "pumps": 0,
            "readings": [],
            "initial_total": 0,
            "payments": []
        }

def calculate_total(calc):

    ms_price = float(calc.get("ms_price", 0))
    hsd_price = float(calc.get("hsd_price", 0))

    pump_details = []
    grand_total = 0

    for r in calc.get("readings", []):

        ms_diff = float(r["ms_close"]) - float(r["ms_start"])
        hsd_diff = float(r["hsd_close"]) - float(r["hsd_start"])

        ms_sale = ms_diff * ms_price
        hsd_sale = hsd_diff * hsd_price

        pump_total = ms_sale + hsd_sale
        grand_total += pump_total

        pump_details.append({
            "ms_diff": round(ms_diff, 2),
            "hsd_diff": round(hsd_diff, 2),
            "ms_sale": round(ms_sale, 2),
            "hsd_sale": round(hsd_sale, 2),
            "pump_total": round(pump_total, 2)
        })

    calc["pump_details"] = pump_details
    calc["initial_total"] = round(grand_total, 2)


def get_current_total():
    calc = session["calc"]
    total = calc["initial_total"]
    for p in calc["payments"]:
        total -= p["amount"]
    return round(total, 2)
