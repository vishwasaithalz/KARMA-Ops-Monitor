#!/usr/bin/env python3
"""Read-only website reachability and metadata audit.

Runs without external dependencies or credentials. Produces a JSON report.
A failed site check marks the workflow unsuccessful and creates no public changes.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

TARGETS = {
    "NetMirror": "https://netmirror.fit/",
    "YinYangYoHackers": "https://yinyangyohackers.blogspot.com/",
    "KARMA Ops Monitor": "https://karma-ops-monitor.vercel.app/",
}

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title = ""
        self.description = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "meta" and (attrs.get("name") or "").lower() == "description":
            self.description = attrs.get("content", "")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

def check(name, url):
    row = {"name": name, "url": url, "ok": False}
    req = urllib.request.Request(url, headers={
        "User-Agent": "KarmaSiteHealth/1.0 (+read-only metadata check)",
        "Accept": "text/html"
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            row["status"] = response.status
            row["final_url"] = response.url
            row["content_type"] = response.headers.get_content_type()
            payload = response.read(500000).decode("utf-8", "replace")
        parser = Metadata()
        parser.feed(payload)
        row["title"] = re.sub(r"\\s+", " ", parser.title).strip()[:160]
        row["description_present"] = bool(parser.description.strip())
        row["ok"] = row["status"] == 200 and bool(row["title"]) and row["content_type"] == "text/html"
        if not row["ok"]:
            row["reason"] = "Missing valid page response/title or HTML content type"
    except (OSError, urllib.error.URLError, ValueError) as exc:
        row["reason"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    return row

def main():
    rows = [check(name, url) for name, url in TARGETS.items()]
    result = {"checked_at_utc": datetime.now(timezone.utc).isoformat(), "sites": rows}
    path = Path("site-health-report.json")
    path.write_text(json.dumps(result, indent=2) + "\\n", encoding="utf-8")
    for row in rows:
        print(("PASS" if row["ok"] else "FAIL") + f": {row['name']} ({row.get('status', 'no response')})")
        if not row["ok"]:
            print("::warning title=Website issue::" + row["name"] + ": " + row.get("reason", "unknown"))
    return 0 if all(row["ok"] for row in rows) else 1

if __name__ == "__main__":
    sys.exit(main())
