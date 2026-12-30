"""브라우저 화면 시험: 출판 신청 마법사(완성 PDF 방식) → 결제 요청에 본문·표지 파일이 실리는지,
내 출판 현황 카드(검토 단계·취소 금액·파일 올리기)가 제대로 그려지는지 확인한다. 로컬 wrangler dev 기준."""
import json, os, re, sys, time, uuid
from playwright.sync_api import sync_playwright

B = 'http://localhost:8787'
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'
OK, BAD = [], []


def check(name, cond, info=''):
    (OK if cond else BAD).append(name)
    print(('  통과 ' if cond else '  실패 ') + name + ('' if cond else '  → ' + str(info)[:400]))


open('/tmp/body.pdf', 'wb').write(PDF); open('/tmp/cover.pdf', 'wb').write(PDF)
email = 'ui%s@example.com' % str(int(time.time()))[-6:]
with sync_playwright() as p:
    br = p.chromium.launch()
    for vp in ({'width': 1280, 'height': 900}, {'width': 390, 'height': 844}):
        ctx = br.new_context(viewport=vp); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        rq = ctx.request; H = {'content-type': 'application/json', 'origin': B}
        em = email.replace('@', '%d@' % vp['width'])
        pre = os.environ.get('UI_USERS', '').split(',')
        if len(pre) == 2:  # 가입 횟수 제한을 피하려고 이미 만든 시험 계정으로 로그인
            em = pre[0] if vp['width'] > 500 else pre[1]
        # 가입: 메일 코드 대신 로컬 메일 파일에서 코드를 읽는다
        sys.path.insert(0, os.path.dirname(__file__))
        from e2e_local import last_mail_text
        t0 = time.time() - 1
        lg = rq.post(B + '/api/auth/login', data=json.dumps({'email': em, 'password': 'testpass123'}), headers=H)
        if lg.ok: em = None
        if em: rq.post(B + '/api/auth/email-code', data=json.dumps({'email': em}), headers=H); time.sleep(1.2)
        if em:
          code = re.findall(r'\b(\d{6})\b', last_mail_text(t0))[-1]
          v = rq.post(B + '/api/auth/email-verify', data=json.dumps({'email': em, 'code': code}), headers=H).json()
          rs = rq.post(B + '/api/auth/signup', data=json.dumps({'name': '화면시험', 'email': em, 'password': 'testpass123', 'agree': True, 'vtoken': v.get('vtoken')}), headers=H)
          if not rs.ok: print('가입 실패', v, rs.text())
        print('\n[화면 %dpx]' % vp['width'])
        sent = {}
        def on_req(r):
            if r.url.endswith('/api/pay/order') and r.method == 'POST':
                sent['spec'] = json.loads(r.post_data)['spec']
        pg.on('request', on_req)
        def on_res(r):
            if r.url.endswith('/api/pay/order') and r.request.method == 'POST' and r.ok:
                sent['order'] = r.json()
        pg.on('response', on_res)
        pg.route('https://js.tosspayments.com/**', lambda r: r.fulfill(status=200, content_type='text/javascript', body='window.TossPayments=function(){return{widgets:function(){return{setAmount:async()=>{},renderPaymentMethods:async()=>{},renderAgreement:async()=>{},requestPayment:async()=>{}}}}}'))
        pg.goto(B + '/#new-paper'); pg.wait_for_timeout(2500); pg.screenshot(path='/tmp/ui_start.png'); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.fill('#iTitle', '화면 시험 책', timeout=8000); pg.fill('#iAuthor', '홍길동')
        pg.click('#bNext'); pg.wait_for_timeout(400)   # → 인쇄 사양
        pg.click('#bNext'); pg.wait_for_timeout(400)   # → 파일 준비
        pg.locator('#oPreset input[value="pdf"]').check(force=True); pg.wait_for_timeout(300)
        pg.set_input_files('#fMs', '/tmp/body.pdf'); pg.wait_for_timeout(300)
        if pg.is_visible('#fCv'):
            pg.set_input_files('#fCv', '/tmp/cover.pdf'); pg.wait_for_timeout(300)
        pg.click('#bNext'); pg.wait_for_timeout(600)   # → 최종 검토
        for s in ['#cRefund', '#cTouch', '#cAgree', '#cSpread']:
            if pg.is_visible(s): pg.check(s)
        pg.click('#bNext'); pg.wait_for_timeout(4000)
        sp = sent.get('spec') or {}
        roles = sorted(f.get('role') for f in sp.get('files', []))
        check('결제 요청에 본문·표지 파일 포함', roles == ['body', 'cover'], (sp, pg.inner_text('#wzErr') if pg.is_visible('#wzErr') else ''))
        check('결제 창 열림', pg.is_visible('#payGo') or pg.is_visible('#payMethods'), pg.inner_text('body')[:300])
        # 서버 쪽에서 결제 승인(모의)
        o = sent.get('order')
        if o:
            r = rq.post(B + '/api/pay/confirm', data=json.dumps({'paymentKey': 'pk_' + uuid.uuid4().hex[:20], 'orderId': o['orderId'], 'amount': o['amount']}), headers=H)
            check('결제 승인(모의)', r.ok, r.text())
        pg.goto(B + '/#progress'); pg.reload(); pg.wait_for_timeout(2500)
        txt = pg.inner_text('#revList')
        check('진행 현황 카드에 보낸 파일', 'body.pdf' in txt and 'cover.pdf' in txt, txt[:500])
        check('취소 버튼 금액이 0원이 아님', '결제 취소' in txt and ' 0원' not in txt, txt[:500])
        check('파일 다시 보내기 버튼', pg.locator('[data-bupb]').count() >= 1)
        pg.screenshot(path='/tmp/ui_before_%d.png' % vp['width'])
        with pg.expect_file_chooser() as fc:
            pg.locator('[data-bupb]').first.click(timeout=5000)
        fc.value.set_files('/tmp/body.pdf'); pg.wait_for_timeout(2500)
        txt2 = pg.inner_text('#revList')
        check('진행 현황에서 파일 올리기', txt2.count('body.pdf') >= 2, txt2[:600])
        check('스크립트 오류 없음', not errs, errs)
        pg.screenshot(path='/tmp/ui_progress_%d.png' % vp['width'], full_page=True)
        ctx.close()
    br.close()
print('\n결과: 통과 %d · 실패 %d' % (len(OK), len(BAD)))
sys.exit(1 if BAD else 0)
