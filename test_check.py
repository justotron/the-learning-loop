# SPDX-License-Identifier: MIT
import unittest

from check import warnings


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
