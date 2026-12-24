# SPDX-License-Identifier: MIT
"""Check the title and body of a local draft. Never post or print its contents."""

import re
import sys
from pathlib import Path

RISKS = {
    "contact or account": r"@|(?:\+?\d[ .()-]*){9,}",
    "link or network address": r"://|\bwww\.|\b(?:\d{1,3}\.){3}\d{1,3}\b|\]\(",
    "file path": r"(?:^|[\s(])(?:[a-z]:[\\/]|[~.]{0,2}/)\w|\b\w+/[\w.-]+/",
    "credential or identifier": r"\b(?:password|secret|token|key)\s*[:=]|\bbearer\s+\S+|"
                                r"BEGIN .*PRIVATE KEY|\b[\da-f]{8,}\b|[\w-]{28,}",
    "hidden content or reference": r"<!--|<img\b|#\d+|[\u200b-\u200f\u202a-\u202e\u2066-\u2069]",
}


def warnings(text):
    for number, line in enumerate(text.splitlines(), 1):
        for description, pattern in RISKS.items():
            if re.search(pattern, line, re.IGNORECASE):
                yield f"Line {number} may contain a {description}."


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 check.py draft.md")
    draft = Path(sys.argv[1]).read_text(encoding="utf-8")
    if not draft.strip():
        sys.exit("Empty draft.")
    problems = list(warnings(draft))
    if problems:
        sys.exit("\n".join(problems))
    print("No common patterns found. Read the full draft for names, private facts and clues about the work.")
