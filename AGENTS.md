# AGENTS.md — raypetal-rest 작업 규칙 (Codex · Claude 공통)

Raypetal 소개·저널 웹사이트(https://raypetal.ipe.rest). 정적 생성기 + GitHub Pages.
아래 규칙은 이 레포에서 코드를 고칠 때 항상 적용한다. 프로젝트 개요·폴더 구조·빌드법은
`README.md` 를 먼저 읽는다. 기획·설계 정본은 `/Users/davy.kim/Developer/_ipe/foundry/F-044_lightgarden/web/`.

## 고칠 때 먼저 보는 파일

- 화면 문구(12개 언어): `content/copy.json` — 한 파일에 en … tr 12개 언어 키가 나란히 있다.
- 페이지 골격·SEO·아이콘·매니페스트: `scripts/build_site.py`
  (홈 `render_home` · 플레이 `render_play` · 저널 `render_journal`/`render_post_page` ·
  약관·개인정보 `render_legal` · 공통 `<head>` `shell` · `asset_url` · `expected_files`)
- 저널 front matter·Markdown: `scripts/journal_md.py`
  (글은 12개 언어판이 다 있고 Iris 검수를 통과해야 발행 — `read_editions`/`load_posts`)
- 스타일: `assets/raypetal.css` · 토큰 `assets/design/tokens.css`
- 브라우저 언어 자동 이동: `assets/language.js`
- 예약 발행: `content/journal/publish.json` · `ops/journal_publish.py`
- 생성물: `public/` — **손으로 고치지 않는다.** `build_site.py` 가 소스에서 다시 만든다.

## 커밋 전 — 항상 `scripts/check.sh`

```sh
scripts/check.sh   # 종료 코드 0 이면 GREEN
```

세 단계를 모두 통과해야 한다: 설치된 킷이 `vendor/ipe_web_kit.lock` 지문과 일치하는지 ·
`tests/` 단위 시험 · `build_site.py --check` 로 `public/` 드리프트.
**킷이 먼저 설치돼 있어야 한다**(비공개 · `.gitignore`): `vendor/ipe_web_kit` 이 없으면
`python3 -m ipe_web_kit.vendor install . --tag v0.10.0` 로 설치한다(태그는 lock 참고).
소스를 고쳤으면 `python3 scripts/build_site.py` 로 `public/` 을 다시 만들어 **함께 커밋**한다.
`public/` 이 소스와 어긋나면 `--check` 가 실패하니, 생성물 갱신을 잊지 않는다.

## 화면 확인

- 좁은 화면을 먼저 본다 — **375px · 320px** 에서 레이아웃이 깨지지 않는지 확인한다.
  헤더·언어 선택·히어로 그림·점수표가 넘치지 않아야 한다(문구가 긴 de·tr 등도 확인).
- 12개 언어는 글자 길이가 달라 한국어·영어만 보고 넘기지 않는다.

## 캐시버스팅 (`?v=`)

`build_site.py` 의 `asset_url()` / `og_image_url()` 이 자산마다 파일 바이트의 sha256 앞
10자로 `?v=` 를 붙인다(예: `/assets/raypetal.css?v=ab12cd34ef`). 자산을 고치면 해시가
바뀌어 자동으로 새 URL 이 된다 — 손으로 버전을 올리지 말고, 생성된 `public/` 이 그 값을
갖도록 `build_site.py` 를 다시 돌린다.

## 12개 언어를 함께 고친다

- 화면 문구를 바꾸면 `content/copy.json` 의 **12개 언어 키 전부**를 같이 고친다.
- 저널은 `content/journal/<slug>/<lang>.md` 12개 판이 모두 있어야 발행된다. 일부만
  고치면 빌드가 "draft not publishable" 로 그 글을 통째로 건너뛴다.
- 은퇴 언어(en 은 제외) zh-Hans · ru · ar · hi 는 리다이렉트 전용이라 번역 대상이 아니다
  (`build_site.py` 의 `LEGACY` · `REDIRECT_OVERRIDES`).

## 저널 규칙

- 새 글: `content/journal/<slug>/` 에 12개 언어판을 만들고, 예약하려면 슬러그를 ISO
  날짜로 시작하고 `content/journal/publish.json` 에 `{"date": "YYYY-MM-DD", "published": false}`
  로 싣는다. 12개 판의 `date`·`time` 이 서로 일치해야 한다(어긋나면 `load_posts` 가 실패).
- `publish.json` 에 실린 글은 `published: true` 가 되기 전까지 **빌드에서 숨는다.**
  발행 상태를 손으로 켜지 말 것 — 06:00 KST 발행기 `ops/journal_publish.py` 만 켠다.
- 상태를 갱신했다면 `python3 scripts/build_site.py` 로 `public/` 도 함께 커밋한다.

## GitHub Pages 배포

- `.github/workflows/pages.yml` 은 `main` 에 **`content/journal/publish.json` 이 바뀌는
  push** 또는 수동 `workflow_dispatch` 때만 돈다. 그 밖의 경로만 바뀐 push 로는 배포가
  돌지 않는다 — 배포는 체크아웃한 `public/` 을 그대로 올리므로, 원본을 고친 커밋은
  `public/` 도 같이 커밋해 두어야 사이트에 반영된다.

## 금지

- `git push --force` — 하지 않는다.
- 훅 건너뛰기(`--no-verify`) — 하지 않는다. 훅이 실패하면 원인을 고친다.
- `vendor/ipe_web_kit` 직접 수정 — 이 킷은 읽기만 한다. 킷 본체는 고정 태그로 설치되고
  `check.sh` 가 지문을 검증한다. 고칠 점이 보이면 고치지 말고 담당자에게 제안한다.
- 비밀값(.env · 키 · 토큰) 커밋 — 절대 하지 않는다. 이 사이트는 비밀값이 필요 없다.
- 처리방침·약관 **문구**를 담당자 확인 없이 고치기 — `content/copy.json` 의 `privacy*` ·
  `terms*` · `legal*` 키와 `build_site.py` 의 `render_legal`/`company_legal`. 회사 법률
  문구와 맞물려 있으니 확인 없이 바꾸지 않는다(`tests/test_site.py` 의 legal 관련 시험이
  이를 지킨다).
