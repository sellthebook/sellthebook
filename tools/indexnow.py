"""새 글 주소를 네이버·빙에 알린다(IndexNow, 로그인·비용 없음).

사용: python3 tools/indexnow.py knowhow <이전 커밋>   # 이전 커밋 뒤에 새로 올리거나 updated를 고친 '출판 노하우' 칼럼
      python3 tools/indexnow.py urls <주소> [<주소> ...]
주소가 실제로 열릴 때까지(최대 10분) 기다렸다가 보낸다. .github/workflows/의 두 작업이 쓴다.
구글은 IndexNow를 받지 않으므로 robots.txt에 적힌 사이트맵으로 찾아온다.
"""
import json, subprocess, sys, time, urllib.error, urllib.request

HOST = 'sellthebook.net'
KEY = '216407c69aa78addee9872027bb808b9'
POSTS = 'tools/knowhow/posts.json'
ENDPOINTS = ('https://searchadvisor.naver.com/indexnow', 'https://api.indexnow.org/indexnow')


def changed_posts(before):
    now = {p['slug']: p for p in json.load(open(POSTS, encoding='utf-8'))}
    old = {p['slug']: p for p in json.loads(subprocess.check_output(['git', 'show', f'{before}:{POSTS}']))}
    stamp = lambda p: p.get('updated') or p['date']
    slugs = [s for s, p in now.items() if s not in old or stamp(old[s]) != stamp(p)]
    return [f'https://{HOST}/knowhow/{s}/' for s in slugs] + ([f'https://{HOST}/knowhow/'] if slugs else [])


def is_open(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'sellthebook-indexnow'})
        return urllib.request.urlopen(req, timeout=20).status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def main():
    urls = changed_posts(sys.argv[2]) if sys.argv[1] == 'knowhow' else sys.argv[2:]
    if not urls:
        print('알릴 새 글이 없습니다')
        return 0
    end = time.time() + 600
    while (wait := [u for u in urls if not is_open(u)]) and time.time() < end:
        time.sleep(20)
    urls = [u for u in urls if u not in wait]
    print('\n'.join(urls))
    if wait:
        print('아직 열리지 않아 보내지 않음:', *wait)
    failed = bool(wait)
    body = json.dumps({'host': HOST, 'key': KEY, 'keyLocation': f'https://{HOST}/{KEY}.txt', 'urlList': urls}).encode()
    for ep in ENDPOINTS if urls else ():
        try:
            req = urllib.request.Request(ep, body, {'Content-Type': 'application/json; charset=utf-8'})
            print(ep, urllib.request.urlopen(req, timeout=30).status)
        except (urllib.error.URLError, TimeoutError) as err:
            print(ep, '실패', err)
            failed = True
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
