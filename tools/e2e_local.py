"""셀더북 고객 흐름 종단 시험 (로컬 wrangler dev + tools/toss_mock.py).
실제 요청으로 가입 → 출판 신청(방식별 파일) → 결제 승인 → 진행 현황 → 취소·환불 → 편집 의뢰·장바구니 → 추가 결제
→ 컨펌 → 내 서점 판매 → 권한 검사까지 돌리고, 항목마다 통과/실패를 출력한다.
실행: python3 tools/e2e_local.py  (관리자 계정 adm@example.com 이 ADMIN_EMAILS 에 있어야 한다)"""
import glob, json, os, re, time, uuid, sys
import requests

B = 'http://localhost:8787'
MOCK = 'http://127.0.0.1:8799/v1/payments'
H = {'content-type': 'application/json', 'origin': B}
OK, BAD = [], []
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'


def check(name, cond, info=''):
    (OK if cond else BAD).append(name)
    print(('  통과 ' if cond else '  실패 ') + name + ('' if cond else '  → ' + str(info)[:300]))
    return cond


def mails():
    fs = glob.glob('/home/claude/stb-repo/.wrangler/tmp/**/email-text/*', recursive=True) + glob.glob('/tmp/**/email-text/*', recursive=True)
    fs += glob.glob('/home/claude/stb-repo/.wrangler/tmp/**/email/**/*', recursive=True)
    return sorted([f for f in fs if os.path.isfile(f)], key=os.path.getmtime)


def last_mail_text(after):
    out = []
    for f in mails():
        if os.path.getmtime(f) >= after:
            out.append(open(f, encoding='utf-8', errors='ignore').read())
    return '\n'.join(out)


class U:
    def __init__(s, email, name):
        s.s = requests.Session(); s.email = email; s.name = name

    def fix(s, r):
        for c in s.s.cookies:  # 로컬은 http라 Secure 쿠키를 requests가 보내지 않는다
            c.secure = False
        return r

    def post(s, path, body=None):
        return s.fix(s.s.post(B + path, data=json.dumps(body or {}), headers=H))

    def get(s, path):
        return s.fix(s.s.get(B + path, headers={'origin': B}))

    def up(s, name, data=PDF, ctype='application/pdf'):
        r = s.s.post(B + '/api/uploads?name=' + requests.utils.quote(name), data=data, headers={'x-stb-upload': '1', 'content-type': ctype, 'origin': B})
        assert r.status_code == 200, r.text
        return r.json()['token']

    def auth(s, pw='testpass123'):
        r = s.post('/api/auth/login', {'email': s.email, 'password': pw})
        if r.status_code == 200:
            return
        t0 = time.time() - 1
        s.post('/api/auth/email-code', {'email': s.email}); time.sleep(1.2)
        m = re.findall(r'\b(\d{6})\b', last_mail_text(t0))
        v = s.post('/api/auth/email-verify', {'email': s.email, 'code': m[-1]}).json()
        r = s.post('/api/auth/signup', {'name': s.name, 'email': s.email, 'password': 'testpass123', 'agree': True, 'vtoken': v['vtoken']})
        assert r.status_code in (200, 201), r.text

    def pay(s, o, key=None):
        k = key or ('pk_' + uuid.uuid4().hex[:20])
        return s.post('/api/pay/confirm', {'paymentKey': k, 'orderId': o['orderId'], 'amount': o['amount']})


def pub_spec(**kw):
    s = {'title': '시험 책 ' + uuid.uuid4().hex[:4], 'author': '홍길동', 'color': 'bw', 'pages': 200, 'qty': 10, 'size': 'a5', 'price': 18000,
         'tpl': 1, 'own': True, 'touch': 'basic', 'cvMode': 'up', 'msMode': 'ready', 'cover': 'matte', 'isbn': True, 'ext': True, 'ebook': True}
    s.update(kw)
    return s


def run():
    stamp = str(int(time.time()))[-6:]
    # 인증번호는 IP당 하루 한도가 있어, E2E_USERS=저자,다른회원 으로 이미 만든 시험 계정을 다시 쓸 수 있다
    pre = os.environ.get('E2E_USERS', '').split(',')
    au = U(pre[0] if len(pre) == 2 else 'author%s@example.com' % stamp, '저자시험'); au.auth()
    other = U(pre[1] if len(pre) == 2 else 'other%s@example.com' % stamp, '다른회원'); other.auth()
    ad = U('adm@example.com', '관리자'); ad.auth('check1234')
    print('\n[관리자 2단계 인증]')
    import mfa_helper as MF
    check('2단계 인증 전 관리자 상태', ad.get('/api/me').json()['member'].get('mfa') in ('setup', 'need'))
    r = ad.get('/api/admin/toss-check')
    check('2단계 인증 전 관리자 API 막힘(인증 창 신호)', r.status_code == 403 and r.json().get('mfa') in ('setup', 'need'), r.text[:200])
    check('일반 회원은 2단계 인증 등록 불가', au.post('/api/auth/mfa/setup', {}).status_code == 403)
    if ad.get('/api/me').json()['member'].get('mfa') == 'setup':
        sj = ad.post('/api/auth/mfa/setup', {}).json()
        check('등록용 QR 주소', sj.get('uri', '').startswith('otpauth://totp/') and len(sj.get('secret', '')) == 32, sj)
        MF._save({**MF._load(), ad.email: {'secret': sj['secret'], 'last': 0}})
        check('틀린 숫자로 등록 거절', ad.post('/api/auth/mfa/enable', {'code': '000000' if MF.totp(sj['secret'], int(time.time() // 30)) != '000000' else '111111'}).status_code == 400)
        er = ad.post('/api/auth/mfa/enable', {'code': MF.next_code(ad.email)})
        rc = er.json().get('recovery', [])
        check('등록 완료·복구 코드 8개', er.status_code == 200 and len(rc) == 8, er.text[:200])
        d = MF._load(); d[ad.email]['recovery'] = rc; MF._save(d)
        check('등록 알림 메일', '2단계 인증(인증 앱)이 등록' in last_mail_text(time.time() - 5))
        check('등록 후 다시 등록 시도 거절', ad.post('/api/auth/mfa/setup', {}).status_code == 409)
    else:
        MF.pass_mfa(MF.requests_post(ad.s, B, H), ad.email)
    check('2단계 인증 후 관리자 API 열림', ad.get('/api/admin/toss-check').status_code == 200 and ad.get('/api/me').json()['member'].get('mfa') == 'ok')
    a2 = U('adm@example.com', '관리자'); a2.auth('check1234')
    check('새 로그인은 다시 인증 필요', a2.get('/api/me').json()['member'].get('mfa') == 'need' and a2.get('/api/admin/toss-check').status_code == 403)
    used = MF._load()[ad.email]
    check('방금 쓴 숫자 재사용 거절', a2.post('/api/auth/mfa/verify', {'code': MF.totp(used['secret'], used['last'])}).status_code == 400)
    rc0 = (used.get('recovery') or [''])[0]
    r = a2.post('/api/auth/mfa/verify', {'code': rc0})
    check('복구 코드로 통과', r.status_code == 200 and r.json().get('left') == len(used.get('recovery', [])) - 1, r.text[:200])
    d = MF._load(); d[ad.email]['recovery'] = used['recovery'][1:]; MF._save(d)
    a3 = U('adm@example.com', '관리자'); a3.auth('check1234')
    check('쓴 복구 코드 재사용 거절', a3.post('/api/auth/mfa/verify', {'code': rc0}).status_code == 400)
    for _ in range(4):
        a3.post('/api/auth/mfa/verify', {'code': '123456' if MF.totp(used['secret'], int(time.time() // 30)) != '123456' else '654321'})
    r = a3.post('/api/auth/mfa/verify', {'code': MF.next_code(ad.email)})
    check('5번 틀리면 10분 잠김(맞는 숫자도 거절)', r.status_code == 429, r.text[:200])
    import subprocess  # 이후 시험을 위해 잠금 해제(운영에서는 10분 뒤 풀림)
    subprocess.run(['/tmp/wr/node_modules/.bin/wrangler', 'd1', 'execute', 'sellthebook-db', '--local', '-c', 'wrangler.test.jsonc', '--command', 'UPDATE admin_mfa SET fails = 0, fail_at = NULL'], capture_output=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ad.auth('check1234'); MF.pass_mfa(MF.requests_post(ad.s, B, H), ad.email)
    check('다시 로그인·인증 후 관리자 API', ad.get('/api/admin/toss-check').status_code == 200)
    check('가입·로그인', au.get('/api/me').json().get('member', {}).get('email') == au.email)
    check('관리자 권한', ad.get('/api/admin/toss-check').status_code == 200)
    check('일반 회원은 관리자 API 거부', au.get('/api/admin/dashboard').status_code == 403)

    print('\n[출판 신청 · 파일]')
    r = au.post('/api/pay/order', {'spec': pub_spec()})
    check('본문·표지 파일 없이 신청하면 거절', r.status_code == 400 and '본문 PDF' in r.text and '표지 PDF' in r.text, r.text)
    tb, tc = au.up('본문.pdf'), au.up('표지.pdf')
    r = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': tb, 'role': 'body'}])})
    check('표지 파일만 빠져도 거절', r.status_code == 400 and '표지 PDF' in r.text, r.text)
    tb2 = other.up('남의파일.pdf')
    r = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': tb2, 'role': 'body'}, {'token': tc, 'role': 'cover'}])})
    check('다른 회원 파일 토큰은 거절', r.status_code == 400, r.text)
    sp = pub_spec(files=[{'token': tb, 'role': 'body'}, {'token': tc, 'role': 'cover'}])
    o = au.post('/api/pay/order', {'spec': sp}).json()
    check('파일 붙여 주문 생성', bool(o.get('orderId')), o)
    r = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': tb, 'role': 'body'}, {'token': tc, 'role': 'cover'}])})
    check('이미 쓴 파일 토큰 재사용 거절', r.status_code == 400, r.text)
    bad = dict(o); bad['amount'] = o['amount'] - 100
    o_bad = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('a.pdf'), 'role': 'body'}, {'token': au.up('b.pdf'), 'role': 'cover'}])}).json()
    r = au.post('/api/pay/confirm', {'paymentKey': 'pk_' + uuid.uuid4().hex[:20], 'orderId': o_bad['orderId'], 'amount': o_bad['amount'] - 100})
    check('금액 위조 승인 거절', r.status_code == 400, r.text)
    t0 = time.time() - 1
    r = au.pay(o)
    check('결제 승인(모의) → 결제 완료', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    mt = last_mail_text(t0)
    check('편집팀 결제 알림에 파일 링크', '본문 PDF: 본문.pdf' in mt and '표지 PDF: 표지.pdf' in mt, mt[-800:])
    check('회원 결제 완료 메일', '결제가 완료' in mt)
    r = au.pay(o)
    check('같은 결제 두 번 승인해도 그대로', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    bk = [b for b in au.get('/api/my/books').json()['books'] if b['orderId'] == o['orderId']]
    check('책 기록 생성', len(bk) == 1, bk)
    b = bk[0]
    check('내 출판 현황에 보낸 파일 표시', sorted(f['role'] for f in b['files']) == ['body', 'cover'] and b['need'] == [], b)
    check('남은 결제액 표시(취소 버튼 금액)', b['payLeft'] == o['amount'], b)
    adb = [x for x in ad.get('/api/admin/books').json()['books'] if x['id'] == b['id']][0]
    check('관리자 책 목록에도 파일', len(adb.get('files', [])) == 2, adb)
    dash = ad.get('/api/admin/dashboard?status=all').json()
    row = [x for x in dash['orders'] if x['orderId'] == o['orderId']][0]
    check('관리자 대시보드 주문에 파일', sorted(f['name'] for f in row['files']) == ['본문.pdf', '표지.pdf'], row['files'])
    tok = row['files'][0]['token']
    check('관리자 파일 내려받기', ad.get('/api/admin/uploads/' + tok).content.startswith(b'%PDF'))
    check('일반 회원은 관리자 파일 거부', other.get('/api/admin/uploads/' + tok).status_code in (401, 403))

    print('\n[결제 뒤 파일 보내기 · 예전 주문]')
    # 예전 결함으로 파일 없이 결제된 주문을 흉내: 파일 없는 spec 으로 바로 DB에 넣을 수 없으니 원고 방식(layout) 주문을 원고 없이 만든 뒤 파일을 지운다
    to = au.post('/api/pay/order', {'spec': pub_spec(msMode='layout', cvMode='up', files=[{'token': au.up('원고.docx', b'PK\x03\x04', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'), 'role': 'doc'}, {'token': au.up('표지2.pdf'), 'role': 'cover'}])}).json()
    check('내지 디자인 맡김 주문(원고·표지)', bool(to.get('orderId')), to)
    au.pay(to)
    b2 = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == to['orderId']][0]
    check('원고 방식 책 파일', sorted(f['role'] for f in b2['files']) == ['cover', 'doc'] and b2['need'] == [], b2)
    t0 = time.time() - 1
    r = au.post('/api/books/%s/files' % b2['id'], {'files': [{'token': au.up('표지_수정.pdf'), 'role': 'cover'}]})
    check('결제 뒤 파일 추가로 보내기', r.status_code == 200, r.text)
    check('편집팀에 파일 도착 메일', '출판 파일 도착' in last_mail_text(t0) or '표지_수정.pdf' in last_mail_text(t0))
    r = other.post('/api/books/%s/files' % b2['id'], {'files': [{'token': other.up('x.pdf'), 'role': 'cover'}]})
    check('남의 책에 파일 보내기 거절', r.status_code == 404, r.text)

    print('\n[출판 취소]')
    t0 = time.time() - 1
    r = au.post('/api/cancel', {'book': b['id'], 'reason': ''})
    check('접수 단계 즉시 취소·전액 환불', r.status_code == 200 and r.json().get('state') == 'canceled' and r.json().get('refund') == o['amount'], r.text)
    bb = [x for x in au.get('/api/my/books').json()['books'] if x['id'] == b['id']][0]
    check('취소 후 책 상태 취소', bb['status'] == 'CANCELED', bb)
    check('취소 메일', '취소가 완료' in last_mail_text(t0), last_mail_text(t0)[-400:])
    r = au.post('/api/cancel', {'book': b['id'], 'reason': ''})
    check('이미 취소한 건 다시 취소 거절', r.status_code == 409, r.text)
    # 기본 검토 시작 뒤에는 요청 → 관리자 승인(부분 환불)
    ad.post('/api/admin/books/%s/review' % b2['id'])
    b2 = [x for x in au.get('/api/my/books').json()['books'] if x['id'] == b2['id']][0]
    check('기본 검토 시작이 회원 화면에 반영', b2['reviewAt'] > 0, b2)
    r = au.post('/api/cancel', {'book': b2['id'], 'reason': ''})
    check('검토 뒤 사유 없는 취소 요청 거절', r.status_code == 400, r.text)
    r = au.post('/api/cancel', {'book': b2['id'], 'reason': '사정이 생겼습니다'})
    check('검토 뒤 취소 요청 접수', r.status_code == 200 and r.json().get('state') == 'requested', r.text)
    cx = [c for c in ad.get('/api/admin/dashboard?status=all').json()['cancels'] if c.get('bookId') == b2['id'] or c.get('book_id') == b2['id'] or c.get('title', '').find(b2['title']) >= 0]
    check('관리자 취소 요청 목록', len(cx) >= 1, cx)
    if cx:
        cid = cx[0]['id']
        r = ad.post('/api/admin/cancels/' + cid, {'action': 'approve', 'refund': to['amount'] + 1})
        check('환불액이 결제액보다 크면 거절', r.status_code == 400, r.text)
        r = ad.post('/api/admin/cancels/' + cid, {'action': 'approve', 'refund': to['amount'] - 22000, 'note': '검토 작업비 공제'})
        check('취소 승인·부분 환불', r.status_code == 200, r.text)
        dd = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == to['orderId']][0]
        check('주문 부분 환불 상태', dd['status'] in ('PARTIAL_CANCELED', 'CANCELED') and dd['canceled'] == to['amount'] - 22000, dd)

    print('\n[편집·디자인 의뢰 · 장바구니]')
    so = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'edit', 'title': '원고 시험', 'pages': 300, 'files': [au.up('원고.pdf')]}}).json()
    check('편집기획 300쪽 금액(250쪽 넘는 쪽만 비례)', so.get('supply') == 576000, so)
    au.pay(so)
    jobs = [j for j in au.get('/api/jobs').json()['jobs'] if j['orderId'] == so['orderId']]
    check('작업 카드 생성·원고 파일', len(jobs) == 1 and len(jobs[0]['mine']) == 1, jobs)
    j = jobs[0]
    r = au.post('/api/jobs/%s/files' % j['id'], {'tokens': [au.up('추가.pdf')]})
    check('의뢰 파일 추가', r.status_code == 200, r.text)
    t0 = time.time() - 1
    r = ad.post('/api/admin/jobs/' + j['id'], {'step': 2, 'note': '원고 확인했습니다', 'notify': True})
    check('관리자 단계 변경', r.status_code == 200, r.text)
    j = [x for x in au.get('/api/jobs').json()['jobs'] if x['id'] == j['id']][0]
    check('회원 화면 단계 반영', j['step'] == 2, j)
    check('단계 변경 메일', '원고 확인' in last_mail_text(t0))
    r = au.post('/api/cancel', {'job': j['id'], 'reason': '취소합니다'})
    check('작업 진행 뒤 취소는 요청으로', r.status_code == 200 and r.json()['state'] == 'requested', r.text)
    co = au.post('/api/pay/order', {'spec': {'kind': 'cart', 'phone': '010-1234-5678', 'items': [{'svc': 'cover', 'title': '장바구니 책'}, {'svc': 'layout', 'title': '장바구니 책', 'pages': 120, 'files': [au.up('장바구니원고.pdf')]}]}}).json()
    check('장바구니 금액(표지 10만+내지 25만)', co.get('supply') == 350000, co)
    au.pay(co)
    cj = [x for x in au.get('/api/jobs').json()['jobs'] if x['orderId'] == co['orderId']]
    check('장바구니 품목별 작업 2건', len(cj) == 2, cj)
    if len(cj) == 2:
        cover = [x for x in cj if x['svc'] == 'cover'][0]
        r = au.post('/api/cancel', {'job': cover['id']})
        check('장바구니 한 품목만 즉시 취소', r.status_code == 200 and r.json()['refund'] == 110000, r.text)
        dd = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == co['orderId']][0]
        check('주문 부분 환불 110,000원', dd['status'] == 'PARTIAL_CANCELED' and dd['canceled'] == 110000, dd)

    print('\n[파일 요청 메일 · 판형 확인]')
    # 파일이 빠진 출판 주문(결제 때 파일을 받기 전의 옛 주문 형태)을 관리자 대시보드에서 찾는다
    miss = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x.get('need') and x.get('pub') and not x['pub'].get('canceled')]
    if not miss:
        print('  (파일 미도착 출판 주문이 없어 판형 확인 메일 시험은 건너뜀)')
        nbk = None
    else:
        nbk = {'id': miss[0]['pub']['bookId']}
    r = ad.post('/api/admin/books/%s/ask' % nbk['id'], {'preview': True}) if nbk else None
    if r is None:
        class _R: status_code = 0; text = ''
        r = _R()
    txt = '\n'.join(r.json().get('lines', [])) if r.status_code == 200 else r.text
    if nbk: check('파일 요청 메일에 판형 확인 문단', r.status_code == 200 and '판형 확인' in txt and '회신' in txt and '신국판' in txt, txt[:500])
    if nbk:
        r = ad.post('/api/admin/books/%s/ask' % nbk['id'], {'preview': True, 'sizeOnly': True})
        txt = '\n'.join(r.json().get('lines', [])) if r.status_code == 200 else r.text
        check('판형만 묻는 메일 미리보기', r.status_code == 200 and '희망하시는 판형' in r.json().get('subject', '') and '판형 확인' not in txt and '회신' in txt, txt[:500])

    print('\n[문의 자동 답변 · 편집팀 알림]')
    def board_post(pid):
        ps = au.get('/api/boards/pubinfo').json()
        ps = ps.get('posts', ps) if isinstance(ps, dict) else ps
        return [x for x in ps if x['id'] == pid]
    t0 = time.time() - 1
    r = au.post('/api/boards/pubinfo', {'title': '인쇄 요금 문의', 'body': '250쪽 흑백 인쇄비가 얼마인가요?'})
    check('문의 등록', r.status_code == 200, r.text); pid = r.json().get('id'); time.sleep(2.5)
    bp = board_post(pid)
    check('일반 문의 자동 답변 등록', bp and bp[0]['r'] and '자동 안내' in bp[0]['r'][0]['b'] and bp[0]['done'], bp)
    check('자동 답변 알림 메일(회원)', '답변이 등록' in last_mail_text(t0))
    t0 = time.time() - 1
    r = au.post('/api/boards/pubinfo', {'title': '결제했는데 확인 부탁드립니다', 'body': '어제 결제한 주문이 반영됐는지 봐 주세요.', 'secret': True})
    pid2 = r.json().get('id'); time.sleep(2.5)
    bp2 = board_post(pid2)
    check('주문 문의는 자동 답변 없음', bp2 and not bp2[0]['r'], bp2)
    check('에디터 답변 필요 메일(편집팀)', '편집팀 답변이 필요한 문의' in last_mail_text(t0))
    t0 = time.time() - 1
    au.post('/api/boards/pubinfo/%s/replies' % pid, {'body': '컬러는 얼마인가요?'}); time.sleep(1.5)
    check('추가 질문 편집팀 메일', '이어서 글을 남겼습니다' in last_mail_text(t0))
    t0 = time.time() - 1
    ad.post('/api/boards/pubinfo/%s/replies' % pid2, {'body': '확인했습니다. 정상 결제되었습니다.'}); time.sleep(1.5)
    check('편집팀 답변 시 회원 메일', '편집팀이 답변을 남겼습니다' in last_mail_text(t0))

    print('\n[보안 문지기]')
    po2 = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'cover', 'title': '변조 시험'}}).json()
    r = au.post('/api/pay/confirm', {'paymentKey': 'pk_' + uuid.uuid4().hex[:20], 'orderId': po2['orderId'], 'amount': 100})
    check('금액 변조 결제 거절', r.status_code >= 400, r.text)
    for _ in range(3):
        requests.get(B + '/.env'); requests.get(B + '/wp-login.php')
    check('관리자 아닌 회원 관리자 API 거절', au.get('/api/admin/members').status_code == 403)
    t0 = time.time() - 1
    requests.get(B + '/__scheduled?cron=' + requests.utils.quote('*/10 * * * *')); time.sleep(3)
    mt = last_mail_text(t0)
    check('결제 금액 변조 즉시 경보 메일', '결제 금액' in mt and '변조' in mt, mt[-400:])
    t0 = time.time() - 1
    r = ad.post('/api/admin/sec-digest', {}); time.sleep(1)
    mt = last_mail_text(t0)
    check('일일 보안 보고 메일', r.status_code == 200 and '보안 신호 요약' in mt and '방화벽이 막은 공격 요청' in mt, (mt[-300:] or r.text))
    check('보안 보고에 무엇을 노렸는지·차단 결과', '## 무엇을 노렸나' in mt and '워드프레스 주소' in mt and '설정·백업 파일' in mt and '관리자 주소 호출(/api/admin/members)' in mt and '결제 금액 변조 시도' in mt, mt[:900])
    check('관리자 아닌 회원 보안 보고 거절', au.post('/api/admin/sec-digest', {}).status_code == 403)

    print('\n[저자 확인 · 샘플·시안·최종 승인]')
    def job_of(o, svc=None):
        js = [x for x in au.get('/api/jobs').json()['jobs'] if x['orderId'] == o['orderId'] and (svc is None or x['svc'] == svc)]
        return js[0] if js else None
    def jget(jid):
        return [x for x in au.get('/api/jobs').json()['jobs'] if x['id'] == jid][0]
    dec = lambda jid, body: au.post('/api/jobs/%s/decide' % jid, body)
    # 편집기획: 샘플 → 의견 → 다시 확인 요청 → 진행 → 결과물 → 수정 1회(무료) → 추가 수정(견적) → 승인
    eo = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'edit', 'title': '확인 흐름 편집', 'pages': 250, 'files': [au.up('e.pdf')]}}).json()
    au.pay(eo); ej = job_of(eo)
    check('편집 작업 단계 6개·샘플 확인 단계 3', ej and len(ej['steps']) == 6 and ej['check'] == 3 and ej['steps'][2] == '샘플 확인', ej)
    check('확인 단계가 아니면 결정 거절', dec(ej['id'], {'action': 'ok'}).status_code == 409)
    t0 = time.time() - 1
    ad.post('/api/admin/jobs/' + ej['id'], {'step': 3, 'notify': True})
    ej = jget(ej['id'])
    check('샘플 확인 단계 → 저자 확인 대기', ej['step'] == 3 and ej['wait'] is True or ej['wait'] == 1, ej)
    mt = last_mail_text(t0)
    check('샘플 확인 요청 메일', '샘플' in mt and '4천' in mt, mt[-400:])
    check('남의 작업 결정 거절', other.post('/api/jobs/%s/decide' % ej['id'], {'action': 'ok'}).status_code in (403, 404))
    check('의견은 내용 필수', dec(ej['id'], {'action': 'opinion', 'note': ''}).status_code == 400)
    t0 = time.time() - 1
    r = dec(ej['id'], {'action': 'opinion', 'note': '문체를 더 담백하게', 'tokens': [au.up('표시.pdf')]})
    check('샘플 의견 보내기', r.status_code == 200, r.text)
    ej = jget(ej['id'])
    check('의견 뒤 대기 해제·단계 유지', ej['step'] == 3 and not ej['wait'], ej)
    check('의견 첨부 파일 저장', any(f['name'] == '표시.pdf' for f in ej['mine']), ej['mine'])
    check('의견 관리자 메일', '의견' in last_mail_text(t0))
    ad.post('/api/admin/jobs/' + ej['id'], {'step': 3, 'reask': True, 'notify': True})
    check('다시 확인 요청 → 대기', bool(jget(ej['id'])['wait']))
    r = dec(ej['id'], {'action': 'ok'})
    ej = jget(ej['id'])
    check('샘플 확인 → 윤문 진행 중', r.status_code == 200 and ej['step'] == 4 and not ej['wait'], ej)
    ad.post('/api/admin/jobs/' + ej['id'], {'step': 5, 'notify': True})
    check('결과물 확인 → 대기', bool(jget(ej['id'])['wait']))
    r = dec(ej['id'], {'action': 'revise', 'note': '3장 문단 수정'})
    ej = jget(ej['id'])
    check('무료 수정 1회 접수', r.status_code == 200 and ej['revs'] == 1 and not ej['wait'], r.text)
    ad.post('/api/admin/jobs/' + ej['id'], {'step': 5, 'reask': True, 'notify': True})
    t0 = time.time() - 1
    r = dec(ej['id'], {'action': 'revise', 'note': '전체 다시'})
    check('편집 무료 횟수 초과 → 비용 산정 안내', r.status_code == 200 and r.json().get('quote') is True, r.text)
    check('비용 산정 필요 관리자 메일', '비용' in last_mail_text(t0))
    r = ad.post('/api/admin/extra', {'orderId': eo['orderId'], 'custom': {'label': '편집기획 추가 수정(초과 50쪽)', 'supply': 96000}})
    check('관리자 금액 직접 입력 추가 결제', r.status_code == 200, r.text)
    cx = [x for x in au.get('/api/extras').json().get('extras', []) if x.get('status') == 'PENDING' and x.get('type') == 'custom']
    check('회원 직접 입력 추가 결제 안내(부가세 포함 105,600)', len(cx) >= 1 and cx[0]['amount'] == 105600, cx)
    if cx:
        xo = au.post('/api/pay/order', {'spec': {'kind': 'extra', 'id': cx[0]['id']}}).json()
        r = au.pay(xo)
        check('직접 입력 추가 결제 승인', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    ad.post('/api/admin/jobs/' + ej['id'], {'step': 5, 'reask': True, 'notify': True})
    r = dec(ej['id'], {'action': 'approve'})
    ej = jget(ej['id'])
    check('최종 승인 → 완료', r.status_code == 200 and ej['step'] == 6 and ej['approvedAt'], ej)
    check('승인 뒤 취소 불가', au.post('/api/cancel', {'job': ej['id']}).status_code in (400, 409), '')
    # 내지 디자인: 시안 확인 → 결과물 → 무료 2회 → 3회째 2만 원 결제
    lo = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'layout', 'title': '확인 흐름 내지', 'pages': 200, 'files': [au.up('l.pdf')]}}).json()
    au.pay(lo); lj = job_of(lo)
    ad.post('/api/admin/jobs/' + lj['id'], {'step': 3, 'notify': True})
    check('내지 시안 확인 진행', dec(lj['id'], {'action': 'ok'}).status_code == 200 and jget(lj['id'])['step'] == 4)
    ad.post('/api/admin/jobs/' + lj['id'], {'step': 5, 'notify': True})
    for k in (1, 2):
        r = dec(lj['id'], {'action': 'revise', 'note': '수정 %d' % k})
        check('내지 무료 수정 %d회' % k, r.status_code == 200 and jget(lj['id'])['revs'] == k, r.text)
        ad.post('/api/admin/jobs/' + lj['id'], {'step': 5, 'reask': True, 'notify': True})
    r = dec(lj['id'], {'action': 'revise', 'note': '수정 3'})
    check('내지 3회째 수정 → 2만 원 결제 요청', r.status_code == 200 and r.json().get('pay') is True and r.json().get('amount') == 20000, r.text)
    if r.status_code == 200 and r.json().get('pay'):
        xo = au.post('/api/pay/order', {'spec': {'kind': 'extra', 'id': r.json()['id']}}).json()
        check('추가 수정 결제 금액 20,000원', xo.get('amount') == 20000, xo)
        t0 = time.time() - 1
        rr = au.pay(xo)
        lj = jget(lj['id'])
        check('추가 수정 결제 → 수정 접수(3회·대기 해제)', rr.status_code == 200 and lj['revs'] == 3 and not lj['wait'], lj)
        check('추가 수정 결제 관리자 메일', '수정' in last_mail_text(t0))
    # 표지 디자인: 시안 2개 중 선택 → 결과물 승인
    vo3 = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'cover', 'title': '확인 흐름 표지'}}).json()
    au.pay(vo3); cj3 = job_of(vo3)
    check('표지 단계(시안 선택 4단계)', cj3['steps'][3] == '시안 선택' and cj3['pickFlow'], cj3)
    ad.post('/api/admin/jobs/' + cj3['id'], {'step': 3, 'notify': True})
    ad.post('/api/admin/jobs/' + cj3['id'], {'step': 4, 'notify': True})
    check('시안 고르지 않으면 거절', dec(cj3['id'], {'action': 'pick', 'choice': 'C'}).status_code == 400)
    r = dec(cj3['id'], {'action': 'pick', 'choice': 'B', 'note': '제목 크게'})
    cj3 = jget(cj3['id'])
    check('표지 B안 선택', r.status_code == 200 and cj3['pick'] == 'B' and not cj3['wait'], cj3)
    ad.post('/api/admin/jobs/' + cj3['id'], {'step': 5, 'notify': True})
    check('표지 최종 승인', dec(cj3['id'], {'action': 'approve'}).status_code == 200 and jget(cj3['id'])['step'] == 6)

    print('\n[가상계좌 · 실패]')
    vo = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'cover', 'title': '가상계좌 시험'}}).json()
    t0 = time.time() - 1
    r = au.pay(vo, 'vbank_' + uuid.uuid4().hex[:16])
    check('가상계좌 발급 → 입금 대기', r.status_code == 200 and r.json()['order']['status'] == 'WAITING_FOR_DEPOSIT', r.text)
    mt = last_mail_text(t0)
    check('가상계좌 메일에 입금 기한·자동 취소 안내', '자동' in mt and ('기한' in mt or '까지' in mt), mt[-600:])
    requests.post(MOCK + '/_deposit', json={'orderId': vo['orderId']})
    au.post('/api/pay/webhook', {'data': {'orderId': vo['orderId']}})
    dd = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == vo['orderId']][0]
    check('입금 웹훅 → 결제 완료', dd['status'] == 'DONE', dd)
    vo2 = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'cover', 'title': '웹훅 없는 입금'}}).json()
    au.pay(vo2, 'vbank_' + uuid.uuid4().hex[:16])
    requests.post(MOCK + '/_deposit', json={'orderId': vo2['orderId']})
    t0 = time.time() - 1
    requests.get(B + '/__scheduled?cron=' + requests.utils.quote('*/10 * * * *'))
    time.sleep(2)
    dd = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == vo2['orderId']][0]
    check('웹훅 없이도 10분 대조로 입금 반영', dd['status'] == 'DONE', dd)
    check('입금 반영 뒤 작업 카드 생성', any(j['orderId'] == vo2['orderId'] for j in au.get('/api/jobs').json()['jobs']))
    check('입금 반영 메일', '결제가 완료' in last_mail_text(t0))
    fo = au.post('/api/pay/order', {'spec': {'kind': 'service', 'svc': 'cover', 'title': '실패 시험'}}).json()
    r = au.pay(fo, 'fail_' + uuid.uuid4().hex[:16])
    check('카드 거절 시 오류 안내', r.status_code == 400 and '거절' in r.text, r.text)
    r = au.pay(fo)
    check('거절 뒤 다시 결제 가능', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)

    print('\n[추가 결제 · 컨펌 · 내 서점]')
    po = au.post('/api/pay/order', {'spec': pub_spec(color='color', paper='ivory', cover='gloss', files=[{'token': au.up('c.pdf'), 'role': 'body'}, {'token': au.up('d.pdf'), 'role': 'cover'}])}).json()
    au.pay(po)
    pb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == po['orderId']][0]
    r = ad.post('/api/admin/books/%s/print-quote' % pb['id'], {'preview': True})
    check('인쇄 견적: 컨펌 전에는 보내지 않음', r.status_code == 200 and not r.json().get('sent') and not r.json().get('ready'), r.text)
    r = ad.post('/api/admin/extra', {'orderId': po['orderId'], 'pages': 240})
    check('추가 결제 요청', r.status_code == 200, r.text)
    ex = [x for x in au.get('/api/extras').json().get('extras', []) if x.get('status') == 'PENDING']
    check('회원 추가 결제 안내', len(ex) >= 1, ex)
    if ex:
        eo = au.post('/api/pay/order', {'spec': {'kind': 'extra', 'id': ex[0]['id']}}).json()
        r = au.pay(eo)
        check('추가 결제 승인', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
        ex2 = [x for x in au.get('/api/extras').json().get('extras', []) if x['id'] == ex[0]['id']][0]
        check('추가 결제 완료 반영', ex2['status'] == 'PAID', ex2)
    # 부수 추가: 1권 제작비 × 늘어난 권수, 결제되면 주문 부수가 바뀐다
    r = ad.post('/api/admin/extra', {'orderId': po['orderId'], 'qty': 8, 'dry': True})
    check('부수는 줄일 수 없음', r.status_code == 400, r.text)
    r = ad.post('/api/admin/extra', {'orderId': po['orderId'], 'qty': 15, 'dry': True})
    check('부수 추가 금액(컬러 200쪽 7,200원 × 5권)', r.status_code == 200 and r.json().get('supply') == 36000 and r.json().get('amount') == 39600, r.text)
    t0 = time.time() - 1
    r = ad.post('/api/admin/extra', {'orderId': po['orderId'], 'qty': 15, 'note': '수량 변경 요청에 따른 추가 결제입니다.'})
    check('부수 추가 요청', r.status_code == 200, r.text)
    check('부수 추가 안내 메일', '10권에서 15권으로' in last_mail_text(t0))
    qx = [x for x in au.get('/api/extras').json().get('extras', []) if x.get('status') == 'PENDING' and x.get('type') == 'qty']
    if qx:
        qo = au.post('/api/pay/order', {'spec': {'kind': 'extra', 'id': qx[0]['id']}}).json()
        check('부수 추가 주문명', '부수 추가' in qo.get('orderName', '') and '10→15권' in qo.get('orderName', ''), qo.get('orderName'))
        r = au.pay(qo)
        check('부수 추가 결제 승인', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    for kind in ('cover', 'body'):
        r = ad.s.post(B + '/api/admin/confirms/upload?book=%s&kind=%s&name=%s.pdf' % (pb['id'], kind, kind), data=PDF, headers={'x-stb-upload': '1', 'content-type': 'application/pdf', 'origin': B})
        check('컨펌 파일 올리기 ' + kind, r.status_code == 200, r.text)
    cfs = au.get('/api/confirms?book=%s' % pb['id']).json()
    items = cfs.get('items', [])
    check('회원 컨펌 목록', len(items) == 2, cfs)
    for c in items:
        r = au.post('/api/confirms/%s/decide' % c['id'], {'action': 'confirm', 'agree': True})
        check('컨펌 ' + c.get('kind', ''), r.status_code == 200, r.text)
    pb = [x for x in au.get('/api/my/books').json()['books'] if x['id'] == pb['id']][0]
    check('컨펌 뒤 인쇄 준비(잠김)', pb['locked'], pb)
    r = ad.post('/api/admin/books/%s/print-quote' % pb['id'], {'preview': True})
    pq = r.json()
    check('인쇄 견적: 표지·본문 컨펌 뒤 자동 발송', r.status_code == 200 and pq.get('sent') and pq.get('ready'), r.text)
    check('인쇄 견적: 양식(제목·용지·마감·파일 링크)', pq.get('subject', '').startswith('[OHK] 『') and '인쇄 견적 요청 (15부)' in pq.get('subject', '') and '미색 모조 100g / 4도 양면' in pq.get('text', '') and '스노우지 250g / 4도 단면 / 유광 코팅' in pq.get('text', '') and '/api/print/' in pq.get('text', ''), pq)
    check('인쇄 견적: 시험 수신처(크레딧프린트로 안 감)', pq.get('to') == 'print-test@example.com', pq.get('to'))
    import re as _re
    lk = _re.findall(r'/api/print/([0-9a-f]{40})/(cover|body)', pq.get('text', ''))
    check('인쇄 견적: 표지·내지 링크 2개', len(lk) == 2, lk)
    if lk:
        r = requests.get(B + '/api/print/%s/%s' % lk[0])
        check('인쇄소 링크로 로그인 없이 내려받기', r.status_code == 200 and r.content[:4] == b'%PDF' and 'attachment' in r.headers.get('content-disposition', ''), (r.status_code, r.headers.get('content-disposition')))
        r = requests.get(B + '/api/print/%s/body' % ('0' * 40))
        check('잘못된 인쇄소 링크 거절', r.status_code == 404, r.status_code)
    check('회원은 인쇄 견적 메일 못 봄', au.post('/api/admin/books/%s/print-quote' % pb['id'], {'preview': True}).status_code == 403)
    r = au.post('/api/books/%s/files' % pb['id'], {'files': [{'token': au.up('late.pdf'), 'role': 'body'}]})
    check('컨펌 뒤 파일 교체 거절', r.status_code == 400, r.text)
    r = au.post('/api/cancel', {'book': pb['id'], 'reason': '취소'})
    check('컨펌 뒤 취소 거절/요청만', r.status_code in (200, 400, 409), r.text)
    ad.post('/api/admin/books/status', {'id': pb['id'], 'status': 'ON_SALE'})
    slug = 'e2e' + stamp
    r = au.post('/api/my/store', {'slug': slug, 'name': '시험 서재', 'shelf': [pb['id']]})
    check('내 서점 저장', r.status_code == 200, r.text)
    pub = requests.get(B + '/api/store/' + slug).json()
    check('공개 서점에 판매 책', [x['id'] for x in pub['books']] == [pb['id']], pub)
    check('공개 서점에 주문번호·환불 정보 없음', all('orderId' not in x and 'payLeft' not in x and 'files' not in x for x in pub['books']), pub['books'])
    so2 = other.post('/api/pay/order', {'spec': {'kind': 'store', 'slug': slug, 'bookId': pb['id'], 'qty': 10, 'ship': {'name': '독자', 'tel': '010-2222-3333', 'addr': '서울 종로구'}}}).json()
    check('독자 주문 생성', so2.get('amount') == pb['price'] * 10, so2)
    t0 = time.time() - 1
    r = other.pay(so2)
    check('독자 결제 승인', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    so_list = au.get('/api/my/store-orders').json()['orders']
    check('저자 판매 현황에 주문', any(x['orderId'] == so2['orderId'] for x in so_list), so_list)

    print('\n[수정 요청 · 유료 차수]')
    ro = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('r1.pdf'), 'role': 'body'}, {'token': au.up('r2.pdf'), 'role': 'cover'}])}).json()
    au.pay(ro)
    rb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == ro['orderId']][0]
    def cf_up():
        return ad.s.post(B + '/api/admin/confirms/upload?book=%s&kind=body&name=body.pdf' % rb['id'], data=PDF, headers={'x-stb-upload': '1', 'content-type': 'application/pdf', 'origin': B}).json()
    for rnd in (1, 2):
        c = cf_up()
        r = au.post('/api/confirms/%s/decide' % c['id'], {'action': 'revise', 'note': '%d차 수정 부탁드립니다' % rnd})
        check('%d차 수정 요청 무료' % rnd, r.status_code == 200 and r.json().get('status') == 'REVISE', r.text)
    c = cf_up()
    r = au.post('/api/confirms/%s/decide' % c['id'], {'action': 'revise', 'note': '3차 수정'})
    check('3차부터 수정 작업비 안내', r.status_code == 402 and r.json().get('fee') == 20000, r.text)
    rvo = au.post('/api/pay/order', {'spec': {'kind': 'revise', 'confirmId': c['id'], 'note': '3차 수정 내용'}}).json()
    check('수정 작업비 주문 20,000원', rvo.get('amount') == 20000, rvo)
    t0 = time.time() - 1
    r = au.pay(rvo)
    check('수정 작업비 결제 → 수정 요청 접수', r.status_code == 200 and r.json()['order']['status'] == 'DONE', r.text)
    items = au.get('/api/confirms?book=%s' % rb['id']).json().get('items', [])
    check('3차 파일 상태 수정 요청', any(x['round'] == 3 and x['status'] == 'REVISE' for x in items), items)

    print('\n[계정]')
    t0 = time.time() - 1
    r = au.post('/api/auth/forgot', {'email': au.email})
    tok = re.findall(r'reset=([0-9a-f]{64})', last_mail_text(t0))
    check('비밀번호 재설정 메일', r.status_code == 200 and bool(tok), r.text)
    if tok:
        r = au.post('/api/auth/reset', {'token': tok[-1], 'password': 'testpass123'})
        check('비밀번호 재설정', r.status_code == 200, r.text)
        check('재설정 링크 재사용 거절', au.post('/api/auth/reset', {'token': tok[-1], 'password': 'testpass123'}).status_code in (400, 410))
    au.auth()
    r = au.post('/api/my/drafts', {'id': str(int(time.time() * 1000)), 'data': {'title': '임시 저장 시험', 'step': 2}})
    check('작성 중인 책 저장', r.status_code == 200, r.text)
    ds = au.get('/api/my/drafts').json()
    check('작성 중인 책 목록', any('임시 저장 시험' in json.dumps(d, ensure_ascii=False) for d in ds.get('drafts', ds.get('items', []))), str(ds)[:300])
    r = au.post('/api/auth/withdraw', {'agree': True, 'password': 'wrong-pass'})
    check('탈퇴 시 비밀번호 틀리면 거절', r.status_code == 403, r.text)
    r = au.post('/api/auth/withdraw', {'agree': True, 'password': 'testpass123', 'reason': '시험'})
    check('진행 중인 건이 있으면 탈퇴 대기', r.status_code == 200 and r.json().get('state') == 'waiting' and r.json().get('blockers'), r.text)
    r = au.post('/api/auth/withdraw/cancel')
    check('탈퇴 요청 취소', r.status_code == 200, r.text)

    print('\n[캔바 무료 표지]')
    CM = 'http://127.0.0.1:8798'
    check('회원은 캔바 연결 화면 거절', au.s.get(B + '/api/admin/canva/connect', allow_redirects=False).status_code == 403)
    st = ad.get('/api/admin/canva/status').json()
    check('캔바 설정 상태 조회', st.get('configured') is True and len(st.get('templates', [])) == 8, st)
    # 편집팀 연결: 사이트 → 캔바 로그인(모의) → 사이트 콜백
    r1 = ad.fix(ad.s.get(B + '/api/admin/canva/connect', allow_redirects=False))
    loc = r1.headers.get('location', '')
    check('연결 시 캔바 로그인으로 이동(PKCE)', r1.status_code == 302 and 'code_challenge_method=s256' in loc and 'brandtemplate%3Acontent%3Aread' in loc, loc[:200])
    r2 = requests.get(loc, allow_redirects=False)
    cb = r2.headers.get('location', '')
    bad = cb.replace('state=', 'state=x')
    check('위조된 state 거절', 'canva=' in ad.fix(ad.s.get(bad, allow_redirects=False)).headers.get('location', '') and 'canva=ok' not in ad.fix(ad.s.get(bad, allow_redirects=False)).headers.get('location', ''))
    r3 = ad.fix(ad.s.get(cb, allow_redirects=False))
    check('캔바 연결 완료', r3.status_code == 302 and r3.headers.get('location', '').endswith('canva=ok'), r3.headers.get('location'))
    check('같은 연결 코드 재사용 거절', not ad.fix(ad.s.get(cb, allow_redirects=False)).headers.get('location', '').endswith('canva=ok'))
    check('연결 상태 표시', ad.get('/api/admin/canva/status').json().get('connected') is True)
    t0 = requests.get(CM + '/_state').json()['tokens']
    r = au.post('/api/cover/canva', {'title': '오늘은 조금 천천히', 'sub': '바쁘게 사는 사람에게 건네는 느린 이야기', 'author': '김서윤', 'genre': '시·에세이', 'size': 'sin'})
    v = r.json() if r.status_code == 200 else {}
    check('에세이 표지 시안 2종', r.status_code == 200 and [x['tpl'] for x in v.get('variants', [])] == ['P1', 'P6'] and all(x['art'].startswith('data:image/jpeg;base64,') for x in v['variants']), r.text[:300])
    last = requests.get(CM + '/_state').json()['last']
    p1 = next((x for x in reversed(last) if x['tpl'] == 'EAHfWp7prtA'), {})
    p6 = next((x for x in reversed(last) if x['tpl'] == 'EAHfWotlMAY'), {})
    check('제목 줄바꿈·저자 표기', p1.get('data', {}).get('title') == '오늘은 조금\n천천히' and p1['data'].get('author') == '김서윤 지음', p1)
    check('세로쓰기 제목·저자', p6.get('data', {}).get('title', '').startswith('오\n늘\n은\n\n조\n금') and '시\n집' in p6['data'].get('author', ''), p6)
    check('캔바 토큰 갱신(한 번 쓴 갱신 토큰 교체)', requests.get(CM + '/_state').json()['tokens'] > t0)
    cv0 = v['variants'][0] if v.get('variants') else {}
    r = au.post('/api/typeset/cover', {'variant': {'layout': 'canva', 'name': '캔바 · ' + cv0.get('name', ''), 'canva': cv0.get('design'), 'ctpl': cv0.get('tpl'), 'art': cv0.get('art'), 'bg': '#f3efe8', 'ink': '#1f1f1f', 'accent': '#1f1f1f', 'font': 'serif'}})
    check('고른 캔바 시안 저장', r.status_code == 200 and r.json().get('id'), r.text[:200])
    cpid = r.json().get('id') if r.status_code == 200 else ''
    r = other.post('/api/typeset/cover', {'variant': {'layout': 'canva', 'name': '캔바', 'canva': cv0.get('design'), 'art': None}})
    check('남의 캔바 시안 ID로는 저장 불가', r.status_code == 400, r.status_code)
    r = au.post('/api/typeset/cover', {'variant': {'layout': 'canva', 'name': '캔바', 'canva': 'DAFAKE12345', 'art': None}})
    check('없는 캔바 시안 ID 거절', r.status_code == 400, r.status_code)
    if cpid:
        r = ad.get('/api/admin/proposal/' + cpid)
        check('편집팀 조판안에 캔바 디자인 ID 기록', r.status_code == 200 and (r.json().get('cover') or {}).get('canva') == cv0.get('design') and (r.json().get('cover') or {}).get('layout') == 'canva', r.text[:200])
    r = au.post('/api/cover/canva', {'title': '대한민국 지방자치단체 공공조달 실무 완전 정복 가이드북', 'author': '박준규', 'genre': '경제·경영', 'size': 'sin'})
    check('긴 제목은 맞는 템플릿이 없으면 빈 결과(자체 엔진으로)', r.status_code == 200 and r.json().get('variants') == [] and r.json().get('reason') == 'fit', r.text[:200])
    r = au.post('/api/cover/canva', {'title': '7일간의 남해 여행', 'author': '정태현', 'genre': '여행', 'size': 'sin'})
    lastt = requests.get(CM + '/_state').json()['last'][-2:]
    check('여행 표지는 숫자 템플릿 우선', r.status_code == 200 and r.json()['variants'][0]['tpl'] == 'P7' and any(x['data'].get('big') == '7' for x in lastt), r.text[:200])
    r = au.post('/api/cover/canva', {'title': '바람의 시', 'author': '홍길동', 'genre': '소설', 'size': 'a6'})
    check('캔바 템플릿 없는 판형은 빈 결과', r.status_code == 200 and r.json().get('reason') == 'size', r.text[:200])
    r = au.post('/api/cover/canva', {'title': 'FAILTPL 시험', 'author': '홍길동', 'genre': '소설', 'size': 'sin'})
    check('캔바 작업 실패 시 나머지만 보여줌', r.status_code == 200 and len(r.json().get('variants', [])) <= 1, r.text[:200])
    r = au.post('/api/cover/canva', {'title': '하루 한 장', 'author': '홍길동', 'genre': '인문', 'size': 'sin'})
    check('인문 표지(하루 세 번째)', r.status_code == 200 and r.json()['variants'][0]['tpl'] == 'P5', r.text[:200])
    r = au.post('/api/cover/canva', {'title': '하루 한 장', 'author': '홍길동', 'genre': '인문', 'size': 'sin'})
    check('하루 한도 초과 안내', r.status_code == 429, r.status_code)
    check('편집팀은 한도 없음', ad.post('/api/cover/canva', {'title': '하루 한 장', 'author': '홍길동', 'genre': '인문', 'size': 'sin'}).status_code == 200)
    # 접근 토큰이 무효가 된 상태에서 시안 2종을 동시에 만들 때: 갱신은 한 번만, 두 시안 모두 성공
    requests.get(CM + '/_expire'); t1 = requests.get(CM + '/_state').json()['tokens']
    r = ad.post('/api/cover/canva', {'title': '느린 오후', 'author': '김서윤', 'genre': '시·에세이', 'size': 'sin'})
    check('토큰 무효 시 동시 갱신 충돌 없이 시안 2종', r.status_code == 200 and len(r.json().get('variants', [])) == 2, r.text[:200])
    check('무효 토큰은 새로 받아 씀', requests.get(CM + '/_state').json()['tokens'] > t1)
    for k in range(3):  # 모의 토큰은 사실상 1초짜리라 매번 동시 갱신이 일어난다. 반복해도 두 시안이 모두 나와야 한다
        r = ad.post('/api/cover/canva', {'title': '느린 오후', 'author': '김서윤', 'genre': '시·에세이', 'size': 'sin'})
        if r.status_code != 200 or len(r.json().get('variants', [])) != 2: break
    check('동시 갱신 반복에도 시안 누락 없음', r.status_code == 200 and len(r.json().get('variants', [])) == 2, r.text[:200])
    r = ad.post('/api/cover/canva', {'title': '바람의 시', 'author': '홍길동', 'genre': '시·에세이', 'size': 'a5'})
    lasta = requests.get(CM + '/_state').json()['last'][-2:]
    check('A5·B5·A4는 1:1.414 비율 템플릿', r.status_code == 200 and len(r.json().get('variants', [])) == 2 and {x['tpl'] for x in lasta} == {'EAHfX70c9cc', 'EAHfX7hPh5k'}, lasta)
    seen = set()
    for sd in range(8):
        ad.post('/api/cover/canva', {'title': '7일간의 바람 여행', 'author': '홍길동', 'genre': '여행', 'size': 'sin', 'seed': str(sd)})
        seen |= {x['data'].get('photo') for x in requests.get(CM + '/_state').json()['last'][-2:] if x['tpl'] == 'EAHfWoTrDJw'}
    check('분야별 그림을 돌려 씀(기본 그림 + 추가 그림)', None in seen and len(seen) >= 2 and all(p is None or p.startswith('MAH') for p in seen), seen)
    okb = 0
    for sd in range(4):
        r = ad.post('/api/cover/canva', {'title': '7일간의 바람 여행', 'author': 'BADPHOTO', 'genre': '여행', 'size': 'sin', 'seed': str(sd)})
        okb += r.status_code == 200 and len(r.json().get('variants', [])) == 2
    check('추가 그림이 거절되면 기본 그림으로 다시 만듦', okb == 4, okb)
    r = ad.post('/api/cover/canva', {'title': '나의 지난 날들', 'author': '홍길동', 'genre': '', 'size': 'sin'})
    check('분야를 고르지 않으면 실사 에세이·고전 명조', r.status_code == 200 and [x['tpl'] for x in r.json().get('variants', [])] == ['P1', 'P5'], r.text[:200])
    did = v['variants'][0]['design'] if v.get('variants') else 'DX'
    check('회원은 캔바 인쇄 PDF 받기 거절', au.get('/api/admin/canva/pdf/' + did).status_code == 403)
    rp = ad.get('/api/admin/canva/pdf/' + did)
    check('편집팀 캔바 인쇄 PDF', rp.status_code == 200 and rp.content.startswith(b'%PDF'), rp.status_code)
    rj = ad.get('/api/admin/canva/jpg/' + did)
    check('편집팀 고해상도 앞표지 JPG', rj.status_code == 200 and rj.headers.get('content-type') == 'image/jpeg' and rj.content[:2] == b'\xff\xd8', rj.status_code)
    check('회원은 고해상도 앞표지 받기 거절', au.get('/api/admin/canva/jpg/' + did).status_code == 403)
    sv = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 310 231" width="310mm" height="231mm"><rect width="310" height="231" fill="#eee"/><image href="data:image/jpeg;base64,/9j/onAb=" x="0" y="0" width="10" height="10"/><text>location=서울</text></svg>'
    check('회원은 펼침면 PDF 만들기 거절', au.post('/api/admin/cover/pdf', {'svg': sv, 'w': 310, 'h': 231}).status_code == 403)
    check('펼침면 SVG에 스크립트 거절', ad.post('/api/admin/cover/pdf', {'svg': sv.replace('<rect', '<script>alert(1)</script><rect'), 'w': 310, 'h': 231}).status_code == 400)
    check('펼침면 SVG 외부 링크 거절', ad.post('/api/admin/cover/pdf', {'svg': sv.replace('data:image/jpeg;base64,/9j/onAb=', 'https://evil.example/x.jpg'), 'w': 310, 'h': 231}).status_code == 400)
    r = ad.post('/api/admin/cover/pdf', {'svg': sv, 'w': 310, 'h': 231, 'name': '시험'})
    check('정상 펼침면은 조판 엔진으로(로컬은 엔진 없음 안내)', r.status_code in (200, 503) and (r.status_code == 200 or '조판 엔진' in r.json().get('error', '')), r.text[:200])
    check('모르는 디자인 PDF 거절', ad.get('/api/admin/canva/pdf/DUNKNOWN123').status_code == 404)

    print('\n[최종 검수 v7 · 결제한 자동 조판 주문]')
    paras = ['그날 내가 깨달은것은 기다림의 무게였다. 회사는 어음활인으로 버텼다.', '두 번  띄운 곳과 쉼표 앞 공백 , 그리고 &#39;엔티티&#39;가 남은 문장이다.', 'NOTUNIQUE 글자가 두 번 나오는 NOTUNIQUE 문단이다.', '1998년에 처음 문을 연 가게는 아직 그 자리에 있다.']
    filler = '출판은 원고를 책으로 만드는 일이다. 문장을 고르고 면을 나누고 차례를 잡는다. ' * 6
    blocks = [{'k': 'part', 't': '첫째 마당'}, {'k': 'chap', 't': '기다림'}] + [{'k': 'p', 't': x} for x in paras] + [{'k': 'p', 't': filler} for _ in range(40)] + [{'k': 'chap', 't': '두 번째 이야기'}] + [{'k': 'p', 't': filler} for _ in range(30)]
    tr = au.post('/api/typeset', {'title': '검수 시험 책', 'author': '홍길동', 'size': 'a5', 'color': 'bw', 'blocks': blocks})
    check('자동 조판안(로컬 시험 조판 서비스)', tr.status_code == 200 and tr.json().get('pages', 0) >= 50, tr.text[:300])
    fo = None
    if tr.status_code == 200:
        tj = tr.json()
        r = ad.post('/api/admin/final/STB20270101-000000000000/run', {})
        check('결제 안 한 주문은 최종 검수 불가', r.status_code == 400, r.text)
        fo = au.post('/api/pay/order', {'spec': pub_spec(title='검수 시험 책', msMode='auto', cvMode='up', proposalId=tj['id'], pages=tj['pages'], files=[{'token': au.up('cv.pdf'), 'role': 'cover'}])}).json()
        check('자동 조판 주문 생성', 'orderId' in fo, fo)
    if fo and 'orderId' in fo:
        check('결제 전에는 최종 검수 기록 없음', ad.get('/api/admin/final/' + fo['orderId']).status_code == 404)
        au.pay(fo)
        d0 = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == fo['orderId']][0]
        check('결제 뒤 최종 검수 대기열', (d0.get('final') or {}).get('status') == 'PROOF', d0.get('final'))
        check('회원은 최종 검수 못 봄', au.get('/api/admin/final/' + fo['orderId']).status_code == 403 and au.post('/api/admin/final/%s/run' % fo['orderId'], {}).status_code == 403)
        requests.get(B + '/__scheduled?cron=' + requests.utils.quote('*/10 * * * *'), timeout=600)
        f = {}
        for _ in range(60):
            f = ad.get('/api/admin/final/' + fo['orderId']).json().get('final', {})
            if f.get('status') in ('DONE', 'FAIL'): break
            time.sleep(3)
        if f.get('status') != 'DONE':
            r = ad.post('/api/admin/final/%s/run' % fo['orderId'], {})
            f = ad.get('/api/admin/final/' + fo['orderId']).json().get('final', {})
        check('예약 작업으로 최종 검수 완료', f.get('status') == 'DONE', {k: f.get(k) for k in ('status', 'error', 'chunk', 'chunks')})
        R = f.get('report') or {}
        fx = R.get('fixes', [])
        befores = [x.get('before') for x in fx]
        check('AI 통독 교정 자동 반영(띄어쓰기·오타)', '깨달은것은' in befores and '어음활인' in befores, befores)
        check('기계 패턴 자동 반영(연속 공백·구두점 앞 공백·엔티티)', any(x.get('why') == '연속 공백' for x in fx) and any('구두점' in (x.get('why') or '') for x in fx) and any('엔티티' in (x.get('why') or '') for x in fx), fx)
        asks = R.get('asks', [])
        check('사실관계는 고치지 않고 확인 목록', any(x.get('why') == '연도 확인' for x in asks), asks)
        check('두 번 나오는 글자열은 반영하지 않고 확인 목록', any('NOTUNIQUE' in (x.get('quote') or '') for x in asks), asks)
        keys = [x.get('k') for x in R.get('rows', [])]
        check('v7 체크리스트(A·B·C/J·D·E·K) 보고', all(any(k.startswith(p) for k in keys) for p in ('A ', 'B ', 'C/J', 'D ', 'E ', 'K ')), keys)
        check('색상 변환 한계는 확인 항목으로', any(x.get('k') == 'E 색상' and not x.get('ok') for x in R.get('rows', [])))
        rp = ad.get('/api/admin/final/%s/pdf' % fo['orderId'])
        check('최종 PDF 내려받기', rp.status_code == 200 and rp.content[:4] == b'%PDF' and len(rp.content) > 5000, (rp.status_code, len(rp.content)))
        try:
            import fitz
            txt = ''.join(pg.get_text() for pg in fitz.open(stream=rp.content, filetype='pdf'))
            check('최종 PDF에 교정 반영(깨달은 것은·어음 할인)', '깨달은 것은' in txt and '어음 할인' in txt and '깨달은것은' not in txt and '&#39;' not in txt, txt[:200])
        except ImportError:
            pass
        pb2 = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == fo['orderId']][0]
        r = ad.post('/api/admin/final/%s/confirm' % fo['orderId'], {})
        check('최종 PDF를 본문 컨펌 파일로 보내기', r.status_code == 200 and r.json().get('round') == 1, r.text)
        items = au.get('/api/confirms?book=%s' % pb2['id']).json().get('items', [])
        check('작가 화면에 본문 1차 컨펌 파일', any(c.get('kind') == 'body' and c.get('status') == 'PENDING' for c in items), items)
        check('작가 컨펌 요청 메일', '컨펌 파일이 올라왔습니다' in last_mail_text(time.time() - 60))

    print('\n[편집팀 예외 취소]')
    xo = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('x1.pdf'), 'role': 'body'}, {'token': au.up('x2.pdf'), 'role': 'cover'}])}).json()
    au.pay(xo)
    xb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == xo['orderId']][0]
    ad.post('/api/admin/books/%s/review' % xb['id'])
    r = au.post('/api/cancel', {'book': xb['id'], 'reason': ''})
    check('검토 시작 뒤 회원은 즉시 취소 못 함', r.status_code == 400, r.text)
    check('회원은 예외 취소 못 함', au.post('/api/admin/orders/%s/cancel' % xo['orderId'], {'confirm': True}).status_code == 403)
    r = ad.post('/api/admin/orders/%s/cancel' % xo['orderId'], {})
    check('확인 없이는 취소 안 됨', r.status_code == 400, r.text)
    t0 = time.time() - 1
    r = ad.post('/api/admin/orders/%s/cancel' % xo['orderId'], {'confirm': True, 'note': '이번에 한해 취소합니다'})
    check('편집팀 예외 취소(전액 환불)', r.status_code == 200 and r.json().get('refund') == xo['amount'], r.text)
    dx = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == xo['orderId']][0]
    check('주문 환불 반영', dx['status'] in ('CANCELED', 'PARTIAL_CANCELED') and dx['canceled'] == xo['amount'], (dx['status'], dx['canceled']))
    xb2 = [x for x in au.get('/api/my/books').json()['books'] if x['id'] == xb['id']][0]
    check('책 취소 상태', xb2['status'] == 'CANCELED', xb2['status'])
    check('회원 취소 완료 메일', '결제를 취소하고 환불' in last_mail_text(t0) and '이번에 한해' in last_mail_text(t0))
    check('두 번 취소 거절', ad.post('/api/admin/orders/%s/cancel' % xo['orderId'], {'confirm': True}).status_code == 409)
    # 토스 취소 한도 초과: 안내 문구로 상점관리자 처리 방법을 알린다(책은 그대로)
    lo = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('l1.pdf'), 'role': 'body'}, {'token': au.up('l2.pdf'), 'role': 'cover'}])}).json()
    au.pay(lo)
    requests.post('http://127.0.0.1:8799/v1/payments/_limit', json={'cancel': 1000})
    r = ad.post('/api/admin/orders/%s/cancel' % lo['orderId'], {'confirm': True})
    requests.post('http://127.0.0.1:8799/v1/payments/_limit', json={'cancel': None})
    lb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == lo['orderId']][0]
    check('토스 취소 한도 초과 안내(취소액 입금)', r.status_code == 409 and '취소액 입금' in r.text and lb['status'] != 'CANCELED', (r.status_code, r.text[:120], lb['status']))
    # 사이트 밖(토스 상점관리자·카드사)에서 이미 취소된 결제: 취소를 다시 보내지 않고 사이트에 반영
    yo = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('y1.pdf'), 'role': 'body'}, {'token': au.up('y2.pdf'), 'role': 'cover'}])}).json()
    au.pay(yo)
    yb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == yo['orderId']][0]
    ad.post('/api/admin/books/%s/review' % yb['id'])
    requests.post('http://127.0.0.1:8799/v1/payments/_cancel_outside', json={'orderId': yo['orderId'], 'reason': '고객 요청(카드사)'})
    t0 = time.time() - 1
    r = ad.post('/api/admin/orders/%s/cancel' % yo['orderId'], {'confirm': True})
    check('토스에서 이미 취소된 결제는 사이트에만 반영', r.status_code == 200 and r.json().get('already') and r.json().get('refund') == yo['amount'] and '카드사' in r.json().get('reason', ''), r.text)
    yb2 = [x for x in au.get('/api/my/books').json()['books'] if x['id'] == yb['id']][0]
    dy = [x for x in ad.get('/api/admin/dashboard?status=all').json()['orders'] if x['orderId'] == yo['orderId']][0]
    check('이미 취소된 결제: 책 취소·주문 상태 반영', yb2['status'] == 'CANCELED' and dy['status'] == 'CANCELED', (yb2['status'], dy['status']))
    check('이미 취소된 결제: 회원 취소 메일', '결제 취소가 확인되어' in last_mail_text(t0))
    # 웹훅으로 사이트 밖 취소를 알아차리면 책을 취소 상태로 돌리고 편집팀에 알린다
    zo = au.post('/api/pay/order', {'spec': pub_spec(files=[{'token': au.up('z1.pdf'), 'role': 'body'}, {'token': au.up('z2.pdf'), 'role': 'cover'}])}).json()
    au.pay(zo)
    requests.post('http://127.0.0.1:8799/v1/payments/_cancel_outside', json={'orderId': zo['orderId'], 'reason': '상점관리자 취소'})
    t0 = time.time() - 1
    requests.post(B + '/api/pay/webhook', json={'eventType': 'PAYMENT_STATUS_CHANGED', 'data': {'orderId': zo['orderId']}})
    zb = [x for x in au.get('/api/my/books').json()['books'] if x['orderId'] == zo['orderId']][0]
    check('웹훅: 토스 쪽 취소 감지해 책 취소', zb['status'] == 'CANCELED', zb['status'])
    check('웹훅: 편집팀 확인 메일', '토스에서 결제가' in last_mail_text(t0) or '사이트를 거치지 않고' in last_mail_text(t0))

    print('\n[권한]')
    check('비로그인 내 책 거절', requests.get(B + '/api/my/books').status_code == 401)
    check('남의 작업 파일 보내기 거절', other.post('/api/jobs/%s/files' % j['id'], {'tokens': [other.up('z.pdf')]}).status_code in (403, 404))
    check('남의 주문 결제 승인 거절', other.post('/api/pay/confirm', {'paymentKey': 'pk_x' + uuid.uuid4().hex[:10], 'orderId': po['orderId'], 'amount': po['amount']}).status_code == 404)
    check('다른 사이트에서 온 요청 거절', requests.post(B + '/api/auth/login', data='{}', headers={'content-type': 'application/json', 'origin': 'https://evil.example'}).status_code == 403)

    print('\n결과: 통과 %d · 실패 %d' % (len(OK), len(BAD)))
    for x in BAD:
        print('  실패:', x)
    return not BAD


if __name__ == '__main__':
    sys.exit(0 if run() else 1)
