"""Build the static site into dist/.

  python3 scripts/build.py              production build (clean URLs, absolute canonicals)
  python3 scripts/build.py --preview    preview build (links point at index.html files)

Environment: BUILD_DATE=YYYY-MM-DD overrides "today" (Australia/Brisbane) for testing.
"""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BRISBANE = timezone(timedelta(hours=10))
EX_START, EX_LAST, EX_PAY = "2017-03-01", "2025-11-28", 1500


class Page(dict):
    def __missing__(self, key):
        return None


def fmt_date(iso):
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d.day} {d.strftime('%B %Y')}"


def wk(x):
    v = round(x + 1e-9, 2)
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return f"{s} week" if v == 1 else f"{s} weeks"


def money(x):
    return f"${x:,.2f}"


def all_but_serious(s, p, reasons):
    return p["reasons"] != "any" and set(p["reasons"]) == reasons - {"dismissed_serious"}


def payout_short(s, reasons):
    first, af = s["payout"][0], E.any_from(s)
    if first["reasons"] == "any":
        return f"Any reason, from {first['from']} years"
    if all_but_serious(s, first, reasons):
        return f"From {first['from']} years, unless dismissed for serious misconduct"
    return f"From {first['from']} years for set reasons" + (f"; any reason from {af} years" if af else "")


def any_from_text(s, reasons):
    af = E.any_from(s)
    if af:
        return f"{af} years"
    if all_but_serious(s, s["payout"][0], reasons):
        return f"{s['payout'][0]['from']} years, except serious misconduct"
    return "Set reasons only"


def the(s):
    return ("the " if s["code"] in ("act", "nt") else "") + s["short"]


def example(s):
    a = E.check(s, {"start": EX_START, "last": EX_LAST, "reason": "resigned", "weekly_pay": EX_PAY})
    b = E.check(s, {"start": EX_START, "last": EX_LAST, "reason": "redundant", "weekly_pay": EX_PAY})
    y = a["years"]
    yy, mm = int(y), int((y - int(y)) * 12 + 1e-9)
    t = (f"Say you started on {fmt_date(EX_START)}, your last day was {fmt_date(EX_LAST)} ({yy} years and {mm} months), "
         f"you took no long service leave and your ordinary pay was ${EX_PAY:,} a week. ")
    if a["status"] == "owed":
        t += f"If you resigned, you're owed {wk(a['weeks'])}: {money(a['amount'])}" + (f" (confirm the exact figure with {s['regulator']['name']})" if a.get("check") else "") + ". "
    else:
        t += f"If you simply resigned, nothing is payable at this length of service in {the(s)}. "
    if b["status"] == "owed":
        same = a["status"] == "owed" and a["weeks"] == b["weeks"]
        t += ("The answer is the same if you were made redundant." if same else
              f"If you were made redundant, you're owed {wk(b['weeks'])}: {money(b['amount'])}.")
    else:
        t += "Redundancy at this length of service doesn't qualify either."
    if s["calc"]["method"] == "completed":
        t += f" {the(s)[0].upper() + the(s)[1:]} counts completed years only, so the {mm} extra months don't add anything."
    if s["calc"]["method"] == "per60":
        t += f" That's {a['days']:,} days of service, divided by 7 and then by 60."
    return t


def state_faq(s, reasons):
    short = s["short"]
    first = s["payout"][0]["from"]
    casual = next((x for x in s["service"] if "asual" in x), "Yes, if their employment is continuous.")
    r12 = E.check(s, {"start": "2013-03-01", "last": "2025-02-28", "reason": "resigned"})
    r8 = E.check(s, {"start": "2017-03-01", "last": "2025-02-28", "reason": "resigned"})
    resign = []
    resign.append("After 8 years: " + ("yes, " + wk(r8["weeks"]) + "." if r8["status"] == "owed" else "no, unless you had a qualifying reason such as illness or a pressing necessity."))
    resign.append("After 12 years: " + ("yes, " + wk(r12["weeks"]) + (" (any full entitlement you haven't taken; the rest depends on your reason)" if r12.get("check") else "") + "." if r12["status"] == "owed" else "no."))
    return [
        {"q": f"How much long service leave do you get in {short}?", "a": s["full"]["text"][0].upper() + s["full"]["text"][1:] + f", under the {s['act']}."},
        {"q": f"Is long service leave paid out if I resign in {short}?", "a": " ".join(resign) + " " + s["payout_text"][1]},
        {"q": f"Can I get long service leave after {first} years in {short}?", "a": " ".join(s["payout_text"][:2])},
        {"q": f"Do casuals get long service leave in {short}?", "a": casual if casual.startswith("Yes") else "Yes. " + casual},
        {"q": f"How is a long service leave payout worked out in {short}?", "a": " ".join(s["pay"][:2])},
        {"q": "What if my employer didn't pay my long service leave?", "a": "Ask for their calculation in writing first. " + s["regulator"]["how"]},
    ]


HOME_FAQ = [
    {"q": "How long do you have to work to get long service leave?",
     "a": "For the full entitlement, 7 years in Victoria and the ACT and 10 years everywhere else. Pro rata can be paid when you leave from 5 years in NSW and the ACT, and from 7 years in the other states, depending on why your job ended."},
    {"q": "Do you get long service leave paid out if you resign?",
     "a": "In Victoria, WA and SA, yes after 7 years. In NSW, Queensland and the NT, a plain resignation needs 10 years; before that you need a qualifying reason such as illness or a domestic or other pressing necessity. In Tasmania, pro rata needs a set reason at any length of service. In the ACT you qualify for leave after 7 years."},
    {"q": "Do casual employees get long service leave?",
     "a": "Yes, in every state, if their employment is continuous. Gaps between engagements are treated differently: Victoria allows gaps of up to 12 weeks, Queensland up to 3 months, and NSW looks at the pattern case by case."},
    {"q": "Does unpaid leave count towards long service leave?",
     "a": "It usually doesn't break your service, but in most states it doesn't count towards it either, so your milestones move back. Victoria counts up to 52 weeks of unpaid leave, including unpaid parental leave."},
    {"q": "Is a long service leave payout based on my current pay or an average?",
     "a": "Usually your ordinary pay when you leave, without overtime or penalties, and including casual loading. If your hours or pay changed, some states average over a longer period and use the higher figure: NSW over 5 years, Victoria over 52 weeks, 5 years or your whole employment, and SA over 3 years for part-time and casual workers."},
    {"q": "What if my employer didn't pay my long service leave?",
     "a": "Ask for their calculation in writing: service dates, periods left out and the weekly rate. If you can't resolve it, each state has a regulator that investigates, and some prosecute employers who don't pay. The checker gives you the letter and the contact for your state."},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "dist"))
    args = ap.parse_args()
    out = Path(args.out)

    site = json.loads((ROOT / "site.config.json").read_text())
    rules = E.load_rules()
    reasons = {x["code"] for x in rules["reasons"]}
    today = os.environ.get("BUILD_DATE") or datetime.now(BRISBANE).date().isoformat()
    year = today[:4]
    build = {"today": today, "version": today.replace("-", "")}
    domain = site["domain"].rstrip("/")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copytree(ROOT / "static", out / "static")
    (out / "data").mkdir()
    (out / "data/rules.json").write_text(json.dumps(rules, indent=1, ensure_ascii=False))

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    nav = [{"path": "", "label": "Check a payout"}, {"path": "rules-by-state/", "label": "Rules by state"},
           {"path": "portable-long-service-leave/", "label": "Portable schemes"}, {"path": "methods/", "label": "How we check"}]
    sitemap = []
    org = {"@type": "Organization", "@id": domain + "/#org", "name": site["brand"], "url": domain + "/", "email": site["contact_email"]}
    website = {"@type": "WebSite", "@id": domain + "/#site", "name": site["brand"], "url": domain + "/", "publisher": {"@id": domain + "/#org"}, "inLanguage": "en-AU"}

    def render(tpl, path, page, jsonld=None, **ctx):
        depth = path.count("/")
        prefix = "../" * depth

        def url(p):
            if args.preview:
                if p == "" or p.endswith("/"):
                    return prefix + p + "index.html"
                return prefix + p
            return "/" + p
        canonical = f"{domain}/{path}"
        html = env.get_template(tpl).render(page=page, site=site, rules=rules, build=build, nav=nav, url=url, canonical=canonical, jsonld=jsonld or [],
                                           fmt_date=fmt_date, payout_short=lambda s: payout_short(s, reasons), any_from_text=lambda s: any_from_text(s, reasons), **ctx)
        target = out / path / "index.html" if path != "404.html" else out / "404.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html)
        if not page.get("noindex") and path != "404.html":
            sitemap.append(canonical)

    def faq_ld(items):
        return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in items]}

    def crumbs(items):
        return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": domain + "/" + p} for i, (n, p) in enumerate(items)]}

    def app(name, url_):
        return {"@type": "WebApplication", "name": name, "url": url_, "applicationCategory": "FinanceApplication", "operatingSystem": "Any",
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "AUD"}, "publisher": {"@id": domain + "/#org"}}

    # Home
    render("home.html", "", Page(path="", title="Long service leave payout calculator for every state",
                                 description="Check the long service leave you're owed when a job ends in any Australian state: pro rata rules, unpaid leave, casuals, and what to do if underpaid."),
           jsonld=[{"@context": "https://schema.org", "@graph": [org, website, app(f"{site['brand']} long service leave payout checker", domain + "/"), faq_ld(HOME_FAQ)]}], faq=HOME_FAQ)

    # State pages
    for s in rules["states"]:
        faq = state_faq(s, reasons)
        title = f"{s['short']} long service leave calculator {year}: payout rules"
        if len(title) > 60:
            title = f"{s['short']} long service leave calculator and payout rules"
        desc = f"{s['headline']}. Check what you're owed in {s['name']} when you leave, and get a letter to send if it's short."
        if len(desc) > 160:
            desc = f"{s['headline']}. Check what you're owed in {s['short']} when you leave."
        if len(desc) > 160:
            desc = f"Check the long service leave you're owed in {s['name']} when a job ends: pro rata rules, casuals, unpaid leave and who to contact."
        art = {"@type": "Article", "headline": f"Long service leave in {s['name']}", "dateModified": rules["verified_on"], "author": {"@id": domain + "/#org"},
               "publisher": {"@id": domain + "/#org"}, "mainEntityOfPage": f"{domain}/{s['code']}/", "inLanguage": "en-AU", "citation": [x["url"] for x in s["sources"]]}
        render("state.html", f"{s['code']}/", Page(path=f"{s['code']}/", title=title, description=desc, og_type="article"),
               jsonld=[{"@context": "https://schema.org", "@graph": [org, art, app(f"{s['short']} long service leave payout calculator", f"{domain}/{s['code']}/#check"),
                                                                     faq_ld(faq), crumbs([("Home", ""), ("Rules by state", "rules-by-state/"), (s["short"], s["code"] + "/")])]}],
               s=s, faq=faq, example=example(s))

    render("compare.html", "rules-by-state/", Page(path="rules-by-state/", title="Long service leave by state: Australia compared",
                                                   description="Long service leave in every Australian state and territory side by side: entitlement, when it's paid out if you leave, and who enforces it."),
           jsonld=[{"@context": "https://schema.org", "@graph": [org, crumbs([("Home", ""), ("Rules by state", "rules-by-state/")])]}])

    # ---------- embeddable checker ----------
    render("embed.html", "embed/checker/", Page(path="embed/checker/", title="Long service leave checker (embed) | LongServiceCheck",
           description="Embeddable long service leave payout checker for every Australian state and territory.", noindex=True),
           checker_title="Check your long service leave payout", preset="")
    render("embed_info.html", "add-to-your-site/", Page(path="add-to-your-site/", title="Free long service leave checker for your website",
           description="Add a free, ad-free long service leave payout checker to your website. Covers every state, updates itself when rules change. Copy one line."),
           jsonld=[{"@context": "https://schema.org", "@graph": [org, crumbs([("Home", ""), ("Add the checker to your site", "add-to-your-site/")])]}])

    # ---------- resign finding ----------
    def resign_row(st):
        def calc(yrs, reason):
            r = E.check(st, {"start": "2015-03-02", "last": f"{2015 + yrs}-03-01", "reason": reason, "pay": 1500})
            if r["status"] != "owed":
                return {"ok": False}
            return {"ok": True, "weeks": wk(r["weeks"]), "amount": f"${round(r['weeks'] * 1500):,}", "check": bool(r.get("check")) or bool(r.get("maybe"))}
        return {"s": st, "r7": calc(7, "resigned"), "r10": calc(10, "resigned"), "p7": calc(7, "resigned_pressing")}
    rrows = [resign_row(st) for st in rules["states"]]
    pay7 = [the(x["s"]) for x in rrows if x["r7"]["ok"]]
    nopay7 = [the(x["s"]) for x in rrows if not x["r7"]["ok"]]
    rfaq = [
        {"q": "Do you get long service leave if you resign?", "a": f"After 10 years, yes, in every state and territory. Between 7 and 10 years it depends on the state: a plain resignation is paid pro rata in {', '.join(pay7[:-1])} and {pay7[-1]}, but not in {', '.join(nopay7[:-1])} or {nopay7[-1]}, unless you resigned for a qualifying reason such as illness or a pressing family need."},
        {"q": "Do you get pro rata long service leave if you resign after 7 years?", "a": f"Only in {', '.join(pay7[:-1])} and {pay7[-1]}. In {', '.join(nopay7[:-1])} and {nopay7[-1]} a resignation for no special reason before 10 years gets nothing."},
        {"q": "What counts as a pressing reason for resigning?", "a": "Each Act words it differently, but illness, incapacity and a domestic or other pressing necessity (such as caring for a family member or moving for a partner's job) are the usual examples. Keep evidence of the reason, and say it in your resignation letter."},
    ]
    render("resign.html", "resign-long-service-leave/", Page(path="resign-long-service-leave/",
           title="Long service leave if you resign: every state compared",
           description=f"Resign after 7 years: long service leave is paid in {', '.join(pay7[:-1])} and {pay7[-1]}, but not in {', '.join(nopay7[:-1])} or {nopay7[-1]}.",
           og_type="article"),
           jsonld=[{"@context": "https://schema.org", "@graph": [org, faq_ld(rfaq), crumbs([("Home", ""), ("Rules by state", "rules-by-state/"), ("Resigning", "resign-long-service-leave/")])]}],
           rows=rrows, pay7=pay7, nopay7=nopay7, faq=rfaq)

    pfaq = [
        {"q": "What is portable long service leave?", "a": "In some industries, long service leave builds up across every employer you work for in that industry, not just one. A government-backed scheme records your service and pays the leave, funded by employer levies."},
        {"q": "Which industries have portable long service leave?", "a": "Building and construction has a scheme in every state and territory. Some states also cover contract cleaning, community services and security. Check the scheme in your state."},
        {"q": "Can I have both portable and normal long service leave?", "a": "Sometimes. In Victoria, for example, portable benefits accrue alongside traditional long service leave. Ask your scheme how it interacts with your state's Act so you aren't paid twice or missed."},
    ]
    render("portable.html", "portable-long-service-leave/", Page(path="portable-long-service-leave/", title="Portable long service leave schemes in Australia",
                                                                 description="Which industries have portable long service leave in each Australian state, who runs the schemes, and how they differ from normal long service leave."),
           jsonld=[{"@context": "https://schema.org", "@graph": [org, faq_ld(pfaq), crumbs([("Home", ""), ("Portable schemes", "portable-long-service-leave/")])]}], faq=pfaq)

    prose = json.loads((ROOT / "templates/prose.json").read_text())
    for p in prose:
        html = p["html"].replace("{brand}", site["brand"]).replace("{contact}", site["contact_email"]).replace("{corrections}", site["corrections_email"]).replace("{verified}", fmt_date(rules["verified_on"]))
        render("prose.html", p["path"], Page(path=p["path"], title=p["title"].replace("{brand}", site["brand"]), description=p["description"].replace("{brand}", site["brand"]), h1=p["h1"].replace("{brand}", site["brand"]), html=html, noindex=p.get("noindex")))

    render("prose.html", "404.html", Page(path="404", title=f"Page not found | {site['brand']}", description="That page doesn't exist. Check your long service leave payout or see the rules for your state.",
                                          h1="Page not found", html='<p>That page doesn\'t exist. <a href="/">Check your long service leave payout</a> or see the <a href="/rules-by-state/">rules by state</a>.</p>', noindex=True))

    # Machine-readable files
    (out / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28"><rect width="28" height="28" rx="6" fill="#1e2559"/><rect x="5" y="6.5" width="18" height="16" rx="2.6" fill="none" stroke="#ff9a6b" stroke-width="2.2"/><path d="M5 11.5h18" stroke="#ff9a6b" stroke-width="2.2"/><path d="m10 17 2.6 2.6 5.4-5.4" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {domain}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{u}</loc><lastmod>{rules['verified_on']}</lastmod></url>" for u in sitemap)
    (out / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    lines = [f"# {site['brand']}", "", f"> {site['tagline']}. Free, independent checker of the long service leave owed when employment ends, for every Australian state and territory, with a letter to send if the payout was short. Rules verified {rules['verified_on']} against official government sources.", "",
             "## Long service leave by state", ""]
    for s in rules["states"]:
        lines.append(f"- [{s['name']}]({domain}/{s['code']}/): {s['full']['text']}. Paid out on leaving: {payout_short(s, reasons).lower()}. {s['payout_text'][1]} Enforced by {s['regulator']['name']}. Law: {s['act']}.")
    lines += ["", "## Pages", "", f"- [Rules by state]({domain}/rules-by-state/)", f"- [Do you get long service leave if you resign? Every state]({domain}/resign-long-service-leave/)", f"- [Portable long service leave]({domain}/portable-long-service-leave/)", f"- [How we check]({domain}/methods/)", f"- [Rules as JSON]({domain}/data/rules.json)", ""]
    (out / "llms.txt").write_text("\n".join(lines))
    (out / "_headers").write_text("/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n/static/*\n  Cache-Control: public, max-age=86400\n")
    if site.get("indexnow_key"):
        (out / f"{site['indexnow_key']}.txt").write_text(site["indexnow_key"])
    print(f"Built {len(sitemap)} indexable pages into {out} (today {today})")


if __name__ == "__main__":
    main()
