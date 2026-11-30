# Lazem Search Bot (LSB) v0

زاحف صغير ومحرك بحث تجريبي لـ Lazem. ياخد مواقع (seeds)، يقرأ الصفحات، يتبع الروابط جوه نفس الموقع/المسار بس، ويحفظ العنوان والوصف ومقتطف نص في `lsb-index.json`. صفحة البحث (`index.html`) بتدور في الملف ده.

A small, polite crawler and a tiny search page. Python standard library only.

- Run: `python3 crawler.py` (writes `lsb-index.json`). Tests: `python3 test_crawler.py`.
- Add a site: add its URL to `seeds.json`. Remove a site from the index: delete it from `seeds` or add it to `block`, run again. Source sites are never touched.
- Rules: obeys robots.txt, meta noindex and rel=nofollow; honest User-Agent with this repo link; 1 request/second per host; page cap; HTML only (max 1 MB, 20 s per fetch); redirects re-checked (max 3, must stay in scope, no private/local addresses); stores a snippet, not full copies; no logins.
- `index.json` counters: `seed_count`, `seed_pages`, `discovered_by_links`.
- Hosted run: Actions tab, "Lazem Search Bot (manual)", Run workflow. Manual only, no schedule.
- Not included: Google-like ranking, domain guessing, crawling the whole web. Pages built with JavaScript index as thin. DNS rebinding between check and connect is not handled.

## External sites (opt-in, demo)
`seeds.json` has an `external` list. Each entry needs `urls`, `path_prefix` (only this path may be crawled), `max_pages` (hard cap) and `follow` (false = listed pages only). Results from these hosts are labelled in the UI with attribution, a link to the licence and a note that the snippet is shortened and edited. Demo set (a demo choice, not a topic preference): MDN Learn path (text CC BY-SA 2.5+, cap 15) and 4 named Arabic Wikipedia articles (CC BY-SA 4.0, no link following).
