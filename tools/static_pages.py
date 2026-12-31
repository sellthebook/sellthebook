"""셀더북 주요 화면을 검색엔진용 정적 페이지로 만든다.

첫 화면(public/index.html)은 화면 전환을 주소 뒤 #로 하는 한 장짜리 앱이라 검색엔진이 화면별로 보지 못한다.
이 스크립트는 그 앱을 헤드리스 브라우저로 열어 각 화면을 그린 뒤, 같은 머리글·꼬리글·스타일을 그대로 써서
/humantouch/ 같은 정적 페이지로 저장한다. 입력칸·계산기처럼 앱에서만 동작하는 부분은 앱으로 가는 링크로 바꾼다.

사용: python3 tools/static_pages.py   (public/index.html을 고친 뒤 매번 실행)
필요: playwright(파이썬), chromium
사이트맵은 tools/knowhow/build.py가 이 페이지들을 포함해 다시 쓴다(STATIC_PAGES).
"""
import asyncio, functools, html, http.server, json, os, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'public')
SITE = 'https://sellthebook.net'
PORT = 8791

# slug, 앱 화면(#), 앱 안의 대상 요소, 제목, 설명(80자 이내), 이동 링크 안내
PAGES = [
    dict(slug='humantouch', hash='humantouch', sel='#v-humantouch', name='휴먼터치',
         title='휴먼터치 — 에디터가 원고를 읽는 POD 출판 | 셀더북',
         desc='출판을 신청하면 셀더북 에디터가 원고를 직접 읽고 고칠 곳을 제안합니다. 전면 윤문은 편집기획으로 맡깁니다.'),
    dict(slug='services', hash='design', sel='#v-design', name='편집·디자인',
         title='편집·디자인 — 표지 10만 원, 내지 25만 원 | 셀더북',
         desc='표지 디자인 10만 원, 내지 디자인 25만 원(250쪽 기준). 교정·윤문·보도자료까지 셀더북 편집팀이 맡습니다.'),
    dict(slug='pricing', hash='pricing', sel='#v-pricing', name='견적·요금',
         title='견적·요금 — POD 인쇄비와 인세 | 셀더북',
         desc='흑백 1권 7천 원, 컬러 9천 원(250쪽 기준), 10권부터 인쇄합니다. 판형·면수·부수별 제작비와 인세를 안내합니다.'),
    dict(slug='published', hash='published', sel='#v-published', name='출간도서 안내',
         title='출간도서 안내 — 셀더북에서 낸 책과 유통 서점 | 셀더북',
         desc='셀더북에서 출간한 책과 교보문고·알라딘·예스24, 전자책 서점 유통처를 안내합니다.'),
    dict(slug='faq', hash='guide', sel='#p-guide', name='자주 묻는 질문',
         title='자주 묻는 질문 — POD 출판 비용·ISBN·인세 | 셀더북',
         desc='셀더북 POD 출판 비용, ISBN, 인세, 제작 기간, 환불까지 자주 묻는 질문을 모았습니다.'),
    # 구글·카카오 등 로그인 동의 화면 심사에는 # 주소가 아닌 독립된 약관·방침 주소가 필요하다(2026-12-31)
    dict(slug='terms', hash='terms', sel='#v-terms', name='이용약관',
         title='서비스 이용약관 | 셀더북',
         desc='셀더북(sellthebook.net) 서비스 이용약관입니다. 출판·인쇄·편집 서비스, 결제와 환불, 인세 기준을 정합니다.'),
    dict(slug='privacy', hash='privacy', sel='#v-privacy', name='개인정보 처리방침',
         title='개인정보 처리방침 | 셀더북',
         desc='셀더북(sellthebook.net)이 처리하는 개인정보의 항목, 목적, 보유 기간과 이용자의 권리를 안내합니다.'),
]
STATIC_MAP = {p['hash']: '/' + p['slug'] + '/' for p in PAGES}
STATIC_MAP['help'] = '/faq/'

EXTRACT = r"""(cfg) => {
  const MAP = cfg.map, APP = '/#' + cfg.hash;
  const fixLinks = root => {
    root.querySelectorAll('a[href]').forEach(a => {
      const h = a.getAttribute('href');
      if (h === '#home' || h === '#') a.setAttribute('href', '/');
      else if (h.startsWith('#')) a.setAttribute('href', MAP[h.slice(1)] || ('/' + h));
    });
    root.querySelectorAll('[src]').forEach(e => {
      const s = e.getAttribute('src');
      if (s && !/^(https?:|data:|\/)/.test(s)) e.setAttribute('src', '/' + s);
      if (s && s.startsWith(location.origin)) e.setAttribute('src', s.slice(location.origin.length));
    });
    root.querySelectorAll('img[src^="http://localhost"]').forEach(e => e.setAttribute('src', new URL(e.src).pathname));
  };
  const toLink = (el, text, href) => {
    const a = document.createElement('a'); a.className = 'btn p'; a.href = href || APP; a.textContent = text;
    const p = document.createElement('p'); p.style.margin = '16px 0'; p.appendChild(a); el.replaceWith(p);
  };
  const v = document.querySelector(cfg.sel).cloneNode(true);
  v.removeAttribute('hidden'); v.hidden = false; v.removeAttribute('id');
  v.querySelectorAll('.post').forEach(p => {
    const bt = p.querySelector(':scope>button'), body = p.querySelector(':scope>.body');
    if (!bt || !body) return;
    const sp = bt.querySelectorAll('span'), d = document.createElement('div'); d.className = 'post static-qa';
    d.innerHTML = '<h3></h3><p class="qa-a"></p>' + (sp[1] && sp[1].textContent ? '<span class="meta"></span>' : '');
    d.querySelector('h3').textContent = (sp[0] || bt).textContent; d.querySelector('.qa-a').textContent = body.textContent;
    if (sp[1] && sp[1].textContent) d.querySelector('.meta').textContent = sp[1].textContent;
    p.replaceWith(d);
  });
  if (cfg.slug === 'faq') { const t = v.querySelector('h2'); if (t) t.textContent = '자주 묻는 질문'; }
  { const t = v.querySelector('h2.h1') || v.querySelector('h2'); if (t) { const n = document.createElement('h1'); [...t.attributes].forEach(a => n.setAttribute(a.name, a.value)); n.innerHTML = t.innerHTML; t.replaceWith(n); } }
  v.querySelectorAll('[hidden]').forEach(e => { if (!e.matches('.pane')) e.remove(); });
  v.querySelectorAll('[data-checker]').forEach(e => toLink(e, 'AI 문체 점검 해 보기', '/#humantouch'));
  v.querySelectorAll('form').forEach(e => toLink(e, '견적 계산기 열기', '/#pricing'));
  v.querySelectorAll('.faqcat').forEach(e => e.remove());
  v.querySelectorAll('details').forEach(d => d.setAttribute('open', ''));
  v.querySelectorAll('button').forEach(b => {
    const a = document.createElement('a'); a.className = b.className; a.innerHTML = b.innerHTML;
    a.href = b.dataset.open === 'join' || b.dataset.open === 'login' ? '/#' + b.dataset.open : APP; b.replaceWith(a);
  });
  v.querySelectorAll('input,textarea,select,label.f').forEach(e => e.remove());
  v.querySelectorAll('[aria-live]').forEach(e => e.removeAttribute('aria-live'));
  fixLinks(v);
  const h = document.querySelector('header.top').cloneNode(true);
  h.querySelector('#acct').innerHTML = '<a class="btn" href="/#login">로그인</a><a class="btn p" href="/#join">회원가입</a>';
  h.querySelectorAll('[data-g]').forEach(a => { a.classList.toggle('on', a.dataset.g === cfg.hash || (cfg.hash === 'guide' && a.dataset.g === 'help')); a.removeAttribute('data-g'); });
  fixLinks(h);
  const f = document.querySelector('footer.band').cloneNode(true); fixLinks(f);
  const styles = [...document.querySelectorAll('style')].map(s => s.textContent).join('\n');
  const links = [...document.querySelectorAll('head link[rel=stylesheet],head link[rel=preconnect]')].map(l => l.outerHTML).join('');
  const faq = cfg.slug === 'faq' ? [...v.querySelectorAll('.static-qa')].map(d => ({ q: d.querySelector('h3').textContent.trim(), a: d.querySelector('.qa-a').textContent.trim() })).filter(x => x.q && x.a) : [];
  const sym = (document.querySelector('body>svg[aria-hidden]') || { outerHTML: '' }).outerHTML;
  const mainHtml = cfg.slug === 'faq' ? '<section class="band"><div class="wrap" style="max-width:880px">' + v.outerHTML + '</div></section>' : v.outerHTML;
  return { sym, styles, links, header: h.outerHTML, main: mainHtml, footer: f.outerHTML, bodyClass: document.body.className, faq };
}"""


def ld(page, faq):
    url = f"{SITE}/{page['slug']}/"
    g = [{"@type": "WebPage", "@id": url, "url": url, "name": page['title'], "description": page['desc'], "inLanguage": "ko",
          "isPartOf": {"@type": "WebSite", "name": "셀더북", "url": SITE + "/"},
          "publisher": {"@type": "Organization", "name": "셀더북", "url": SITE + "/", "logo": SITE + "/icon-512.png"}},
         {"@type": "BreadcrumbList", "itemListElement": [
             {"@type": "ListItem", "position": 1, "name": "셀더북", "item": SITE + "/"},
             {"@type": "ListItem", "position": 2, "name": page['name'], "item": url}]}]
    if faq:
        g.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": x['q'], "acceptedAnswer": {"@type": "Answer", "text": x['a']}} for x in faq]})
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace('</', '<\\/')


def page_html(page, r):
    e = html.escape
    url = f"{SITE}/{page['slug']}/"
    icons = ('<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml">'
             '<link rel="icon" href="/favicon-96.png" type="image/png" sizes="96x96"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'
             '<link rel="manifest" href="/site.webmanifest">')
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{icons}
<title>{e(page['title'])}</title><meta name="description" content="{e(page['desc'])}"><link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="셀더북"><meta property="og:title" content="{e(page['title'])}">
<meta property="og:description" content="{e(page['desc'])}"><meta property="og:url" content="{url}"><meta property="og:locale" content="ko_KR"><meta property="og:image" content="{SITE}/og-image.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}/og-image.png">
{r['links']}<style>{r['styles']}
.static-crumb{{font-size:14px;color:var(--mute);margin:18px 0 0}}.static-crumb a{{color:inherit}}.static-page a.pubitem,.static-page a.pubitem *{{text-decoration:none;color:inherit}}.static-qa{{padding:18px 0;border-bottom:1px solid var(--line)}}.static-qa h3{{font-size:17px;margin:0 0 8px}}.static-qa .qa-a{{margin:0;color:var(--ink);line-height:1.75}}.static-qa .meta{{display:inline-block;margin-top:8px;font-size:13px;color:var(--mute)}}</style>
<script type="application/ld+json">{ld(page, r['faq'])}</script></head>
<body class="static-page">{r['sym']}{r['header']}<main>{r['main']}</main>{r['footer']}</body></html>
"""


def page_404(r):
    icons = ('<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml">'
             '<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
    links = ''.join(f'<li><a href="{h}">{t}</a></li>' for h, t in [
        ('/', '셀더북 홈'), ('/knowhow/', '출판 노하우'), ('/humantouch/', '휴먼터치'), ('/services/', '편집·디자인'),
        ('/pricing/', '견적·요금'), ('/published/', '출간도서 안내'), ('/faq/', '자주 묻는 질문')])
    main = ('<section class="band"><div class="wrap" style="padding:72px 0 96px">'
            '<h1>찾으시는 페이지가 없습니다</h1>'
            '<p style="margin:14px 0 26px;line-height:1.75">주소가 바뀌었거나 없는 페이지입니다. 아래에서 원하시는 곳으로 이동해 주세요.</p>'
            f'<ul class="nf-links">{links}</ul></div></section>')
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{icons}
<title>페이지를 찾을 수 없습니다 | 셀더북</title><meta name="robots" content="noindex">
{r['links']}<style>{r['styles']}
.nf-links{{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:10px}}.nf-links a{{display:inline-block;padding:10px 16px;border:1px solid var(--line);border-radius:999px;color:var(--ink);text-decoration:none}}</style></head>
<body class="static-page">{r['sym']}{r['header']}<main>{main}</main>{r['footer']}</body></html>
"""


async def run():
    from playwright.async_api import async_playwright
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=PUB)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            ctx = await b.new_context(viewport={'width': 1280, 'height': 900})
            await ctx.route('**/api/**', lambda route: route.fulfill(status=200, content_type='application/json', body='{"member":null}'))
            for page in PAGES:
                pg = await ctx.new_page()
                await pg.goto(f'http://127.0.0.1:{PORT}/#{page["hash"]}')
                await pg.wait_for_timeout(1500)
                if page['slug'] == 'faq':
                    await pg.evaluate("()=>{const b=[...document.querySelectorAll('#faqCat button')].find(x=>x.textContent.trim()==='전체');if(b)b.click()}")
                    await pg.wait_for_timeout(300)
                r = await pg.evaluate(EXTRACT, {**page, 'map': STATIC_MAP})
                out = os.path.join(PUB, page['slug']); os.makedirs(out, exist_ok=True)
                open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page_html(page, r))
                print(page['slug'], len(r['main']), 'bytes main', len(r['faq']), 'faq')
                await pg.close()
                last = r
            open(os.path.join(PUB, '404.html'), 'w', encoding='utf-8').write(page_404(last))
            print('404.html written')
            await b.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    for p in PAGES:
        assert len(p['desc']) <= 80, (p['slug'], len(p['desc']))
    asyncio.run(run())
