"""배포 전 URL 검사 — 구글·네이버 로봇이 사이트에서 찾아낼 수 있는 주소가 모두 실제로 열리는지 확인한다.

2026-12 사고: 스크립트 속 서버 통신 경로 문자열 api('/my/store')를 구글이 페이지 주소로 읽어
https://sellthebook.net/my/store 를 404로 보고했다. 링크(href)만 검사하던 기존 점검이 놓친 경로다.

검사 대상 (public/ 아래 모든 .html·.xml·.json·.webmanifest):
  1. href·src·content·action 속성의 사이트 내부 주소
  2. 스크립트·본문 어디든 따옴표로 감싼 '/로 시작하는 경로' 문자열
  3. https://sellthebook.net/... 절대 주소
각 주소가 public/의 실제 파일이나 폴더/index.html로 열리는지 본다.
robots.txt가 막아 둔 /api/, /typeset/ 와 서버가 처리하는 /@서점주소 는 예외.

실패하면 종료 코드 1로 빌드를 멈춘다. 서버 통신 경로는 api('my/store')처럼 앞의 /를 빼고 쓴다.
"""
import os, re, sys
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'public')
SITE = 'sellthebook.net'
ALLOW_PREFIX = ('/api/', '/typeset/', '/@', '/cdn-cgi/')
EXT = ('.html', '.xml', '.json', '.webmanifest')

ATTR = re.compile(r'''\b(?:href|src|content|action|poster|srcset)\s*=\s*(["'])(.*?)\1''', re.I | re.S)
QUOTED = re.compile(r'''(["'`])(/[A-Za-z0-9_\-][A-Za-z0-9_\-./%]*)\1''')
ABS = re.compile(r'https?://(?:www\.)?' + re.escape(SITE) + r'''(/[^\s"'<>)\]\\]*)?''')


def exists(path):
    path = unquote(path.split('?')[0].split('#')[0])
    if path in ('', '/'):
        return True
    if path.startswith(ALLOW_PREFIX) or path.rstrip('/') in ('/api', '/typeset'):
        return True
    # 영상(/media/*.mp4)은 워커가 R2에서 부분 요청(206)과 함께 내보낸다. 원본은 public/media-src/ 에 두고 처음 요청 때 R2로 옮긴다
    if re.fullmatch(r'/media/[a-z0-9-]{1,60}\.mp4', path) and os.path.isfile(os.path.join(PUB, 'media-src', path[len('/media/'):])):
        return True
    f = os.path.join(PUB, path.lstrip('/'))
    if os.path.isfile(f):
        return True
    if os.path.isfile(os.path.join(f, 'index.html')):
        return True
    if not path.endswith('/') and os.path.isfile(f + '.html'):
        return True
    return False


def scan():
    bad = {}
    for d, _, files in os.walk(PUB):
        for fn in files:
            if not fn.endswith(EXT) or fn == '404.html':
                continue
            fp = os.path.join(d, fn)
            rel = os.path.relpath(fp, PUB)
            s = open(fp, encoding='utf-8', errors='ignore').read()
            cands = set()
            for m in ATTR.finditer(s):
                for v in m.group(2).split(','):
                    v = re.split(r'''['"`]\s*\+''', v.strip())[0].split(' ')[0]
                    if v.startswith('/') and not v.startswith('//'):
                        cands.add(v)
            for m in QUOTED.finditer(s):
                cands.add(m.group(2))
            for m in ABS.finditer(s):
                cands.add(m.group(1) or '/')
            for v in cands:
                if v.startswith('http'):
                    v = urlparse(v).path or '/'
                if not exists(v):
                    bad.setdefault(v, set()).add(rel)
    return bad


def main():
    bad = scan()
    if bad:
        print('URL 검사 실패 — 로봇이 찾아낼 수 있지만 열리지 않는 주소:')
        for v in sorted(bad):
            print(f'  {v}   ← {", ".join(sorted(bad[v])[:3])}')
        print('서버 통신 경로라면 앞의 /를 빼고 api(\'경로\')로 쓰고, 실제 페이지라면 파일을 만드세요.')
        sys.exit(1)
    print('URL 검사 통과')


if __name__ == '__main__':
    main()
