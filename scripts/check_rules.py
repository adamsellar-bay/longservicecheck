"""Validate rules/states.json and warn when it's due for a re-check. Never blocks a build on age alone:
stale-but-correct rules beat no site. Fails only if the rules file is malformed."""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["code", "name", "short", "act", "full", "calc", "payout", "headline", "payout_text", "reason_notes", "service", "pay", "regulator", "portable", "sources"]
METHODS = {"linear", "per60", "completed"}


def main():
    r = json.loads((ROOT / "rules/states.json").read_text())
    today = date.fromisoformat(os.environ.get("BUILD_DATE") or datetime.now(timezone(timedelta(hours=10))).date().isoformat())
    errs = []
    reasons = {x["code"] for x in r["reasons"]}
    codes = [s.get("code") for s in r["states"]]
    if sorted(codes) != sorted(["nsw", "vic", "qld", "wa", "sa", "tas", "act", "nt"]):
        errs.append(f"states should be the 8 jurisdictions, got {codes}")
    for s in r["states"]:
        c = s.get("code")
        for k in REQUIRED:
            if k not in s:
                errs.append(f"{c}: missing {k}")
        if s.get("calc", {}).get("method") not in METHODS:
            errs.append(f"{c}: unknown calc method")
        prev_to = None
        for p in s.get("payout", []):
            if p["reasons"] != "any" and not set(p["reasons"]) <= reasons:
                errs.append(f"{c}: unknown reason in payout rule")
            if not set(p.get("maybe", [])) <= reasons:
                errs.append(f"{c}: unknown maybe reason")
            if prev_to is not None and p["from"] != prev_to:
                errs.append(f"{c}: payout bands don't join up")
            prev_to = p["to"]
            if p.get("else_method") == "blocks" and "blocks" not in s:
                errs.append(f"{c}: blocks rule without blocks")
        if prev_to is not None:
            errs.append(f"{c}: last payout band must be open-ended")
        if set(s.get("reason_notes", {})) - reasons:
            errs.append(f"{c}: reason_notes has unknown reasons")
        if not s.get("sources"):
            errs.append(f"{c}: no sources")
        if not s.get("regulator", {}).get("url", "").startswith("https://"):
            errs.append(f"{c}: regulator needs an https url")
    if errs:
        for e in errs:
            print("ERROR:", e)
        sys.exit(1)
    age = (today - date.fromisoformat(r["verified_on"])).days
    if age > r.get("review_every_days", 90):
        print(f"WARN: rules last verified {r['verified_on']} ({age} days ago); re-check every state's official page")
    print(f"Rules OK: {len(codes)} jurisdictions, verified {r['verified_on']} ({age} days ago)")


if __name__ == "__main__":
    main()
