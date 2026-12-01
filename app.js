// Lazem Browser - نسخة الويب (بدون Electron)
// صفحة بسيطة: تابات + عنوان داخلي lazem:// + بحث + اختصارات + تحكم في المكان والحجم

const ENGINES = [
  { id: 'google',     name: 'Google',     url: 'https://www.google.com/search?q=' },
  { id: 'bing',       name: 'Bing',       url: 'https://www.bing.com/search?q=' },
  { id: 'duckduckgo', name: 'DuckDuckGo', url: 'https://duckduckgo.com/?q=' },
  { id: 'brave',      name: 'Brave',      url: 'https://search.brave.com/search?q=' },
  { id: 'yahoo',      name: 'Yahoo',      url: 'https://search.yahoo.com/search?p=' },
  { id: 'yandex',     name: 'Yandex',     url: 'https://yandex.com/search/?text=' },
  { id: 'baidu',      name: 'Baidu',      url: 'https://www.baidu.com/s?wd=' },
  { id: 'ecosia',     name: 'Ecosia',     url: 'https://www.ecosia.org/search?method=index&q=' },
  { id: 'startpage',  name: 'Startpage',  url: 'https://www.startpage.com/sp/search?query=' },
  { id: 'perplexity', name: 'Perplexity', url: 'https://www.perplexity.ai/search?q=' },
  { id: 'chatgpt',    name: 'ChatGPT',    url: 'https://chatgpt.com/?q=' },
];

const PAGES = { newtab: 'lazem://newtab', settings: 'lazem://settings' };

const DEF = {
  tabs: [{ id: 1, page: 'newtab' }],
  active: 1, nextId: 2,
  engine: 'google',
  layout: { x: null, y: null, scale: 100, bg: '#0f172a' },
  cuts: [], // اختصارات المواقع: {name, url}
  lastErr: '',
};
const KEY = 'lsb-demo-v1';   // مفتاح خاص بالنموذج ده، عشان ما يلمسش إعدادات Lazem Browser الأصلي

let S;
try { S = { ...DEF, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; }
catch (e) { S = JSON.parse(JSON.stringify(DEF)); }
const save = () => localStorage.setItem(KEY, JSON.stringify(S));
const $ = id => document.getElementById(id);
const cur = () => S.tabs.find(t => t.id === S.active) || S.tabs[0];

// وسيلة معاينة بالرابط (للقطات المراجعة): ?tabs=3&active=2&engine=brave&x=60&y=90&page=settings
const QP = new URLSearchParams(location.search);
if (QP.has('tabs')) {
  const n = Math.max(1, Math.min(8, +QP.get('tabs') || 1));
  S.tabs = Array.from({ length: n }, (_, i) => ({ id: i + 1, page: 'newtab' }));
  S.nextId = n + 1; S.active = Math.max(1, Math.min(n, +QP.get('active') || 1));
}
if (QP.has('engine') && ENGINES.some(e => e.id === QP.get('engine'))) S.engine = QP.get('engine');
if (QP.has('x') && QP.has('y')) { S.layout.x = +QP.get('x'); S.layout.y = +QP.get('y'); }
if (QP.has('page')) cur().page = QP.get('page');
if (QP.has('q')) { const t0 = cur(); t0.page = 'search'; t0.q = QP.get('q'); t0.src = 'lazem'; t0.article = null; }
if (QP.has('err')) S.lastErr = QP.get('err');
if (QP.has('modal')) addEventListener('load', () => { $('modal').hidden = false; });
if (QP.has('cuts')) {
  try { S.cuts = JSON.parse(decodeURIComponent(QP.get('cuts'))); } catch (e) {}
}

/* العنوان الداخلي */
function addrOf(tab) {
  if (tab.page === 'search') return 'lazem://search?q=' + encodeURIComponent(tab.q || '');
  return tab.page === 'error' ? S.lastErr : (PAGES[tab.page] || PAGES.newtab);
}
function tabTitle(tab) {
  if (tab.page === 'search') return 'بحث: ' + (tab.q || '').slice(0, 14);
  return tab.page === 'settings' ? 'الإعدادات' : 'تاب ' + tab.id;
}
function setPage(page, bad) {
  cur().page = page;
  if (page === 'error') S.lastErr = bad || 'lazem://';
  save(); render();
}

/* التابات */
function renderTabs() {
  const box = $('tabs'); box.innerHTML = '';
  S.tabs.forEach(t => {
    const d = document.createElement('div');
    d.className = 'tab' + (t.id === S.active ? ' on' : '');
    const name = document.createElement('span'); name.textContent = tabTitle(t);
    const x = document.createElement('b'); x.textContent = '×'; x.title = 'قفل التاب';
    d.append(name, x);
    d.onclick = () => { S.active = t.id; save(); render(); };
    x.onclick = e => {
      e.stopPropagation();
      S.tabs = S.tabs.filter(v => v.id !== t.id);
      if (!S.tabs.length) S.tabs = [{ id: S.nextId++, page: 'newtab' }];
      if (S.active === t.id) S.active = S.tabs[S.tabs.length - 1].id;
      save(); render();
    };
    box.appendChild(d);
  });
}
$('newtab').onclick = () => {
  const t = { id: S.nextId++, page: 'newtab' };
  S.tabs.push(t); S.active = t.id; save(); render();
};

/* الصفحات */
function renderPages() {
  const p = cur().page;
  $('page-newtab').hidden = p !== 'newtab';
  $('page-settings').hidden = p !== 'settings';
  $('page-error').hidden = p !== 'error';
  $('page-search').hidden = p !== 'search';
  if (p === 'search') renderSearch();
  if (p === 'error') $('erraddr').textContent = S.lastErr;
  if (document.activeElement !== $('addr')) $('addr').value = addrOf(cur());
}

/* شريط العنوان: lazem:// للصفحات الداخلية، وغيره بحث/موقع حقيقي */
$('addr').addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  const v = $('addr').value.trim(); if (!v) return;
  if (/^lazem:\/\//i.test(v)) {
    const name = v.replace(/^lazem:\/\//i, '').toLowerCase().replace(/[\/?].*$/, '');
    if (name === 'search') {
      const qq = new URLSearchParams(v.slice(v.indexOf('?') + 1)).get('q');
      if (qq && v.includes('?')) doSearch(qq); else setPage('newtab');
    }
    else if (name === 'newtab' || name === 'settings') setPage(name);
    else setPage('error', v);
  } else {
    openExternal(v);
    $('addr').value = addrOf(cur());
  }
});

/* محركات البحث */
function renderEngines() {
  const box = $('engines'); box.innerHTML = '';
  ENGINES.forEach(e => {
    const b = document.createElement('button');
    b.className = 'eng' + (e.id === S.engine ? ' on' : '');
    b.textContent = e.name;
    b.onclick = () => { S.engine = e.id; save(); renderEngines(); };
    box.appendChild(b);
  });
}

/* فتح موقع أو بحث في تاب حقيقي جديد من المتصفح */
function openExternal(q) {
  q = (q || '').trim(); if (!q) return;
  let url;
  if (/^https?:\/\//i.test(q)) url = q;
  else if (/^[^\s]+\.[a-z]{2,}(\/.*)?$/i.test(q)) url = 'https://' + q;
  else {
    const e = ENGINES.find(v => v.id === S.engine) || ENGINES[0];
    url = e.url + encodeURIComponent(q);
  }
  window.open(url, '_blank', 'noopener');
}
function isSite(q) { return /^https?:\/\//i.test(q) || /^[^\s]+\.[a-z]{2,}(\/.*)?$/i.test(q); }
function submitQuery(q) {
  q = (q || '').trim(); if (!q) return;
  if (isSite(q)) openExternal(q); else doSearch(q);
}
$('go').onclick = () => submitQuery($('q').value);
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') submitQuery($('q').value); });

/* نتائج البحث جوه لازم: مصادر بتسمح للمتصفح يطلب منها مباشرة (CORS) من غير مفتاح */
const SOURCES = [
  { id: 'lazem',  name: 'فهرس لازم' },
  { id: 'wiki',   name: 'ويكيبيديا' },
  { id: 'github', name: 'GitHub' },
  { id: 'ddg',    name: 'DuckDuckGo' },
];
const cache = {};
const isAr = s => /[\u0600-\u06FF]/.test(s);
async function getJSON(url) {
  if (cache[url]) return cache[url];
  const r = await fetch(url);
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return (cache[url] = await r.json());
}
const cut = (s, n) => s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, '') + '…';
const wikiHost = q => (isAr(q) ? 'ar' : 'en') + '.wikipedia.org';
const tok = s => (s.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []);
async function lazemIndex(q) {
  const d = await getJSON('lsb-index.json');
  const words = tok(q); if (!words.length) return [];
  const out = [];
  for (const p of d.pages) {
    const T = tok(p.title), D = tok(p.description || ''), X = tok(p.text || ''), U = tok(p.url);
    const has = (arr, w) => arr.some(t => t.startsWith(w));
    let sc = 0, hit = 0;
    for (const w of words) {
      const s = (has(T, w) ? 5 : 0) + (has(D, w) ? 3 : 0) + (has(U, w) ? 2 : 0) + (has(X, w) ? 1 : 0);
      if (s) hit++; sc += s;
    }
    if (hit === words.length) out.push({ sc, title: p.title, url: p.url,
      text: cut(p.description || p.text || '', 220), ext: p.external ? { who: p.attribution, lic: p.license, url: p.license_url } : p.discovered ? { disc: true, who: p.host } : null });
  }
  return out.sort((x, y) => y.sc - x.sc).slice(0, 15);
}
async function fetchResults(src, q) {
  if (src === 'lazem') return lazemIndex(q);
  if (src === 'wiki') {
    const d = await getJSON('https://' + wikiHost(q) + '/w/api.php?action=query&generator=search&gsrlimit=10&gsrsearch=' +
      encodeURIComponent(q) + '&prop=extracts|pageimages&exintro=1&explaintext=1&exlimit=max&exsentences=3&piprop=thumbnail&pithumbsize=96&format=json&origin=*');
    const pages = Object.values((d.query && d.query.pages) || {}).sort((x, y) => x.index - y.index);
    return pages.map(p => ({ title: p.title, text: p.extract || '', img: p.thumbnail && p.thumbnail.source,
      url: 'https://' + wikiHost(q) + '/wiki/' + encodeURIComponent(p.title.replace(/ /g, '_')), article: p.title }));
  }
  if (src === 'github') {
    const d = await getJSON('https://api.github.com/search/repositories?per_page=10&q=' + encodeURIComponent(q));
    return (d.items || []).map(i => ({ title: i.full_name, url: i.html_url,
      text: (i.description || '') + (i.stargazers_count ? '  ★ ' + i.stargazers_count : '') }));
  }
  const d = await getJSON('https://api.duckduckgo.com/?format=json&no_html=1&skip_disambig=1&q=' + encodeURIComponent(q));
  const out = [];
  if (d.AbstractText) out.push({ title: d.Heading || q, text: d.AbstractText, url: d.AbstractURL, img: d.Image ? 'https://duckduckgo.com' + d.Image : '' });
  const walk = list => (list || []).forEach(t => t.Topics ? walk(t.Topics) : t.FirstURL && out.push({ title: (t.Text || '').split(' - ')[0], text: t.Text, url: t.FirstURL }));
  walk(d.RelatedTopics);
  return out;
}

function doSearch(q) {
  const t = cur();
  t.page = 'search'; t.q = q; t.src = t.src || 'lazem'; t.article = null;
  save(); render();
}
let searchToken = 0;
async function renderSearch() {
  const t = cur(), box = $('sres'), tok = ++searchToken;
  $('sq').value = t.q || '';
  const sb = $('ssrc'); sb.innerHTML = '';
  SOURCES.forEach(s => {
    const b = document.createElement('button'); b.className = 'eng' + (s.id === t.src ? ' on' : '');
    b.textContent = s.name; b.onclick = () => { t.src = s.id; t.article = null; save(); renderSearch(); };
    sb.appendChild(b);
  });
  const eng = ENGINES.find(v => v.id === S.engine) || ENGINES[0];
  const ext = $('sext'); ext.textContent = 'افتح نتائج ' + eng.name + ' الكاملة ↗';
  ext.onclick = () => window.open(eng.url + encodeURIComponent(t.q || ''), '_blank', 'noopener');
  box.innerHTML = '';
  const note = m => { const p = document.createElement('p'); p.className = 'hint'; p.textContent = m; box.appendChild(p); };
  if (t.article && t.src === 'wiki') return renderArticle(t, box, tok);
  note('جاري البحث…');
  try {
    const rs = await fetchResults(t.src, t.q);
    if (tok !== searchToken) return;
    box.innerHTML = '';
    if (!rs.length) return note('مفيش نتائج هنا لـ "' + t.q + '". جرّب مصدر تاني فوق أو افتح نتائج ' + eng.name + '.');
    rs.forEach(r => {
      const a = document.createElement('div'); a.className = 'res';
      if (r.img) { const im = document.createElement('img'); im.src = r.img; im.alt = ''; a.appendChild(im); }
      const body = document.createElement('div');
      const h = document.createElement('h4'); h.dir = 'auto'; h.textContent = r.title;
      const u = document.createElement('small'); u.dir = 'ltr'; u.textContent = r.url || '';
      const p = document.createElement('p'); p.dir = 'auto'; p.textContent = r.text;
      body.append(h, u, p);
      if (r.ext) {
        const e = document.createElement('small'); e.dir = 'auto'; e.className = 'ext';
        if (r.ext.disc) { e.append('موقع خارجي · ' + r.ext.who + ' · نتيجة من الزحف التجريبي · مقتطف قصير، والصفحة الأصلية عند الضغط'); body.appendChild(e); }
        else {
        e.append('موقع خارجي · ' + r.ext.who + ' · ');
        const l = document.createElement('a'); l.href = r.ext.url; l.target = '_blank'; l.rel = 'noopener'; l.textContent = r.ext.lic;
        l.onclick = ev => ev.stopPropagation(); e.appendChild(l);
        e.append(' · مقتطف مقصوص ومعدّل من النص الأصلي، والصفحة الأصلية عند الضغط');
        body.appendChild(e);
        }
      }
      a.appendChild(body);
      a.onclick = () => { if (r.article) { t.article = r.article; save(); renderSearch(); } else window.open(r.url, '_blank', 'noopener'); };
      box.appendChild(a);
    });
  } catch (e) {
    if (tok === searchToken) { box.innerHTML = ''; note('تعذّر تحميل النتائج (' + e.message + '). تأكد من النت أو افتح نتائج ' + eng.name + '.'); }
  }
}
async function renderArticle(t, box, tok) {
  const back = document.createElement('button'); back.textContent = '→ رجوع للنتائج';
  back.onclick = () => { t.article = null; save(); renderSearch(); };
  box.appendChild(back);
  const h = document.createElement('h3'); h.dir = 'auto'; h.textContent = t.article; box.appendChild(h);
  const p = document.createElement('div'); p.className = 'article'; p.dir = 'auto'; p.textContent = 'جاري التحميل…'; box.appendChild(p);
  try {
    const d = await getJSON('https://' + wikiHost(t.q) + '/w/api.php?action=query&prop=extracts&explaintext=1&exsectionformat=plain&redirects=1&format=json&origin=*&titles=' + encodeURIComponent(t.article));
    if (tok !== searchToken) return;
    const pg = Object.values(d.query.pages)[0];
    p.textContent = (pg.extract || 'مفيش محتوى.').slice(0, 12000);
    const more = document.createElement('a'); more.href = 'https://' + wikiHost(t.q) + '/wiki/' + encodeURIComponent(t.article.replace(/ /g, '_'));
    more.target = '_blank'; more.rel = 'noopener'; more.textContent = 'فتح المقال الكامل في ويكيبيديا ↗'; box.appendChild(more);
  } catch (e) { p.textContent = 'تعذّر التحميل (' + e.message + ').'; }
}
$('sgo').onclick = () => submitQuery($('sq').value);
$('sq').addEventListener('keydown', e => { if (e.key === 'Enter') submitQuery($('sq').value); });
if (QP.has('q')) addEventListener('load', () => { if (QP.has('src')) cur().src = QP.get('src'); doSearch(QP.get('q')); });

/* الاختصارات */
function renderCuts() {
  const box = $('cuts'); box.innerHTML = '';
  S.cuts.forEach((c, i) => {
    const a = document.createElement('div'); a.className = 'cut';
    const ic = document.createElement('i'); ic.textContent = (c.name[0] || '•');
    const nm = document.createElement('span'); nm.textContent = c.name;
    const x = document.createElement('b'); x.textContent = '×'; x.title = 'حذف الاختصار';
    a.append(ic, nm, x);
    a.onclick = () => window.open(c.url, '_blank', 'noopener');
    x.onclick = e => { e.stopPropagation(); S.cuts.splice(i, 1); save(); renderCuts(); };
    box.appendChild(a);
  });
  const add = document.createElement('div'); add.className = 'cut add';
  add.innerHTML = '<i>+</i><span>إضافة</span>';
  add.onclick = () => { $('modal').hidden = false; $('cutname').value = ''; $('cuturl').value = ''; $('cutname').focus(); };
  box.appendChild(add);
}
$('cutcancel').onclick = () => { $('modal').hidden = true; };
$('cutok').onclick = () => {
  const name = $('cutname').value.trim();
  let url = $('cuturl').value.trim();
  if (!name || !url) return;
  if (!/^https?:\/\//i.test(url)) url = 'https://' + url;
  try { new URL(url); } catch (e) { $('cuturl').focus(); return; }
  S.cuts.push({ name, url }); save();
  $('modal').hidden = true; renderCuts();
};
$('cuturl').addEventListener('keydown', e => { if (e.key === 'Enter') $('cutok').click(); });

/* السحب: المستخدم يحط العناصر في أي مكان يريحه */
const panel = $('panel');
function applyLayout() {
  document.body.style.background = S.layout.bg;
  panel.style.zoom = S.layout.scale / 100;
  if (S.layout.x !== null && S.layout.y !== null) {
    panel.style.right = 'auto'; panel.style.transform = 'none';
    panel.style.left = S.layout.x + 'px'; panel.style.top = S.layout.y + 'px';
  }
}
let drag = null;
$('grip').addEventListener('pointerdown', e => {
  const r = panel.getBoundingClientRect();
  drag = { dx: e.clientX - r.left, dy: e.clientY - r.top };
  $('grip').setPointerCapture(e.pointerId);
});
$('grip').addEventListener('pointermove', e => {
  if (!drag) return;
  const x = Math.max(0, Math.min(innerWidth - 80, e.clientX - drag.dx));
  const y = Math.max(84, Math.min(innerHeight - 60, e.clientY - drag.dy));
  panel.style.right = 'auto'; panel.style.transform = 'none';
  panel.style.left = x + 'px'; panel.style.top = y + 'px';
  S.layout.x = x; S.layout.y = y;
});
$('grip').addEventListener('pointerup', () => { drag = null; save(); });

/* الإعدادات */
$('gear').onclick = () => setPage(cur().page === 'settings' ? 'newtab' : 'settings');
$('scale').oninput = e => { S.layout.scale = +e.target.value; save(); applyLayout(); };
$('bg').oninput = e => { S.layout.bg = e.target.value; save(); applyLayout(); };
$('reset').onclick = () => {
  S.layout = { ...DEF.layout };
  panel.style.left = 'auto'; panel.style.top = '150px';
  panel.style.right = '50%'; panel.style.transform = 'translateX(50%)';
  $('scale').value = 100; $('bg').value = DEF.layout.bg;
  save(); applyLayout();
};

function render() { renderTabs(); renderPages(); renderEngines(); renderCuts(); applyLayout(); }

/* تشغيل */
$('scale').value = S.layout.scale;
$('bg').value = S.layout.bg;
render();
