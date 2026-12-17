#!/usr/bin/env python3
"""Save the latest posts of the 3dots and Culture Finance Standard Substacks
to _data/substack.json, which the homepage's Writing section reads.

Run by .github/workflows/substack.yml every two hours. If a Substack can't be
reached, its posts from the last successful run are kept.
"""
import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

PUBLICATIONS = [
    {"key": "3dots", "name": "3dots", "home": "https://3dotsvs.substack.com"},
    {"key": "cfs", "name": "Culture Finance Standard", "home": "https://culturefinance.substack.com"},
]
KEEP = 6
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_data", "substack.json")
UA = "Mozilla/5.0 (compatible; 3dots-website/1.0; +https://www.3dots.ooo)"


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse(xml_bytes):
    channel = ET.fromstring(xml_bytes).find("channel")
    posts = []
    for item in channel.findall("item"):
        title = clean(item.findtext("title"))
        url = (item.findtext("link") or "").strip()
        published = item.findtext("pubDate")
        if not (title and url and published):
            continue
        when = parsedate_to_datetime(published)
        posts.append((when, {
            "title": title,
            "url": url,
            "date": when.date().isoformat(),
            "subtitle": clean(item.findtext("description")),
        }))
    posts.sort(key=lambda p: p[0], reverse=True)
    return [p for _, p in posts[:KEEP]]


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    previous = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            previous = {p["key"]: p for p in json.load(f).get("publications", [])}

    result, failures = [], 0
    for pub in PUBLICATIONS:
        entry = dict(pub, subscribe=pub["home"] + "/subscribe", archive=pub["home"] + "/archive")
        try:
            entry["posts"] = parse(fetch(pub["home"] + "/feed"))
            print(f"{pub['name']}: {len(entry['posts'])} posts")
        except Exception as e:  # keep what we had if Substack can't be reached
            failures += 1
            entry["posts"] = previous.get(pub["key"], {}).get("posts", [])
            print(f"{pub['name']}: could not read the feed ({e}); keeping {len(entry['posts'])} saved posts")
        result.append(entry)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"publications": result}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return 1 if failures == len(PUBLICATIONS) else 0


if __name__ == "__main__":
    sys.exit(main())
