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
- `assets/` — `raypetal.css` · `language.js` · `design/*.svg`
- `scripts/build_site.py` · `scripts/journal_md.py` · `scripts/check.sh`
- `public/` — 생성된 사이트(커밋)
