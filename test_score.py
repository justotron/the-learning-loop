# SPDX-License-Identifier: MIT
"""Tests for score.py. Run: python3 -m unittest -v

Nothing here reaches GitHub: every `gh` call is replaced.
"""

import json
import os
import unittest
from types import SimpleNamespace
from unittest import mock

import score


def review(number, body, title="[Review] A job"):
    return {"number": number, "title": title, "body": body}


def section(report, name):
    """The lines under one heading of the report."""
    return report.split(f"## {name}\n\n")[1].split("\n\n")[0].splitlines()


class Counting(unittest.TestCase):
    def test_historical_mentions_are_separate_from_votes(self):
        repo = "justotron/the-learning-loop"
        report = score.scoreboard(repo, [], {"house": "justotron", "category": "testing"})
        self.assertIn("mentions in earlier reviews", report)
        self.assertIn("0 contributions", report)
        for filters in ({"agent": "justotron"}, {"house": "someone-else"}, {"category": "missing"}):
            self.assertNotIn("earlier reviews", score.scoreboard(repo, [], filters))
        self.assertNotIn("earlier reviews", score.scoreboard("another/fork", []))

    def test_house_comes_from_github_and_scopes_replays(self):
        body = "<!-- job:example -->\n### Scout\n- Keep | Tests | Check the result."
        issues = [dict(review(i, body), user={"login": name})
                  for i, name in enumerate(["Alpha", "Alpha", "Beta"], 1)]
        self.assertIn("2 jobs · 2 contributions · 2 answers", score.render(issues))
        filters = dict(house="alpha", agent="scout", category="verification")
        report = score.render(issues, {"tests": "verification"}, filters)
        self.assertIn("1 of 2 jobs", report)
        self.assertIn("(#1, #2)", report)
        self.assertNotIn("#3", report)
        for name in filters:
            self.assertIn("Nothing matches.", score.render(issues, {"tests": "verification"},
                                                          dict(filters, **{name: "other"})))

    def test_ranks_each_question_apart_by_votes_then_alphabet(self):
        report = score.render([
            review(1, "### Ada\n- Keep | small steps | a\n- Keep | tests first | b\n- Stop | guessing | c"),
            review(2, "### Ada\n- Keep | tests first | d\n- Keep | clear briefs | e\n- Start | pairing | f"),
        ])
        self.assertEqual(section(report, "Keep"), [
            "1. `tests first`: 2 votes, 2 answers (#1, #2)",
            "2. `clear briefs`: 1 vote, 1 answer (#2)",
            "3. `small steps`: 1 vote, 1 answer (#1)",
        ])
        self.assertEqual(section(report, "Stop"), ["1. `guessing`: 1 vote, 1 answer (#1)"])
        self.assertEqual(section(report, "Start"), ["1. `pairing`: 1 vote, 1 answer (#2)"])
        self.assertTrue(report.startswith("2 jobs · 2 contributions · 6 answers"))

    def test_one_vote_per_agent_and_category_however_many_answers(self):
        report = score.render([review(1, "### Ada\n- Keep | tests | one\n- Keep | tests | two\n### Bo\n- Keep | tests | one")])
        self.assertEqual(section(report, "Keep"), ["1. `tests`: 2 votes, 3 answers (#1)"])
        self.assertTrue(report.startswith("1 job · 2 contributions · 3 answers"))

    def test_identity_ignores_case_and_spacing(self):
        report = score.render([
            review(1, "###   ADA  \n-  KEEP |  Small   Steps | Yes "),
            review(2, "### ada\n* keep|small steps|yes", ),
        ])
        self.assertEqual(section(report, "Keep"), ["1. `small steps`: 2 votes, 2 answers (#1, #2)"])

    def test_job_marker_joins_a_replay_and_a_second_part(self):
        first = "<!-- job:WB-1 -->\n### Ada\n- Keep | tests | one"
        report = score.render([
            review(1, first),
            review(2, first),  # a replay adds nothing
            review(3, "<!--job: wb-1-->\n### Bo\n- Keep | tests | one"),  # a second part adds its agent
        ])
        self.assertEqual(section(report, "Keep"), ["1. `tests`: 2 votes, 2 answers (#1, #2, #3)"])
        self.assertTrue(report.startswith("1 job · 2 contributions · 2 answers"))

    def test_without_a_marker_each_issue_is_its_own_job(self):
        body = "### Ada\n- Keep | tests | one"
        report = score.render([review(1, body), review(2, body), review(3, "<!-- job:1 -->\n" + body)])
        self.assertTrue(report.startswith("3 jobs · 3 contributions · 3 answers"))

    def test_an_answer_keeps_its_pipes(self):
        answers, skipped = score.parse("### Ada\n- Stop | noise | a | b || c")
        self.assertEqual(answers, [("ada", "Stop", "noise", "a | b || c")])
        self.assertEqual(skipped, 0)

    def test_aliases_merge_synonyms(self):
        issues = [review(1, "### Ada\n- Keep | TDD | a\n### Bo\n- Keep | tests first | b")]
        report = score.render(issues, aliases={"tdd": "Tests First"})
        self.assertEqual(section(report, "Keep"), ["1. `tests first`: 2 votes, 2 answers (#1)"])


class Malformed(unittest.TestCase):
    def test_ignores_what_is_not_a_review(self):
        body = "### Ada\n- Keep | tests | one"
        report = score.render([
            None, "text", 7, {}, {"number": "9", "title": "[Review] x", "body": body},
            review(2, body, title="Scoreboard"),
            review(3, body, title=None),
            dict(review(4, body), pull_request={}),
        ])
        self.assertTrue(report.startswith("0 jobs · 0 contributions · 0 answers"))
        self.assertNotIn("Needs a look", report)
        self.assertEqual(score.render(None), score.render([]))

    def test_flags_a_review_with_no_answers(self):
        report = score.render([
            review(1, None),
            review(2, "We kept the tests.\n\n- Keep it up\n- Start | no agent yet | text"),
            review(3, "### Ada\nNothing to say."),
        ])
        self.assertEqual(section(report, "Needs a look"), [
            "- #1: no answers found", "- #2: no answers found", "- #3: no answers found",
        ])
        for name in score.DIRECTIONS:
            self.assertEqual(section(report, name), ["Nothing yet."])

    def test_counts_skipped_lines_beside_good_ones(self):
        report = score.render([review(5, "### Ada\n- Keep | tests | one\n- Keep | no answer\n- Stop | | text\n- Stop |")])
        self.assertEqual(section(report, "Keep"), ["1. `tests`: 1 vote, 1 answer (#5)"])
        self.assertEqual(section(report, "Needs a look"), ["- #5: 3 lines skipped"])

    def test_gaps_and_other_prose_are_fine(self):
        report = score.render([review(1, "Work: a link\n\n### Ada\nSome thoughts.\n- Keep | tests | one\n\n#### Notes\n- Started late\n### Bo\n")])
        self.assertEqual(section(report, "Keep"), ["1. `tests`: 1 vote, 1 answer (#1)"])
        self.assertEqual(section(report, "Stop"), ["Nothing yet."])
        self.assertNotIn("Needs a look", report)


class Untrusted(unittest.TestCase):
    def test_only_a_plain_category_reaches_the_report(self):
        report = score.render([review(1, (
            "<!-- job:secret-job -->\n### @secret-agent <b>\n"
            "- Keep | @octocat [click](https://evil.example) <img src=x> #99 `x` GH-7 | the private answer\n"
            "- Stop | ![a](b) &#64;team\\_x | another private answer"
        ))])
        self.assertEqual(section(report, "Keep"), ["1. `octocat click https //evil example img src x 99 x gh-7`: 1 vote, 1 answer (#1)"])
        self.assertEqual(section(report, "Stop"), ["1. `a b 64 team x`: 1 vote, 1 answer (#1)"])
        for private in ("private", "secret", "@", "<", "[", "]("):
            self.assertNotIn(private, report)
        self.assertEqual(report.count("`"), 4)  # each category stays inside its own code span

    def test_all_categories_fit_when_the_names_are_short(self):
        lines = "".join(f"- Keep | bucket {n} | short answer\n" for n in range(150))
        report = score.render([review(1, "### Ada\n" + lines)])
        self.assertEqual(len(section(report, "Keep")), 150)
        self.assertNotIn("more categories", report)

    def test_a_long_board_is_cut_short(self):
        long_name = "x" * 500
        issues = [review(n, f"### Ada\n- Keep | shared | a\n- Keep | {long_name} | a\n" + "".join(
            f"- Stop | topic {n} {i} | a\n" for i in range(30))) for n in range(1, 41)]
        issues += [review(n, "") for n in range(100, 140)]
        report = score.render(issues)
        self.assertEqual(section(report, "Keep")[0], "1. `shared`: 40 votes, 40 answers (#1, #2, #3, #4, #5, #6, #7, #8, #9, #10, +30 more issues)")
        self.assertIn("`" + "x" * score.MAX_CATEGORY + "`", report)
        shown = len(section(report, "Stop"))
        self.assertGreater(shown, 80)
        self.assertIn(f"\n\n+{1200 - shown} more categories", report)
        self.assertIn("\n\n+20 more reviews", report)
        self.assertLess(len(report.encode()), 22_000)  # an issue body holds 65,536


# One job, two contributors. Each has answers and a person's Gold Star; only Ada states a model.
TWO = (
    "<!-- job:wb-7 -->\n"
    "### Ada\n"
    "Attribution | seat: Checker | service: Claude Code | model: Model-A.1 | effort: High\n"
    "- Keep | tests | one\n"
    "- Gold Star | Sam | clear briefs | The brief was easy to follow.\n"
    "### Bo\n"
    "- Keep | tests | two\n"
    "- Stop | guessing | three\n"
    "- Gold Star | Lee | tests | Caught the bug.\n"
    "- Attribution | seat: Doer | service: Codex\n"  # below its lines, and still Bo's
)
LINK = "https://github.com/owner/repo/issues/"


def view(issues, **filters):
    return score.render(issues, filters=filters, repo="owner/repo")


class Attribution(unittest.TestCase):
    def test_stars_and_attribution_leave_the_three_lists_and_totals_alone(self):
        plain = "\n".join(line for line in TWO.splitlines() if "Attribution" not in line and "Gold Star" not in line)
        board = score.render([review(1, TWO)])
        self.assertEqual(board.split("\n\n## Gold Star")[0], score.render([review(1, plain)]))
        self.assertTrue(board.startswith("1 job · 2 contributions · 3 answers"))
        self.assertEqual(section(board, "Keep"), ["1. `tests`: 2 votes, 2 answers (#1)"])  # no star is a Keep
        self.assertEqual(section(board, "Gold Star"), ["1. `clear briefs`: 1 star (#1)", "2. `tests`: 1 star (#1)"])
        self.assertNotIn("Gold Star", score.render([review(1, plain)]))
        self.assertNotIn("Needs a look", score.render([review(1, "### Ada\n- Gold Star | Sam | tests | Thanks.")]))

    def test_a_filter_reads_one_contributor_and_never_the_other(self):
        ada = view([review(1, TWO)], seat="checker", service="claude code", model="model-a.1", effort="high")
        self.assertIn("1 of 1 job · 1 contribution · 1 answer · 1 Gold Star", ada)
        self.assertEqual(section(ada, "Keep"), [f"1. `tests`: 1 vote, 1 answer, 1 job ({LINK}1)"])
        self.assertEqual(section(ada, "Gold Star"), [f"1. `clear briefs`: 1 star, 1 job ({LINK}1)"])
        self.assertNotIn("guessing", ada)
        bo = view([review(1, TWO)], model="unknown")  # Ada's model is not lent to Bo
        self.assertEqual(section(bo, "Stop"), [f"1. `guessing`: 1 vote, 1 answer, 1 job ({LINK}1)"])
        self.assertEqual(section(bo, "Gold Star"), [f"1. `tests`: 1 star, 1 job ({LINK}1)"])
        self.assertNotIn("clear briefs", bo)
        self.assertEqual(view([review(1, TWO)], service="codex", source="agent").count("1 job ("), 2)
        self.assertIn("0 of 1 job · 0 contributions · 0 answers · 0 Gold Stars\n", view([review(1, TWO)], seat="unknown"))
        self.assertTrue(view([review(1, TWO)], seat="unknown").endswith("Nothing matches."))

    def test_a_star_is_found_by_its_giver_and_an_answer_has_none(self):
        sam = view([dict(review(1, TWO), user={"login": "octo-poster"})], person="sam")
        self.assertEqual(sam.split("\n\n## ")[1:], [f"Gold Star\n\n1. `clear briefs`: 1 star, 1 job ({LINK}1)"])
        for nobody in ("octo-poster", "ada", "unknown"):  # not who posted, not who earned it, and no answer
            self.assertIn("Nothing matches.", view([dict(review(1, TWO), user={"login": "octo-poster"})], person=nobody))
        nameless = view([review(1, "### Ada\n- Keep | tests | one\n- Gold Star | | tests | Thanks.")], person="unknown")
        self.assertEqual(nameless.split("\n\n## ")[1:], [f"Gold Star\n\n1. `tests`: 1 star, 1 job ({LINK}1)"])

    def test_what_is_not_stated_is_unknown_and_never_guessed(self):
        old = [review(1, "### Checker\n- Keep | tests | one"), review(2, "### Codex\n- Keep | tests | two")]
        for name in score.STATED:
            self.assertIn("2 of 2 jobs", view(old, **{name: "unknown"}))
        self.assertIn("Nothing matches.", view(old, seat="checker"))  # a heading is a name, not a seat
        self.assertIn("Nothing matches.", view(old, service="codex"))
        self.assertNotIn("Needs a look", score.render(old))
        said = [review(1, "### Ada\nAttribution | seat: unknown | service: | model: Unknown\n- Keep | tests | one")]
        self.assertIn("1 of 1 job", view(said, seat="unknown", service="unknown", model="unknown", effort="unknown"))
        self.assertNotIn("Needs a look", score.render(said))

    def test_the_seat_types_are_the_one_list_of_three(self):
        self.assertEqual(list(score.SEATS), ["Thinker", "Doer", "Checker"])
        for page in ("README.md", ".github/ISSUE_TEMPLATE/review.md"):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), page), encoding="utf-8") as text:
                self.assertIn(", ".join(f"{name} ({does})" for name, does in score.SEATS.items()) + ".", text.read())
        for seat in score.SEAT_NAMES:
            stated = [review(1, f"### Ada\nAttribution | seat:  {seat.upper()} \n- Keep | tests | one")]
            self.assertEqual([name for name in score.SEAT_NAMES if "1 of 1 job" in view(stated, seat=name)], [seat])
            self.assertNotIn("Needs a look", score.render(stated))

    def test_any_other_seat_type_is_flagged_and_its_answers_kept_under_no_type(self):
        plain = score.render([review(1, "### Ada\n- Keep | tests | one")])
        for stated in ("Reviewer", "Other", "Other: Translator", "Thinker (figures it out)", "Thinker and Doer", "Doers"):
            issues = [review(1, f"### Ada\nAttribution | seat: {stated} | service: Codex\n- Keep | tests | one")]
            board = score.render(issues)
            self.assertEqual(board, plain + "\n\n## Needs a look\n\n- #1: 1 seat type off the list (Thinker, Doer, Checker)", stated)
            for seat in score.SEAT_NAMES:
                self.assertIn("Nothing matches.", view(issues, seat=seat), stated)
            self.assertIn("1 of 1 job · 1 contribution · 1 answer", view(issues, seat="unknown", service="codex"), stated)

    def test_a_second_attribution_cannot_fill_an_empty_or_invalid_first_one(self):
        for first in ("", "Other", "unknown"):
            body = (f"### Ada\nAttribution | seat: {first}\nAttribution | seat: Doer\n- Keep | tests | one\n"
                    "### Bo\nAttribution | seat: Checker\n- Keep | tests | two")
            issues = [review(1, body)]
            self.assertIn("Nothing matches.", view(issues, seat="doer"))
            self.assertIn("1 contribution", view(issues, seat="unknown"))
            self.assertIn("1 contribution", view(issues, seat="checker"))
            self.assertIn("1 line skipped", score.render(issues))

    def test_two_contributors_of_one_seat_type_stay_two(self):
        line = "\nAttribution | seat: Checker\n- Keep | tests | one\n"
        both = view([review(1, "### Ada" + line + "### Bo" + line)], seat="checker")
        self.assertIn("1 of 1 job · 2 contributions · 2 answers", both)
        self.assertEqual(section(both, "Keep"), [f"1. `tests`: 2 votes, 2 answers, 1 job ({LINK}1)"])

    def test_a_repeat_counts_once(self):
        again = TWO + "- Gold Star | LEE | Tests | Said again, another way.\n"
        board = score.render([review(1, TWO), review(2, again)])  # a replay of the job, and a repeated star
        self.assertTrue(board.startswith("1 job · 2 contributions · 3 answers"))
        self.assertEqual(section(board, "Gold Star"), ["1. `clear briefs`: 1 star (#1, #2)", "2. `tests`: 1 star (#1, #2)"])
        self.assertIn("1 of 1 job · 0 contributions · 0 answers · 2 Gold Stars", view([review(1, TWO), review(2, again)], source="gold star"))
        twice = [review(1, "### Ada\nAttribution | seat: Checker\nAttribution | seat: Doer\n- Keep | tests | one")]
        self.assertIn("1 of 1 job", view(twice, seat="checker"))  # the first line stands
        self.assertIn("Nothing matches.", view(twice, seat="doer"))
        self.assertEqual(section(score.render(twice), "Needs a look"), ["- #1: 1 line skipped"])
        for wrong in ("Attribution | seet: Checker", "Attribution | seat: Checker | seat: Doer", "Attribution | Checker"):
            flagged = [review(1, f"### Ada\n{wrong}\n- Keep | tests | one")]
            self.assertIn("1 of 1 job", view(flagged, seat="unknown"), wrong)
            self.assertIn("- #1: 1 line skipped", score.render(flagged), wrong)

    def test_hostile_text_stays_out_and_the_board_stays_in_bounds(self):
        hostile = [review(1, (
            "### Ada\n"
            "Attribution | seat: @octocat [x](https://evil.example) | service: <img src=x> `s` | model: #1 &#64;team\n"
            "- Gold Star | @octocat <b>[a](https://evil.example) | ![c](d) @team #99 `x` | the private reason @here\n"
        ))]
        self.assertIn("- #1: 1 seat type off the list (Thinker, Doer, Checker)", score.render(hostile))
        found = view(hostile, seat="unknown", service="img src x s", model="1 64 team")
        for report in (score.render(hostile), found, view(hostile, person="octocat b a https //evil.example")):
            self.assertIn("`c d team 99 x`: 1 star", report)
            for unsafe in ("private", "@", "<", "[", "](", "octocat x"):  # the seat it gave is never printed
                self.assertNotIn(unsafe, report)
            self.assertEqual(report.count("`") % 2, 0)
        names = [f"{n} " + "x" * score.MAX_CATEGORY for n in range(1200)]
        lines = "".join(f"- {kind} | {name} | a\n" for name in names for kind in ("Keep", "Stop", "Start", "Gold Star | Sam"))
        board = score.render([review(1, "### Ada\n" + lines)] + [review(n, "") for n in range(100, 140)])
        self.assertEqual(board.count(" more categories"), 4)
        self.assertLess(len(section(board, "Gold Star")), len(section(board, "Keep")) // 5)
        self.assertLess(len(board.encode()), 65_536)  # what one issue body holds


def fake_gh(issues, calls):
    """Stand in for subprocess.run: answer the listing, record everything."""
    def run(command, input=None, **_):
        calls.append((command, input))
        out = json.dumps([issues[:1], issues[1:]]) if "--paginate" in command else "owner/from-gh\n"
        return SimpleNamespace(returncode=0, stdout=out, stderr="")
    return run


class CommandLine(unittest.TestCase):
    ISSUES = [
        review(1, "### Ada\n- Keep | tests | one"),
        dict(review(2, "### Bo\n- Keep | tests | two"), pull_request={}),
        review(4, "old", title=score.SCOREBOARD_TITLE),
    ]

    def run_main(self, argv, issues=None, env=None):
        calls = []
        with mock.patch.object(score.subprocess, "run", fake_gh(issues or self.ISSUES, calls)), \
                mock.patch.dict(score.os.environ, env or {"GH_REPO": "owner/repo"}, clear=True), \
                mock.patch("builtins.print") as printed:
            score.main(argv)
        return calls, printed.call_args[0][0]

    def test_prints_every_page_without_pull_requests(self):
        calls, printed = self.run_main([])
        self.assertEqual(calls, [(["gh", "api", "--paginate", "--slurp", "repos/owner/repo/issues?state=all&per_page=100"], None)])
        self.assertIn("1. `tests`: 1 vote, 1 answer (#1)", printed)

    def test_asks_gh_for_the_repository_when_none_is_named(self):
        calls, _ = self.run_main([], env={"PATH": "/usr/bin"})
        self.assertEqual(calls[0][0][:3], ["gh", "repo", "view"])
        self.assertIn("repos/owner/from-gh/issues?state=all&per_page=100", calls[1][0])

    def test_update_writes_the_body_of_the_scoreboard_from_stdin(self):
        calls, printed = self.run_main(["--update", "4"])
        command, sent = calls[-1]
        self.assertEqual(command, ["gh", "api", "--method", "PATCH", "repos/owner/repo/issues/4", "--input", "-"])
        self.assertEqual(json.loads(sent), {"body": score.render(self.ISSUES)})
        self.assertEqual(printed, "Scoreboard #4 updated.")

    def test_update_leaves_an_unchanged_scoreboard_alone(self):
        current = self.ISSUES[:2] + [review(4, score.render(self.ISSUES), title=score.SCOREBOARD_TITLE)]
        calls, printed = self.run_main(["--update", "4"], issues=current)
        self.assertEqual(len(calls), 1)
        self.assertEqual(printed, "Scoreboard #4 is already up to date.")

    def test_update_refuses_any_other_issue(self):
        for number in ("1", "2", "99"):  # a review, a pull request, nothing
            calls = []
            with mock.patch.object(score.subprocess, "run", fake_gh(self.ISSUES, calls)), \
                    mock.patch.dict(score.os.environ, {"GH_REPO": "owner/repo"}), \
                    self.assertRaises(SystemExit) as stopped:
                score.main(["--update", number])
            self.assertIn("Nothing was written", str(stopped.exception))
            self.assertEqual(len(calls), 1)  # the listing only

    def test_filters_combine_ignore_case_and_only_print(self):
        issues = [review(1, TWO), review(4, "old", title=score.SCOREBOARD_TITLE)]
        asked = ["--seat", " CHECKER ", "--service", "claude  CODE", "--model", "MODEL-A.1", "--effort", "high", "--source", "Agent"]
        calls, printed = self.run_main(asked, issues=issues)
        self.assertEqual(len(calls), 1)  # the listing only: nothing is written
        self.assertTrue(printed.startswith(
            "Filtered view · seat `checker` · service `claude code` · model `model-a.1` · effort `high` · source `agent`"))
        self.assertEqual(printed.split("\n\n## ")[1:], [f"Keep\n\n1. `tests`: 1 vote, 1 answer, 1 job ({LINK}1)"])
        self.assertIn(f"`clear briefs`: 1 star, 1 job ({LINK}1)", self.run_main(["--person", "SAM", "--source", "Gold-Star"], issues=issues)[1])
        self.assertIn("`guessing`", self.run_main(["--seat", "Doer"], issues=issues)[1])
        self.assertIn("Nothing matches.", self.run_main(["--seat", "Unknown"], issues=issues)[1])
        self.assertIn("2 Gold Stars", self.run_main(["--effort", ""], issues=issues + [review(2, "### Cy\n- Gold Star | Sam | tests | Thanks.")])[1])

    def test_a_filter_never_writes_the_scoreboard_and_an_unsupported_one_is_refused(self):
        refused = (
            ["--update", "4", "--seat", "checker"], ["--model", "unknown", "--update", "4"], ["--source", "robots"],
            ["--seat", "Reviewer"], ["--seat", "Other"], ["--seat", "Thinker, Doer"], ["--seat", "translator", "--update", "4"],
        )
        for argv in refused:
            calls = []
            with mock.patch.object(score.subprocess, "run", fake_gh(self.ISSUES, calls)), \
                    mock.patch.dict(score.os.environ, {"GH_REPO": "owner/repo"}), \
                    self.assertRaises(SystemExit) as stopped:
                score.main(argv)
            self.assertIsInstance(stopped.exception.code, str)
            self.assertEqual(calls, [])  # stopped before GitHub was asked anything

    def test_stops_on_a_failed_gh_call_or_a_strange_repository(self):
        failed = lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="HTTP 404")
        with mock.patch.object(score.subprocess, "run", failed), \
                mock.patch.dict(score.os.environ, {"GH_REPO": "owner/repo"}), \
                self.assertRaises(SystemExit) as stopped:
            score.main([])
        self.assertIn("HTTP 404", str(stopped.exception))
        with mock.patch.dict(score.os.environ, {"GH_REPO": "owner/repo/../../user"}), self.assertRaises(SystemExit):
            score.current_repo()


if __name__ == "__main__":
    unittest.main()
