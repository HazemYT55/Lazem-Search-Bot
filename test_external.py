import crawler
page = lambda t, links: ("<html><head><title>%s</title></head><body><p>%s</p>%s</body></html>" % (t, "word " * 40, "".join('<a href="%s">x</a>' % l for l in links))).encode()
P = {"https://ext.test/docs/a": page("a", ["https://ext.test/docs/b", "https://ext.test/other/c", "https://ext.test/docs/c"]),
     "https://ext.test/docs/b": page("b", []), "https://ext.test/docs/c": page("c", []), "https://ext.test/other/c": page("oc", []),
     "https://w.test/wiki/a": page("wa", ["https://w.test/wiki/b"]), "https://w.test/wiki/b": page("wb", [])}
def fetch(u, robots=False): return (404, None) if robots or u not in P else (200, P[u])
def test_external_scope_cap_follow():
    cfg = {"seeds": [], "delay_seconds": 0, "max_pages": 50, "external": [
        {"urls": ["https://ext.test/docs/a"], "path_prefix": "/docs/", "max_pages": 2, "follow": True},
        {"urls": ["https://w.test/wiki/a"], "path_prefix": "/wiki/", "max_pages": 5, "follow": False}]}
    idx, _ = crawler.crawl(cfg, fetch=fetch, sleep=lambda s: None, log=lambda *a: None)
    urls = [p["url"] for p in idx["pages"]]
    assert "https://ext.test/other/c" not in urls          # outside path_prefix
    assert sum("ext.test" in u for u in urls) == 2          # host cap
    assert "https://w.test/wiki/b" not in urls              # follow=false: seed pages only
    assert idx["external_pages"] == 3
if __name__ == "__main__": test_external_scope_cap_follow(); print("OK")
