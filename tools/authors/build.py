"""저자 연재(/authors/) 생성기 — tools/authors/books/<주소>/ 의 책마다 책 소개와 연재 글을 만든다.

  book.json    서지·저자 소개·차례·연재 시작일(start)·간격(interval_days). status가 active가 아니면 그 책의 페이지를 모두 내린다.
  episodes.md  연재 원고. '=== 제목' 아래에 '장:'·'설명:'을 적고 본문을 쓴다. 저자가 공개에 동의한 분량만 넣는다.
  cover.jpg    앞표지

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


def shell(title, desc, url, body, ld, image='/og-image.png', kind='article'):
    data = json.dumps(ld, ensure_ascii=False).replace('</', '<\\/')
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{SITE}{url}">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<meta property="og:type" content="{kind}"><meta property="og:site_name" content="셀더북"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{url}"><meta property="og:image" content="{SITE}{image}"><meta property="og:locale" content="ko_KR">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.css"><style>{CSS}</style>
<script type="application/ld+json">{data}</script></head>
<body><header><a href="/authors/">저자 연재</a><a href="/">셀더북</a></header>
<main>{body}</main>
<footer>OHK출판사 · 셀더북 | 글의 저작권은 저자에게 있습니다.</footer></body></html>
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


def main():
    shutil.rmtree(os.path.join(A.out, 'authors'), ignore_errors=True)
    cards, urls, fresh = [], [], []
    for slug in sorted(os.listdir(os.path.join(HERE, 'books'))):
        b, eps = load(slug)
        live = [x for x in eps if x['date'] <= TODAY]
        if b['status'] != 'active' or not live:
            print(slug, '게시하지 않음')
            continue
        url = f'/authors/{slug}/'
        T = f"『{b['title']}』"
        pid, bid = SITE + url + '#author', SITE + url + '#book'
        person = {'@type': 'Person', '@id': pid, 'name': b['author'], 'jobTitle': b['author_role'], 'description': b['bio'][0], 'url': SITE + url}
        book = {'@type': 'Book', '@id': bid, 'name': b['title'], 'author': {'@id': pid}, 'isbn': b['isbn'].replace('-', ''),
                'numberOfPages': b['pages'], 'datePublished': b['published'], 'inLanguage': 'ko', 'genre': b['field'],
                'publisher': {'@type': 'Organization', 'name': b['publisher']}, 'image': f'{SITE}{url}cover.jpg',
                'description': b['summary'], 'sameAs': [u for _, u in b['links']]}
        at = lambda x: f'{url}{x["no"]:02d}/'
        rows = ''.join(f'<tr><td>{x["no"]}</td><td><a href="{at(x)}">{e(x["title"])}</a></td><td>{dot(x["date"])}</td></tr>' for x in reversed(live))
        toc = ''.join(f'<li class="sub">{e(t[2:])}</li>' if t.startswith('- ') else f'<li>{e(t)}</li>' for t in b['toc'])
        shops = ' · '.join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in b['links'])
        body = f'''<p class="crumb"><a href="/authors/">저자 연재</a></p><h1>{e(b['author'])}</h1><p class="lead">{e(b['author_role'])}</p>
<section class="book"><img src="{url}cover.jpg" alt="{e(b['author'])} {e(T)} 표지" width="200"><div><h2>{e(b['title'])}</h2><p>{e(b['summary'])}</p>
<dl><dt>발행</dt><dd>{dot(b['published'])} · {e(b['publisher'])}</dd><dt>분야</dt><dd>{e(b['field'])}</dd><dt>ISBN</dt><dd>{b['isbn']}</dd><dt>사양</dt><dd>{b['pages']}쪽 · {b['size']}</dd><dt>정가</dt><dd>{b['price']:,}원</dd><dt>서점</dt><dd>{shops}</dd></dl></div></section>
<section><h2>연재</h2><table class="board"><thead><tr><th>회</th><th>제목</th><th>날짜</th></tr></thead><tbody>{rows}</tbody></table></section>
<section><h2>저자 소개</h2>{''.join(f'<p>{e(t)}</p>' for t in b['bio'])}</section>
<section><h2>차례</h2><ol class="toc">{toc}</ol></section>'''
        write(url, shell(f"{b['author']} {T} 저자 소개와 연재", f"{b['author']} {T} 책 소개, 저자 소개, 차례와 본문 연재.", url, body,
                         {'@context': 'https://schema.org', '@graph': [person, book]}, url + 'cover.jpg', 'book'))
        shutil.copy(os.path.join(HERE, 'books', slug, 'cover.jpg'), os.path.join(A.out, 'authors', slug, 'cover.jpg'))
        urls.append((url, live[-1]['date']))
        for i, x in enumerate(live):
            u = at(x)
            side = lambda label, y: f'<a href="{at(y)}"><span>{label}</span>{e(y["title"])}</a>' if y else '<i></i>'
            nav = side('이전 회', live[i - 1] if i else None) + side('다음 회', live[i + 1] if i + 1 < len(live) else None)
            body = f'''<p class="crumb"><a href="/authors/">저자 연재</a> / <a href="{url}">{e(b['author'])} {e(T)}</a></p>
<article><p class="no">{x['no']}회</p><h1>{e(x['title'])}</h1><p class="meta">{e(b['author'])} 지음 · {e(x['chap'])} · {dot(x['date'])}</p>
{prose(x['paras'])}</article>
<aside><img src="{url}cover.jpg" alt="" width="84"><div><b>{e(T)}</b><p>이 글은 {e(b['author'])}의 {e(T)}({e(b['publisher'])}, {b['published'][:4]}) 「{e(x['chap'])}」에서 옮겼습니다.</p><a href="{url}">책 소개와 전체 연재 보기</a></div></aside>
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
        cards.append((live[-1]['date'], f'<li><a href="{url}"><img src="{url}cover.jpg" alt="" width="96"><div><b>{e(b["title"])}</b><span>{e(b["author"])} 지음</span><em>{len(live)}회 연재 · {dot(live[-1]["date"])}</em></div></a></li>'))
        print(f'{slug}: {len(eps)}회 가운데 {len(live)}회 공개')
    cards.sort(key=lambda c: c[0], reverse=True)
    write('/authors/', shell('저자 연재 — OHK출판사 저자와 책 | 셀더북', 'OHK출판사에서 책을 낸 저자의 글을 책에서 옮겨 연재합니다.', '/authors/',
          f'<h1>저자 연재</h1><p class="lead">책을 낸 저자의 글을 본문에서 옮겨 차례로 싣습니다.</p><ul class="list">{"".join(c for _, c in cards)}</ul>',
          {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': '저자 연재', 'url': SITE + '/authors/'}, kind='website'))
    urls.insert(0, ('/authors/', max([d for _, d in urls] or [TODAY])))
    open(os.path.join(A.out, 'sitemap-authors.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n' for u, d in urls) + '</urlset>\n')
    open(os.path.join(HERE, 'new_urls.txt'), 'w', encoding='utf-8').write('\n'.join(dict.fromkeys(fresh)))


if __name__ == '__main__':
    main()
