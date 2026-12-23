"""F-044 저널 예약 발행 — 06:00 KST 하루 한 편 게이트 시험.

정적 빌드는 커밋된 발행 상태(publish.json)만 따르고, 예약 스크립트만 시각·날짜를 본다.
아래는 그 동작을 원격 없이 임시 폴더의 모의 원격(bare) 저장소로 검증한다 — 실제 네트워크·
launchctl 은 전혀 쓰지 않는다(모의시험).
"""
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import journal_md
from scripts import build_site as site

HERE = site.ROOT
SLUG1 = "2026-12-long-chain-tips"
SLUG2 = "2026-12-four-gardens"
SLUG3 = "2026-12-why-light-stops"
SCHEDULE = "content/journal/publish.json"
SCHEDULE_CONTRACT = "tests/fixtures/schedule_contract.txt"


def versioned_slug(slug):
    """A slug is scheduled (versioned) when it starts with an ISO date — `2026-12-13-…`."""
    return bool(re.match(r"\d{4}-\d{2}-\d{2}-", slug))


def versioned_slugs(slugs):
    return {slug for slug in slugs if versioned_slug(slug)}


def date_from_slug(slug):
    return slug[:10]


def read_listing_slugs(path):
    """Slugs of the versioned entries in a checked-in publish.json snapshot (`tests/fixtures/`)."""
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(document.get("posts", {}))


# The publisher's green gate runs `vendor/ipe_web_kit/vendor.py` inside the throwaway clone.
# On some developer machines that exact path is environmentally unwritable (the harness denies
# creating it), so the kit may live instead at `vendor/kit_tmp/ipe_web_kit`. Place the kit at the
# canonical path in the clone from whichever copy is present, so the publish flow can run.
KIT_SOURCES = ("vendor/ipe_web_kit", "vendor/kit_tmp/ipe_web_kit")


def install_kit(root):
    target = Path(root) / "vendor" / "ipe_web_kit"
    if target.exists():
        return
    for source in KIT_SOURCES:
        candidate = HERE / source
        if (candidate / "vendor.py").is_file():
            shutil.copytree(candidate, target)
            return

# 발행 전 기준 상태. 테스트는 운영 저장소의 `publish.json`(발행기가 06:00에 실제로 고치는
# 파일)을 복사하지 않고 이 픽스처를 명시적으로 써 넣는다 — 그래야 운영 스냅샷이 0편·1편·2편·
# 3편 어디에 있어도 같은 결과가 나온다.
FIXTURE_SCHEDULE = {
    "last_published_date": None,
    "posts": {
        SLUG1: {"date": "2026-12-13", "published": False},
        SLUG2: {"date": "2026-12-14", "published": False},
        SLUG3: {"date": "2026-12-15", "published": False},
    },
}

# All scheduled posts (every versioned slug in the checked-in schedule) must appear in the
# fixture, otherwise they become *unlisted* after the rewrite and, per the old rule, publish
# immediately — the journal would go live all at once instead of one post per day.


def write_fixture_schedule(root):
    """Copy the checked-in content tree with a deterministic, unpublished schedule.

    The operational `content/journal/publish.json` is flipped by the 06:00 publisher, so tests
    that assume nothing is published yet must build their own baseline instead of reading it.
    Every versioned slug in the operating schedule is carried over as `published: False` so the
    fixture hides exactly the same set of posts (and no new post leaks through as unlisted).
    """
    schedule = dict(FIXTURE_SCHEDULE)
    schedule["posts"] = dict(FIXTURE_SCHEDULE["posts"])
    operating = Path(root) / SCHEDULE
    if operating.exists():
        for slug, entry in journal_md.read_schedule(root)["posts"].items():
            if versioned_slug(slug) and slug not in schedule["posts"]:
                schedule["posts"][slug] = {"date": entry["date"], "published": False}
    contract = Path(root) / SCHEDULE_CONTRACT
    if contract.exists():
        for slug in versioned_slugs(read_listing_slugs(contract)):
            if slug not in schedule["posts"]:
                schedule["posts"][slug] = {"date": date_from_slug(slug), "published": False}
    operating.write_text(json.dumps(schedule, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class ScheduleGateTests(unittest.TestCase):
    """정적 빌드 게이트 — 커밋된 상태만 입력으로 쓰고 시각을 보지 않는다."""

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copytree(HERE / "content", self.root / "content")
        write_fixture_schedule(self.root)

    def schedule(self):
        return journal_md.read_schedule(self.root)

    def test_committed_schedule_hides_pending_posts_from_the_static_build(self):
        # 원본 3편은 12개 언어판 + Iris 검수를 갖췄지만 예약 상태가 published 가 아니므로 숨는다.
        self.assertEqual(journal_md.load_posts(self.root), {})

    def test_flipping_one_entry_publishes_only_that_post(self):
        schedule = self.schedule()
        schedule["posts"][SLUG1]["published"] = True
        (self.root / SCHEDULE).write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")
        posts = journal_md.load_posts(self.root)
        self.assertEqual(set(posts), {SLUG1})

    def test_unlisted_post_publishes_as_before_and_drafts_stay_hidden(self):
        schedule = self.schedule()
        del schedule["posts"][SLUG2]  # 예약표에 없는 글은 종전 규칙(12판·검수)대로 공개된다
        (self.root / SCHEDULE).write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")
        posts = journal_md.load_posts(self.root)
        self.assertEqual(set(posts), {SLUG2})
        self.assertNotIn("2026-12-garden-notes", posts)

    def test_schedule_entry_forms_and_validation(self):
        schedule = {"posts": {
            "a": "2026-12-13",                         # 날짜만 줄축 표기
            "b": {"date": "2026-12-14", "published": True, "published_on": "2026-12-14"},
        }}
        self.assertEqual(journal_md.schedule_entry(schedule, "a"), {"date": "2026-12-13"})
        self.assertIsNone(journal_md.schedule_entry(schedule, "c"))
        entry = journal_md.schedule_entry(schedule, "b")
        self.assertTrue(entry["published"])
        for bad in ("2026-13-01", {"date": "2026-12-1"}, {"date": "2026-12-14", "published": "yes"},
                    {"date": "2026-12-14", "published_on": "어제"}, 13, {"published": True}):
            with self.subTest(entry=bad):
                with self.assertRaises(ValueError):
                    journal_md.schedule_entry({"posts": {"x": bad}}, "x")

    def test_schedule_date_must_match_the_editions(self):
        schedule = self.schedule()
        schedule["posts"][SLUG1]["date"] = "2026-12-31"
        (self.root / SCHEDULE).write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "schedule date disagrees"):
            journal_md.load_posts(self.root)

    def test_malformed_schedule_fails_the_build_loudly(self):
        (self.root / SCHEDULE).write_text('{"posts": []}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "posts table"):
            journal_md.load_posts(self.root)


class PublisherSelectionTests(unittest.TestCase):
    def pending(self, schedule, today):
        sys.path.insert(0, str(HERE))
        from ops import journal_publish as publisher
        return publisher.pending_posts(schedule, today)

    def test_picks_the_earliest_due_post_only(self):
        schedule = {"posts": {
            SLUG3: {"date": "2026-12-15"},
            SLUG1: {"date": "2026-12-13"},
            SLUG2: {"date": "2026-12-14"},
        }}
        self.assertEqual(self.pending(schedule, "2026-12-13"), [("2026-12-13", SLUG1)])
        self.assertEqual(self.pending(schedule, "2026-12-15"), [
            ("2026-12-13", SLUG1), ("2026-12-14", SLUG2), ("2026-12-15", SLUG3)])
        schedule["posts"][SLUG1]["published"] = True
        self.assertEqual(self.pending(schedule, "2026-12-14"), [("2026-12-14", SLUG2)])

    def test_future_posts_and_published_posts_are_not_eligible(self):
        schedule = {"posts": {SLUG1: {"date": "2026-12-13", "published": True},
                              SLUG2: {"date": "2026-12-14"}}}
        self.assertEqual(self.pending(schedule, "2026-12-13"), [])
        self.assertEqual(self.pending(schedule, "2026-12-14"), [("2026-12-14", SLUG2)])


class LaunchAgentTemplateTests(unittest.TestCase):
    def test_ticks_only_at_six_kst_with_push_enabled(self):
        job = plistlib.loads((HERE / "ops/rest.ipe.raypetal-publish.plist").read_bytes())
        self.assertEqual(job["Label"], "rest.ipe.raypetal-publish")
        self.assertEqual(job["StartCalendarInterval"], [{"Hour": 6, "Minute": 0}])
        self.assertTrue(job["RunAtLoad"])
        self.assertEqual(job["EnvironmentVariables"]["RAYPETAL_PUSH"], "1")
        self.assertEqual(job["EnvironmentVariables"]["TZ"], "Asia/Seoul")
        self.assertIn("ops/journal_publish.py", job["ProgramArguments"][-1])


class PublishFlowTests(unittest.TestCase):
    """임시 클론 + 모의 원격(bare) 으로 돌리는 운영 모의시험 — 실제 원격·launchctl 없음."""

    base_check = "python3 vendor/ipe_web_kit/vendor.py verify . && python3 scripts/build_site.py --check\n"

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.remote = self.root / "remote.git"
        self.state = self.root / "state"
        for name in ("assets", "content", "ops", "scripts", "vendor"):
            shutil.copytree(HERE / name, self.repo / name,
                            ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        install_kit(self.repo)
        for name in (".gitignore", "CNAME"):
            shutil.copyfile(HERE / name, self.repo / name)
        # 운영 발행기가 고친 `publish.json` 을 물려받지 않도록 픽스처 기준 상태를 명시적으로 다시 쓴다.
        write_fixture_schedule(self.repo)
        # 외부 green gate 가 이 파일을 돌리므로 픽스처의 check 는 킷 검증·빌드 드리프트만 돌린다.
        (self.repo / "scripts/check.sh").write_text(self.base_check, encoding="utf-8")
        self.build()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Journal Test")
        self.git("config", "user.email", "journal@example.test")
        self.git("add", ".")
        self.git("commit", "-m", "Fixture")
        self.base = self.git("rev-parse", "HEAD")
        self.git("init", "--bare", "-b", "main", str(self.remote))
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "origin", "main")

    def build(self):
        subprocess.run([sys.executable, "scripts/build_site.py"], cwd=self.repo,
                       check=True, capture_output=True)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def publish(self, date, time, push=True, dry=False):
        argv = [sys.executable, "ops/journal_publish.py", "--date", date, "--time", time]
        if dry:
            argv.append("--dry-run")
        return subprocess.run(
            argv, cwd=self.repo, capture_output=True, text=True, timeout=120,
            env={**os.environ, "RAYPETAL_PUSH": "1" if push else "0",
                 "RAYPETAL_STATE_DIR": str(self.state), "PYTHONDONTWRITEBYTECODE": "1"},
        )

    def remote_git(self, *args):
        return subprocess.run(["git", "--git-dir", str(self.remote), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def remote_head(self):
        return self.remote_git("rev-parse", "main")

    def remote_show(self, path):
        return self.remote_git("show", f"main:{path}")

    def remote_tree(self):
        return self.remote_git("ls-tree", "-r", "--name-only", "main").splitlines()

    def remote_schedule(self):
        return json.loads(self.remote_show(SCHEDULE))

    def visible_slugs(self):
        """원격 main 의 public/ 에 페이지가 있는 글 — en 판(기본 언어 라우트) 기준."""
        return {line.split("/")[2] for line in self.remote_tree()
                if re.fullmatch(r"public/journal/\d{4}-\d{2}-[^/]+/index\.html", line)}

    def assert_result(self, result, expected=0):
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_before_six_kst_publishes_nothing(self):
        result = self.publish("2026-12-13", "05:59")
        self.assert_result(result)
        self.assertIn("대기", result.stdout)
        self.assertEqual(self.remote_head(), self.base)
        self.assertEqual(self.visible_slugs(), set())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_six_kst_publishes_exactly_the_first_scheduled_post(self):
        result = self.publish("2026-12-13", "06:00")
        self.assert_result(result)
        self.assertIn(f"발행 완료: {SLUG1}", result.stdout)
        self.assertEqual(self.visible_slugs(), {SLUG1})
        schedule = self.remote_schedule()
        self.assertTrue(schedule["posts"][SLUG1]["published"])
        self.assertEqual(schedule["posts"][SLUG1]["published_on"], "2026-12-13")
        self.assertEqual(schedule["last_published_date"], "2026-12-13")
        self.assertFalse(schedule["posts"][SLUG2]["published"])
        self.assertFalse(schedule["posts"][SLUG3]["published"])
        for lang in site.languages.SUPPORTED:
            route = "public/" if lang == "en" else f"public/{lang}/"
            self.assertIn(f"{route}journal/{SLUG1}/index.html", self.remote_tree())
        self.assertNotIn(f"public/journal/{SLUG2}/index.html", self.remote_tree())
        listing = self.remote_show("public/journal/index.html")
        self.assertIn(f"/journal/{SLUG1}/", listing)
        self.assertNotIn(SLUG2, listing)
        sitemap = self.remote_show("public/sitemap.xml")
        self.assertIn(f"/journal/{SLUG1}/", sitemap)
        self.assertNotIn(SLUG2, sitemap)

    def test_published_commit_touches_only_status_and_public(self):
        self.assert_result(self.publish("2026-12-13", "06:00"))
        commit = self.remote_head()
        changed = self.remote_git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).splitlines()
        self.assertTrue(changed)
        for path in changed:
            self.assertTrue(path.startswith("public/") or path == SCHEDULE, path)
        # 원고 3개는 발행 커밋에서 단 한 글자도 바뀌지 않는다.
        for slug in (SLUG1, SLUG2, SLUG3):
            diff = self.remote_git("diff", self.base, commit, "--", f"content/journal/{slug}")
            self.assertEqual(diff, "")
        # 카피 검수 도장은 발행 뒤에도 그대로다.
        for lang in ("ko", "en", "ja", "tr"):
            source = self.remote_show(f"content/journal/{SLUG1}/{lang}.md")
            self.assertIn("copy_review: iris", source)
            self.assertIn("copy_review_date: 2026-12-12", source)
        # 기존 공개 파일은 하나도 지워지지 않는다.
        deletions = [line for line in
                     self.remote_git("diff", "--name-status", self.base, commit, "--", "public").splitlines()
                     if line.startswith("D\t")]
        self.assertEqual(deletions, [])
        message = self.remote_git("log", "-1", "--format=%B", commit)
        self.assertIn(f"저널 발행: {SLUG1} (2026-12-13 06:00 KST)", message)
        self.assertIn("Room: 2026-12-08-8acf g23.빛을 잇는 꽃잎", message)
        self.assertIn("Room-Task: ", message)

    def test_same_day_rerun_changes_nothing(self):
        self.assert_result(self.publish("2026-12-13", "06:00"))
        head = self.remote_head()
        again = self.publish("2026-12-13", "09:30")
        self.assert_result(again)
        self.assertIn("이미 발행했습니다", again.stdout)
        self.assertEqual(self.remote_head(), head)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.visible_slugs(), {SLUG1})

    def test_next_day_publishes_the_next_post_once(self):
        self.assert_result(self.publish("2026-12-13", "06:00"))
        result = self.publish("2026-12-14", "06:00")
        self.assert_result(result)
        self.assertIn(f"발행 완료: {SLUG2}", result.stdout)
        self.assertEqual(self.visible_slugs(), {SLUG1, SLUG2})
        schedule = self.remote_schedule()
        self.assertEqual(schedule["last_published_date"], "2026-12-14")
        self.assertFalse(schedule["posts"][SLUG3]["published"])
        head = self.remote_head()
        self.assert_result(self.publish("2026-12-14", "12:00"))
        self.assertEqual(self.remote_head(), head)

    def test_catch_up_day_publishes_exactly_one_earliest_post(self):
        # 며칠 놓쳤어도 한 번의 실행은 정확히 한 편 — 가장 이른 예약 글부터.
        result = self.publish("2026-12-15", "06:00")
        self.assert_result(result)
        self.assertIn(f"발행 완료: {SLUG1}", result.stdout)
        self.assertEqual(self.visible_slugs(), {SLUG1})
        schedule = self.remote_schedule()
        self.assertEqual(schedule["last_published_date"], "2026-12-15")
        self.assertEqual(schedule["posts"][SLUG1]["published_on"], "2026-12-15")

    def test_gate_failure_stamps_nothing_and_retry_publishes_once(self):
        check = self.repo / "scripts/check.sh"
        check.write_text(self.base_check + "exit 8\n")
        self.git("add", "scripts/check.sh")
        self.git("commit", "-m", "Failing gate")
        self.git("push", "origin", "main")
        failing = self.remote_head()
        result = self.publish("2026-12-13", "06:00")
        self.assert_result(result, 1)
        self.assertEqual(self.remote_head(), failing)
        schedule = self.remote_schedule()
        self.assertFalse(schedule["posts"][SLUG1]["published"])
        self.assertIsNone(schedule["last_published_date"])
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), failing)

        self.git("checkout", self.base, "--", "scripts/check.sh")
        self.git("commit", "-m", "Restore gate")
        self.git("push", "origin", "main")
        self.assert_result(self.publish("2026-12-13", "06:00"))
        self.assert_result(self.publish("2026-12-13", "07:00"))
        published = [line for line in self.remote_git("log", "--format=%s", "main").splitlines()
                      if line.startswith("저널 발행: ")]
        self.assertEqual(published, [f"저널 발행: {SLUG1} (2026-12-13 06:00 KST)"])
        self.assertEqual(self.visible_slugs(), {SLUG1})

    def test_local_simulation_publishes_without_pushing(self):
        # RAYPETAL_PUSH 없이는 커밋을 검증만 하고 로컬 main 에 fast-forward — 원격은 그대로.
        self.assert_result(self.publish("2026-12-13", "06:00", push=False))
        local = self.git("rev-parse", "HEAD")
        self.assertNotEqual(local, self.base)
        self.assertEqual(self.remote_head(), self.base)
        self.assertIn(f"저널 발행: {SLUG1}", self.git("log", "-1", "--format=%s"))
        self.assert_result(self.publish("2026-12-13", "06:30", push=False))
        self.assertEqual(self.git("rev-parse", "HEAD"), local)
        self.assert_result(self.publish("2026-12-14", "06:00", push=False))
        self.assertIn(f"저널 발행: {SLUG2}", self.git("log", "-1", "--format=%s"))
        self.assertEqual(self.remote_head(), self.base)

    def test_dirty_clone_refuses_to_publish(self):
        (self.repo / "public/index.html").write_text("local edit\n", encoding="utf-8")
        before = self.git("status", "--porcelain")
        result = self.publish("2026-12-13", "06:00")
        self.assert_result(result, 4)
        self.assertIn("깨끗한 main", result.stderr)
        self.assertEqual(self.remote_head(), self.base)
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_separate_local_commit_blocks_push_mode_only(self):
        (self.repo / "local-note.txt").write_text("keep\n", encoding="utf-8")
        self.git("add", "local-note.txt")
        self.git("commit", "-m", "Local work")
        local = self.git("rev-parse", "HEAD")
        result = self.publish("2026-12-13", "06:00")
        self.assert_result(result, 1)
        self.assertIn("별도 로컬 커밋", result.stderr)
        self.assertEqual(self.remote_head(), self.base)
        # 모의(로컬) 모드에서는 로컬 커밋 위로 이어 붙인다.
        self.assert_result(self.publish("2026-12-13", "06:00", push=False))
        self.assertIn(f"저널 발행: {SLUG1}", self.git("log", "-1", "--format=%s"))
        self.assertEqual(self.git("rev-parse", "HEAD^"), local)

    def test_cli_rejects_impossible_dates_and_times(self):
        # 정규식만으로는 2026-13-01 · 25:00 · 6:00 을 못 걸러낸다 — 달력·시계로 검증한다.
        for date, time in (("2026-13-01", "06:00"), ("2026-12-13", "25:00"), ("2026-12-13", "6:00")):
            with self.subTest(date=date, time=time):
                result = self.publish(date, time)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("YYYY-MM-DD", result.stderr)

    def test_dry_run_touches_nothing(self):
        result = self.publish("2026-12-13", "05:59", dry=True)
        self.assert_result(result)
        self.assertIn("대기", result.stdout)
        result = self.publish("2026-12-13", "06:00", dry=True)
        self.assert_result(result)
        self.assertIn(SLUG1, result.stdout)
        self.assertEqual(self.remote_head(), self.base)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)


if __name__ == "__main__":
    unittest.main()
