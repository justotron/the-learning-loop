# SPDX-License-Identifier: MIT
import unittest
from pathlib import Path

from check import review_warnings, warnings

PREVIEW = "[Review] Delivery\n\nWhen: Sending a result.\n\n### Scout\n- Keep | Evidence | Check the receipt.\n"


class Draft(unittest.TestCase):
    def test_checks_title_and_body_without_echoing_them(self):
        for example in ("sample@example.com", "+1 555 010 9999", "/home/example/data",
                        "https://example.org", "192.0.2.1", "token=example", "<!-- note -->",
                        "ghp_" + "x" * 36, "work #123"):
            for text in (example + "\nBody", "Title\n" + example):
                found = list(warnings(text))
                self.assertTrue(found)
                self.assertNotIn(example, " ".join(found))

    def test_allows_an_ordinary_lesson(self):
        self.assertEqual(list(warnings("[Review] Delivery\n### Scout\n- Keep | Evidence | Check the receipt.")), [])


class Preview(unittest.TestCase):
    def test_allows_a_whole_preview_and_the_template(self):
        more = ("Attribution | seat: Doer | model:\n- Gold Star | Alex | Honesty | You said what was unchecked.\n"
                "### Ada\n* stop | Scope | Guessing.\n")
        template = Path(__file__).parent / ".github/ISSUE_TEMPLATE/review.md"
        body = template.read_text(encoding="utf-8").split("---\n", 2)[2]
        for text in (PREVIEW, PREVIEW + more, "[Review] Reconnecting\n" + body):
            self.assertEqual(list(review_warnings(text)), [])

    def test_rejects_anything_else_without_echoing_it(self):
        extras = ("Source: zebra", "- Stop | Sharing | example.co.uk", "- Keep | Links | example.lan",
                  "- Keep | Note | The password is zebra", "- Keep | Notes | See ABC-123 for zebra", "# zebra", "zebra notes", "<span hidden>zebra</span>", "<!-- job:zebra -->",
                  "[//]: # (zebra)", "- Keep | zebra |", "- Keep | Evidence | See zebra.example.com today.",
                  "- Keep | Evidence | zebra&#64;home", "- Keep | Evidence | zebra\U000e0041",
                  "Attribution | owner: zebra", "Attribution | seat: zebra", "### zebra",
                  "- Gold Star | zebra")
        whole = [PREVIEW + extra for extra in extras]
        whole += [PREVIEW.replace(old, new) for old, new in (
            ("[Review] Delivery", "# zebra"), ("[Review] Delivery", "[Review] "), ("When: Sending a result.", "When:"),
            ("### Scout\n", ""), ("- Keep | Evidence | Check the receipt.", "- Gold Star | A | Care | zebra"))]
        for text in whole:
            found = list(review_warnings(text))
            self.assertTrue(found, ascii(text))
            self.assertNotIn("zebra", " ".join(found))
