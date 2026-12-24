# SPDX-License-Identifier: MIT
"""Check the title and body of a local draft. Never post or print its contents."""

import re
import sys
import unicodedata
from pathlib import Path

import score

RISKS = {
    "contact or account": r"@|(?:\+?\d[ .()-]*){9,}",
    "link or network address": r"://|\bwww\.|\b[\w-]+\.(?:lan|co\.uk|com\.au)\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|\]\(",
    "file path": r"(?:^|[\s(])(?:[a-z]:[\\/]|[~.]{0,2}/)\w|\b\w+/[\w.-]+/",
    "credential or identifier": r"\b(?:password|secret|token|key)\s*[:=]|\b(?:password|secret|token)\s+is\s+\S+|\bbearer\s+\S+|"
                                r"BEGIN .*PRIVATE KEY|\b[\da-f]{8,}\b|[\w-]{28,}",
    "hidden content or reference": r"<!--|<img\b|#\d+|[\u200b-\u200f\u202a-\u202e\u2066-\u2069]",
}


def warnings(text):
    for number, line in enumerate(text.splitlines(), 1):
        for description, pattern in RISKS.items():
            if re.search(pattern, line, re.IGNORECASE):
                yield f"Line {number} may contain a {description}."


def review_warnings(text):
    """Check an entire public preview: the usual warnings plus its shape. Never quote the draft."""
    yield from warnings(text)
    lines = [line.strip() for line in text.splitlines()]
    for number, line in enumerate(lines, 1):
        if re.search(r"(?i:\bsource\s*:)|\b[A-Z]{2,}-[0-9]{2,}\b", line):
            yield f"Line {number} may contain an internal reference."
        # Bare web addresses, HTML and entities: stricter than a private draft needs.
        if re.search(r"<[a-z!/?]|&#?\w+;|\b[\w-]+\.(?:com|org|net|io|ai|dev|app|internal|local|corp)\b",
                     line, re.IGNORECASE):
            yield f"Line {number} may contain a web address or hidden markup."
    if any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Zl", "Zp") and c not in "\t\r\n" for c in text):
        yield "The draft contains an invisible or control character."
    if not lines or not re.fullmatch(r"\[Review\]\s+\S.*", lines[0]):
        yield "Line 1 must be [Review] and a short title."
    body = [line for line in lines[1:] if line]
    if not body or not re.fullmatch(r"When:\s*\S.*", body[0]):
        yield "The first line after the title must be When: and the general situation."
    answered = []  # one flag for each ### alias section
    for line in body[1:]:
        if score.HEADING.fullmatch(line):
            answered.append(False)
        elif answered and score.ANSWER.fullmatch(line):
            answered[-1] = True
        elif not (answered and (score.ATTRIBUTION.fullmatch(line) or score.STAR_LINE.fullmatch(line))):
            answered.append(False)  # an unrelated line fails the whole preview
            break
    _, skipped, unlisted = score.read("\n".join(body[1:]))
    if not answered or not all(answered) or skipped or unlisted:
        yield ("After When, use only ### alias sections, each with a complete Keep, Stop or Start line. "
               "Attribution and Gold Star lines are optional.")


if __name__ == "__main__":
    args = sys.argv[1:]
    public = args[:1] == ["--review"]
    if len(args) != 1 + public:
        sys.exit("Usage: python3 check.py [--review] draft.md")
    try:
        draft = Path(args[-1]).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        sys.exit("Could not read the draft. Check the file path and save it as UTF-8 text.")
    if not draft.strip():
        sys.exit("Empty draft.")
    problems = list((review_warnings if public else warnings)(draft))
    if problems:
        sys.exit("\n".join(problems))
    print("No common patterns found. Read the full draft for names, private facts and clues about the work.")
