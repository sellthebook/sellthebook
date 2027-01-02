#!/usr/bin/env bash
# 배포 전 점검 (2026-12-30). 하나라도 실패하면 멈춘다. 통과해야 push 한다.
#  1) 빌드 산출물 갱신  2) 서버·화면 스크립트 문법  3) 금지 주소 검사
#  4) 로컬 종단 시험(wrangler dev + 모의 결제 서버가 떠 있을 때): 고객 흐름 · 화면 렌더 · 마법사 화면
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/build_kb.py public/index.html src/kb.js >/dev/null
python3 tools/static_pages.py >/dev/null
python3 tools/knowhow/build.py >/dev/null
node --check src/worker.js
python3 - <<'EOF'
import re, subprocess, sys
s = open('public/index.html', encoding='utf-8').read()
for i, sc in enumerate(re.findall(r'<script(?![^>]*(?:src|ld\+json))[^>]*>(.*?)</script>', s, re.S)):
    open('/tmp/_pd%d.js' % i, 'w').write(sc)
    r = subprocess.run(['node', '--check', '/tmp/_pd%d.js' % i], capture_output=True, text=True)
    if r.returncode:
        print('화면 스크립트 문법 오류', r.stderr[:400]); sys.exit(1)
print('문법 통과')
EOF
python3 tools/url_guard.py
if curl -s -o /dev/null -m 3 http://localhost:8787/ && curl -s -o /dev/null -m 3 http://127.0.0.1:8799/; then
  # 캔바 모의 서버(자동 표지)도 함께 띄운다
  curl -s -o /dev/null -m 2 http://127.0.0.1:8798/_state || { (python3 tools/canva_mock.py 8798 >/dev/null 2>&1 &); sleep 1; }
  # 최종 검수(지시문 v7) 시험용: AI 교정 모의 서버와 로컬 조판 서비스(.dev.vars의 PROOF_BASE·TS_MOCK_URL)
  curl -s -o /dev/null -m 2 http://127.0.0.1:8797/_state || { (python3 tools/claude_mock.py 8797 >/dev/null 2>&1 &); sleep 1; }
  curl -s -o /dev/null -m 2 -X POST -d '{}' http://127.0.0.1:8796/ || { (python3 tools/ts_mock.py 8796 >/dev/null 2>&1 &); sleep 2; }

  # 반복 시험이 요청 한도(rl)·비밀번호 재설정 한도(시간당 3회)에 걸리지 않도록 로컬 DB만 비운다
  WR=${WRANGLER:-$( [ -x /tmp/wr/node_modules/.bin/wrangler ] && echo /tmp/wr/node_modules/.bin/wrangler || echo "npx wrangler" )}
  CFG=$( [ -f wrangler.test.jsonc ] && echo wrangler.test.jsonc || echo wrangler.jsonc )
  $WR d1 execute sellthebook-db --local -c $CFG --command "DELETE FROM rl; DELETE FROM resets; DELETE FROM sec_alerts" >/dev/null 2>&1 || true
  # 관리자 2단계 인증: 매 시험마다 새로 등록(시험용 비밀 키 파일도 지움)
  $WR d1 execute sellthebook-db --local -c $CFG --command "DELETE FROM admin_mfa" >/dev/null 2>&1 || true; rm -f /tmp/stb_mfa.json
  $WR d1 execute sellthebook-db --local -c $CFG --command "DELETE FROM ai_usage WHERE kind IN ('canva', 'typeset'); DELETE FROM canva_kv" >/dev/null 2>&1 || true
  python3 tools/e2e_local.py
  python3 tools/e2e_pages.py
  python3 tools/e2e_ui.py
  python3 tools/e2e_jobs_ui.py
  # 앞 시험들의 로그인이 요청 한도에 쌓이지 않도록 화면 시험 사이에 한도 기록만 비운다
  $WR d1 execute sellthebook-db --local -c $CFG --command "DELETE FROM rl" >/dev/null 2>&1 || true
  python3 tools/e2e_canva_ui.py
  $WR d1 execute sellthebook-db --local -c $CFG --command "DELETE FROM rl" >/dev/null 2>&1 || true
  python3 tools/e2e_menu_ui.py
else
  echo '로컬 서버가 없어 종단 시험은 건너뜀 (wrangler dev --test-scheduled 와 tools/toss_mock.py 를 띄우면 함께 돈다)'
fi
echo '배포 전 점검 통과'
