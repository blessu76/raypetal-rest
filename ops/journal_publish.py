#!/usr/bin/env python3
"""06:00 KST 예약 시각을 확인해 저널 글 한 편을 공개 상태로 바꾸고 빌드·검사한 뒤 main에 올린다.

정적 빌드는 커밋된 `content/journal/publish.json` 만 본다(시각 의존 없음). 이 스크립트가
유일하게 KST 06:00과 날짜를 확인해 아직 공개되지 않은 예정 글 중 가장 이른 날짜의 한 편을
고른다. 상태 갱신 → 빌드 → check 가 모두 통과해야 커밋이 만들어지므로, 어느 단계에서
실패해도 중복 발행도 성공 도장도 남지 않고 다음 틱에서 다시 시도한다.
"""

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True

KST = timezone(timedelta(hours=9), "KST")
PUBLISH_TIME = "06:00"
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCHEDULE = "content/journal/publish.json"
STATE_DIR = Path(os.environ.get("RAYPETAL_STATE_DIR", "~/.ipe/raypetal-publish")).expanduser()
LOCK_FILE = "publish.lock"
GIT_TIMEOUT = 60
ROOM = "Room: 2026-12-08-8acf g23.빛을 잇는 꽃잎"
ROOM_TASK = "Room-Task: 저널 하루 한 편 06:00 KST 예약 발행"

sys.path.insert(0, str(REPO))
from scripts import journal_md  # noqa: E402
from ipe_web_kit import languages  # noqa: E402


def command(*args, cwd=None, env=None, timeout=None):
    result = subprocess.run(
        args, cwd=cwd or REPO, check=True, capture_output=True, text=True, timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})},
    )
    return result.stdout.strip()


def git(*args, **kwargs):
    return command("git", *args, timeout=GIT_TIMEOUT, **kwargs)


def clean_main():
    return (git("branch", "--show-current") == "main"
            and not git("--no-optional-locks", "status", "--porcelain"))


def publication_base(local, push_enabled):
    git("fetch", "--no-tags", "--refmap=", "origin", "refs/heads/main")
    remote = git("rev-parse", "FETCH_HEAD")
    common = git("merge-base", local, remote)
    if common == local:
        return remote
    if not push_enabled and common == remote:
        return local
    raise ValueError("발행 전용 main에 별도 로컬 커밋이 있습니다.")


def checkout_snapshot(root, base):
    # Git 객체와 설정만 운영 클론을 공유한다. 작업 파일과 인덱스는 실행마다 따로 둔다.
    snapshot_git = partial(git, "--git-dir", git("rev-parse", "--absolute-git-dir"),
                           "--work-tree", str(root), cwd=root,
                           env={"GIT_INDEX_FILE": str(root.parent / "index")})
    snapshot_git("read-tree", base)
    snapshot_git("checkout-index", "--all")
    shutil.copytree(REPO / "vendor/ipe_web_kit", root / "vendor/ipe_web_kit")
    return snapshot_git


def write_schedule(root, schedule):
    destination = Path(root) / SCHEDULE
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = destination.with_suffix(".json.tmp")
    pending.write_text(json.dumps(schedule, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.replace(destination)


def pending_posts(schedule, today):
    """아직 공개되지 않았고 예약 날짜가 지난 글 — (date, slug) 오름차순. 하루 한 편은 호출 쪽이 지킨다."""
    pending = []
    for slug in schedule.get("posts", {}):
        entry = journal_md.schedule_entry(schedule, slug)
        if not entry.get("published") and entry["date"] <= today:
            pending.append((entry["date"], slug))
    return sorted(pending)


def apply_publication(schedule, slug, today):
    entry = schedule["posts"][slug]
    entry["published"] = True
    entry["published_on"] = today
    schedule["last_published_date"] = today


def page_path(root, lang, slug):
    prefix = "" if lang == languages.DEFAULT else f"{lang}/"
    return Path(root) / "public" / prefix / "journal" / slug / "index.html"


def verify_visibility(root, slug, other_pending):
    """발행 결과 검증: 이 글은 12개 언어판이 모두 생겼고, 다른 예정 글은 여전히 숨겨져 있다."""
    missing = [lang for lang in languages.SUPPORTED if not page_path(root, lang, slug).is_file()]
    if missing:
        raise ValueError(f"발행된 글의 언어판 페이지가 없습니다: {slug}: {', '.join(missing)}")
    leaked = [other for _, other in other_pending
              if page_path(root, languages.DEFAULT, other).is_file()]
    if leaked:
        raise ValueError(f"예정되지 않은 글이 함께 공개되었습니다: {', '.join(leaked)}")


def insert_publication(snapshot_git, base, slug, today):
    snapshot_git("add", "--", SCHEDULE, "public")
    message = (f"저널 발행: {slug} ({today} {PUBLISH_TIME} KST)\n\n"
               f"{ROOM}\n{ROOM_TASK}")
    return snapshot_git("commit-tree", snapshot_git("write-tree"), "-p", base, "-m", message)


def deliver(local, commit, push_enabled):
    if not clean_main() or git("rev-parse", "HEAD") != local:
        raise ValueError("발행 도중 운영 클론이 변경되었습니다.")
    if push_enabled:
        # 새 커밋의 부모는 fetch한 main이다. 원격 main이 앞서면 push가 실패하고 다음 틱에서 다시 시도한다.
        git("push", "--no-follow-tags", "origin", f"{commit}:refs/heads/main")
        print("PUSH 완료: origin main")
    else:
        git("merge", "--ff-only", commit)


def dry_run(args):
    schedule = journal_md.read_schedule(REPO)
    if args.time < PUBLISH_TIME:
        print(f"[dry-run] {PUBLISH_TIME} KST 전이라 대기합니다: {args.date} {args.time}")
        return "wait"
    pending = pending_posts(schedule, args.date)
    if schedule.get("last_published_date") == args.date or not pending:
        print(f"[dry-run] {args.date} 에는 새로 발행할 글이 없습니다.")
        return "empty"
    date, slug = pending[0]
    print(f"[dry-run] {args.date} {args.time} KST · {slug} (예약 {date})")
    for path in sorted((REPO / "content/journal" / slug).glob("*.md")):
        print(f"  {path.name}")
    return "dry-run"


def valid_time(value):
    try:
        return datetime.strptime(value, "%H:%M").strftime("%H:%M") == value
    except ValueError:
        return False


def run(args, push_enabled):
    if args.time < PUBLISH_TIME:
        print(f"{PUBLISH_TIME} KST 전입니다. 대기합니다: {args.date} {args.time}")
        return "wait"
    if not clean_main():
        print("발행 전용 클론에 깨끗한 main이 필요합니다.", file=sys.stderr)
        return 4
    local = git("rev-parse", "HEAD")
    base = publication_base(local, push_enabled)
    with TemporaryDirectory(prefix="raypetal-publish-") as directory:
        root = Path(directory) / "site"
        root.mkdir()
        snapshot_git = checkout_snapshot(root, base)
        # 발행 여부는 base(main)에 커밋된 상태를 기준으로 판정한다.
        schedule = journal_md.read_schedule(root)
        if schedule.get("last_published_date") == args.date:
            print(f"이미 발행했습니다: {args.date} KST")
            return "skip"
        pending = pending_posts(schedule, args.date)
        if not pending:
            print(f"발행할 예정 글이 없습니다: {args.date} KST")
            return "empty"
        _, slug = pending[0]
        apply_publication(schedule, slug, args.date)
        write_schedule(root, schedule)
        print(command(sys.executable, "scripts/build_site.py", cwd=root))
        print(command("/bin/bash", "scripts/check.sh", cwd=root))
        verify_visibility(root, slug, pending[1:])
        commit = insert_publication(snapshot_git, base, slug, args.date)
        deliver(local, commit, push_enabled)
        print(f"발행 완료: {slug} · {args.date} {PUBLISH_TIME} KST · 12개 언어판")
        return "published"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    now = datetime.now(KST)
    parser.add_argument("--date", default=now.date().isoformat())
    parser.add_argument("--time", default=now.strftime("%H:%M"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not journal_md.is_iso_date(args.date) or not valid_time(args.time):
        parser.error("날짜는 YYYY-MM-DD, 시각은 HH:MM(KST)이어야 합니다.")

    try:
        if args.dry_run:
            return 0 if dry_run(args) in ("wait", "empty", "dry-run") else 1
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with (STATE_DIR / LOCK_FILE).open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("발행기가 이미 실행 중입니다.", file=sys.stderr)
                return 1
            result = run(args, push_enabled=os.environ.get("RAYPETAL_PUSH") == "1")
            return result if isinstance(result, int) else (
                0 if result in ("wait", "skip", "empty", "published") else 1)
    except subprocess.CalledProcessError as exc:
        print(f"명령 실패: {exc.cmd[0]}\n{exc.stdout or ''}{exc.stderr or ''}", file=sys.stderr)
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError) as exc:
        print(f"발행 중단: {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
