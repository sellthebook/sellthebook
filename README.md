# 셀더북 (sellthebook.net)

리퍼블릭미디어(OHK출판사)가 운영하는 POD 출판 플랫폼 사이트.

- `public/` — 사이트 화면 (index.html, robots.txt, sitemap.xml)
- `src/worker.js` — 서버: 회원가입·로그인, 저자 라운지·출판정보 게시판, 문의하기 (`/api/*`)
- `wrangler.jsonc` — Cloudflare Workers 배포 설정 (D1 데이터베이스 `sellthebook-db` 연결)

## 배포
- `main` 브랜치 → sellthebook.net 에 자동 배포
- 그 밖의 브랜치(예: `dev`) → Cloudflare 미리보기 주소로 배포 (같은 DB를 사용)

## 데이터베이스
표는 서버가 처음 요청을 받을 때 자동으로 만든다 (`CREATE TABLE IF NOT EXISTS`).
- members: 회원 (비밀번호는 PBKDF2-SHA256으로 암호화한 값만 저장)
- sessions: 로그인 상태 (토큰은 SHA-256 해시만 저장, 30일)
- posts / replies / images: 게시판 글·답변·첨부 이미지
- inquiries: 1:1 문의

`ADMIN_EMAILS`에 적은 이메일로 가입한 계정은 '셀더북 편집팀'으로 표시되고 모든 문의를 볼 수 있다.

수정 이력은 이 저장소의 커밋 기록에서 확인할 수 있습니다.
