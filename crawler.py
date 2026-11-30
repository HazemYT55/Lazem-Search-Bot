#!/usr/bin/env python3
"""Lazem Search Bot (LSB) v0 - a small, polite crawler. Standard library only.

seeds.json  : {"seeds":[urls], "block":[url prefixes or words], "max_pages":N, ...}
Each seed is also the SCOPE: the bot only follows links that stay on the same
host AND under the seed's first path segment (e.g. /Dev-Guide/). To add a site,
add its URL to "seeds". To remove a site from the index, delete it from "seeds"
or add it to "block" and run again. Source sites are never touched.
"""
import json, re, sys, time, argparse, socket, ipaddress, http.client, urllib.request, urllib.robotparser, urllib.parse
from html.parser import HTMLParser

UA = "LazemSearchBot/0.1 (+https://github.com/HazemYT55/Lazem-Search-Bot)"
MAX_BYTES = 1_000_000

class Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "head"}
    def __init__(s):
        super().__init__(convert_charrefs=True)
        s.title = ""; s.desc = ""; s.links = []; s.text = []; s.noindex = False
        s.nofollow = False; s._in_title = False; s._skip = 0; s._in_p = 0; s.ptext = []; s._title_done = False
    def handle_starttag(s, tag, a):
        a = dict(a)
        if tag == "title" and not s._skip and not s._title_done: s._in_title = True
        if tag == "p": s._in_p += 1
        if tag in ("script", "style", "noscript", "svg", "template"): s._skip += 1
        if tag == "meta":
            n = (a.get("name") or "").lower(); c = a.get("content") or ""
            if n == "description": s.desc = c.strip()
            if n == "robots":
                c = c.lower(); s.noindex = "noindex" in c or "none" in c
                s.nofollow = "nofollow" in c or "none" in c
        if tag == "a" and a.get("href"):
            if "nofollow" not in (a.get("rel") or "").lower(): s.links.append(a["href"])
    def handle_endtag(s, tag):
        if tag == "title" and s._in_title: s._in_title = False; s._title_done = True
        if tag == "p" and s._in_p: s._in_p -= 1
        if tag in ("script", "style", "noscript", "svg", "template") and s._skip: s._skip -= 1
    def handle_data(s, d):
        if s._in_title: s.title += d
        elif not s._skip and d.strip():
            s.text.append(d.strip())
            if s._in_p: s.ptext.append(d.strip())

def norm(url):
    u = urllib.parse.urldefrag(url)[0]
    p = urllib.parse.urlsplit(u)
    path = urllib.parse.quote(p.path or "/", safe="/%:@!$&'()*+,;=~-._")   # Arabic etc. paths: always percent-encoded
    if path.endswith("/index.html"): path = path[:-len("index.html")]
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))

def scope_of(seed):
    p = urllib.parse.urlsplit(seed)
    seg = [x for x in p.path.split("/") if x]
    prefix = "/" + seg[0] + "/" if len(seg) > 1 or (seg and p.path.endswith("/")) else "/"
    return (p.scheme, p.netloc.lower(), prefix)

def in_scope(url, scopes):
    p = urllib.parse.urlsplit(url)
    return any(p.scheme in ("http", "https") and p.netloc.lower() == h and p.path.startswith(pre)
               for _, h, pre in scopes)

def blocked(url, block):
    return any(b and b.lower() in url.lower() for b in block)

class Robots:
    def __init__(s, ua): s.ua = ua; s.cache = {}
    def allowed(s, url, fetch):
        p = urllib.parse.urlsplit(url); key = p.scheme + "://" + p.netloc
        if key not in s.cache:
            rp = urllib.robotparser.RobotFileParser()
            code, body = fetch(key + "/robots.txt", robots=True)
            if code == 200 and body is not None: rp.parse(body.decode("utf-8", "replace").splitlines())
            elif code and 400 <= code < 500: rp.parse([])            # no robots.txt: allowed
            else: rp.parse(["User-agent: *", "Disallow: /"])          # server error / unreachable: stay out
            s.cache[key] = rp
        return s.cache[key].can_fetch(s.ua, url)
    def delay(s, url):
        p = urllib.parse.urlsplit(url); rp = s.cache.get(p.scheme + "://" + p.netloc)
        return (rp.crawl_delay(s.ua) if rp else None) or 0

TOTAL_TIMEOUT = 20      # seconds for one whole fetch (connect + headers + body)
MAX_REDIRECTS = 3

def public_host(host, allow_private=False):
    """True only if every address the name resolves to is a public one."""
    if allow_private: return True
    try: infos = socket.getaddrinfo(host, None)
    except OSError: return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global: return False
    return bool(infos)

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def http_get(url, robots=False, check=None, allow_private=False):
    """One GET. Redirects are followed by hand (max 3) and every hop goes through
    check(url) -> reason or None, so a redirect can't leave scope or reach a private
    address. Body is read in chunks with a byte cap and a total time cap."""
    opener = urllib.request.build_opener(_NoRedirect)
    deadline = time.time() + TOTAL_TIMEOUT
    for _ in range(MAX_REDIRECTS + 1):
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or not public_host(p.hostname or "", allow_private): return 0, None
        if check and check(url): return 0, None
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/plain" if robots else "text/html"})
        try:
            r = opener.open(req, timeout=min(10, max(1, deadline - time.time())))
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = norm(urllib.parse.urljoin(url, e.headers["Location"])); continue
            return e.code, None
        except Exception: return 0, None
        with r:
            ct = (r.headers.get("Content-Type") or "").lower()
            if not robots and "text/html" not in ct: return r.status, None
            try:
                if int(r.headers.get("Content-Length") or 0) > MAX_BYTES: return r.status, None
            except ValueError: pass
            buf = b""
            while len(buf) <= MAX_BYTES:
                if time.time() > deadline: return 0, None
                try: chunk = r.read(16384)
                except Exception: return 0, None
                if not chunk: break
                buf += chunk
            if len(buf) > MAX_BYTES: return r.status, None     # too big: drop it, don't index a cut-off page
            return r.status, buf
    return 0, None   # too many redirects

RETRY_CODES = (0, 429, 500, 502, 503, 504)

def crawl(cfg, fetch=None, sleep=time.sleep, log=print):
    seeds = [norm(s) for s in cfg["seeds"]]
    scopes = [scope_of(s) for s in seeds]
    # External sites (opt-in, explicit). Each entry: urls (seed pages), path_prefix (the only part of the host
    # that may be crawled), max_pages (hard cap for that host), follow (false = seed pages only, no link following).
    ext = {}   # host -> settings
    for e in cfg.get("external", []):
        us = [norm(u) for u in e["urls"]]; p = urllib.parse.urlsplit(us[0]); host = p.netloc.lower()
        ext[host] = {"cap": int(e.get("max_pages", len(us))), "follow": bool(e.get("follow", False)),
                     "license": e.get("license", ""), "license_url": e.get("license_url", ""), "attribution": e.get("attribution", ""), "n": 0}
        for u in us: seeds.append(u)
        scopes.append((p.scheme, host, e.get("path_prefix", p.path)))
    block = cfg.get("block", []); maxp = int(cfg.get("max_pages", 200)); delay = float(cfg.get("delay_seconds", 1.0))
    allow_private = bool(cfg.get("allow_private", False))
    robots = Robots(UA)
    raw = lambda u, robots=False: http_get(u, robots, allow_private=allow_private)
    def check(u):   # runs on every redirect hop too
        if blocked(u, block): return "blocked"
        if not in_scope(u, scopes): return "out of scope"
        if not robots.allowed(u, raw): return "robots.txt"
        return None
    if fetch is None:
        fetch = lambda u, robots=False: http_get(u, robots, check=None if robots else check, allow_private=allow_private)
    seed_set = set(seeds)
    seen = set(); queue = list(seeds); pages = []; skipped = []
    last = {}; sigs = set()
    while queue and len(pages) < maxp:
        url = norm(queue.pop(0))
        if url in seen: continue
        seen.add(url)
        if blocked(url, block): skipped.append((url, "blocked")); continue
        if not in_scope(url, scopes): skipped.append((url, "out of scope")); continue
        if not robots.allowed(url, fetch): skipped.append((url, "robots.txt")); continue
        host = urllib.parse.urlsplit(url).netloc
        X = ext.get(host.lower())
        if X and X["n"] >= X["cap"]: skipped.append((url, "host cap")); continue
        wait = max(delay, robots.delay(url)) - (time.time() - last.get(host, 0))
        if wait > 0: sleep(wait)
        code, body = fetch(url); last[host] = time.time()
        tries = 0
        while code in RETRY_CODES and tries < 2:   # transient (503 from Pages, timeouts): wait, then try again, politely
            tries += 1; sleep(5 * tries); code, body = fetch(url); last[host] = time.time()
        if code != 200 or body is None: skipped.append((url, "http %s / not html" % code)); continue
        p = Page(); p.feed(body.decode("utf-8", "replace"))
        if not p.nofollow and (not X or X["follow"]):
            for h in p.links:
                if h.startswith(("mailto:", "tel:", "javascript:")): continue
                queue.append(urllib.parse.urljoin(url, h))
        if p.noindex: skipped.append((url, "meta noindex")); continue
        ptxt = re.sub(r"\s+", " ", " ".join(p.ptext)).strip()   # prefer real paragraph text over menus/navigation
        text = ptxt if len(ptxt) >= 120 else re.sub(r"\s+", " ", " ".join(p.text)).strip()
        sig = (p.title.strip(), text[:500])
        if sig in sigs: skipped.append((url, "duplicate of another page")); continue
        sigs.add(sig)
        if X: X["n"] += 1
        pages.append({"url": url, **({"external": True, "license": X["license"], "license_url": X["license_url"], "attribution": X["attribution"]} if X else {}), "title": re.sub(r"\s+", " ", p.title).strip() or url,
                      "description": p.desc[:300], "text": text[:1500], "found": "seed" if url in seed_set else "link"})
        log("indexed", url)
    return {"bot": UA, "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "seeds": seeds, "seed_count": len(seeds),
            "page_count": len(pages), "seed_pages": sum(p["found"] == "seed" for p in pages),
            "discovered_by_links": sum(p["found"] == "link" for p in pages),
            "external_pages": sum(bool(p.get("external")) for p in pages),
            "domains": sorted({urllib.parse.urlsplit(p["url"]).netloc for p in pages}),
            "seeds_not_indexed": [u for u, why in skipped if u in seed_set], "pages": pages}, skipped

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--config", default="seeds.json"); ap.add_argument("--out", default="lsb-index.json")
    a = ap.parse_args(); cfg = json.load(open(a.config, encoding="utf-8"))
    idx, skipped = crawl(cfg)
    try: old = json.load(open(a.out, encoding="utf-8"))
    except Exception: old = None
    if old and old.get("pages") == idx["pages"]: print("no content changes, index file left as is")
    else: json.dump(idx, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("seeds:", idx["seed_count"], "| indexed:", idx["page_count"], "(seed pages:", idx["seed_pages"], ", found by following links:", idx["discovered_by_links"], ") | skipped:", len(skipped))
    for u, why in skipped[:20]: print(" skip", why, u)
