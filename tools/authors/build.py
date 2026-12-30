"""저자 연재(/authors/) 생성기 — tools/authors/books/<주소>/ 의 책마다 책 소개와 연재 글을 만든다.

  book.json    서지·저자 소개·차례·연재 시작일(start)·간격(interval_days). status가 active가 아니면 그 책의 페이지를 모두 내린다.
  episodes.md  연재 원고. '=== 제목' 아래에 '장:'·'설명:'을 적고 본문을 쓴다. 저자가 공개에 동의한 분량만 넣는다.
  cover.jpg    앞표지
  photo.jpg    저자 사진(정사각형). 책 표지·날개에 실린 사진을 쓴다
  card.jpg     공유 카드 1200×630. book.json이나 사진을 바꾸면 python3 tools/authors/card.py <주소>로 다시 만든다
  저자 첫 화면은 셀더북 '내 서점'과 같은 얼개(머리띠·진열대)에 저자 소개와 연재를 붙인 '저자 서점'이다.

사용: python3 tools/authors/build.py [--today 2026-12-28] [--out public]
공개일이 된 회차만 public/authors/에 쓴다. .github/workflows/authors.yml이 날마다 실행한다.
사이트맵은 /sitemap-authors.xml로 따로 둔다(sitemap.xml은 tools/knowhow/build.py가 통째로 다시 쓴다).
새로 공개된 주소는 tools/authors/new_urls.txt에 남긴다.
"""
import argparse, datetime as D, html, json, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SITE = 'https://sellthebook.net'
KST = D.timezone(D.timedelta(hours=9))
e = html.escape
dot = lambda d: str(d).replace('-', '.')

ap = argparse.ArgumentParser()
ap.add_argument('--today')
ap.add_argument('--out', default=os.path.join(ROOT, 'public'))
A = ap.parse_args()
TODAY = D.date.fromisoformat(A.today) if A.today else D.datetime.now(KST).date()
CSS = open(os.path.join(HERE, 'style.css'), encoding='utf-8').read().strip()


def write(url, text):
    p = os.path.join(A.out, url.strip('/'), 'index.html')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(text)


def shell(title, desc, url, body, ld, image='/og-image.png', kind='article', hero='', foot=''):
    data = json.dumps(ld, ensure_ascii=False).replace('</', '<\\/')
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{SITE}{url}">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="{kind}"><meta property="og:site_name" content="셀더북"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{url}"><meta property="og:image" content="{SITE}{image}"><meta property="og:locale" content="ko_KR">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.css"><style>{CSS}</style>
<script type="application/ld+json">{data}</script></head>
<body{' class="shop"' if hero else ''}><header><a href="/authors/">저자 연재</a><a href="/">셀더북</a></header>
{hero}<main>{body}</main>
<footer>OHK출판사 · 셀더북 | 글의 저작권은 저자에게 있습니다.</footer>{foot}</body></html>
'''


def load(slug):
    base = os.path.join(HERE, 'books', slug)
    b = json.load(open(os.path.join(base, 'book.json'), encoding='utf-8'))
    eps = []
    for part in re.split(r'^=== ', open(os.path.join(base, 'episodes.md'), encoding='utf-8').read(), flags=re.M)[1:]:
        head, text = part.split('\n\n', 1)
        title, *meta = head.split('\n')
        meta = dict(m.split(': ', 1) for m in meta)
        no = len(eps) + 1
        day = D.date.fromisoformat(b['start']) + D.timedelta(days=(no - 1) * b['interval_days'])
        eps.append(dict(no=no, title=title.strip(), chap=meta['장'], desc=meta['설명'], date=day,
                        paras=[p.strip() for p in text.split('\n\n') if p.strip()]))
    return b, eps


def prose(paras):
    out, items = [], []
    for p in paras + [None]:
        if p and p.startswith('- '):
            items.append(f'<li>{e(p[2:])}</li>')
            continue
        if items:
            out.append('<ul>' + ''.join(items) + '</ul>')
            items = []
        if p:
            out.append(f'<p>{e(p)}</p>')
    return '\n'.join(out)


SHARE = """<script>(()=>{const u=document.querySelector('link[rel=canonical]').href,$=i=>document.getElementById(i),t=document.title;
const say=(b,m)=>{const o=b.dataset.t||(b.dataset.t=b.textContent);b.textContent=m;setTimeout(()=>b.textContent=o,1600)};
const copy=async b=>{try{await navigator.clipboard.writeText(u);say(b,'복사했습니다')}catch(e){prompt('주소를 복사해 주세요',u)}};
$('shCopy').onclick=e=>copy(e.currentTarget);
$('shGo').onclick=e=>{const b=e.currentTarget;navigator.share?navigator.share({title:t,url:u}).catch(()=>{}):copy(b)}})()</script>"""


def shelf(title, meta, price, cover, links, badge='', read=''):
    """진열대의 책 한 권. 셀더북 '내 서점' 진열과 같은 차례(표지·제목·사양·정가·버튼)"""
    btn = ''.join(f'<a class="btn" href="{e(u)}" target="_blank" rel="noopener">{e(n)}에서 보기</a>' for n, u in links)
    return (f'<div class="bk"><div class="cv"><img src="{cover}" alt="{e(title)} 표지" width="300"></div>' + (f'<span class="badge">{e(badge)}</span>' if badge else '') +
            f'<h3>{e(title)}</h3><p class="note">{e(meta)}</p><p class="won">{price:,}원</p>{btn}{read}</div>')


def main():
    shutil.rmtree(os.path.join(A.out, 'authors'), ignore_errors=True)
    cards, urls, fresh, names = [], [], [], []
    for slug in sorted(os.listdir(os.path.join(HERE, 'books'))):
        b, eps = load(slug)
        live = [x for x in eps if x['date'] <= TODAY]
        if b['status'] != 'active' or not live:
            print(slug, '게시하지 않음')
            continue
        url = f'/authors/{slug}/'
        T = f"『{b['title']}』"
        pid, bid = SITE + url + '#author', SITE + url + '#book'
        person = {'@type': 'Person', '@id': pid, 'name': b['author'], 'jobTitle': b['author_role'], 'description': b['bio'][0], 'url': SITE + url,
                  'image': f'{SITE}{url}photo.jpg', 'sameAs': [u for _, u in b['sns']]}
        book = {'@type': 'Book', '@id': bid, 'name': b['title'], 'author': {'@id': pid}, 'isbn': b['isbn'].replace('-', ''),
                'numberOfPages': b['pages'], 'datePublished': b['published'], 'inLanguage': 'ko', 'genre': b['field'],
                'publisher': {'@type': 'Organization', 'name': b['publisher']}, 'image': f'{SITE}{url}cover.jpg',
                'description': b['summary'], 'sameAs': [u for _, u in b['links']]}
        at = lambda x: f'{url}{x["no"]:02d}/'
        rows = ''.join(f'<tr><td>{x["no"]}</td><td><a href="{at(x)}">{e(x["title"])}</a></td><td>{dot(x["date"])}</td></tr>' for x in reversed(live))
        toc = ''.join(f'<li class="sub">{e(t[2:])}</li>' if t.startswith('- ') else f'<li>{e(t)}</li>' for t in b['toc'])
        shops = ' · '.join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in b['links'])
        hero = f'''<div class="hero"><div class="in"><img src="{url}photo.jpg" alt="{e(b['author'])} 저자 사진" width="220" height="220"><div>
<p class="url">sellthebook.net{url.rstrip('/')}</p><h1>{e(b['author'])}</h1><p class="role">{e(b['author_role'])}</p><p class="short">{e(b['short'])}</p>
<div class="act"><button type="button" id="shGo">공유하기</button><button type="button" id="shCopy">주소 복사</button><a href="{url}card.jpg" download="{slug}-card.jpg">프로필 카드 저장</a>{''.join(f'<a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n, u in b['sns'])}</div></div><p class="tag">셀더북 저자 서점</p></div></div>'''
        books = shelf(b['title'], f"{b['author']} · {b['publisher']} · {b['published'][:4]} · {b['pages']}쪽", b['price'], url + 'cover.jpg', b['links'], '신간', '<a class="btn line" href="#serial">본문 연재 읽기</a>')
        books += ''.join(shelf(m['title'], f"{b['author']} · {m['publisher']} · {m['published'][:4]} · {m['pages']}쪽", m['price'], url + m['cover'], m['links'], m['badge']) for m in b['more'])
        body = f'''<section><h2>저자의 책</h2><div class="shelf">{books}</div></section>
<section><h2>저자 소개</h2><div class="who"><div>{''.join(f'<p>{e(t)}</p>' for t in b['bio'])}</div><div><h3>주요 이력</h3><ul>{''.join(f'<li>{e(c)}</li>' for c in b['career'])}</ul></div></div></section>
<section id="serial"><h2>본문 연재</h2><p class="lead">{e(T)}의 본문 일부를 차례로 싣습니다.</p><table class="board"><thead><tr><th>회</th><th>제목</th><th>날짜</th></tr></thead><tbody>{rows}</tbody></table></section>
<section><h2>신간 소개</h2><blockquote>{e(b['tagline'])}</blockquote><p>{e(b['summary'])}</p>
<dl><dt>발행</dt><dd>{dot(b['published'])} · {e(b['publisher'])}</dd><dt>분야</dt><dd>{e(b['field'])}</dd><dt>ISBN</dt><dd>{b['isbn']}</dd><dt>사양</dt><dd>{b['pages']}쪽 · {b['size']}</dd><dt>정가</dt><dd>{b['price']:,}원</dd><dt>서점</dt><dd>{shops}</dd></dl></section>
<section><h2>차례</h2><ol class="toc">{toc}</ol></section>'''
        old = [{'@type': 'Book', 'name': m['title'], 'author': {'@id': pid}, 'isbn': m['isbn'].replace('-', ''), 'numberOfPages': m['pages'], 'datePublished': m['published'],
                'publisher': {'@type': 'Organization', 'name': m['publisher']}, 'image': SITE + url + m['cover'], 'sameAs': [u for _, u in m['links']]} for m in b['more']]
        write(url, shell(f"{b['author']} {T} 저자 서점 | 셀더북", f"{b['author']} {b['author_role']}의 저자 소개와 {T} 책 정보, 본문 연재입니다.", url, body,
                         {'@context': 'https://schema.org', '@graph': [{'@type': 'ProfilePage', 'url': SITE + url, 'mainEntity': {'@id': pid}}, person, book] + old}, url + 'card.jpg', 'profile', hero, SHARE))
        for f in ['cover.jpg', 'photo.jpg', 'card.jpg'] + [m['cover'] for m in b['more']]:
            shutil.copy(os.path.join(HERE, 'books', slug, f), os.path.join(A.out, 'authors', slug, f))
        urls.append((url, live[-1]['date']))
        for i, x in enumerate(live):
            u = at(x)
            side = lambda label, y: f'<a href="{at(y)}"><span>{label}</span>{e(y["title"])}</a>' if y else '<i></i>'
            nav = side('이전 회', live[i - 1] if i else None) + side('다음 회', live[i + 1] if i + 1 < len(live) else None)
            body = f'''<p class="crumb"><a href="/authors/">저자 연재</a> / <a href="{url}">{e(b['author'])} {e(T)}</a></p>
<article><p class="no">{x['no']}회</p><h1>{e(x['title'])}</h1><p class="meta">{e(b['author'])} 지음 · {e(x['chap'])} · {dot(x['date'])}</p>
{prose(x['paras'])}</article>
<aside><img src="{url}cover.jpg" alt="" width="84"><div><b>{e(T)}</b><p>이 글은 {e(b['author'])}의 {e(T)}({e(b['publisher'])}, {b['published'][:4]}) 「{e(x['chap'])}」에서 옮겼습니다.</p><a href="{url}">저자 서점과 전체 연재 보기</a></div></aside>
<nav class="pn">{nav}</nav>'''
            crumbs = [('저자 연재', '/authors/'), (f"{b['author']} {T}", url), (x['title'], u)]
            ld = {'@context': 'https://schema.org', '@graph': [person, book,
                  {'@type': 'Article', 'headline': x['title'], 'description': x['desc'], 'author': {'@id': pid}, 'isPartOf': {'@id': bid},
                   'datePublished': str(x['date']), 'inLanguage': 'ko', 'image': f'{SITE}{url}cover.jpg', 'mainEntityOfPage': SITE + u,
                   'publisher': {'@type': 'Organization', 'name': b['publisher']}},
                  {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': k, 'name': n, 'item': SITE + v} for k, (n, v) in enumerate(crumbs, 1)]}]}
            write(u, shell(f"{x['title']} | {b['author']} {T}", x['desc'], u, body, ld, url + 'cover.jpg'))
            urls.append((u, x['date']))
            if x['date'] == TODAY:
                fresh += [SITE + u, SITE + url]
        names.append((live[-1]['date'], f"{b['author']} {T}"))
        cards.append((live[-1]['date'], f'<li><a href="{url}"><img src="{url}cover.jpg" alt="" width="96"><div><b>{e(b["title"])}</b><span>{e(b["author"])} 지음</span><em>{len(live)}회 연재 · {dot(live[-1]["date"])}</em></div></a></li>'))
        print(f'{slug}: {len(eps)}회 가운데 {len(live)}회 공개')
    cards.sort(key=lambda c: c[0], reverse=True)
    write('/authors/', shell('저자 연재 — OHK출판사 저자와 책 | 셀더북', '책을 낸 저자의 글을 본문에서 옮겨 연재합니다. ' + ', '.join(n for _, n in sorted(names, reverse=True)[:2]), '/authors/',
          f'<h1>저자 연재</h1><p class="lead">책을 낸 저자의 글을 본문에서 옮겨 차례로 싣습니다.</p><ul class="list">{"".join(c for _, c in cards)}</ul>',
          {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': '저자 연재', 'url': SITE + '/authors/'}, kind='website'))
    urls.insert(0, ('/authors/', max([d for _, d in urls] or [TODAY])))
    open(os.path.join(A.out, 'sitemap-authors.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in urls) + '</urlset>\n')
    open(os.path.join(HERE, 'new_urls.txt'), 'w', encoding='utf-8').write('\n'.join(dict.fromkeys(fresh)))


if __name__ == '__main__':
    main()
