# LongServiceCheck: one command per job. Python 3.11+ and Node 20+.
.PHONY: all test check build preview serve clean
all: check test build
test:            ## payout maths: regulator examples + JS/Python parity
	node tests/parity.test.js
check:           ## validate rules file; warn if due for re-check
	python3 scripts/check_rules.py
build:           ## production build into dist/, then audit it
	python3 scripts/build.py
	python3 scripts/audit_site.py
preview:         ## build with index.html links (works from a file viewer)
	python3 scripts/build.py --preview
serve: build
	python3 -m http.server 8000 -d dist
clean:
	rm -rf dist
