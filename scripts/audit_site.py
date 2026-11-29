"""Audit dist/ after a build. Exit 1 on anything that would hurt search or AI citation.

Checks every HTML page for: one <title> (<=60 chars) and unique; meta description
70-160 chars and unique; exactly one <h1>; canonical on the site domain; valid JSON-LD;
no unrendered placeholders; no broken internal links. Checks sitemap, robots.txt, llms.txt exist.
"""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def main():
    domain = json.loads((ROOT / "site.config.json").read_text())["domain"].rstrip("/")
    errs, titles, descs = [], Counter(), Counter()
    pages = sorted(DIST.rglob("*.html"))
    for f in pages:
        p, s = str(f.relative_to(DIST)), f.read_text()
        is404 = p == "404.html"
        t = re.search(r"<title>(.*?)</title>", s, re.S)
        d = re.search(r'<meta name="description" content="(.*?)"', s)
        if not t or not d:
            errs.append(f"{p}: missing title or description"); continue
        t, d = html.unescape(t.group(1)), html.unescape(d.group(1))
        if not is404:
            titles[t] += 1; descs[d] += 1
            if len(t) > 60: errs.append(f"{p}: title {len(t)} chars")
            if not 70 <= len(d) <= 160: errs.append(f"{p}: description {len(d)} chars")
        if len(re.findall(r"<h1[\s>]", s)) != 1: errs.append(f"{p}: needs exactly one h1")
        can = re.search(r'<link rel="canonical" href="(.*?)"', s)
        if not is404 and (not can or not can.group(1).startswith(domain + "/")): errs.append(f"{p}: bad canonical")
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
            try: json.loads(blk)
            except ValueError as e: errs.append(f"{p}: JSON-LD {e}")
        text = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
        if re.search(r"\{\{|\{%|\{[a-z_]+\}|\bNaN\b|\bundefined\b", text): errs.append(f"{p}: unrendered placeholder")
        if not is404:
            for href in re.findall(r'(?:href|src)="([^"#?]+)', s):
                if href.startswith(("http", "mailto:", "data:", "//")): continue
                target = (DIST / href.lstrip("/")) if href.startswith("/") else (f.parent / href)
                target = target.resolve()
                if not (target.exists() or (target / "index.html").exists()): errs.append(f"{p}: broken link {href}")
    errs += [f"duplicate title: {t}" for t, c in titles.items() if c > 1]
    errs += [f"duplicate description: {d[:60]}" for d, c in descs.items() if c > 1]
    for need in ("sitemap.xml", "robots.txt", "llms.txt", "favicon.svg", "data/rules.json"):
        if not (DIST / need).exists(): errs.append(f"missing {need}")
    if (DIST / "robots.txt").exists() and "Disallow: /\n" in (DIST / "robots.txt").read_text(): errs.append("robots.txt blocks the site")
    for e in errs[:50]:
        print("ERROR:", e)
    if errs:
        sys.exit(f"{len(errs)} problems in {len(pages)} pages")
    print(f"Site audit OK: {len(pages)} pages")


if __name__ == "__main__":
    main()
