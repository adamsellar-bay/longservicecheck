"""Python mirror of static/js/engine.js. Used by build.py for worked examples on static pages.
tests/parity.test.js runs both on the same inputs and fails on any difference."""
import json
import math
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_rules():
    return json.loads((ROOT / "rules/states.json").read_text())


def parse(iso):
    try:
        y, m, d = (int(x) for x in str(iso).split("-"))
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def add_days(iso, n):
    return (parse(iso) + timedelta(days=n)).isoformat()


def anniversary(d, n):
    y = d.year + n
    try:
        return date(y, d.month, d.day)
    except ValueError:  # 29 Feb in a non-leap year
        return date(y, d.month, 28)


def num(x):
    """JS-style +x || 0."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if math.isnan(v) else v


def r4(x):
    return math.floor(x * 10000 + 0.5) / 10000


def r2(x):
    return math.floor(x * 100 + 0.5) / 100


def service(start, last, unpaid_weeks=0):
    s, l = parse(start), parse(last)
    if s is None or l is None:
        return None
    unpaid = max(0, math.floor(num(unpaid_weeks) * 7 + 0.5))  # JS Math.round
    frm, end = s + timedelta(days=unpaid), l + timedelta(days=1)
    if end <= frm:
        return {"years": 0, "completed": 0, "days": 0}
    c = 0
    while anniversary(frm, c + 1) <= end:
        c += 1
    a, b = anniversary(frm, c), anniversary(frm, c + 1)
    return {"years": c + (end - a).days / (b - a).days, "completed": c, "days": (end - frm).days}


def accrue(st, sv):
    m = st["calc"]["method"]
    if m == "per60":
        return sv["days"] / 7 / 60
    if m == "completed":
        return sv["completed"] * st["calc"]["rate"]
    return sv["years"] * st["calc"]["rate"]


def blocks(st, sv):
    b = st.get("blocks")
    if not b or sv["completed"] < b["first_years"]:
        return 0
    return b["first_weeks"] + math.floor((sv["completed"] - b["first_years"]) / b["every_years"]) * b["every_weeks"]


def any_from(st):
    for p in st["payout"]:
        if p["reasons"] == "any":
            return p["from"]
    return None


def check(st, inp):
    if not st or not inp.get("start") or not inp.get("last") or not inp.get("reason"):
        return {"status": "missing"}
    s, l = parse(inp["start"]), parse(inp["last"])
    if s is None or l is None or l < s:
        return {"status": "bad_dates"}
    sv = service(inp["start"], inp["last"], inp.get("unpaid_weeks"))
    y = sv["years"]
    out = {"years": r4(y), "completed": sv["completed"], "days": sv["days"], "first": st["payout"][0]["from"], "any_from": any_from(st)}
    if y < st["payout"][0]["from"]:
        out["status"] = "too_short"
        return out
    rule = None
    for p in st["payout"]:
        if y >= p["from"] and (p["to"] is None or y < p["to"]):
            rule = p
    reasons = rule["reasons"]
    ok = reasons == "any" or inp["reason"] in reasons
    maybe = (not ok) and inp["reason"] in rule.get("maybe", [])
    gross, possible, chk = 0, None, bool(rule.get("check"))
    if ok or maybe:
        gross = accrue(st, sv)
    elif rule.get("else_method") == "blocks" and y >= rule["else_from"]:
        gross = blocks(st, sv)
        if rule.get("else_check"):
            chk, possible = True, accrue(st, sv)
    else:
        out["status"] = "not_payable"
        out["rule_to"] = rule["to"]
        return out
    taken = max(0, num(inp.get("taken_weeks")))
    weeks = max(0, gross - taken)
    out.update(status="owed", maybe=maybe, check=chk, partial=(not ok and not maybe), gross=r4(gross), weeks=r4(weeks))
    if possible is not None:
        out["possible"] = r4(max(0, possible - taken))
    pay = num(inp.get("weekly_pay"))
    if pay > 0:
        out["amount"] = r2(weeks * pay)
        if possible is not None:
            out["possible_amount"] = r2(out["possible"] * pay)
        paid = inp.get("paid")
        if paid not in (None, ""):
            try:
                out["paid"] = r2(float(paid))
                out["shortfall"] = r2(out["amount"] - out["paid"])
            except ValueError:
                pass
    return out
