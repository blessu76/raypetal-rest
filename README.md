# Raypetal — 빛을 잇는 꽃잎 · official website

## 개요

Raypetal 은 빛을 거울로 돌려 꽃에 잇는 퍼즐 게임(ipe studio · 앱 `rest.ipe.raypetal`)이고,
이 레포는 그 게임의 소개·플레이·저널·약관·개인정보 웹사이트다. https://raypetal.ipe.rest

정적 사이트를 Python 표준 라이브러리만으로 `public/` 에 생성해 GitHub Pages 로 내보낸다.
생성물은 커밋한다(`public/`). 손으로 고치는 원본은 `content/` · `assets/` · `scripts/` 에 있고,
`public/` 은 절대 직접 고치지 않는다(다음 빌드에 덮어써진다).

- 도메인: `raypetal.ipe.rest` (`CNAME` 한 줄)
- 앱: `rest.ipe.raypetal` (foundry F-044)
- 언어 12개: en · ko · ja · zh-Hant · es · pt-BR · fr · de · id · th · vi · tr
  (은퇴 언어 zh-Hans · ru · ar · hi 는 리다이렉트 전용 페이지)
- 기획·설계 정본: ipe-studio 문서 레포의 `foundry/F-044_lightgarden/web/`

## 빠른 시작

킷은 커밋하지 않고 태그로 설치한다(비공개 · `vendor/ipe_web_kit`, `.gitignore`).
**`check.sh`·`build_site.py` 어느 쪽이든 먼저 이 킷이 설치돼 있어야 한다** — 없으면
`vendor/ipe_web_kit/vendor.py` 를 못 찾아 바로 실패한다.

킷 설치는 **킷 소스 레포에서** 돈다(`ipe_web_kit` 은 설치된 패키지가 아니라, 그 레포 안에서
`python3 -m ipe_web_kit.vendor` 가 자기 자신을 모듈로 찾는 방식) — 이 레포에서 그대로 치면
`No module named 'ipe_web_kit'` 로 실패한다. `<킷 소스 레포>` 와 `<이 레포>` 를 실제 경로로 바꾼다.

```sh
# 1) 킷 소스 레포에서 — 이 레포의 vendor/ipe_web_kit/ 로 태그 복사(태그는 lock 참고)
cd <킷 소스 레포>
python3 -m ipe_web_kit.vendor install <이 레포> --tag v0.10.0

# 2) 이 레포에서
python3 scripts/build_site.py                           # public/ 생성(쓰기)
python3 scripts/build_site.py --check                   # public/ 가 소스와 일치하는지(쓰기 없음)
scripts/check.sh                                        # 아래 세 단계
```

`vendor/ipe_web_kit.lock` 이 설치해야 할 태그(`v0.10.0`)와 매니페스트 지문을 고정한다.

## 구조

레포 루트 기준 경로(모두 이 레포 안에 있다):

- `content/copy.json` — 12개 언어 화면 문구(한 파일에 12개 언어 키)
- `content/journal/<slug>/<lang>.md` — 저널 글 한 편이 12개 언어판(`en.md` … `tr.md`).
  슬러그가 ISO 날짜로 시작하면 예약 글이다
- `content/journal/publish.json` — 저널 예약 발행 상태(커밋 — 아래 참고)
- `assets/` — `raypetal.css` · `language.js`(브라우저 언어 자동 이동) · 아이콘 PNG ·
  `design/*.svg`(거울·꽃잎·빛·정원 그림) · `design/tokens.css`
- `scripts/build_site.py` — 사이트 전체 생성기(`--check` 로 드리프트 검사)
- `scripts/journal_md.py` — 저널 front matter·Markdown 읽기/파싱/렌더
- `scripts/check.sh` — 킷 검증 · 단위 시험 · 빌드 드리프트(아래)
- `ops/journal_publish.py` · `ops/rest.ipe.raypetal-publish.plist` — 예약 발행기 · launchd 템플릿
- `tests/test_site.py` · `tests/test_journal_ops.py` — 단위 시험 · 발행기 시험
- `vendor/ipe_web_kit.lock` — 설치해야 할 킷 태그·지문(킷 본체는 `.gitignore`)
- `public/` — 생성된 사이트(커밋). `public/CNAME` · `.nojekyll` 도 생성물이다
- `.github/workflows/pages.yml` — GitHub Pages 배포 워크플로(아래)

## 아키텍처

- **소스 → 생성물 단방향.** `scripts/build_site.py` 가 `content/` · `assets/` 를 읽어
  `public/` 아래 정적 HTML·자산을 통째로 다시 만든다. 손으로 고치는 원본은 소스뿐이고
  `public/` 은 언제나 소스의 함수다. `--check` 는 소스에서 다시 만들어 본 결과와 커밋된
  `public/` 을 byte 단위로 대조해 드리프트가 있으면 종료 코드 1 로 알린다.
- **라이브러리 의존 없음.** Python 표준 라이브러리만으로 렌더한다. 페이지 골격·SEO·아이콘·
  매니페스트는 `build_site.py` 의 `render_home` · `render_play` · `render_journal` /
  `render_post_page` · `render_legal` 과 공통 `<head>` 를 만드는 `shell` 이 맡는다.
- **다국어.** 화면 문구는 `content/copy.json` 의 12개 언어 키가 정본이고, 저널은 글마다
  12개 언어판이 따로 있다. 은퇴 언어(`build_site.py` 의 `LEGACY` · `REDIRECT_OVERRIDES`)는
  번역 대상이 아니라 리다이렉트 전용 페이지로 생성된다.
- **캐시버스팅.** `asset_url()` / `og_image_url()` 이 자산마다 파일 바이트의 sha256 앞 10자로
  `?v=` 를 붙인다(예: `/assets/raypetal.css?v=ab12cd34ef`). 자산을 고치면 해시가 바뀌어
  자동으로 새 URL 이 되므로 손으로 버전을 올리지 않는다.

## 테스트

```sh
python3 -m unittest discover -s tests   # tests/ 단위 시험
scripts/check.sh                        # 아래 세 단계
```

`scripts/check.sh` 는 세 단계다 — 설치된 킷이 `vendor/ipe_web_kit.lock` 의 매니페스트
지문과 일치하는지(`vendor/ipe_web_kit/vendor.py verify .`) · `tests/` 단위 시험
(`python3 -m unittest discover -s tests`) · `build_site.py --check` 로 `public/` 드리프트.
모두 통과하면 `GREEN` 을 찍고 종료 코드 0, 하나라도 틀리면 0이 아니다.
`tests/test_site.py` 는 페이지·법률 문구를, `tests/test_journal_ops.py` 는 임시 클론·모의
원격으로 발행 게이트·하루 한 편·실패 무결성·모의 push 를 검증한다(실제 네트워크·launchctl 없음).

## 배포 (GitHub Pages)

- `.github/workflows/pages.yml` 은 `main` 에 **`content/journal/publish.json` 이 바뀌는 push**
  가 들어올 때만(그리고 수동 `workflow_dispatch` 때) 돈다. 빌드를 하지 않고 체크아웃한
  `public/` 를 그대로 아티팩트로 올려 배포한다 — 그래서 원본을 고친 커밋은 `public/` 도
  함께 커밋해 두어야 사이트에 반영된다. 그 밖의 경로만 바뀐 push 에서는 배포가 돌지 않는다.
- 원본을 고쳤으면 `python3 scripts/build_site.py` 로 `public/` 을 다시 만들어 **함께 커밋**한다.
  `public/` 이 소스와 어긋나면 `--check` 가 실패하니 생성물 갱신을 잊지 않는다.

## 저널 예약 발행 (06:00 KST 하루 한 편)

정적 빌드는 시각을 보지 않는다. `content/journal/publish.json` 의 커밋된 상태가
그대로 빌드 입력이라, 일반 재빌드로는 예정 글이 새어 나가지 않는다.

- `publish.json` 에 실린 글은 `published: true` 가 되기 전까지 숨는다(빌드는 로그로
  "hidden until the publish run" 만 남기고 건너뛴다). 실리지 않은 글은 종전 규칙
  (12개 언어판 · Iris 검수 — `journal_md.load_posts`)대로 공개된다.
- 저널 글은 12개 언어판이 모두 있고 각 판이 Iris 카피 검수를 통과해야 발행 가능하다
  (`journal_md.read_editions` · `ipe_web_kit.journal.is_publishable`). 원문(ko·en)만 있으면
  초안이라 공개되지 않는다.
- `ops/journal_publish.py` 가 유일하게 시각(06:00 KST 이후)과 날짜를 본다. 예약 날짜가
  지났고 아직 공개되지 않은 글 중 가장 이른 한 편만 골라 상태를 갱신하고, 스냅샷에서
  빌드·`check.sh`를 돌려 통과한 커밋만 `main` 에 올린다(RAYPETAL_PUSH=1).
  실패하면 상태·원격 모두 그대로라 다음 틱에 다시 시도한다(중복·성공 도장 없음).
- launchd 템플릿은 06:00 단일 틱(`ops/rest.ipe.raypetal-publish.plist`)이며, 제작 맥에
  `rest.ipe.raypetal-publish` 로 설치·등록돼 예약 글을 발행한다. 운영 클론은
  `$HOME/.ipe/raypetal-publish/repo`(main, 항상 깨끗하게).
- 모의 실행: `python3 ops/journal_publish.py --dry-run` · RAYPETAL_PUSH 없이 실행하면
  원격 push 없이 로컬 main 에 fast-forward 만 한다.

## AI 작업 안내

이 레포에서 AI 에이전트(Codex · Claude)가 코드를 고칠 때의 작업 규칙은
[`AGENTS.md`](AGENTS.md) 와 Claude 전용 추가 규칙 [`CLAUDE.md`](CLAUDE.md) 에 있다.
- 공통 규칙·금지·커밋 전 `scripts/check.sh` 관문: [`AGENTS.md`](AGENTS.md)
- 킷 수정 위치·`check.sh` 를 쓸 수 없는 환경·여러 워크트리 동시 작업: [`CLAUDE.md`](CLAUDE.md)

두 문서를 먼저 읽고, 소스를 고치면 `public/` 도 함께 커밋한다.
