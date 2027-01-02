#!/usr/bin/env python3
"""출판 노하우 칼럼 정적 페이지 생성기.

posts.json(이 폴더)에 적힌 칼럼마다 public/knowhow/<slug>/index.html 을 만들고,
public/knowhow/index.html(목록), public/knowhow/posts.json(메인 화면용 목록), public/sitemap.xml 을 다시 쓴다.
원고는 루틴의 최종 .md(제미나이 최종본) 형식: '# 제목' → '## 질문형 소제목'… → '## 태그' → '## 브랜드 푸터'.
본문 안 '@@IMG:파일명@@' 줄은 그 자리에 이미지를 넣는다(파일은 public/knowhow/<slug>/ 에 둔다).

사용법: python3 tools/knowhow/build.py
정책 점검(2026-12-21): 본문에 '모든 원고에 기본 검토 무료'나 '대형 서점 인세 10%' 같은 옛 정책 문장이 있으면 빌드를 멈춘다(POLICY).
설명문(desc) 규칙(2026-12-19): 공백 포함 80자 이내, 핵심 키워드를 앞에, 이 글에서 무엇을 알 수 있는지 한두 문장 요약. 본문 첫 문단을 잘라 쓰지 않는다.
posts.json 항목: {"slug","md","date","desc","thumb","imgs":[...], "alt":{파일명: 대체텍스트}}
  sources: 본문이 근거로 드는 법령·기관이 있으면 SOURCES의 이름표를 적는다(글 끝 '관련 법령·공식 기관'). updated: 내용을 고친 날
  md    : 이 저장소 기준 원고 경로(tools/knowhow/src/…)
  thumb : 대표 이미지 파일명(목록·공유 이미지), imgs: 원고 안 @@IMG 순서대로 쓸 파일명
"""
import sys, json, re, html, os, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PUB = os.path.join(ROOT, 'public')
SITE = 'https://sellthebook.net'
here = os.path.dirname(os.path.abspath(__file__))
posts = json.load(open(os.path.join(here, 'posts.json'), encoding='utf-8'))

idx = open(os.path.join(PUB, 'index.html'), encoding='utf-8').read()
LOGO_DEFS = re.search(r'<svg width="0" height="0"[^\n]*?</svg>', idx).group(0)

CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#1a1a1a);--ink:light-dark(#1d1d1f,#ededed);--mute:light-dark(#6e6e73,#a1a1a6);--line:light-dark(#e3e3e8,#34343a);--soft:light-dark(#f5f5f7,#232326);--brand:light-dark(#017cb7,#3fa9e0);--brand2:light-dark(#e2f1f9,#0d2b3b);--hl:light-dark(#fff1b8,#5a4a00);--ff:Pretendard,"Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--ff);font-size:17px;line-height:1.7;word-break:keep-all;-webkit-font-smoothing:antialiased}
a{color:var(--brand)}.wrap{max-width:760px;margin:0 auto;padding:0 20px}
header{border-bottom:1px solid var(--line)}header .wrap{display:flex;align-items:center;justify-content:space-between;height:64px;max-width:1100px}
.logo{color:var(--ink);display:block}.logo svg{height:30px;width:auto;display:block}
header nav a{color:var(--ink);text-decoration:none;margin-left:18px;font-size:15px}header nav a.cta{background:var(--brand);color:#fff;padding:10px 16px;border-radius:12px;font-weight:600}
.crumb{font-size:14px;color:var(--mute);margin:28px 0 8px}.crumb a{color:var(--mute);text-decoration:none}
h1{font-size:32px;line-height:1.35;font-weight:700;letter-spacing:-.02em;margin:0 0 10px}time{color:var(--mute);font-size:14px}
article img{max-width:100%;height:auto;border-radius:10px;display:block;margin:28px auto}
article h2{font-size:22px;line-height:1.45;font-weight:700;letter-spacing:-.01em;margin:52px 0 14px;color:var(--brand)}
article h3{font-size:19px;line-height:1.5;font-weight:600;margin:32px 0 10px}article p{margin:0 0 16px;font-size:17px}
article p.lead{background:var(--hl);display:inline;padding:2px 0;font-weight:700}
article ul,article ol{padding-left:22px;margin:0 0 16px;font-size:17px}
article blockquote{margin:24px 0;padding:6px 0 6px 16px;border-left:4px solid var(--brand);font-weight:700}
.tbl{overflow-x:auto;margin:24px 0}table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.6;font-variant-numeric:tabular-nums}th,td{border:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top}th{background:var(--soft)}
.cta-box{background:var(--brand2);border-radius:16px;padding:24px 28px;margin:48px 0}.cta-box b{display:block;font-size:18px;margin-bottom:6px}
.cta-box a{display:inline-flex;align-items:center;min-height:44px;margin:12px 8px 0 0;background:var(--brand);color:#fff;text-decoration:none;padding:0 18px;border-radius:12px;font-size:15px;font-weight:600}
.cta-box a.sub{background:transparent;color:var(--brand);border:1px solid var(--brand)}
.brand{color:var(--mute);font-size:15px;border-top:1px solid var(--line);padding-top:18px;margin-top:40px}
.src{border-top:1px solid var(--line);margin-top:44px}article .src h2{font-size:16px;margin:18px 0 8px;color:var(--ink)}article .src ul{font-size:15px;margin:0}.more h2{font-size:18px;margin:40px 0 10px}.more a{display:block;padding:10px 0;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.list a{display:flex;gap:18px;padding:20px 0;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none}
.list img{width:160px;height:100px;object-fit:cover;border-radius:8px;flex:none}.list b{display:block;font-size:18px;line-height:1.5}.list span{color:var(--mute);font-size:15px}
footer{border-top:1px solid var(--line);margin-top:64px;padding:28px 0 48px;font-size:13px;color:var(--mute)}footer .wrap{max-width:1100px}
@media(max-width:640px){h1{font-size:26px}header nav a:not(.cta){display:none}.list img{width:96px;height:64px}}"""

HEADER = f"""{LOGO_DEFS}
<header><div class="wrap"><a class="logo" href="/" aria-label="셀더북 홈"><svg viewBox="0 0 1489 412" role="img" aria-label="셀더북"><use href="#lg-ic" width="420" height="412"/><use href="#lg-word" x="560" y="40" width="929" height="288"/></svg></a>
<nav><a href="/knowhow/">출판 노하우</a><a href="/pricing/">견적 내기</a><a href="/humantouch/">휴먼터치</a><a class="cta" href="/#new-paper">출판하기</a></nav></div></header>"""

FOOTER = """<footer><div class="wrap">리퍼블릭미디어(OHK출판사)가 운영하는 POD 출판 플랫폼 · 상호 오에이치케이(OHK) · 대표 오혜교 · 사업자등록번호 207-42-00085 · 통신판매업 제2026-경기김포-7283호 · 경기도 김포시 양촌읍 양곡로 495, 6층 605-EG74호 · 대표전화 1800-9386 · soaprecord@gmail.com · 호스팅 서비스 Cloudflare, Inc.<br><a href="/published/">출간도서 안내</a> · <a href="/knowhow/">출판 노하우</a> · <a href="/authors/">저자 연재</a><br>© 2022–2026 셀더북. All rights reserved.</div></footer>"""

CTA = """<div class="cta-box"><b>원고가 있다면 셀더북에서 바로 시작하세요</b>AI 문체 점검과 휴먼터치 기본 검토는 무료이고, 인쇄는 10권부터 가능합니다.<br><a href="/#new-paper">출판하기</a><a class="sub" href="/pricing/">견적 내기</a><a class="sub" href="/humantouch/">휴먼터치 알아보기</a></div>"""

e = lambda s: html.escape(s, quote=True)

# 글쓴이(2026-12-30): '셀더북 편집자' 대신 실명과 이력 페이지를 밝힌다
AUTHOR = {"name": "오혜교", "job": "책임편집", "url": "https://www.r2publik.com/about-director"}
AUTHOR_LD = {"@type": "Person", "name": AUTHOR['name'], "jobTitle": AUTHOR['job'], "url": AUTHOR['url'],
             "worksFor": {"@type": "Organization", "name": "리퍼블릭미디어(OHK출판사)", "url": "https://www.r2publik.com/"}}
BYLINE = f'<a href="{AUTHOR["url"]}" target="_blank" rel="author noopener">{AUTHOR["name"]} {AUTHOR["job"]}</a>'

# 관련 법령·공식 기관(2026-12-30): posts.json의 "sources"에 아래 이름표를 적으면 글 끝에 링크가 붙는다. 본문이 실제로 그 법령·기관을 근거로 드는 글에만 쓴다
LAW = 'https://www.law.go.kr/법령/'
SOURCES = {
    '국가계약법시행령': ('국가를 당사자로 하는 계약에 관한 법률 시행령', LAW + '국가를당사자로하는계약에관한법률시행령'),
    '지방계약법시행령': ('지방자치단체를 당사자로 하는 계약에 관한 법률 시행령', LAW + '지방자치단체를당사자로하는계약에관한법률시행령'),
    '계약집행기준': ('지방자치단체 입찰 및 계약집행기준(행정안전부 예규)', 'https://www.law.go.kr/행정규칙/지방자치단체입찰및계약집행기준'),
    '출판법': ('출판문화산업 진흥법', LAW + '출판문화산업진흥법'),
    '도서관법': ('도서관법', LAW + '도서관법'),
    '저작권법': ('저작권법', LAW + '저작권법'),
    '개인정보보호법': ('개인정보 보호법', LAW + '개인정보보호법'),
    '공직선거법': ('공직선거법', LAW + '공직선거법'),
    'ISBN시스템': ('국립중앙도서관 ISBN·ISSN·UCI·납본 시스템', 'https://www.nl.go.kr/seoji/'),
    '어문규범': ('국립국어원 한국어 어문 규범', 'https://korean.go.kr/kornorms/main/main.do'),
    '표준국어대사전': ('국립국어원 표준국어대사전', 'https://stdict.korean.go.kr/'),
    '대한성서공회': ('대한성서공회', 'https://www.bskorea.or.kr/'),
}


def inline(s):
    s = e(s)
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)


def parse(md_text, slug, imgs, alt):
    lines = md_text.replace('\r\n', '\n').split('\n')
    title, out, faq, tags, brand = '', [], [], '', ''
    sec, cur_q, cur_a, k, i = None, None, [], 0, 0
    def close_q():
        if cur_q and cur_a:
            faq.append((cur_q, ' '.join(cur_a)))
    while i < len(lines):
        l = lines[i].rstrip()
        if l.startswith('# ') and not title:
            title = l[2:].strip(); i += 1; continue
        m = re.match(r'^## (.+)', l)
        if m:
            h = m.group(1).strip()
            if h in ('태그', '브랜드 푸터', '출처'):
                close_q(); cur_q = None; sec = h; i += 1; continue
            close_q(); sec = 'body'; cur_q, cur_a = h, []
            out.append(f'<h2>{inline(h)}</h2>'); i += 1; first = True; continue
        if sec == '태그':
            if l.strip() and not l.startswith('원형') and not tags:
                tags = ' '.join(t.lstrip('#') for t in l.split())
            i += 1; continue
        if sec == '브랜드 푸터':
            if l.strip():
                brand = re.sub(r'^>\s*', '', l).replace('**', '').strip()
            i += 1; continue
        mi = re.match(r'^@@IMG:(.+?)@@$', l.strip())
        if mi:
            fn = imgs[k] if k < len(imgs) else os.path.basename(mi.group(1))
            k += 1
            out.append(f'<img src="/knowhow/{slug}/{e(fn)}" alt="{e(alt.get(fn, title))}" loading="lazy">')
            i += 1; continue
        if l.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                if not re.match(r'^\|\s*-', lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            t = '<div class="tbl"><table>' + ''.join('<tr>' + ''.join((f'<th>{inline(c)}</th>' if r == 0 else f'<td>{inline(c)}</td>') for c in row) + '</tr>' for r, row in enumerate(rows)) + '</table></div>'
            out.append(t); continue
        if re.match(r'^### ', l):
            out.append(f'<h3>{inline(l[4:])}</h3>'); i += 1; continue
        if re.match(r'^>\s*', l) and l.strip() != '>':
            out.append(f'<blockquote>{inline(re.sub(r"^>\s*", "", l))}</blockquote>'); i += 1; continue
        if re.match(r'^(\d+)\. ', l):
            items = []
            while i < len(lines) and re.match(r'^(\d+)\. ', lines[i]):
                items.append('<li>' + inline(re.sub(r'^\d+\. ', '', lines[i])) + '</li>'); i += 1
            out.append('<ol>' + ''.join(items) + '</ol>'); continue
        if re.match(r'^[-*] ', l):
            items = []
            while i < len(lines) and re.match(r'^[-*] ', lines[i]):
                items.append('<li>' + inline(lines[i][2:]) + '</li>'); i += 1
            out.append('<ul>' + ''.join(items) + '</ul>'); continue
        if l.strip() in ('', '---'):
            i += 1; continue
        if sec == 'body' and cur_q is not None and not cur_a:
            # 소제목 바로 아래 첫 문장(질문에 대한 직접 답)을 형광 강조
            first_sent = re.split(r'(?<=[.?!])\s+', l.strip(), maxsplit=1)
            rest = first_sent[1] if len(first_sent) > 1 else ''
            out.append(f'<p><span class="lead">{inline(first_sent[0])}</span>' + (' ' + inline(rest) if rest else '') + '</p>')
        else:
            out.append(f'<p>{inline(l.strip())}</p>')
        if sec == 'body' and cur_q is not None and len(cur_a) < 2:
            cur_a.append(re.sub(r'\*\*', '', l.strip()))
        i += 1
    close_q()
    return title, '\n'.join(out), faq, tags, brand


def page(p, title, body, faq, tags, brand, others):
    url = f'{SITE}/knowhow/{p["slug"]}/'
    img = f'{SITE}/knowhow/{p["slug"]}/{p["thumb"]}' if p.get('thumb') else ''
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": p['desc'],
           "datePublished": p['date'], "dateModified": p.get('updated', p['date']), "image": [img] if img else [],
           "author": AUTHOR_LD,
           "publisher": {"@type": "Organization", "name": "셀더북", "url": SITE}, "mainEntityOfPage": url, "keywords": tags},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "셀더북", "item": SITE + '/'},
              {"@type": "ListItem", "position": 2, "name": "출판 노하우", "item": SITE + '/knowhow/'},
              {"@type": "ListItem", "position": 3, "name": title, "item": url}]}]
    if p.get('sources'):
        ld[0]['citation'] = [SOURCES[k][1] for k in p['sources']]
    src = ('<section class="src"><h2>관련 법령·공식 기관</h2><ul>' + ''.join(f'<li><a href="{e(SOURCES[k][1])}" target="_blank" rel="noopener">{e(SOURCES[k][0])}</a></li>' for k in p['sources']) + '</ul></section>') if p.get('sources') else ''
    more = ''.join(f'<a href="/knowhow/{o["slug"]}/">{e(o["t"])}</a>' for o in others[:5])
    cover = f'<img src="/knowhow/{p["slug"]}/{e(p["thumb"])}" alt="{e(p.get("alt", {}).get(p["thumb"], title))}">' if p.get('thumb') else ''
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" type="image/png" sizes="96x96"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">
<title>{e(title)} | 셀더북 출판 노하우</title>
<meta name="description" content="{e(p['desc'])}"><meta name="keywords" content="{e(tags.replace(' ', ', '))}">
<link rel="canonical" href="{url}"><meta property="og:type" content="article"><meta property="og:site_name" content="셀더북">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(p['desc'])}"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image">{f'<meta property="og:image" content="{img}">' if img else ''}
<meta property="article:published_time" content="{p['date']}">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.css">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script></head><body>
{HEADER}
<main class="wrap"><div class="crumb"><a href="/">셀더북</a> › <a href="/knowhow/">출판 노하우</a></div>
<article><h1>{e(title)}</h1><time datetime="{p['date']}">{p['date'].replace('-', '.')}</time>{'<time> · ' + p['updated'].replace('-', '.') + ' 수정</time>' if p.get('updated') else ''} · {BYLINE}
{cover}
{body}
{src}
{CTA}
<p class="brand">{e(brand)}</p></article>
{f'<section class="more"><h2>함께 읽으면 좋은 글</h2>{more}</section>' if more else ''}
</main>
{FOOTER}</body></html>"""


# 셀더북 정책과 어긋나는 표현이 칼럼에 들어가면 빌드를 멈춘다(2026-12-21)
POLICY = [
    (r'모든 원고[^.\n]{0,40}기본 검토|기본 검토[^.\n]{0,40}모든 원고|어떤 원고든 무료|원고는 모두 이 검토',
     "휴먼터치 기본 검토는 '모든 원고 무료'가 아니라 출판을 신청한 원고에 1회 무료, 에디터가 고칠 곳과 방향을 제안하는 범위. 직접 고쳐 쓰는 작업은 유료 편집기획"),
    (r'대형 서점[^.\n]{0,40}(?<![0-9])10\s?%',
     '셀더북 대형 서점(교보문고·알라딘·예스24) 인세는 정가의 15%'),
]


def main():
    built = []
    for p in posts:
        if len(p['desc']) > 80:
            sys.exit(f"설명문 80자 초과: {p['slug']} ({len(p['desc'])}자)")
        md = open(os.path.join(ROOT, p['md']), encoding='utf-8-sig').read()
        for pat, why in POLICY:
            m = re.search(pat, md)
            if m:
                sys.exit(f"셀더북 정책과 다른 문장: {p['slug']} — '{m.group(0)}' ({why})")
        title, body, faq, tags, brand = parse(md, p['slug'], p.get('imgs', []), p.get('alt', {}))
        p['t'] = title; p['_parts'] = (body, faq, tags, brand)
        mt = re.search(r'원형:\s*(.*)', md)
        _stop = {'셀더북', '책', '출판', '방법', '뜻', '비용', '만들기', '하는', '법', '쓰기', '고르기'}
        p['_tags'] = {w for x in (mt.group(1) if mt else '').split(',') for w in x.split() if w not in _stop and len(w) >= 2}
        built.append(p)
    built.sort(key=lambda x: x['date'], reverse=True)
    # 본문 속 "'다른 글 제목' 글/편" 언급을 그 글 링크로 바꾼다(내부 링크, 2026-12-30).
    # 따옴표 안 문구가 어떤 글 제목의 앞부분과 (띄어쓰기·문장부호를 빼고) 같고, 그런 글이 하나뿐일 때만 잇는다.
    nz = lambda t: re.sub(r'[\s,·.:?!~\'"‘’“”()]+', '', t)
    keys = [(nz(o['t']), o) for o in built]
    def autolink(body, me):
        def rep(m):
            q, tail = m.group(2), m.group(4)
            k = nz(html.unescape(q))
            hit = [o for t, o in keys if len(k) >= 3 and t.startswith(k)]
            if len(hit) != 1 or hit[0] is me:
                return m.group(0)
            return f'<a href="/knowhow/{hit[0]["slug"]}/">{m.group(1)}{q}{m.group(3)}</a> {tail}'
        return re.sub(r"(&#x27;|‘)([^&<‘’]{2,60}?)(&#x27;|’) (글|편)", rep, body)
    for p in built:
        b, f_, t_, br = p['_parts']
        p['_parts'] = (autolink(b, p), f_, t_, br)
    for p in built:
        # 함께 볼 글: 태그가 많이 겹치는 글부터 5편(겹치는 글이 모자라면 최신 글로 채움). 모든 글이 최신 5편만 가리키던 것을 바꿔 오래된 글에도 내부 링크가 가게 한다(2026-12-30).
        rest = [o for o in built if o is not p]
        rel = sorted(rest, key=lambda o: (-len(p['_tags'] & o['_tags']), -int(o['date'].replace('-', ''))))
        others = [o for o in rel if p['_tags'] & o['_tags']][:5]
        others += [o for o in rest if o not in others][:5 - len(others)]
        d = os.path.join(PUB, 'knowhow', p['slug']); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(page(p, p['t'], *p['_parts'], others))
    lst = ''.join(f'<a href="/knowhow/{p["slug"]}/">' + (f'<img src="/knowhow/{p["slug"]}/{e(p["thumb"])}" alt="" loading="lazy">' if p.get('thumb') else '') +
                  f'<div><b>{e(p["t"])}</b><span>{e(p["desc"])}</span><br><time>{p["date"].replace("-", ".")}</time></div></a>' for p in built)
    open(os.path.join(PUB, 'knowhow', 'index.html'), 'w', encoding='utf-8').write(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-96.png" type="image/png" sizes="96x96"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">
<title>출판 노하우 | 셀더북</title><meta name="description" content="셀더북 편집팀이 원고 쓰기부터 편집, 디자인, 인쇄, 출간 뒤 홍보까지 책을 만들며 쌓은 노하우를 질문과 답으로 나눕니다.">
<link rel="canonical" href="{SITE}/knowhow/"><meta property="og:type" content="website"><meta property="og:site_name" content="셀더북"><meta property="og:title" content="출판 노하우 | 셀더북"><meta property="og:description" content="셀더북 편집팀이 원고 쓰기부터 편집, 디자인, 인쇄, 출간 뒤 홍보까지 책을 만들며 쌓은 노하우를 질문과 답으로 나눕니다."><meta property="og:url" content="{SITE}/knowhow/"><meta property="og:locale" content="ko_KR"><meta property="og:image" content="{SITE}/og-image.png"><meta name="twitter:card" content="summary_large_image"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.css"><style>{CSS}</style></head><body>
{HEADER}<main class="wrap"><div class="crumb"><a href="/">셀더북</a> › 출판 노하우</div><h1>출판 노하우</h1>
<p>셀더북 편집팀이 원고 쓰기부터 편집, 디자인, 인쇄, 출간 뒤 홍보까지 책을 만들며 쌓은 노하우를 질문과 답으로 나눕니다.</p>
<div class="list">{lst}</div></main>{FOOTER}</body></html>""")
    json.dump([{"slug": p['slug'], "t": p['t'], "d": p['date'].replace('-', '.'), "desc": p['desc'], "thumb": p.get('thumb', '')} for p in built],
              open(os.path.join(PUB, 'knowhow', 'posts.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    # 메인 화면(index.html)의 '출판 노하우' 칸에 최신 3편 링크를 HTML로 직접 적어 둔다.
    # 화면 스크립트가 같은 3편을 다시 그리지만, 스크립트를 실행하지 않는 검색 로봇(네이버 Yeti 등)도 홈에서 칼럼으로 갈 수 있게 한다.
    idx = os.path.join(PUB, 'index.html')
    if os.path.isfile(idx):
        h = open(idx, encoding='utf-8').read()
        latest = ''.join(f'<a href="/knowhow/{p["slug"]}/"><span>{e(p["t"])}</span><time>{p["date"].replace("-", ".")}</time></a>' for p in built[:3])
        h2 = re.sub(r'(<div class="newslist" id="homeNotice">)(.*?)(</div>)', lambda m: m.group(1) + latest + m.group(3), h, count=1, flags=re.S)
        if h2 != h:
            open(idx, 'w', encoding='utf-8').write(h2)
    today = datetime.date.today().isoformat()
    urls = [(SITE + '/', '2026-12-08'), (SITE + '/knowhow/', max([p['date'] for p in built] + [today]))] + [(f'{SITE}/knowhow/{p["slug"]}/', p.get('updated', p['date'])) for p in built]
    # tools/static_pages.py가 만든 주요 화면 정적 페이지(있을 때만)
    for slug in ('humantouch', 'services', 'pricing', 'published', 'faq'):
        fp = os.path.join(PUB, slug, 'index.html')
        if os.path.exists(fp):
            urls.insert(1, (f'{SITE}/{slug}/', datetime.date.fromtimestamp(os.path.getmtime(fp)).isoformat()))
    open(os.path.join(PUB, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        ''.join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n' for u, d in urls) + '</urlset>\n')
    # RSS 2.0 피드(네이버 서치어드바이저 RSS 제출용): /rss.xml
    from email.utils import format_datetime
    def rfc(d):
        y, m, dd = map(int, d.split('-'))
        return format_datetime(datetime.datetime(y, m, dd, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9))))
    items = ''.join(f'<item><title>{e(p["t"])}</title><link>{SITE}/knowhow/{p["slug"]}/</link><guid isPermaLink="true">{SITE}/knowhow/{p["slug"]}/</guid>'
                    f'<description>{e(p["desc"])}</description><pubDate>{rfc(p["date"])}</pubDate></item>\n' for p in built)
    open(os.path.join(PUB, 'rss.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>셀더북 출판 노하우</title>'
        f'<link>{SITE}/knowhow/</link><description>셀더북 편집팀이 책을 만들며 쌓은 출판 노하우</description><language>ko</language>'
        f'<lastBuildDate>{rfc(built[0]["date"])}</lastBuildDate>\n' + items + '</channel></rss>\n')
    print(f'built {len(built)} posts')
    # 배포 전 URL 검사: 로봇이 찾아낼 수 있는 모든 주소가 실제로 열리는지 확인 (실패 시 빌드 중단)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import url_guard
    url_guard.main()


if __name__ == '__main__':
    main()
