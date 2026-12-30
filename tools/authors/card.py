"""저자 공유 카드(1200×630) 만들기 — python3 tools/authors/card.py seo-jinyoung  (Chrome과 playwright 필요)"""
import html, json, os, sys
from playwright.sync_api import sync_playwright
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'books', sys.argv[1])
b = json.load(open(os.path.join(base, 'book.json'), encoding='utf-8'))
e = html.escape
page_html = f"""<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box;margin:0}}body{{width:1200px;height:630px;background:#111;color:#fff;font-family:Pretendard,"Noto Sans CJK KR",sans-serif;word-break:keep-all;display:grid;grid-template-columns:470px 1fr;position:relative}}
.ph{{width:470px;height:630px;object-fit:cover}}.t{{padding:62px 56px 0}}p,b{{text-wrap:balance}}h1{{font-size:78px;line-height:1.15;letter-spacing:-.02em}}.r{{font-size:32px;font-weight:700;margin-top:10px}}.s{{font-size:25px;line-height:1.5;color:#ccc;margin-top:12px}}
.b{{display:flex;gap:24px;align-items:center;position:absolute;left:526px;right:56px;bottom:56px;border-top:1px solid #555;padding-top:28px}}.b img{{height:178px}}.b b{{display:block;font-size:26px;line-height:1.45}}.b span{{font-size:22px;color:#bbb;display:block;margin-top:10px}}</style>
<img class=ph src="photo.jpg"><div class=t><h1>{e(b['author'])}</h1><p class=r>{e(b['author_role'])}</p><p class=s>{e(b['short'])}</p></div>
<div class=b><img src="cover.jpg"><div><b>{e(b['title'])}</b><span>셀더북 저자 서점</span></div></div>"""
tmp = os.path.join(base, '_card.html')
open(tmp, 'w', encoding='utf-8').write(page_html)
try:
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
        pg = br.new_page(viewport={'width': 1200, 'height': 630})
        pg.goto('file://' + tmp)
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(base, 'card.jpg'), type='jpeg', quality=90)
        br.close()
finally:
    os.remove(tmp)
