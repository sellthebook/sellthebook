"""로컬 시험용 조판 서비스 (최종 검수 재조판 시험 전용). 개발 서버에는 Cloudflare 브라우저 렌더링이 없어서,
worker가 TS_MOCK_URL 로 보낸 조판 요청을 로컬 크로미움(Playwright)으로 public/typeset/render.html에서 그대로 조판해 보고서와 PDF를 돌려준다.
실행: python3 tools/ts_mock.py 8796 (개발 서버 http://127.0.0.1:8787 이 떠 있어야 함)"""
import base64, json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8796
BASE = sys.argv[2] if len(sys.argv) > 2 else 'http://127.0.0.1:8787'
LOCK = threading.Lock()
def render(data, mode, shots=False):
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1400, 'height': 1000})
        pg.goto(BASE + '/typeset/render.html', wait_until='load')
        rep = pg.evaluate('d => window.typeset(d)', {**data, 'mode': mode})
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True) if rep and rep.get('ok') and mode == 'print' else None
        prev = []
        if rep and rep.get('ok') and shots:
            for n in rep.get('keyPages') or []:
                el = pg.query_selector('.pg[data-n="%s"]' % n)
                if el: prev.append({'n': n, 'src': 'data:image/jpeg;base64,' + base64.b64encode(el.screenshot(type='jpeg', quality=60)).decode()})
        b.close()
        return rep, pdf, prev
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get('content-length') or 0); req = json.loads(self.rfile.read(n))
        with LOCK:
            try: rep, pdf, prev = render(req['data'], req.get('mode', 'print'), req.get('shots')); out = {'report': rep, 'previews': prev, 'pdf': base64.b64encode(pdf).decode() if pdf else None}
            except Exception as e: out = {'report': {'ok': False, 'error': str(e)[:300]}, 'pdf': None}
        b = json.dumps(out, ensure_ascii=False).encode(); self.send_response(200); self.send_header('content-type', 'application/json'); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
HTTPServer(('127.0.0.1', PORT), H).serve_forever()
