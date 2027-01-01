"""브라우저 화면 시험: 편집·디자인 저자 확인 흐름(샘플 확인·의견, 표지 시안 선택, 최종 승인, 유료 추가 수정 결제 창)과
관리자 작업 처리 창(단계 목록·다시 확인 요청·금액 직접 입력). 로컬 wrangler dev 기준."""
import json, os, sys, time, uuid
from playwright.sync_api import sync_playwright

B = 'http://localhost:8787'
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'
OK, BAD = [], []
H = {'content-type': 'application/json', 'origin': B}


def check(name, cond, info=''):
    (OK if cond else BAD).append(name)
    print(('  통과 ' if cond else '  실패 ') + name + ('' if cond else '  → ' + str(info)[:400]))


pre = os.environ.get('UI_USERS', '').split(',')
email = pre[0] if len(pre) == 2 else sys.exit('UI_USERS 필요')
with sync_playwright() as p:
    br = p.chromium.launch()
    for vp in ({'width': 1280, 'height': 900}, {'width': 390, 'height': 844}):
        print('\n[저자 확인 화면 %dpx]' % vp['width'])
        ctx = br.new_context(viewport=vp); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        rq = ctx.request
        em = email if vp['width'] > 500 else pre[1]
        assert rq.post(B + '/api/auth/login', data=json.dumps({'email': em, 'password': 'testpass123'}), headers=H).ok
        adc = br.new_context(viewport=vp); ar = adc.request
        assert ar.post(B + '/api/auth/login', data=json.dumps({'email': 'adm@example.com', 'password': 'check1234'}), headers=H).ok
        import mfa_helper as MF; MF.pass_mfa(MF.pw_post(ar, B, H), 'adm@example.com')
        def order(spec):
            o = rq.post(B + '/api/pay/order', data=json.dumps({'spec': spec}), headers=H).json()
            rq.post(B + '/api/pay/confirm', data=json.dumps({'paymentKey': 'pk_' + uuid.uuid4().hex[:20], 'orderId': o['orderId'], 'amount': o['amount']}), headers=H)
            return [x for x in rq.get(B + '/api/jobs').json()['jobs'] if x['orderId'] == o['orderId']][0]
        jget = lambda jid: [x for x in rq.get(B + '/api/jobs').json()['jobs'] if x['id'] == jid][0]
        setp = lambda jid, st, **kw: ar.post(B + '/api/admin/jobs/' + jid, data=json.dumps({'step': st, 'notify': False, **kw}), headers=H)
        tag = uuid.uuid4().hex[:4]
        ej = order({'kind': 'service', 'svc': 'edit', 'title': '화면 편집 ' + tag, 'pages': 250})
        cj = order({'kind': 'service', 'svc': 'cover', 'title': '화면 표지 ' + tag})
        lj = order({'kind': 'service', 'svc': 'layout', 'title': '화면 내지 ' + tag, 'pages': 200})
        setp(ej['id'], 3); setp(cj['id'], 4); setp(lj['id'], 5)
        for _ in range(2):
            setp(lj['id'], 5, reask=True)
            ar  # noqa
            rq.post(B + '/api/jobs/%s/decide' % lj['id'], data=json.dumps({'action': 'revise', 'note': '무료 수정'}), headers=H)
        setp(lj['id'], 5, reask=True)
        pg.route('https://js.tosspayments.com/**', lambda r: r.fulfill(status=200, content_type='text/javascript', body='window.TossPayments=function(){return{widgets:function(){return{setAmount:async()=>{},renderPaymentMethods:async()=>{},renderAgreement:async()=>{},requestPayment:async()=>{}}}}}'))
        pg.goto(B + '/#requests'); pg.wait_for_timeout(2500); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        sel = lambda jid, a: '[data-jdec="%s:%s"]' % (jid, a)
        check('샘플 확인 버튼 보임', pg.is_visible(sel(ej['id'], 'ok')) and pg.is_visible(sel(ej['id'], 'opinion')))
        check('표지 A·B안 버튼 보임', pg.is_visible(sel(cj['id'], 'pickA')) and pg.is_visible(sel(cj['id'], 'pickB')))
        check('내지 추가 수정(2만 원) 버튼 보임', pg.is_visible(sel(lj['id'], 'revise')) and '20,000원' in pg.inner_text(sel(lj['id'], 'revise')), pg.inner_text(sel(lj['id'], 'revise')) if pg.is_visible(sel(lj['id'], 'revise')) else '')
        pg.screenshot(path='/tmp/jobs_ui_%d.png' % vp['width'], full_page=True)
        # 의견 보내기: 빈 내용 거절 → 내용 넣어 전송
        pg.click(sel(ej['id'], 'opinion')); pg.wait_for_timeout(300)
        pg.click('#jdGo'); pg.wait_for_timeout(300)
        check('의견 빈 내용 안내', '적어' in pg.inner_text('#jdErr'), pg.inner_text('#jdErr'))
        pg.fill('#jdNote', '조금 더 담백하게'); pg.click('#jdGo'); pg.wait_for_timeout(1500)
        check('의견 전송 완료 창', '요청을 보냈습니다' in pg.inner_text('#mdT'), pg.inner_text('#mdT'))
        check('의견 뒤 대기 해제', not jget(ej['id'])['wait'])
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        setp(ej['id'], 3, reask=True); pg.goto(B + '/#studio'); pg.goto(B + '/#requests'); pg.wait_for_timeout(1800)
        pg.click(sel(ej['id'], 'ok')); pg.wait_for_timeout(300); pg.click('#jdGo'); pg.wait_for_timeout(1500)
        check('샘플 확인 → 윤문 진행 중', jget(ej['id'])['step'] == 4)
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.click(sel(cj['id'], 'pickB')); pg.wait_for_timeout(300); pg.fill('#jdNote', '제목 크게'); pg.click('#jdGo'); pg.wait_for_timeout(1500)
        c = jget(cj['id'])
        check('표지 B안 선택 반영', c['pick'] == 'B' and not c['wait'], c)
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.click(sel(lj['id'], 'revise')); pg.wait_for_timeout(300); pg.fill('#jdNote', '3쪽 오탈자'); pg.click('#jdGo'); pg.wait_for_timeout(2500)
        txt = pg.inner_text('#ov') if pg.is_visible('#ov') else ''
        check('추가 수정 → 결제 창(20,000원)', '20,000' in txt, txt[:300])
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        # 관리자 작업 처리 창
        apg = adc.new_page(); apg.on('pageerror', lambda e: errs.append('admin: ' + str(e)))
        apg.goto(B + '/#admin'); apg.wait_for_timeout(2500); apg.keyboard.press('Escape')
        setp(cj['id'], 5)
        apg.goto(B + '/#studio'); apg.goto(B + '/#admin'); apg.wait_for_timeout(2500)
        btn = apg.locator('[data-jedit="%s"]' % cj['id']).first
        try: btn.wait_for(state='visible', timeout=8000)
        except Exception: pass
        if btn.count():
            btn.scroll_into_view_if_needed(); btn.click(); 
            try: apg.wait_for_selector('#jeStep', timeout=8000)
            except Exception: apg.screenshot(path='/tmp/jobs_admin_fail_%d.png' % vp['width'], full_page=True)
            opts = apg.inner_text('#jeStep') if apg.query_selector('#jeStep') else apg.inner_text('#ov')[:300]
            check('관리자 표지 단계 목록(시안 선택·저자 확인)', '시안 선택' in opts and '(저자 확인)' in opts, opts)
            check('관리자 저자 확인 대기 표시', '저자 확인 대기' in apg.inner_text('#ov'))
        else:
            check('관리자 작업 처리 열기 버튼', False, apg.inner_text('body')[:300])
        apg.keyboard.press('Escape'); apg.wait_for_timeout(300)
        xb = apg.locator('[data-xreq="%s"]' % cj['orderId']).first
        if xb.count():
            xb.scroll_into_view_if_needed(); xb.click(); apg.wait_for_selector('#xrMode', timeout=8000)
            check('표지 주문 추가 결제는 금액 직접 입력', apg.input_value('#xrMode') == 'custom' and apg.is_visible('#xrLb'))
            apg.fill('#xrLb', '레퍼런스 추가 작업'); apg.fill('#xrAm', '30000'); apg.click('#xrCalc'); apg.wait_for_timeout(1200)
            check('금액 직접 입력 계산(부가세 포함 33,000원)', '33,000' in apg.inner_text('#xrOut'), apg.inner_text('#xrOut') + apg.inner_text('#xrErr'))
            apg.keyboard.press('Escape')
        else:
            check('표지 주문 추가 결제 버튼', False)
        check('스크립트 오류 없음', not errs, errs)
        ctx.close(); adc.close()
    br.close()
print('\n결과: 통과 %d · 실패 %d' % (len(OK), len(BAD)))
sys.exit(1 if BAD else 0)
