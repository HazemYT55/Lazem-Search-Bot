import discover
page = lambda t, links: ("<html><head><title>%s</title></head><body><p>%s</p>%s</body></html>" % (t, "word " * 40, "".join('<a href="%s">x</a>' % l for l in links))).encode()
P = {"https://a.test/": page("a", ["https://b.test/x", "https://a.test/login", "https://a.test/f.zip", "https://a.test/p1", "https://a.test/p2", "https://a.test/p3"]),
     "https://b.test/x": page("bx", ["https://b.test/deep"]), "https://b.test/deep": page("deep", ["https://b.test/deeper"]),
     "https://a.test/p1": page("p1", []), "https://a.test/p2": page("p2", []), "https://a.test/p3": page("p3", [])}
def fetch(u, robots=False):
    if robots: return (200, b"User-agent: *\nDisallow: /p2\n") if "a.test" in u else (404, None)
    return (200, P[u]) if u in P else (404, None)
def run(**kw):
    t = [0.0]
    def sleep(s): t[0] += s
    cfg = {"seeds": ["https://a.test/"], "delay_seconds": 1, **kw}
    return discover.discover(cfg, fetch=fetch, now=lambda: t[0], sleep=sleep, log=lambda *a: None)
def test_rules():
    r = run(per_host_cap=2, max_depth=1)
    urls = [a["url"] for a in r["added"]]; why = {s["url"]: s["reason"] for s in r["skipped"]}
    assert "https://b.test/x" in urls and "https://b.test/deep" not in urls      # cross-site follow, depth cap
    assert "login" in why["https://a.test/login"] and "file type" in why["https://a.test/f.zip"]
    r2 = run(max_depth=1); assert {x["url"]: x["reason"] for x in r2["skipped"]}["https://a.test/p2"] == "robots.txt"
    assert r["pages_per_host"]["a.test"] == 2 and any("host cap" in v for v in why.values())
def test_time_stop():
    r = run(max_seconds=2.5)                       # fake clock: 1s delay per fetch -> must stop on its own
    assert r["stop_reason"] == "time limit reached" and r["elapsed_seconds"] <= 3.5, r["elapsed_seconds"]
def test_page_limit():
    assert run(max_pages=1)["stop_reason"] == "page limit reached"
def test_seed_domains_dupes_exclusions():
    r = run(seeds=["a.test", "https://www.a.test/", "bad.test", "z.test"], exclude_domains=["bad.test"], max_depth=0)
    st = {x["seed"]: x["status"] for x in r["seed_results"]}
    assert st["a.test"] == "fetched_and_added" and st["https://www.a.test/"] == "duplicate" and st["bad.test"] == "excluded"
    assert st["z.test"].startswith("not_added") and not any("bad.test" in a["url"] for a in r["added"])
def test_unvisited_seeds_reported():
    r = run(seeds=["a.test", "b.test", "z.test"], max_seconds=0.5, delay_seconds=1, max_depth=0)
    assert r["stop_reason"] == "time limit reached" and r["unvisited_seed_count"] >= 1
    assert any(x["status"] == "unvisited_time_or_page_cap" for x in r["seed_results"])
def test_allowlist_and_private():
    r = run(seeds=["a.test"], allowlist_only=True, max_depth=1)
    cats = {x["url"]: x["category"] for x in r["skipped"]}
    assert cats["https://b.test/x"] == "out_of_trial_scope" and not any("b.test" in a["url"] for a in r["added"])
    r = run(seeds=["a.test"], private_hosts=["a.test"]); assert r["added_count"] == 0 and r["seed_results"][0]["status"].startswith("not_added") or r["unvisited_seed_count"] == 0
if __name__ == "__main__": test_rules(); test_time_stop(); test_page_limit(); test_seed_domains_dupes_exclusions(); test_unvisited_seeds_reported(); test_allowlist_and_private(); print("OK")
