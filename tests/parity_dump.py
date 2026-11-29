"""Read [{code, inp}, ...] on stdin, print engine.py results as JSON (for tests/parity.test.js)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import engine as E  # noqa: E402

rules = E.load_rules()
S = {s["code"]: s for s in rules["states"]}
print(json.dumps([E.check(S[c["code"]], c["inp"]) for c in json.load(sys.stdin)]))
