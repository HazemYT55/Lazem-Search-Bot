#!/usr/bin/env python3
"""Lazem Search Bot - bounded discovery trial. Standard library only.

Starts from the seed sites in discovery.json, follows ordinary public HTML links (including to other sites),
and stops by itself after max_seconds (default 300 = 5 minutes) or max_pages, whichever comes first.
It never copies source code: only title, meta description and a short text snippet are kept.
It obeys robots.txt and meta robots, never touches private/local addresses, waits between requests to the same
host, caps pages per host, and does NOT use search-engine result pages (see README note on DuckDuckGo).
Output: discovery-report.json (what was added, what was skipped, and why). Nothing is published by this script.
"""
import json, re, sys, time, argparse, urllib.parse
import crawler
from crawler import Page, Robots, norm, blocked, http_get

SKIP_WORDS = ("login", "signin", "sign-in", "signup", "register", "logout", "cart", "checkout", "account", "password", "oauth", "/admin")
BAD_EXT = (".zip", ".exe", ".dmg", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".mp4", ".mp3", ".css", ".js", ".json", ".xml", ".gz", ".apk")

def host_in(host, domains):
    host = host.lower().split(":")[0]
    return any(host == d or host.endswith("." + d) for d in domains)

def seed_url(x):
    x = x.strip()
    return norm(x if "://" in x else "https://" + x + "/")

def discover(cfg, fetch=None, now=time.time, sleep=time.sleep, log=print):
    max_s = float(cfg.get("max_seconds", 300)); maxp = int(cfg.get("max_pages", 150))
    host_cap = int(cfg.get("per_host_cap", 12)); max_depth = int(cfg.get("max_depth", 2))
    delay = float(cfg.get("delay_seconds", 1.5)); block = cfg.get("block", [])
    snippet = int(cfg.get("snippet_chars", 300)); allow_private = bool(cfg.get("allow_private", False))
    start = now(); deadline = start + max_s
    crawler.MAX_BYTES = int(cfg.get("max_bytes", 3_000_000))   # run #2 dropped many pages for size/type; allow bigger homepages
    retry_once = set()
    robots = Robots(crawler.UA)
    def remaining(): return deadline - now()
    def raw(u, robots=False):
        crawler.TOTAL_TIMEOUT = max(1, min(10, remaining()))      # a fetch can never run past the deadline by much
        chk = None if robots else (lambda x: None if rb_ok(x) else 'robots.txt')   # every redirect hop is robots-checked too
        return http_get(u, robots, check=chk, allow_private=allow_private)
    rb_ok = lambda x: robots.allowed(x, lambda u, robots=False: raw(u, True))
    fetch = fetch or raw
    def ok_fetch(u, robots_flag=False): return fetch(u, robots_flag)
    excl = [d.lower() for d in cfg.get("exclude_domains", [])]; links_cap = int(cfg.get("links_per_page", 8))
    priv = [d.lower() for d in cfg.get("private_hosts", [])]
    seeds = []; seeds_log = []; seen_seed = set()
    for raw_s in cfg.get("seeds", []):
        u = seed_url(raw_s); h = urllib.parse.urlsplit(u).netloc.lower()
        if h.startswith("www."): h = h[4:]
        if h in seen_seed: seeds_log.append({"seed": raw_s, "status": "duplicate"}); continue
        seen_seed.add(h)
        if host_in(h, excl): seeds_log.append({"seed": raw_s, "status": "excluded"}); continue
        if host_in(h, priv): seeds_log.append({"seed": raw_s, "status": "excluded_private_endpoint"}); continue
        seeds.append(u); seeds_log.append({"seed": raw_s, "status": "queued"})
    allow = sorted({urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.") for u in seeds}) if cfg.get("allowlist_only") else None
    queue = [(u, 0, "") for u in seeds]; seen = set(); added = []; skipped = []; per_host = {}; last = {}; sigs = set()
    stop = "queue empty"
    def skip(u, why, src):
        cat = "excluded" if why.startswith("excluded") else "out_of_trial_scope" if why.startswith("out of trial") else "denied" if (why == "robots.txt" or "http 401" in why or "http 403" in why or "http 429" in why) else "not_fetched_or_not_indexed"
        skipped.append({"url": u, "category": cat, "reason": why, "found_from": src})
    from concurrent.futures import ThreadPoolExecutor
    W = int(cfg.get("workers", 8))
    def precheck(url, src):
        """Return host if the URL may be fetched, else log a skip and return None."""
        p = urllib.parse.urlsplit(url); low = url.lower()
        if p.scheme not in ("http", "https"): skip(url, "not http(s)", src); return None
        if host_in(p.netloc, excl): skip(url, "excluded domain (policy list)", src); return None
        if host_in(p.netloc, priv): skip(url, "excluded: private/mail/account endpoint (policy)", src); return None
        if allow is not None and not host_in(p.netloc, allow): skip(url, "out of trial scope (host not in supplied allowlist)", src); return None
        if blocked(url, block): skip(url, "blocked by config", src); return None
        if low.split("?")[0].endswith(BAD_EXT): skip(url, "not an HTML page (file type)", src); return None
        if any(w in low for w in SKIP_WORDS): skip(url, "login/account/cart style page", src); return None
        if len(p.query) > 60: skip(url, "long query string (likely generated page)", src); return None
        host = p.netloc.lower()
        if per_host.get(host, 0) >= host_cap: skip(url, "host cap reached (%d)" % host_cap, src); return None
        return host
    def work(url):
        if not robots.allowed(url, lambda u, robots=False: fetch(u, True) if robots else fetch(u, False)): return "robots", None
        return fetch(url, False)
    pool = ThreadPoolExecutor(max_workers=W)
    while queue:
        if remaining() <= 0: stop = "time limit reached"; break
        if len(added) >= maxp: stop = "page limit reached"; break
        batch = []; used = set(); keep = []; i = 0; next_ready = None
        while i < len(queue) and len(batch) < W and i < 600:
            item = queue[i]; i += 1
            url, depth, src = item
            if url in seen: continue
            host = urllib.parse.urlsplit(url).netloc.lower()
            if host in used: keep.append(item); continue
            wait = max(delay, robots.delay(url)) - (now() - last.get(host, 0))
            if wait > 0:
                keep.append(item); next_ready = wait if next_ready is None else min(next_ready, wait); continue
            seen.add(url)
            if precheck(url, src) is None: continue
            used.add(host); batch.append(item)
        queue[:] = keep + queue[i:]
        if not batch:
            if not queue: break
            w = next_ready if next_ready is not None else 0.2
            if w >= remaining(): stop = "time limit reached"; break
            sleep(max(w, 0.05)); continue
        futs = [(it, pool.submit(work, it[0])) for it in batch]
        for (url, depth, src), fu in futs:
            host = urllib.parse.urlsplit(url).netloc.lower()
            try: code, body = fu.result()
            except Exception as e: code, body = 0, None
            last[host] = now()
            if code == "robots": skip(url, "robots.txt", src); continue
            if code in (0, 500, 502, 503, 504) and url not in retry_once and remaining() > 30:
                retry_once.add(url); seen.discard(url); queue.append((url, depth, src)); continue   # one polite retry for timeouts/5xx
            if code != 200 or body is None: skip(url, "http %s / not html / too big / unreachable" % code, src); continue
            pg = Page(); pg.feed(body.decode("utf-8", "replace"))
            if not pg.nofollow and depth < max_depth:
                for h in [l for l in pg.links if not l.startswith(("#",))][:links_cap]:
                    if h.startswith(("mailto:", "tel:", "javascript:", "#")): continue
                    queue.append((norm(urllib.parse.urljoin(url, h)), depth + 1, url))
            if pg.noindex: skip(url, "meta noindex", src); continue
            ptxt = re.sub(r"\s+", " ", " ".join(pg.ptext)).strip()
            text = ptxt if len(ptxt) >= 120 else re.sub(r"\s+", " ", " ".join(pg.text)).strip()
            if len(text) < 80: skip(url, "too little text", src); continue
            sig = (pg.title.strip(), text[:300])
            if sig in sigs: skip(url, "duplicate of another page", src); continue
            sigs.add(sig); per_host[host] = per_host.get(host, 0) + 1
            added.append({"url": url, "title": re.sub(r"\s+", " ", pg.title).strip() or url, "description": pg.desc[:200],
                          "snippet": text[:snippet], "depth": depth, "found_from": src or "(seed)",
                          "reason": "seed page" if depth == 0 else "linked from %s, passed robots/meta/cap checks" % src})
            log("added", url)
    pool.shutdown(wait=False, cancel_futures=True)
    left = [q for q in queue if q[0] not in seen]
    unvisited_seeds = [q[0] for q in left if q[1] == 0]
    for sl in seeds_log:
        if sl["status"] == "queued":
            u = seed_url(sl["seed"])
            if u in unvisited_seeds: sl["status"] = "unvisited_time_or_page_cap"
            elif any(a["url"] == u for a in added): sl["status"] = "fetched_and_added"
            else:
                m = [x for x in skipped if x["url"] == u]; sl["status"] = ("not_added: " + m[0]["reason"]) if m else "not_added"
    if stop == "queue empty" and queue: stop = "stopped early"
    return {"bot": crawler.UA, "trial": "bounded discovery", "seeds_queued": seeds,
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start)), "ended": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now())),
            "elapsed_seconds": round(now() - start, 1), "max_seconds": max_s, "stop_reason": stop,
            "limits": {"links_per_page": links_cap, "max_pages": maxp, "per_host_cap": host_cap, "max_depth": max_depth, "delay_seconds": delay},
            "not_used": "search-engine result pages (DuckDuckGo /html is disallowed by its robots.txt and answers bots with a challenge)",
            "added_count": len(added), "skipped_count": len(skipped), "unvisited_in_queue": len(left), "unvisited_seed_count": len(unvisited_seeds), "seed_results": seeds_log,
            "pages_per_host": per_host, "added": added, "skipped": skipped}

def print_report(rep):
    """Readable summary for the Actions log (the full JSON is still written to the artifact)."""
    from collections import Counter, defaultdict
    P = lambda *x: print(*x, flush=True)
    P("=== REPORT SUMMARY ===")
    P("stop_reason:", rep["stop_reason"], "| elapsed_seconds:", rep["elapsed_seconds"], "| limit:", rep["max_seconds"])
    P("added pages:", rep["added_count"], "| distinct sites added:", len(rep["pages_per_host"]), "| skipped urls:", rep["skipped_count"], "| unvisited in queue:", rep["unvisited_in_queue"], "| unvisited seeds:", rep["unvisited_seed_count"])
    P("--- seeds by status ---")
    by = defaultdict(list)
    for x in rep["seed_results"]: by[x["status"]].append(x["seed"])
    for k in sorted(by): P("%s (%d): %s" % (k, len(by[k]), ", ".join(by[k])))
    P("--- skipped by category / reason ---")
    c = Counter((x["category"], x["reason"]) for x in rep["skipped"])
    for (cat, why), n in sorted(c.items(), key=lambda t: (-t[1], t[0])): P("%5d  %s | %s" % (n, cat, why))
    P("--- skipped urls (first 5 per reason) ---")
    shown = Counter()
    for x in rep["skipped"]:
        k = (x["category"], x["reason"])
        if shown[k] < 5: shown[k] += 1; P("  [%s | %s] %s" % (x["category"], x["reason"], x["url"]))
    P("--- added pages per site ---")
    for h, n in sorted(rep["pages_per_host"].items(), key=lambda t: -t[1]): P("%4d  %s" % (n, h))
    P("=== END SUMMARY ===")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default="discovery.json"); ap.add_argument("--out", default="discovery-report.json")
    ap.add_argument("--max-seconds", type=float, default=None)
    a = ap.parse_args(); cfg = json.load(open(a.config, encoding="utf-8"))
    if a.max_seconds is not None: cfg["max_seconds"] = a.max_seconds
    if cfg.get("max_seconds", 300) > 3600: sys.exit("refusing runs over 3600 s without a fresh approval")
    if not cfg.get("seeds"): sys.exit("no seeds in config")
    rep = discover(cfg)
    json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print_report(rep)
    print("stop:", rep["stop_reason"], "| seconds:", rep["elapsed_seconds"], "| added:", rep["added_count"], "| skipped:", rep["skipped_count"])
