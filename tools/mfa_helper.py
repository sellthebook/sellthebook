"""시험용: 관리자 2단계 인증(TOTP)을 통과시킨다. 로컬 시험 서버 전용.
처음이면 등록하고 비밀 키를 /tmp/stb_mfa.json에 남겨, 다른 시험 스크립트가 같은 키로 인증한다.
같은 30초 칸의 숫자는 한 번만 쓸 수 있어서, 마지막으로 쓴 칸 다음 칸 숫자를 쓰고 필요하면 기다린다."""
import base64, hashlib, hmac, json, os, struct, time

F = '/tmp/stb_mfa.json'


def totp(secret, step):
    key = base64.b32decode(secret + '=' * (-len(secret) % 8))
    h = hmac.new(key, struct.pack('>Q', step), hashlib.sha1).digest()
    o = h[19] & 15
    return '%06d' % ((struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 1000000)


def _load():
    try:
        return json.load(open(F))
    except Exception:
        return {}


def _save(d):
    json.dump(d, open(F, 'w'))


def next_code(email):
    d = _load(); e = d[email]
    st = max(int(time.time() // 30) - 1, e.get('last', 0) + 1)
    while st > int(time.time() // 30) + 1:
        time.sleep(2)
    e['last'] = st; _save(d)
    return totp(e['secret'], st)


def pass_mfa(post, email):
    """post(path, body) -> (status, json). 등록이 안 되어 있으면 등록, 되어 있으면 인증."""
    st, j = post('/api/auth/mfa/setup', {})
    d = _load()
    if st == 200:
        d[email] = {'secret': j['secret'], 'last': 0}; _save(d)
        st2, j2 = post('/api/auth/mfa/enable', {'code': next_code(email)})
        assert st2 == 200, (st2, j2)
        d = _load(); d[email]['recovery'] = j2['recovery']; _save(d)
        return j2
    assert st == 409 and email in d, ('MFA 비밀 키 없음', st, j)
    st2, j2 = post('/api/auth/mfa/verify', {'code': next_code(email)})
    assert st2 == 200, (st2, j2)
    return j2


def requests_post(sess, base, headers):
    def post(path, body):
        r = sess.post(base + path, data=json.dumps(body), headers=headers)
        for c in sess.cookies:
            c.secure = False
        try:
            return r.status_code, r.json()
        except Exception:
            return r.status_code, {}
    return post


def pw_post(req, base, headers):
    """playwright APIRequestContext(ctx.request)용"""
    def post(path, body):
        r = req.post(base + path, data=json.dumps(body), headers=headers)
        try:
            return r.status, r.json()
        except Exception:
            return r.status, {}
    return post
