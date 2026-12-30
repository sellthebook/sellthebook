"""배포 직후 실사이트 점검 — 브라우저가 직접 여는 것과 같은 요청(Sec-Fetch-Mode: navigate)으로 확인한다.

2026-12-29 장애: assets 설정 때문에 브라우저가 직접 연 /api/auth/google(구글 로그인)이 워커 실행 전에 404로 막혔는데,
curl·페이지 안 fetch로만 시험해 놓쳤다. 배포 후 반드시: python3 tools/smoke_live.py
"""
import sys, urllib.request, urllib.error

SITE = 'https://sellthebook.net'
NAV = {'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Accept': 'text/html',
       'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36'}
# (주소, 기대 상태코드 집합)
CHECKS = [
    ('/', {200}), ('/faq/', {200}), ('/knowhow/', {200}), ('/sitemap.xml', {200}), ('/robots.txt', {200}),
    ('/api/auth/google?next=%23home', {302}),   # 구글 로그인 시작
    ('/api/me', {200}),                         # 서버 응답
    ('/@smoke-test', {404}),                    # 없는 서점 주소는 404·noindex(있는 서점은 서점별 제목으로 200)
    ('/no-such-page-xyz', {404}),               # 없는 주소는 404 안내 페이지
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def status(path):
    op = urllib.request.build_opener(NoRedirect)
    try:
        return op.open(urllib.request.Request(SITE + path, headers=NAV), timeout=20).status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    bad = []
    for path, want in CHECKS:
        st = status(path)
        print(('OK  ' if st in want else 'FAIL'), st, path)
        if st not in want:
            bad.append(path)
    if bad:
        print('실사이트 점검 실패:', ', '.join(bad))
        sys.exit(1)
    print('실사이트 점검 통과')


if __name__ == '__main__':
    main()
