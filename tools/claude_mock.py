"""로컬 시험용 Claude 메시지 API 모의 서버 (최종 검수 AI 통독 시험 전용, 실서버와 무관).
.dev.vars 에 PROOF_API_KEY=test · PROOF_BASE=http://127.0.0.1:8797 을 두면 worker의 최종 검수 교정만 이 서버로 보낸다.
원고 조각에서 정해 둔 오타를 찾아 fixes로, '1998년'이 든 문단은 asks로 돌려준다. 'NOTUNIQUE'가 든 문단에는 두 번 나오는 글자열을 fixes로 준다(반영 거절 시험).
GET /_state 로 받은 요청 수를 본다"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8797
ST = {'n': 0, 'systems': []}
TYPO = [('깨달은것은', '깨달은 것은', '의존 명사 띄어쓰기'), ('어음활인', '어음 할인', '오타'), ('내딛을', '내디딜', '표준어')]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, code, o):
        b = json.dumps(o, ensure_ascii=False).encode(); self.send_response(code); self.send_header('content-type', 'application/json'); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self._j(200, ST)
    def do_POST(self):
        n = int(self.headers.get('content-length') or 0); req = json.loads(self.rfile.read(n) or b'{}')
        if self.headers.get('x-api-key') != 'test': return self._j(401, {'error': {'message': 'bad key'}})
        ST['n'] += 1; ST['systems'].append(req.get('system', '')[:40])
        text = req['messages'][0]['content']; fixes, asks = [], []
        for m in re.finditer(r'^\[(\d+)\] (.*)$', text, re.M):
            b, t = int(m.group(1)), m.group(2)
            for a, r, why in TYPO:
                if a in t: fixes.append({'b': b, 'find': a, 'replace': r, 'why': why})
            if 'NOTUNIQUE' in t: fixes.append({'b': b, 'find': 'NOTUNIQUE', 'replace': 'X', 'why': '시험'})
            if '1998년' in t: asks.append({'b': b, 'quote': '1998년', 'suggest': '', 'why': '연도 확인'})
        out = '설명 없이 출력합니다.\n' + json.dumps({'fixes': fixes, 'asks': asks}, ensure_ascii=False)
        self._j(200, {'content': [{'type': 'text', 'text': out}]})
HTTPServer(('127.0.0.1', PORT), H).serve_forever()
