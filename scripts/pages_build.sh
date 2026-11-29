#!/usr/bin/env bash
# Cloudflare Pages build command: bash scripts/pages_build.sh   (output directory: dist)
# Every deploy checks the rules file, runs the payout maths tests and audits the site; any failure stops the deploy.
set -euo pipefail
python3 -m pip install --quiet -r requirements.txt
python3 scripts/check_rules.py
node tests/parity.test.js
python3 scripts/build.py
python3 scripts/audit_site.py
