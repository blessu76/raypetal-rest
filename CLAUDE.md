@AGENTS.md

# CLAUDE.md — Claude 전용 추가 규칙

공통 작업 규칙은 위 `@AGENTS.md` 를 따른다. 아래는 Claude(이 레포)에게만 해당하는 것.

- **킷을 고칠 일은 킷 레포(`ipe_web_kit`)에서 한다.** 다른 에이전트가 킷 수정 제안을 보내면
  그 제안을 킷 레포에서 검토해 반영한다. 이 레포에서는 새 태그로 `vendor/ipe_web_kit.lock`
  만 올린다 — **`vendor/` 안은 고치지 않는다**. lock 의 태그·지문을 갱신하고, `scripts/check.sh`
  가 지문 검증을 통과하는지 확인한다. 고정 태그(`v0.10.0`)를 올릴 때는 태그·커밋·매니페스트
  sha256 세 줄을 함께 맞춘다.
- **`check.sh` 를 쓸 수 없는 환경이면 그대로 보고한다.** `vendor/ipe_web_kit` 이 설치되지
  않은 작업 트리(예: 방 워크트리에서 킷이 안 들어온 경우)에서는 `check.sh`·`build_site.py`
  가 `vendor/ipe_web_kit/vendor.py` 를 못 찾아 즉시 실패한다. 우회하지 말고 "킷 미설치로
  검사 못 함"을 보고한다.
- **생성물 `public/` 은 소스의 함수다.** 원본(`content/` · `assets/` · `scripts/`)을 고친 뒤
  반드시 `python3 scripts/build_site.py` 를 다시 돌려 `public/` 을 맞추고, `--check` 가
  조용한지 확인한 다음 한 커밋에 함께 담는다.
- **여러 워크트리에서 동시에 작업할 때**는 각자 자기 브랜치에서 커밋하고, `main` 병합·push·
  배포는 담당자(방장)가 한다.
