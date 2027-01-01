"""브라우저 화면 시험: 출판 신청 마법사 표지 단계에서 캔바 시안 2종이 보이고, 고른 시안이
미리보기·펼침면·조판안 저장까지 이어지는지 확인한다. 로컬 wrangler dev + 캔바 모의 서버 기준.
(AI 시안 A·B·C는 로컬에 AI 키가 없어 실패하므로, 캔바 시안만으로 고를 수 있어야 한다.)"""
import json, os, sys
from playwright.sync_api import sync_playwright

B = 'http://localhost:8787'
OK, BAD = [], []


def check(name, cond, info=''):
    (OK if cond else BAD).append(name)
    print(('  통과 ' if cond else '  실패 ') + name + ('' if cond else '  → ' + str(info)[:400]))


import docx
_d = docx.Document(); _d.add_heading('1장 느리게', 1)
for _ in range(12): _d.add_paragraph('아침마다 창문을 열고 바람의 온도를 잰다. 서두르지 않아도 하루는 제 속도로 흘러간다. ' * 3)
_d.save('/tmp/canva_ms.docx')
pre = os.environ.get('UI_USERS', '').split(',')
em = pre[0] if len(pre) == 2 else None
ems = {1280: pre[0], 390: pre[1]} if len(pre) == 2 else {}
print('\n[캔바 표지 시안 화면]')
if not em:
    print('  건너뜀: UI_USERS 시험 계정이 없습니다.'); sys.exit(0)
with sync_playwright() as p:
    br = p.chromium.launch()
    for vp in ({'width': 1280, 'height': 900}, {'width': 390, 'height': 844}):
        ctx = br.new_context(viewport=vp); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        H = {'content-type': 'application/json', 'origin': B}
        lg = ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': ems[vp['width']], 'password': 'testpass123'}), headers=H)
        check('시험 계정 로그인 %dpx' % vp['width'], lg.ok, lg.text()[:200])
        pg.goto(B + '/#new-paper'); pg.wait_for_timeout(2500); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.fill('#iTitle', '오늘은 조금 천천히', timeout=8000); pg.fill('#iAuthor', '김서윤')
        pg.select_option('#iCat', '시·에세이')
        pg.click('#bNext'); pg.wait_for_timeout(400)  # → 인쇄 사양
        pg.locator('input[name="size"][value="sin"]').check(force=True); pg.wait_for_timeout(300)
        pg.click('#bNext'); pg.wait_for_timeout(600)  # → 파일 준비(원고만 있음 · AI 디자인 = 무료 표지)
        if pg.is_visible('#fDoc'):
            pg.set_input_files('#fDoc', '/tmp/canva_ms.docx'); pg.wait_for_timeout(800)
        check('무료 표지 칸 보임', pg.is_visible('#aiGo'), pg.inner_text('#wz')[:300] if pg.is_visible('#wz') else '')
        pg.click('#aiGo')
        try: pg.wait_for_selector('[data-aipick]', timeout=60000)
        except Exception: print('  (안내)', pg.inner_text('#aiErr'), pg.inner_text('#aiOut')[:200])
        pg.wait_for_timeout(500)
        cards = pg.locator('#aiOut .aiv')
        names = [cards.nth(i).locator('b').inner_text() for i in range(cards.count())]
        check('캔바 시안 2종 표시', sum(n.startswith('캔바') for n in names) == 2, names)
        check('캔바 시안 그림이 실제로 그려짐', pg.evaluate("[...document.querySelectorAll('#aiOut .aiv svg image')].filter(i=>(i.getAttribute('href')||'').startsWith('data:image/jpeg')).length") >= 2)
        pg.locator('[data-aipick]').first.click(); pg.wait_for_timeout(500)
        pg.locator('#aiOut').scroll_into_view_if_needed(); pg.screenshot(path='/tmp/canva_pick_%d.png' % vp['width'])
        check('시안 선택 표시', '선택한 시안' in cards.first.inner_text(), cards.first.inner_text())
        sp = pg.evaluate("(document.querySelector('#spread')||{}).innerHTML||''")
        if pg.is_visible('#spread'): pg.locator('#spread').scroll_into_view_if_needed(); pg.screenshot(path='/tmp/canva_spread_%d.png' % vp['width'])
        check('펼침면 앞표지에 캔바 그림', 'data:image/jpeg' in sp, sp[:200])
        check('책 정보 요약에 캔바 시안 이름', '캔바' in pg.inner_text('body'))
        rv = pg.evaluate("(document.querySelector('#rvCover')||{}).innerHTML||''")
        check('최종 검토 표지 미리보기', 'data:image/jpeg' in rv, rv[:200])
        # 결제 직전 표지 저장과 같은 호출(로컬에는 내지 조판 엔진이 없어 조판 단계를 건너뛴다)
        drafts = []
        pg.on('request', lambda q: drafts.append(json.loads(q.post_data)) if q.url.endswith('/api/my/drafts') and q.method == 'POST' else None)
        pg.click('#bSave'); pg.wait_for_timeout(1200)
        aiv = next((d['data'].get('aiv') for d in reversed(drafts) if (d.get('data') or {}).get('aiv')), None) or {}
        check('작성 중 저장에 고른 캔바 시안 포함', aiv.get('layout') == 'canva', [list((d.get('data') or {}).keys())[:5] for d in drafts])
        r = pg.evaluate("v=>fetch('/api/typeset/cover',{method:'POST',credentials:'same-origin',headers:{'content-type':'application/json'},body:JSON.stringify({variant:{...v,tpl:null}})}).then(r=>r.json()).then(j=>({id:j.id,err:j.error,layout:v.layout,canva:v.canva,bg:v.bg}))", aiv)
        check('고른 캔바 시안이 조판안에 저장됨', r.get('id') and r.get('layout') == 'canva' and str(r.get('canva', '')).startswith('D'), r)
        check('뒤표지·책등 색을 그림에서 뽑음', r.get('bg') not in (None, '', '#f3efe8'), r)
        if vp['width'] > 500 and r.get('id'):
            # 편집팀 화면: 조판안 창에서 인쇄용 펼침면 만들기(로컬은 PDF 엔진이 없어 같은 내용의 SVG로 받는다)
            actx = br.new_context(viewport=vp, accept_downloads=True); apg = actx.new_page(); aerrs = []
            apg.on('pageerror', lambda e: aerrs.append(str(e)))
            actx.request.post(B + '/api/auth/login', data=json.dumps({'email': 'adm@example.com', 'password': 'check1234'}), headers=H)
            import mfa_helper as MF; MF.pass_mfa(MF.pw_post(actx.request, B, H), 'adm@example.com')
            apg.goto(B + '/'); apg.wait_for_timeout(2000); apg.keyboard.press('Escape')
            apg.evaluate("id=>{const b=document.createElement('button');b.dataset.prop=id;b.id='tprop';b.textContent='x';document.body.appendChild(b)}", r['id'])
            apg.click('#tprop'); apg.wait_for_selector('#cvSpreadGo', timeout=10000)
            check('편집팀 조판안 창에 펼침면 만들기 버튼', apg.is_visible('#cvSpreadGo'))
            with apg.expect_download(timeout=30000) as dl:
                apg.click('#cvSpreadGo')
            path = dl.value.path(); body = open(path, 'rb').read()
            msg = apg.inner_text('#cvSpreadMsg')
            check('펼침면 파일 받음(앞표지 캔바 그림·mm 규격)', body[:4] in (b'<svg', b'%PDF') and (body[:4] == b'%PDF' or (b'data:image/jpeg' in body and b'mm"' in body)), (body[:80], msg))
            check('펼침면 안내 문구', 'mm' in msg, msg)
            check('편집팀 화면 스크립트 오류 없음', not aerrs, aerrs)
            actx.close()
        check('화면 스크립트 오류 없음', not errs, errs)
        pg.screenshot(path='/tmp/canva_ui_%d.png' % vp['width'], full_page=False)
        ctx.close()
    br.close()
print('\n결과: 통과 %d · 실패 %d' % (len(OK), len(BAD)))
sys.exit(1 if BAD else 0)
