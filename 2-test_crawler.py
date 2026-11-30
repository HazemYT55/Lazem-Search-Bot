import json, time, tempfile, threading, http.server, functools, unittest, os
import crawler
class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        root = tempfile.mkdtemp()
        def w(path, text):
            os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
            open(os.path.join(root, path), "w", encoding="utf-8").write(text)
        w("robots.txt", "User-agent: *\nDisallow: /a/private.html\n")
        w("index.html", '<title>Home</title><meta name="description" content="مرحبا بالموقع"><a href="/a/">A</a><a href="/outside/x.html">out</a><a href="/a/private.html">p</a>')
        w("a/index.html", '<title>صفحة أ</title><p>برمجة جافاسكربت</p><a href="page2.html">2</a><a href="noindex.html">n</a><a href="blocked-secret.html">b</a><a href="https://example.org/">ext</a><a rel="nofollow" href="nf.html">nf</a>')
        w("a/page2.html", "<title>Two</title><p>Second page about python</p>")
        w("a/noindex.html", '<meta name="robots" content="noindex"><title>NI</title>')
        w("a/blocked-secret.html", "<title>S</title>secret"); w("a/private.html", "<title>P</title>")
        w("a/nf.html", "<title>NF</title>"); w("b/x.html", "<title>OUT</title>")
        class H(http.server.SimpleHTTPRequestHandler):
            def __init__(s, *a, **k): super().__init__(*a, directory=root, **k)
            def log_message(s, *a, **k): pass
            def do_GET(s):
                routes = {"/a/redir-in": "/a/page2.html", "/a/redir-out": "http://127.0.0.2:8765/b/x.html",
                          "/a/redir-loop": "/a/redir-loop", "/a/redir-robots": "/a/private.html"}
                if s.path in routes:
                    s.send_response(302); s.send_header("Location", routes[s.path]); s.end_headers(); return
                if s.path == "/a/huge":
                    s.send_response(200); s.send_header("Content-Type", "text/html"); s.send_header("Content-Length", "5000000"); s.end_headers(); return
                if s.path == "/a/huge-chunked":
                    s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers()
                    try:
                        for _ in range(100): s.wfile.write(b"x" * 50000)
                    except Exception: pass
                    return
                if s.path == "/a/slow":
                    s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers()
                    try:
                        for _ in range(6): s.wfile.write(b"<p>x</p>"); s.wfile.flush(); time.sleep(0.5)
                    except Exception: pass
                    return
                return super().do_GET()
        h = H
        c.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), h); threading.Thread(target=c.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(c): c.srv.shutdown()
    def run_crawl(self, **cfg):
        base = {"seeds": ["http://127.0.0.1:8765/a/"], "delay_seconds": 0, "max_pages": 50, "allow_private": True}; base.update(cfg)
        return crawler.crawl(base, sleep=lambda s: None, log=lambda *a: None)
    def urls(self, idx): return sorted(p["url"].replace("http://127.0.0.1:8765", "") for p in idx["pages"])
    def test_follows_links_in_scope_only(self):
        idx, sk = self.run_crawl(block=["blocked-secret"])
        self.assertEqual(self.urls(idx), ["/a/", "/a/page2.html"])
        why = dict((u.split("8765")[1] if "8765" in u else u, w) for u, w in sk)
        self.assertEqual(why["/a/noindex.html"], "meta noindex"); self.assertEqual(why["/a/blocked-secret.html"], "blocked")
        self.assertEqual(why["https://example.org/"], "out of scope")
    def test_robots_txt_respected(self):
        idx, sk = self.run_crawl(seeds=["http://127.0.0.1:8765/a/private.html", "http://127.0.0.1:8765/a/"], block=["blocked-secret"])
        self.assertNotIn("/a/private.html", self.urls(idx)); self.assertTrue(any(w == "robots.txt" for _, w in sk))
    def test_nofollow_link_not_followed(self):
        idx, _ = self.run_crawl(); self.assertNotIn("/a/nf.html", self.urls(idx))
    def test_remove_site_from_index_by_block(self):
        idx, _ = self.run_crawl(block=["/a/"]); self.assertEqual(idx["page_count"], 0)
    def test_max_pages_and_fields(self):
        idx, _ = self.run_crawl(max_pages=1, block=["blocked-secret"]); self.assertEqual(idx["page_count"], 1)
        self.assertIn("title", idx["pages"][0]); self.assertEqual(idx["bot"], crawler.UA)
    def test_server_error_robots_means_stay_out(self):
        idx, sk = crawler.crawl({"seeds": ["http://127.0.0.1:8765/a/"], "delay_seconds": 0, "allow_private": True},
            fetch=lambda u, robots=False: (503, None), sleep=lambda s: None, log=lambda *a: None)
        self.assertEqual(idx["page_count"], 0)
    def test_description_arabic(self):
        idx, _ = self.run_crawl(seeds=["http://127.0.0.1:8765/index.html"], max_pages=1)
        self.assertEqual(idx["pages"][0]["description"], "مرحبا بالموقع")
    def test_duplicate_and_index_html_collapsed(self):
        idx, sk = self.run_crawl(seeds=["http://127.0.0.1:8765/a/", "http://127.0.0.1:8765/a/index.html"], block=["blocked-secret"])
        self.assertEqual(self.urls(idx), ["/a/", "/a/page2.html"])
    def seeds_only(self, path, **cfg):
        return self.run_crawl(seeds=["http://127.0.0.1:8765" + path], max_pages=1, **cfg)
    def test_private_addresses_refused_by_default(self):
        idx, _ = crawler.crawl({"seeds": ["http://127.0.0.1:8765/a/"], "delay_seconds": 0}, sleep=lambda s: None, log=lambda *a: None)
        self.assertEqual(idx["page_count"], 0)
        self.assertFalse(crawler.public_host("localhost")); self.assertFalse(crawler.public_host("169.254.169.254"))
        self.assertFalse(crawler.public_host("10.0.0.5")); self.assertTrue(crawler.public_host("93.184.216.34"))
    def test_redirect_inside_scope_ok(self):
        idx, _ = self.seeds_only("/a/redir-in"); self.assertEqual(idx["page_count"], 1); self.assertEqual(idx["pages"][0]["title"], "Two")
    def test_redirect_out_of_scope_refused(self):
        idx, _ = self.seeds_only("/a/redir-out"); self.assertEqual(idx["page_count"], 0)
    def test_redirect_to_robots_disallowed_refused(self):
        idx, _ = self.seeds_only("/a/redir-robots"); self.assertEqual(idx["page_count"], 0)
    def test_redirect_loop_stops(self):
        idx, _ = self.seeds_only("/a/redir-loop"); self.assertEqual(idx["page_count"], 0)
    def test_oversize_dropped_during_download(self):
        t0 = time.time(); idx, _ = self.seeds_only("/a/huge"); self.assertEqual(idx["page_count"], 0)
        idx, _ = self.seeds_only("/a/huge-chunked"); self.assertEqual(idx["page_count"], 0); self.assertLess(time.time() - t0, 10)
    def test_total_time_cap_during_download(self):
        old = crawler.TOTAL_TIMEOUT; crawler.TOTAL_TIMEOUT = 1
        try: idx, _ = self.seeds_only("/a/slow")
        finally: crawler.TOTAL_TIMEOUT = old
        self.assertEqual(idx["page_count"], 0)
    def test_found_counts(self):
        idx, _ = self.run_crawl(block=["blocked-secret"])
        self.assertEqual((idx["seed_pages"], idx["discovered_by_links"]), (1, 1))
    def test_transient_failure_is_retried_and_failed_seed_is_listed(self):
        calls = {"n": 0}
        def flaky(u, robots=False):
            if robots: return 404, None
            calls["n"] += 1
            return (503, None) if calls["n"] == 1 else (200, b"<title>OK</title><p>hello</p>")
        idx, _ = crawler.crawl({"seeds": ["https://example.org/"], "delay_seconds": 0}, fetch=flaky, sleep=lambda s: None, log=lambda *a: None)
        self.assertEqual((idx["page_count"], calls["n"], idx["seeds_not_indexed"]), (1, 2, []))
        idx, _ = crawler.crawl({"seeds": ["https://example.org/"], "delay_seconds": 0}, fetch=lambda u, robots=False: (404, None) if robots else (503, None), sleep=lambda s: None, log=lambda *a: None)
        self.assertEqual((idx["page_count"], idx["seeds_not_indexed"]), (0, ["https://example.org/"]))
if __name__ == "__main__": unittest.main(verbosity=2)
