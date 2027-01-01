"""브라우저 화면 시험: 로그인한 회원의 '마이페이지' 버튼과 펼침 메뉴(데스크톱·모바일).
버튼 표시, 메뉴 항목, 이동 후 닫힘, Esc 닫기, 바깥 클릭 닫기, 편집팀 전용 항목, 메뉴 안 로그아웃을 확인한다."""
import json, os, sys
from playwright.sync_api import sync_playwright

B = 'http://localhost:8787'
OK, BAD = [], []


def check(name, cond, info=''):
    (OK if cond else BAD).append(name)
    print(('  통과 ' if cond else '  실패 ') + name + ('' if cond else '  → ' + str(info)[:400]))


pre = os.environ.get('UI_USERS', '').split(',')
print('\n[마이페이지 메뉴]')
if len(pre) != 2:
    print('  건너뜀: UI_USERS 시험 계정이 없습니다.'); sys.exit(0)
H = {'content-type': 'application/json', 'origin': B}
import mfa_helper as MF, e2e_local as EL
with sync_playwright() as p:
    br = p.chromium.launch()
    # 관리자 2단계 인증 화면: 처음 등록(QR·복구 코드)과 다음 로그인 때 숫자 확인
    EL.U('adm2@example.com', '편집이').auth()
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': 'adm2@example.com', 'password': 'testpass123'}), headers=H)
    pg.goto(B + '/#home'); pg.wait_for_timeout(2500)
    check('관리자 첫 로그인: 2단계 인증 등록 창', pg.is_visible('#mfaStart'))
    if pg.is_visible('#mfaStart'):
        pg.click('#mfaStart'); pg.wait_for_selector('.mfa-img svg', timeout=8000)
        check('등록 QR 코드 그려짐', pg.locator('.mfa-img svg').count() == 1)
        sec = pg.inner_text('.mfa-key code').replace(' ', '')
        pg.fill('#mfaC', '000000' if MF.totp(sec, int(__import__('time').time() // 30)) != '000000' else '111111'); pg.click('#mfaEn button'); pg.wait_for_timeout(800)
        check('틀린 숫자 안내', '맞지 않습니다' in pg.inner_text('#mfaE'), pg.inner_text('#mfaE'))
        d = MF._load(); d['adm2@example.com'] = {'secret': sec, 'last': 0}; MF._save(d)
        pg.fill('#mfaC', MF.next_code('adm2@example.com')); pg.click('#mfaEn button'); pg.wait_for_timeout(1200)
        check('등록 완료·복구 코드 8개 표시', pg.locator('.mfa-rc li').count() == 8)
        pg.screenshot(path='/tmp/mfa_recovery.png')
        pg.click('[data-close]'); pg.wait_for_timeout(1200)
        check('등록 후 관리자 기능 열림', pg.evaluate("fetch('/api/admin/toss-check',{credentials:'same-origin'}).then(r=>r.status)") == 200)
        pg.click('#mpBtn'); pg.wait_for_timeout(200)
        check('인증 후 메뉴에 인증 필요 표시 없음', '2단계 인증' not in pg.inner_text('#mpMenu'), pg.inner_text('#mpMenu'))
    check('인증 화면 스크립트 오류 없음', not errs, errs)
    ctx.close()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}); pg = ctx.new_page()
    ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': 'adm2@example.com', 'password': 'testpass123'}), headers=H)
    pg.goto(B + '/#home'); pg.wait_for_timeout(2500)
    check('다음 로그인: 숫자 확인 창(모바일)', pg.is_visible('#mfaC') and not pg.is_visible('#mfaStart'))
    pg.screenshot(path='/tmp/mfa_verify_390.png')
    if pg.is_visible('#mfaC'):
        pg.fill('#mfaC', MF.next_code('adm2@example.com')); pg.click('#mfaV button'); pg.wait_for_timeout(1500)
        check('숫자 확인 후 창 닫힘·관리자 기능 열림', not pg.is_visible('#mfaC') and pg.evaluate("fetch('/api/admin/toss-check',{credentials:'same-origin'}).then(r=>r.status)") == 200)
    ctx.close()
    for vp, em, pw, admin in (({'width': 1280, 'height': 900}, pre[0], 'testpass123', False), ({'width': 390, 'height': 844}, pre[1], 'testpass123', False), ({'width': 1280, 'height': 900}, 'adm@example.com', 'check1234', True)):
        tag = '%dpx%s' % (vp['width'], ' 편집팀' if admin else '')
        ctx = br.new_context(viewport=vp); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        lg = ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': em, 'password': pw}), headers=H)
        check('로그인 ' + tag, lg.ok, lg.text()[:200])
        if admin:
            import mfa_helper as MF; MF.pass_mfa(MF.pw_post(ctx.request, B, H), em)
        pg.goto(B + '/#home'); pg.wait_for_timeout(2000); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        bt = pg.locator('#mpBtn')
        check('마이페이지 버튼 보임 ' + tag, bt.is_visible())
        box = bt.bounding_box() or {}
        if vp['width'] > 600:
            check('데스크톱은 글자 "마이페이지" 표시', '마이페이지' in bt.inner_text(), bt.inner_text())
        else:
            check('모바일은 아이콘 버튼(40px)', abs(box.get('width', 0) - 40) < 2 and abs(box.get('height', 0) - 40) < 2, box)
        check('메뉴는 처음에 닫혀 있음 ' + tag, not pg.is_visible('#mpMenu'))
        bt.click(); pg.wait_for_timeout(200)
        mn = pg.locator('#mpMenu')
        txt = mn.inner_text() if mn.is_visible() else ''
        check('누르면 메뉴 열림 ' + tag, mn.is_visible() and bt.get_attribute('aria-expanded') == 'true')
        check('메뉴 항목 ' + tag, all(k in txt for k in ['출판 현황', '작성 중인 책', '진행 상황', '판매·인세', '회원 정보', '로그아웃']), txt)
        check(('편집팀 항목 보임' if admin else '편집팀 항목 숨김') + ' ' + tag, ('관리자 대시보드' in txt) == admin, txt)
        mb = mn.bounding_box() or {}
        check('메뉴가 화면 안에 들어옴 ' + tag, mb and mb['x'] >= 0 and mb['x'] + mb['width'] <= vp['width'] + 1, mb)
        pg.screenshot(path='/tmp/menu_%s.png' % tag.replace(' ', '_'))
        mn.locator('a[href="#progress"]').click(); pg.wait_for_timeout(600)
        check('항목을 누르면 이동하고 메뉴 닫힘 ' + tag, pg.url.endswith('#progress') and not pg.is_visible('#mpMenu'), pg.url)
        bt.click(); pg.wait_for_timeout(150); pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
        check('Esc로 닫힘 ' + tag, not pg.is_visible('#mpMenu'))
        bt.click(); pg.wait_for_timeout(150); pg.mouse.click(5, vp['height'] - 5); pg.wait_for_timeout(150)
        check('바깥을 누르면 닫힘 ' + tag, not pg.is_visible('#mpMenu'))
        if vp['width'] > 600 and not admin:
            bt.click(); pg.wait_for_timeout(150); mn.locator('[data-logout]').click(); pg.wait_for_timeout(1200)
            check('메뉴 안 로그아웃', not pg.is_visible('#mpBtn') and pg.locator('#acct [data-open="login"]').is_visible())
        check('화면 스크립트 오류 없음 ' + tag, not errs, errs)
        ctx.close()
    br.close()
print('\n결과: 통과 %d · 실패 %d' % (len(OK), len(BAD)))
sys.exit(1 if BAD else 0)
