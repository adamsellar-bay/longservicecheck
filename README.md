# LongServiceCheck

Free checker of the long service leave owed when a job ends, for all 8 Australian states and territories: whether anything is payable (by length of service and reason), how many weeks, the dollar amount, the gap against what was paid, and a letter to the employer.

- `rules/states.json` — every rule, with official sources. **The only file to edit when a law changes.** Update `verified_on` after re-checking every state.
- `static/js/engine.js` — browser engine. `scripts/engine.py` mirrors it for static pages. `tests/parity.test.js` checks regulator worked examples and JS/Python parity.
- `scripts/build.py` → `dist/`; `scripts/audit_site.py` blocks bad titles, descriptions, links, JSON-LD.
- Deploy: Cloudflare Pages on push to `main` (build `bash scripts/pages_build.sh`, output `dist`).
- Weekly workflow rebuilds (so year-stamped titles roll over) and opens an issue when rules are older than 90 days.

When a state changes its rules: edit `rules/states.json` (text + numbers + sources), add a hand-worked test from the regulator's own example, `make all`, push.
