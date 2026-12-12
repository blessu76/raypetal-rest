# Raypetal — 빛을 잇는 꽃잎 · official website

정적 사이트를 Python 표준 라이브러리만으로 `public/` 에 생성해 GitHub Pages 로 내보낸다.
생성물은 커밋한다(`public/`). 원본은 `content/`, `assets/`, `scripts/` 에 있다.

- 도메인: `raypetal.ipe.rest` (`CNAME`)
- 앱: `rest.ipe.raypetal` (F-043)
- 언어 12개: en · ko · ja · zh-Hant · es · pt-BR · fr · de · id · th · vi · tr
  (은퇴 언어 zh-Hans · ru · ar · hi 는 리다이렉트 전용)

## 빌드 · 검사

킷은 커밋하지 않고 태그로 설치한다(비공개 · `vendor/ipe_web_kit`, `.gitignore`).

```sh
python3 -m ipe_web_kit.vendor install . --tag v0.10.0   # vendor/ipe_web_kit 설치
python3 scripts/build_site.py                           # public/ 생성
scripts/check.sh                                        # 킷 검증 · 단위 시험 · 빌드 드리프트
```

`scripts/check.sh` 는 세 단계다 — 설치된 킷이 매니페스트와 일치하는지(`vendor.py verify`) ·
`tests/test_site.py` 단위 시험 · `build_site.py --check` 로 `public/` 드리프트.
`vendor/ipe_web_kit.lock` 이 설치해야 할 태그와 매니페스트 지문을 고정한다.

## 구조

- `content/copy.json` — 12개 언어 문구
- `content/journal/<slug>/{ko,en}.md` — 저널 글(원문 2편 → Iris 카피 검수 뒤 12개 언어판)
- `content/journal/publish.json` — 저널 예약 발행 상태(커밋 — 아래 참고)
- `assets/` — `raypetal.css` · `language.js` · `design/*.svg`
- `scripts/build_site.py` · `scripts/journal_md.py` · `scripts/check.sh`
- `ops/journal_publish.py` · `ops/rest.ipe.raypetal-publish.plist` — 하루 한 편 발행기 · launchd 템플릿
- `public/` — 생성된 사이트(커밋)

## 저널 예약 발행 (06:00 KST 하루 한 편)

정적 빌드는 시각을 보지 않는다. `content/journal/publish.json` 의 커밋된 상태가
그대로 빌드 입력이라, 일반 재빌드로는 예정 글이 새어 나가지 않는다.

- `publish.json` 에 실린 글은 `published: true` 가 되기 전까지 숨는다. 실리지 않은
  글은 종전 규칙(12개 언어판 · Iris 검수)대로 공개된다.
- `ops/journal_publish.py` 가 유일하게 시각(06:00 KST 이후)과 날짜를 본다. 예약 날짜가
  지났고 아직 공개되지 않은 글 중 가장 이른 한 편만 골라 상태를 갱신하고, 스냅샷에서
  빌드·`check.sh`를 돌려 통과한 커밋만 `main` 에 올린다(RAYPETAL_PUSH=1).
  실패하면 상태·원격 모두 그대로라 다음 틱에 다시 시도한다(중복·성공 도장 없음).
- launchd 템플릿은 06:00 단일 틱(`ops/rest.ipe.raypetal-publish.plist` — 설치하지 않고
  커밋만). 운영 클론은 `$HOME/.ipe/raypetal-publish/repo`(main, 항상 깨끗하게).
- 모의 실행: `python3 ops/journal_publish.py --dry-run` · RAYPETAL_PUSH 없이 실행하면
  원격 push 없이 로컬 main 에 fast-forward 만 한다.
- 시험: `tests/test_journal_ops.py` — 임시 클론·모의 원격으로 게이트·하루 한 편·실패
  무결성·모의 push 를 검증한다(실제 네트워크·launchctl 없음).
