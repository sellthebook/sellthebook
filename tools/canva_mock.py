"""로컬 시험용 캔바 REST API 모의 서버 (실서버와 무관).
.dev.vars 에 CANVA_API_MOCK=http://127.0.0.1:8798/rest/v1 · CANVA_CLIENT_ID=mockid · CANVA_CLIENT_SECRET=mocksecret 를 두면
worker가 로그인 연결(PKCE)·토큰 갱신·자동 채우기·내보내기를 이 서버로 보낸다. TOSS_API_MOCK 이 있을 때만 worker가 따른다.
- 액세스 토큰은 61초짜리라 worker는 매번 갱신 토큰을 쓴다(한 번 쓴 갱신 토큰은 무효 → 실서비스와 같은 순환 시험)
- 제목에 'FAILTPL' 이 들어가면 그 자동 채우기 작업은 실패로 답한다
- GET /_state 로 마지막 자동 채우기 값·토큰 발급 횟수를 볼 수 있다"""
import base64, hashlib, json, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8798
TEMPLATES = {'EAHfWp7prtA', 'EAHfWotlMAY', 'EAHfWvjXIXw', 'EAHfWmBMIDI', 'EAHfWuw6-0M', 'EAHfWhkRaUc', 'EAHfWoTrDJw', 'EAHfWktAzr0',
             # A5·B5·A4 비율(1:1.414)
             'EAHfX70c9cc', 'EAHfX7hPh5k', 'EAHfX5bg2P4', 'EAHfX7PCiI4', 'EAHfX6w0nRU', 'EAHfX6v7oyc', 'EAHfX85ySf4', 'EAHfX7hY1nM'}
# 그림 칸에 'MBAD'로 시작하는 자산 ID가 오거나 제목에 BADPHOTO가 있으면 그림이 든 요청을 잘못된 자산으로 거절한다
ST = {'codes': {}, 'refresh': set(), 'access': set(), 'n': 0, 'jobs': {}, 'last': [], 'tokens': 0, 'moves': 0}
JPG = b'\xff\xd8\xff\xe0' + b'mock-jpeg' * 8 + b'\xff\xd9'
try:  # 화면 시험용: 실제로 그려지는 표지 크기 JPEG
    import io
    from PIL import Image, ImageDraw
    _im = Image.new('RGB', (574, 850), (236, 229, 216)); ImageDraw.Draw(_im).rectangle((0, 520, 574, 850), fill=(40, 60, 90))
    _b = io.BytesIO(); _im.save(_b, 'JPEG', quality=80); JPG = _b.getvalue()
except Exception:
    pass
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'


def nid(p):
    ST['n'] += 1
    return p + str(ST['n']).zfill(8)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj=None, raw=None, ctype='application/json', loc=None):
        b = raw if raw is not None else json.dumps(obj or {}).encode()
        self.send_response(code)
        if loc:
            self.send_header('location', loc)
        self.send_header('content-type', ctype)
        self.send_header('content-length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def bearer(self):
        a = self.headers.get('authorization') or ''
        return a.startswith('Bearer ') and a[7:] in ST['access']

    def body(self):
        n = int(self.headers.get('content-length') or 0)
        return self.rfile.read(n) if n else b''

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == '/rest/v1/authorize':
            if q.get('code_challenge_method') != 's256' or q.get('response_type') != 'code' or q.get('client_id') != 'mockid':
                return self.send(400, {'error': 'bad authorize'})
            code = nid('code')
            ST['codes'][code] = (q['code_challenge'], q['redirect_uri'])
            return self.send(302, raw=b'', loc=q['redirect_uri'] + '?' + urllib.parse.urlencode({'code': code, 'state': q['state']}))
        if u.path == '/_expire':  # 접근 토큰을 모두 무효로(캔바 쪽 회수 흉내)
            ST['access'].clear()
            return self.send(200, {'ok': True})
        if u.path == '/_state':
            return self.send(200, {'last': ST['last'][-6:], 'tokens': ST['tokens'], 'moves': ST['moves'], 'refresh': len(ST['refresh'])})
        if u.path.startswith('/file/'):
            return self.send(200, raw=PDF if u.path.endswith('.pdf') else JPG, ctype='application/pdf' if u.path.endswith('.pdf') else 'image/jpeg')
        for kind in ('autofills', 'exports'):
            pre = '/rest/v1/%s/' % kind
            if u.path.startswith(pre):
                if not self.bearer():
                    return self.send(401, {'code': 'invalid_access_token'})
                j = ST['jobs'].get(u.path[len(pre):])
                if not j:
                    return self.send(404, {'code': 'not_found'})
                j['polls'] += 1
                return self.send(200, {'job': j['final'] if j['polls'] >= 1 else {'id': j['final']['id'], 'status': 'in_progress'}})
        return self.send(404, {'code': 'not_found'})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        raw = self.body()
        if u.path == '/rest/v1/oauth/token':
            if self.headers.get('authorization') != 'Basic ' + base64.b64encode(b'mockid:mocksecret').decode():
                return self.send(401, {'error': 'invalid_client'})
            f = dict(urllib.parse.parse_qsl(raw.decode()))
            if f.get('grant_type') == 'authorization_code':
                c = ST['codes'].pop(f.get('code', ''), None)
                if not c:
                    return self.send(400, {'error': 'invalid_grant'})
                ch = base64.urlsafe_b64encode(hashlib.sha256(f.get('code_verifier', '').encode()).digest()).decode().rstrip('=')
                if ch != c[0] or f.get('redirect_uri') != c[1]:
                    return self.send(400, {'error': 'invalid_grant', 'error_description': 'pkce'})
            elif f.get('grant_type') == 'refresh_token':
                if f.get('refresh_token') not in ST['refresh']:
                    return self.send(400, {'error': 'invalid_grant'})
                ST['refresh'].discard(f['refresh_token'])
            else:
                return self.send(400, {'error': 'unsupported_grant_type'})
            a, r = nid('acc'), nid('ref')
            ST['access'].add(a); ST['refresh'].add(r); ST['tokens'] += 1
            return self.send(200, {'access_token': a, 'refresh_token': r, 'token_type': 'Bearer', 'expires_in': 61})
        if not self.bearer():
            return self.send(401, {'code': 'invalid_access_token'})
        b = json.loads(raw or b'{}')
        if u.path == '/rest/v1/autofills':
            if b.get('brand_template_id') not in TEMPLATES or 'title' not in (b.get('data') or {}):
                return self.send(400, {'code': 'invalid_field'})
            ph = (b['data'].get('photo') or {})
            if ph and (ph.get('type') != 'image' or str(ph.get('asset_id', '')).startswith('MBAD') or 'BADPHOTO' in json.dumps(b['data'], ensure_ascii=False)):
                return self.send(400, {'code': 'invalid_field', 'message': 'asset not found'})
            ST['last'].append({'tpl': b['brand_template_id'], 'data': {k: (v.get('text') if v.get('type') == 'text' else v.get('asset_id')) for k, v in b['data'].items()}})
            jid = nid('af')
            fail = 'FAILTPL' in json.dumps(b['data'], ensure_ascii=False)
            final = {'id': jid, 'status': 'failed', 'error': {'code': 'autofill_error'}} if fail else {'id': jid, 'status': 'success', 'result': {'type': 'create_design', 'design': {'id': nid('DMOCK')}}}
            ST['jobs'][jid] = {'final': final, 'polls': 0}
            return self.send(200, {'job': {'id': jid, 'status': 'in_progress'}})
        if u.path == '/rest/v1/exports':
            t = (b.get('format') or {}).get('type')
            jid = nid('ex')
            url = 'http://127.0.0.1:%d/file/%s.%s' % (PORT, jid, 'pdf' if t == 'pdf' else 'jpg')
            ST['jobs'][jid] = {'final': {'id': jid, 'status': 'success', 'urls': [url]}, 'polls': 0}
            return self.send(200, {'job': {'id': jid, 'status': 'in_progress'}})
        if u.path == '/rest/v1/folders/move':
            ST['moves'] += 1
            return self.send(200, {})
        return self.send(404, {'code': 'not_found'})


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', PORT), H).serve_forever()
