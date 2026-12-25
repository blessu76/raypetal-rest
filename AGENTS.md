# AGENTS.md — raypetal-rest 작업 규칙 (Codex · Claude 공통)

Raypetal 소개·저널 웹사이트(https://raypetal.ipe.rest). 정적 생성기 + GitHub Pages.
아래 규칙은 이 레포에서 코드를 고칠 때 항상 적용한다. 프로젝트 개요·폴더 구조·빌드법은
`README.md` 를 먼저 읽는다. 기획·설계 정본은 ipe-studio 문서 레포의
`foundry/F-044_lightgarden/web/` 다.

## 명령

레포 루트에서 실행한다(모두 이 레포 안 경로).

```sh
# 1) 킷 설치 — 킷 소스 레포에서 돈다(이 레포에서 치면 No module named 'ipe_web_kit')
cd <킷 소스 레포> && python3 -m ipe_web_kit.vendor install <이 레포> --tag v0.10.0   # 태그는 lock 참고

# 2) 이 레포 루트에서
python3 scripts/build_site.py                           # public/ 생성(쓰기)
python3 scripts/build_site.py --check                   # public/ 드리프트 검사(쓰기 없음)
python3 -m unittest discover -s tests                    # tests/ 단위 시험
scripts/check.sh                                         # 아래 세 단계 — 종료 코드 0 이면 GREEN
```

`scripts/check.sh` 는 (1) 설치된 킷이 `vendor/ipe_web_kit.lock` 매니페스트 지문과
일치하는지(`vendor/ipe_web_kit/vendor.py verify .`) · (2) `tests/` 단위 시험 ·
(3) `build_site.py --check` 로 `public/` 드리프트를 본다. **킷이 먼저 설치돼 있어야 한다**
(비공개 · `.gitignore`) — 없으면 `vendor/ipe_web_kit/vendor.py` 를 못 찾아 즉시 실패한다.

## 코드 지도 (구조)

- `content/copy.json` — 12개 언어 화면 문구(한 파일에 en … tr 12개 언어 키).
- `scripts/build_site.py` — 페이지 골격·SEO·아이콘·매니페스트 생성기
  (홈 `render_home` · 플레이 `render_play` · 저널 `render_journal`/`render_post_page` ·
  약관·개인정보 `render_legal` · 공통 `<head>` `shell` · `asset_url` · `expected_files` ·
  `LEGACY`/`REDIRECT_OVERRIDES`).
- `scripts/journal_md.py` — 저널 front matter·Markdown 읽기/파싱/렌더
  (`read_schedule` · `schedule_entry` · `read_editions` · `load_posts`).
- `content/journal/<slug>/` — 저널 글(글마다 `<lang>.md` 판이 여럿) ·
  `content/journal/publish.json` — 예약 발행 상태(커밋).
- `scripts/check.sh` — 커밋 전 관문(킷 지문 · 단위 시험 · 빌드 드리프트).
- `ops/journal_publish.py` · `ops/rest.ipe.raypetal-publish.plist` — 예약 발행기 · launchd 템플릿.
- `tests/test_site.py` · `tests/test_journal_ops.py` — 단위 시험 · 발행기 시험.
- `vendor/ipe_web_kit.lock` — 설치할 킷 태그·지문(킷 본체는 `.gitignore`).
- `assets/` — `raypetal.css` · `language.js`(브라우저 언어 자동 이동) · 아이콘 PNG ·
  `design/*.svg` · `design/tokens.css`.
- `public/` — 생성물. **손으로 고치지 않는다.** `build_site.py` 가 소스에서 다시 만든다.

## 규칙

- **소스를 고치면 생성물도 맞춘다.** `python3 scripts/build_site.py` 로 `public/` 을 다시
  만들어 **함께 커밋**한다. `public/` 이 소스와 어긋나면 `--check` 가 실패한다.
- **12개 언어를 함께 고친다.** 화면 문구를 바꾸면 `content/copy.json` 의 12개 언어 키 전부를
  같이 고치고, 저널은 `content/journal/<slug>/<lang>.md` 12개 판을 모두 채운다.
  은퇴 언어(en 은 제외) zh-Hans · ru · ar · hi 는 리다이렉트 전용이라 번역 대상이 아니다
  (`build_site.py` 의 `LEGACY` · `REDIRECT_OVERRIDES`).
- **캐시버스팅은 자동이다.** `asset_url()` / `og_image_url()` 이 자산마다 파일 바이트의
  sha256 앞 10자를 붙인다(예: `/assets/raypetal.css?v=ab12cd34ef`). 자산을 고치면 해시가
  바뀌어 새 URL 이 된다 — 손으로 버전을 올리지 말고 `build_site.py` 를 다시 돌린다.
- **화면은 좁은 폭부터 본다.** 375px · 320px 에서 헤더·언어 선택·히어로 그림·점수표가
  넘치지 않아야 한다(문구가 긴 de·tr 등도 확인). 12개 언어는 글자 길이가 달라 한국어·영어만
  보고 넘기지 않는다.

## 저널 규칙

- 새 글: `content/journal/<slug>/` 에 12개 언어판을 만들고, 예약하려면 슬러그를 ISO
  날짜로 시작하고 `content/journal/publish.json` 에
  `{"date": "YYYY-MM-DD", "published": false}` 로 싣는다. 12개 판의 `date`·`time` 이
  서로 일치해야 한다(어긋나면 `load_posts` 가 실패).
- `publish.json` 에 실린 글은 `published: true` 가 되기 전까지 **빌드에서 숨는다.**
  발행 상태를 손으로 켜지 말 것 — 06:00 KST 발행기 `ops/journal_publish.py` 만 켠다.

## 금지 (하지 말 것)

- `git push --force` — 하지 않는다.
- 훅 건너뛰기(`--no-verify`) — 하지 않는다. 훅이 실패하면 원인을 고친다.
- `vendor/ipe_web_kit` 직접 수정 — 이 킷은 읽기만 한다. 킷 본체는 고정 태그로 설치되고
  `check.sh` 가 지문을 검증한다. 고칠 점이 보이면 고치지 말고 담당자에게 제안한다.
- 비밀값(.env · 키 · 토큰) 커밋 — 절대 하지 않는다. 이 사이트는 비밀값이 필요 없다.
- 처리방침·약관 **문구**를 담당자 확인 없이 고치기 — `content/copy.json` 의 `privacy*` ·
  `terms*` · `legal*` 키와 `build_site.py` 의 `render_legal`/`company_legal`. 회사 법률
  문구와 맞물려 있으니 확인 없이 바꾸지 않는다(`tests/test_site.py` 의 legal 관련 시험이
  이를 지킨다).

## 완료 기준

고친 뒤 아래를 **직접 돌려** 확인하고, 결과를 그대로 보고한다.

1. 킷 설치: 킷 소스 레포에서 `python3 -m ipe_web_kit.vendor install <이 레포> --tag v0.10.0`(한 번).
2. `scripts/check.sh` 가 `GREEN` 을 찍고 종료 코드 0. 세 단계(킷 지문 · 단위 시험 ·
   `public/` 드리프트)를 모두 통과해야 한다.
3. 소스를 고쳤으면 `public/` 이 그 변경을 반영(다시 만들고 함께 커밋).
4. 커밋은 방 꼬리표(`Room` · `Room-Task`)를 달고, `push`·`main` 병합·배포는 담당자가 한다.
   못 돌린 검사가 있으면 통과했다고 쓰지 말고 "못 돌렸다"고 그대로 적는다.

## GitHub Pages 배포

- `.github/workflows/pages.yml` 은 `main` 에 **`content/journal/publish.json` 이 바뀌는
  push** 또는 수동 `workflow_dispatch` 때만 돈다. 그 밖의 경로만 바뀐 push 로는 배포가
  돌지 않는다 — 배포는 체크아웃한 `public/` 을 그대로 올리므로, 원본을 고친 커밋은
  `public/` 도 같이 커밋해 두어야 사이트에 반영된다.

## 저널 발행 건너뜀 조건 (코드와 대조)

`journal_md.py` 의 `load_posts` 는 글마다 다음 순서로 판단한다(빌드는 커밋된 상태만 입력으로
쓰고 시각을 보지 않는다).

1. `read_editions` 가 폴더의 `*.md` 를 모두 읽는다 — 지원하지 않는 언어 판이거나
   `title`·`desc`·본문이 비면 그 자리에서 빌드를 실패시킨다(건너뜀이 아니라 오류).
2. 원문(`ko`·`en`) 판이 없거나 `ipe_web_kit.journal.is_publishable` 이 거짓이면
   (12개 판이 다 없거나 Iris 카피 검수가 없으면) `"journal draft not publishable yet, skipping"`
   로 그 글만 건너뛴다 — 통째로 초안 취급이다.
3. 12개 판이 있으면 각 판의 `date`·`time` 이 모두 같아야 한다(다르면 `ValueError`).
4. `publish.json` 에 실린 글은 `schedule_entry` 를 보고, 예약 날짜가 판의 날짜와 다르면
   오류, `published` 가 참이 아니면 `"hidden until the publish run"` 로 그 글만 건너뛴다.
   **예약표에 없는 글은 이 숨김 없이 2번 규칙(12판·검수)만으로 공개된다.**
