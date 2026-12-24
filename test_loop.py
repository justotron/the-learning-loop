# SPDX-License-Identifier: MIT
"""Tests for loop.py. Made-up reviews, temporary folders, no network."""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = """# Trailer cut
When: editing a short video for launch
Source: vault-77

### Scout
Attribution | seat: Checker | service: | model: | effort:
- Keep | Ending | Watch the last second at Full Speed.
  It looked fine as a thumbnail.
  Only playback showed the stall.
- Stop | Motion | Don't let the picture freeze early.
- Gold Star | Alex | Honesty | You said what you couldn't verify.
"""
OTHER = """# Ledger cleanup
When: reconciling invoices
### Scout
- Start | Merging | Agree the merge order first.
"""


def tree(folder):
    return {str(path.relative_to(folder)): path.read_bytes() if path.is_file() else None
            for path in folder.rglob("*")}


class Loop(unittest.TestCase):
    """Each test runs a fresh copy of the toolkit, as someone who downloaded it would."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.kit, self.home = self.base / "toolkit", self.base / "private"
        (self.kit / "lessons").mkdir(parents=True)
        for name in ("loop.py", "score.py", "lessons/justotron.md"):
            shutil.copy(HERE / name, self.kit / name)
        self.before = tree(self.kit)

    def tearDown(self):
        self.assertEqual(tree(self.kit), self.before, "the downloaded folder changed")

    def run_loop(self, *args, review="", home=None, ok=True, **env):
        env = {**os.environ, "LEARNING_LOOP_HOME": str(home or self.home), "PATH": "", **env}  # no gh, no git
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        # Some Macs keep compiled files elsewhere. Put them beside the source, so a stray one is caught.
        start = "import runpy, sys; sys.pycache_prefix = None; sys.path.insert(0, '.'); sys.argv.pop(0); " \
                "runpy.run_path('loop.py', run_name='__main__')"
        done = subprocess.run([sys.executable, "-c", start, "loop.py", *args], cwd=self.kit, env=env, capture_output=True,
                              input=review if isinstance(review, bytes) else review.encode())
        out, err = done.stdout.decode(), done.stderr.decode()
        self.assertEqual(done.returncode == 0, ok, out + err)
        self.assertNotIn("Traceback", err)
        return out + err

    def test_saves_one_owner_only_file_and_never_overwrites(self):
        self.run_loop("save", "Trailer-1", review=REVIEW)
        saved = self.home / "trailer-1.md"
        self.assertEqual(saved.read_text(encoding="utf-8"), REVIEW)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)
        self.run_loop("save", "trailer-1", review=OTHER, ok=False)
        self.assertEqual(saved.read_text(encoding="utf-8"), REVIEW)

    def test_default_folder_is_in_the_home_directory(self):
        self.run_loop("save", "job", review=REVIEW, LEARNING_LOOP_HOME="", HOME=str(self.base),
                      USERPROFILE=str(self.base))
        self.assertTrue((self.base / ".learning-loop" / "job.md").is_file())

    def test_refuses_unsafe_keys_and_incomplete_reviews(self):
        for key in ("../job", "a/b", ".hidden", "a.b", "", "a b", "a\n", "x" * 65):
            self.run_loop("save", key, review=REVIEW, ok=False)
        for review in ("", b"\xff\xfe", REVIEW.replace("# Trailer cut\n", ""), REVIEW.replace("When:", "Then:"),
                       REVIEW.replace("### Scout\n", ""), REVIEW + "- Start | Topic |\n",
                       REVIEW.replace("Checker", "Wizard"), "# Job\n### Scout\nWhen: too late\n- Keep | A | B\n"):
            self.assertIn("Nothing saved", self.run_loop("save", "job", review=review, ok=False))
        self.assertFalse(self.home.exists())

    def test_never_writes_inside_the_toolkit(self):
        for home in (self.kit, self.kit / "mine", self.kit / "lessons", ".", "notes"):
            self.assertIn("inside", self.run_loop("save", "job", review=REVIEW, home=home, ok=False))
        other_case = self.base / "TOOLKIT"
        if other_case.exists():  # a disk that ignores case, as on a Mac
            self.run_loop("save", "job", review=REVIEW, home=other_case / "mine", ok=False)

    @unittest.skipUnless(os.name == "posix", "links and file modes")
    def test_never_follows_links_or_uses_a_shared_folder(self):
        outside = self.base / "outside.md"
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir(mode=0o700)
        self.home.symlink_to(elsewhere)
        self.assertIn("symbolic link", self.run_loop("save", "job", review=REVIEW, ok=False))
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.home.unlink()
        self.home.mkdir(mode=0o700)
        (self.home / "job.md").symlink_to(outside)
        self.run_loop("save", "job", review=REVIEW, ok=False)
        self.assertFalse(outside.exists())
        outside.write_text(REVIEW)
        self.assertIn("No lesson matches", self.run_loop("find", "freeze"))
        self.home.chmod(0o755)
        self.assertIn("chmod 700", self.run_loop("save", "new", review=REVIEW, ok=False))

    def test_finds_by_lesson_job_and_notes_with_a_reference(self):
        self.run_loop("save", "trailer", review=REVIEW)
        self.run_loop("save", "ledger", review=OTHER)
        found = self.run_loop("find", "VIDEO", "freezes", "early")
        self.assertTrue(found.startswith("Stop | Motion | Don't let the picture freeze early."), found)
        self.assertIn("private trailer.md:10", found)
        self.assertNotIn("ledger", found)
        self.assertIn("ledger.md:4", self.run_loop("find", "invoice"))  # only the job's situation says it
        self.assertIn("Full Speed", self.run_loop("find", "thumbnails"))  # only a note says it
        self.assertIn("Gold Star | Honesty", self.run_loop("find", "honesty"))
        self.assertNotIn("vault", self.run_loop("find", "launch"))
        self.assertIn("No lesson matches", self.run_loop("find", "vault"))

    def test_private_references_stay_in_the_file(self):
        review = REVIEW.replace("### Scout", "<!-- job:secretword -->\n### Scout") + "Source: privateword\n"
        self.run_loop("save", "sample", review=review)
        self.assertIn("No lesson matches", self.run_loop("find", "secretword", "privateword"))
        self.assertNotIn("secretword", self.run_loop("find", "launch"))
        self.assertNotIn("privateword", self.run_loop("find", "honesty"))

    def test_public_lessons_are_included_only_when_asked(self):
        self.run_loop("save", "trailer", review=REVIEW)
        self.assertNotIn("public lessons", self.run_loop("find", "freeze"))
        self.assertNotIn("Camera movement", self.run_loop("topics"))
        both = self.run_loop("find", "freeze", "--public")
        self.assertIn("private trailer.md", both)
        self.assertIn("public lessons/justotron.md:", both)
        topics = self.run_loop("topics", "--public")
        self.assertIn("Honesty (1)", self.run_loop("topics"))
        self.assertIn("Camera movement", topics)
        self.assertLess(len(topics), 2500)

    def test_everyday_searches_find_a_few_downloaded_lessons(self):
        for query, expected in (("video freezes early", "settle into a freeze"), ("notifications", "Notify only"),
                                ("merge", "merge order"), ("delivery", "deliver")):
            found = self.run_loop("find", "--public", *query.split())
            self.assertIn(expected, found.split("\n")[0] if " " in query else found)
            self.assertLessEqual(found.count("public lessons/"), 5)
            self.assertLess(len(found), 2500)

    def test_no_match_offers_topics_and_reading_creates_nothing(self):
        self.assertIn("--public", self.run_loop("find", "zebra"))
        self.assertIn("No private lessons yet", self.run_loop("topics"))
        self.assertIn("Topics: ", self.run_loop("find", "zebra", "--public"))
        self.assertIn("No lesson matches", self.run_loop("find", "the", "--public"))
        self.assertFalse(self.home.exists())


if __name__ == "__main__":
    unittest.main()
