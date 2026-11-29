"""Tell IndexNow search engines (Bing and partners) that pages changed. Run after deploy.
Google does not use IndexNow; it reads sitemap.xml (submit it once in Search Console)."""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    site = json.loads((ROOT / "site.config.json").read_text())
    key = site.get("indexnow_key")
    if not key:
        sys.exit("No indexnow_key in site.config.json")
    host = re.sub(r"^https?://", "", site["domain"]).rstrip("/")
    urls = re.findall(r"<loc>(.*?)</loc>", (ROOT / "dist/sitemap.xml").read_text())
    body = json.dumps({"host": host, "key": key, "keyLocation": f"https://{host}/{key}.txt", "urlList": urls[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"IndexNow: submitted {len(urls)} URLs, HTTP {r.status}")


if __name__ == "__main__":
    main()
