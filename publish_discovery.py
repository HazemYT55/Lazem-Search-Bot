#!/usr/bin/env python3
"""Merge the pages from a discovery report into lsb-index.json (existing pages are kept).
Usage: python3 publish_discovery.py discovery-report.json lsb-index.json
Only pages the discovery run accepted (robots, noindex, caps already applied) are added."""
import json, sys, time, urllib.parse

def merge(index, report, text_cap=600):
    have = {p["url"] for p in index["pages"]}
    added = 0
    for a in report["added"]:
        if a["url"] in have: continue
        host = urllib.parse.urlsplit(a["url"]).netloc.lower()
        index["pages"].append({"url": a["url"], "title": a["title"], "description": a.get("description", ""),
                               "text": (a.get("snippet") or "")[:text_cap], "discovered": True, "host": host})
        have.add(a["url"]); added += 1
    index["discovered_pages"] = sum(1 for p in index["pages"] if p.get("discovered"))
    index["page_count"] = len(index["pages"])
    index["domains"] = sorted(set(index.get("domains", [])) | {p["host"] for p in index["pages"] if p.get("discovered")})
    index["generated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    index["discovery_run"] = {"started": report.get("started"), "ended": report.get("ended"), "pages_added": added}
    return added

if __name__ == "__main__":
    rep = json.load(open(sys.argv[1])); idx = json.load(open(sys.argv[2]))
    n = merge(idx, rep)
    json.dump(idx, open(sys.argv[2], "w"), ensure_ascii=False, separators=(",", ":"))
    print("added", n, "total", idx["page_count"], "generated", idx["generated"])
