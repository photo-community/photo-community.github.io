# 커뮤니티 모아보기

https://photo-community.github.io/

- `index.html` — 화면
- `collect.py` — 매일 아침 GitHub Actions가 실행해서 커뮤니티 인기글 목록을 모읍니다. 각 사이트의 robots.txt에서 허용한 목록만 읽고 글 본문은 읽지 않습니다
- `rules.json` — 카테고리 분류 낱말과 연예인 이름 목록. 여기만 고치면 분류가 바뀝니다
- `.github/workflows/update.yml` — 매일 한국 시간 오전 6시 41분 자동 실행, Actions 화면에서 바로 실행도 가능
- 모은 글은 `data` 브랜치의 `posts.json`에 최근 7일 치가 저장되고, 사이트가 그 파일을 읽습니다
- 에펨코리아(자동 수집 차단)와 루리웹(접속 안 됨)은 바로가기만 있습니다
