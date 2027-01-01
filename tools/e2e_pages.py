"""모든 화면(해시 경로)을 비회원·회원·편집팀으로 열어 스크립트 오류, 빈 화면, 실패한 API 요청을 찾는다.
BASE 환경변수로 실사이트도 볼 수 있다(그때는 비회원만)."""
import json, os, re, sys
from playwright.sync_api import sync_playwright

B = os.environ.get('BASE', 'http://localhost:8787')
LOCAL = B.startswith('http://localhost')
html = open(os.path.join(os.path.dirname(__file__), '..', 'public', 'index.html'), encoding='utf-8').read()
routes = sorted(set(re.findall(r'<section class="view" id="v-([a-z-]+)"', html)) | set(re.findall(r'data-p="([a-z-]+)"', html)))
H = {'content-type': 'application/json', 'origin': B}
bad = 0
users = [('비회원', None)]
if LOCAL:
    users += [('회원', (os.environ.get('E2E_USER', 'author633263@example.com'), 'testpass123')), ('편집팀', ('adm@example.com', 'check1234'))]
with sync_playwright() as p:
    br = p.chromium.launch()
    for label, cred in users:
        for vp in ({'width': 1280, 'height': 900}, {'width': 390, 'height': 844}):
            ctx = br.new_context(viewport=vp); pg = ctx.new_page()
            if cred:
                r = ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': cred[0], 'password': cred[1]}), headers=H)
                assert r.ok, r.text()
                if cred[0] == 'adm@example.com':
                    import mfa_helper as MF; MF.pass_mfa(MF.pw_post(ctx.request, B, H), cred[0])
            errs, fails = [], []
            pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
            pg.on('response', lambda r: fails.append('%d %s' % (r.status, r.url.replace(B, ''))) if '/api/' in r.url and r.status >= 500 else None)
            pg.goto(B + '/'); pg.wait_for_timeout(1200)
            for rt in routes:
                errs.clear(); fails.clear()
                pg.evaluate('h=>{location.hash=h}', rt); pg.wait_for_timeout(700)
                vis = pg.evaluate("()=>{const s=[...document.querySelectorAll('section.view')].filter(e=>!e.hidden&&e.innerText.trim().length>40);return s.length}")
                if errs or fails or not vis:
                    bad += 1
                    print('문제 %s %dpx #%s  오류=%s 실패=%s 보이는영역=%s' % (label, vp['width'], rt, errs, fails, vis))
            ctx.close()
    br.close()
print('화면 %d개 × 계정 %d × 화면폭 2 점검, 문제 %d건' % (len(routes), len(users), bad))
sys.exit(1 if bad else 0)
