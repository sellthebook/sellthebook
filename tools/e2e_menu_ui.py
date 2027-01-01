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
with sync_playwright() as p:
    br = p.chromium.launch()
    for vp, em, pw, admin in (({'width': 1280, 'height': 900}, pre[0], 'testpass123', False), ({'width': 390, 'height': 844}, pre[1], 'testpass123', False), ({'width': 1280, 'height': 900}, 'adm@example.com', 'check1234', True)):
        tag = '%dpx%s' % (vp['width'], ' 편집팀' if admin else '')
        ctx = br.new_context(viewport=vp); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        lg = ctx.request.post(B + '/api/auth/login', data=json.dumps({'email': em, 'password': pw}), headers=H)
        check('로그인 ' + tag, lg.ok, lg.text()[:200])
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
