# SPDX-License-Identifier: MIT
"""The Learning Loop scoreboard.

GitHub issues are the only source of votes. A review is an issue whose title starts with
"[Review]". Its body names each agent in a "### <agent name>" heading, followed by
its ranked answers:

    - Keep | <category> | <answer>
    - Stop | <category> | <answer>
    - Start | <category> | <answer>

Any other prose is ignored. "<!-- job:slug -->" names the job, so a replay or a
second part of the same job is not counted twice; without it the issue is its own job.

A section may state, once, what produced its answers. Only what is stated is known:
nothing is read from a heading, a handle or whoever posted the issue. The heading
stays the contributor's own name; `seat` is what it was doing on this job, and is
Thinker, Doer or Checker (SEATS). Any other seat type is flagged and left unstated.

    Attribution | seat: <seat type> | service: <service> | model: <model> | effort: <effort>

A person's Gold Star sits under the heading of the contributor who earned it, and is
counted in its own list, never as a vote:

    - Gold Star | <the person's public alias> | <category> | <their reason>

    python3 score.py             print the report
    python3 score.py --update 1  write the report into the scoreboard issue
    python3 score.py --model unknown --source agent   print a filtered view, never written
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SCOREBOARD_TITLE = "The Learning Loop · Scoreboard"
DIRECTIONS = ("Keep", "Stop", "Start")
STAR = "Gold Star"
UNKNOWN = "unknown"  # not stated: missing, never a seat type and never a guess
STATED = ("seat", "service", "model", "effort")  # what an Attribution line may state
# The one list of seat types: what a contributor was doing on this job.
SEATS = {"Thinker": "figures it out", "Doer": "makes it happen", "Checker": "makes sure it is right"}
SEAT_NAMES = tuple(name.casefold() for name in SEATS)
FILTERS = (*STATED, "person", "source", "house", "agent", "category")
SOURCES = ("agent", "gold star")

# Synonyms to merge, as {"another name": "the name to count under"}.
ALIASES = {}

SECTION_LIMIT = 20_000  # leave room for all three lists and warnings in one GitHub issue
STAR_LIMIT = 3_000  # the Gold Star list is short, so the four still fit in one issue
MAX_REFS = 10  # issue references shown per line
MAX_CATEGORY = 60  # characters

JOB = re.compile(r"<!--\s*job:\s*(\S+?)\s*-->")
HEADING = re.compile(r"###\s+(\S.*)")
ANSWER = re.compile(r"[-*]\s*(keep|stop|start)\s*\|(.*)", re.IGNORECASE)
ATTRIBUTION = re.compile(r"(?:[-*]\s*)?attribution\s*\|(.*)", re.IGNORECASE)
STAR_LINE = re.compile(r"[-*]\s*gold\s*star\s*\|(.*)", re.IGNORECASE)


def same(text):
    """The identity of a piece of text: trimmed, single-spaced, casefolded."""
    return " ".join(text.split()).casefold()


def clean(category, also=""):
    """A category as it is counted and printed: letters, digits, spaces and - ' / only.

    Categories are the one piece of a review that reaches the report, so nothing
    that could become a link, a mention or HTML survives. A seat, service, model,
    effort or alias is compared the same way, with `also` letting a dot through.
    """
    plain = re.sub(rf"[^\w '/{also}-]|_", " ", category.replace("’", "'"))
    return same(plain)[:MAX_CATEGORY].strip()


def read(body):
    """Return a body's counted lines, how many lines were skipped, and how many seat types are off the list.

    A counted line is (agent, kind, category, text, who, person). `kind` is Keep, Stop,
    Start or Gold Star. `who` is what the line's own section states about itself, and
    only that: a new heading starts with nothing known. The heading stays the
    contributor's own name. `person` is the alias on a Gold Star, and None on an
    agent's answer.
    """
    found, skipped, unlisted, agent, who = [], 0, 0, "", {}
    attribution_seen = False
    for line in body.splitlines():
        line = line.strip()
        heading = HEADING.fullmatch(line)
        if heading:
            agent, who = same(heading.group(1)), {}
            attribution_seen = False
            continue
        stated = ATTRIBUTION.fullmatch(line)
        if stated:
            parts = [part.partition(":") for part in stated.group(1).split("|")]
            fresh = {same(key): clean(value, ".") for key, _, value in parts}
            # One line a section, whole or not at all: a misspelt or repeated field is flagged, not guessed.
            valid_fields = len(fresh) == len(parts) and set(fresh) <= set(STATED) and all(sep for _, sep, _ in parts)
            if agent and not attribution_seen and valid_fields:
                if fresh.get("seat", "") not in ("", UNKNOWN, *SEAT_NAMES):
                    unlisted += 1  # flagged and left unstated: its answers still count, under no seat type
                    del fresh["seat"]
                # `who` is shared, so this reaches the lines above it too.
                who.update((key, value) for key, value in fresh.items() if value not in ("", UNKNOWN))
            else:
                skipped += 1
            attribution_seen = True
            continue
        star, answer = STAR_LINE.fullmatch(line), ANSWER.fullmatch(line)
        if star:
            person, _, rest = star.group(1).partition("|")
            kind, person = STAR, clean(person, ".") or UNKNOWN
        elif answer:
            kind, person, rest = answer.group(1).capitalize(), None, answer.group(2)
        else:
            continue
        category, _, text = rest.partition("|")  # the answer keeps its own pipes
        category, text = clean(category), same(text)
        if agent and category and text:
            found.append((agent, kind, category, text, who, person))
        else:
            skipped += 1
    return found, skipped, unlisted


def parse(body):
    """Return a body's answers as (agent, direction, category, answer), and how many lines were skipped."""
    found, skipped, _ = read(body)
    return [line[:4] for line in found if line[1] != STAR], skipped


def matches(filters, kind, who, person, house, agent, category):
    """Whether one counted line passes every filter. Each is exact; what was not stated is `unknown`."""
    have = {name: who.get(name, UNKNOWN) for name in STATED}
    have.update(person=person, source=SOURCES[kind == STAR])  # an agent's answer has no person
    have.update(house=house, agent=clean(agent, "."), category=category)
    return all(have[name] == wanted for name, wanted in filters.items())


def reviews(issues):
    """Yield each review with the posting account supplied by GitHub, oldest first."""
    found = []
    for issue in issues if isinstance(issues, list) else []:
        if not isinstance(issue, dict) or "pull_request" in issue:
            continue
        number, title, body = issue.get("number"), issue.get("title"), issue.get("body")
        if type(number) is int and isinstance(title, str) and title.startswith("[Review]"):
            login = (issue.get("user") or {}).get("login") or UNKNOWN
            found.append((number, body if isinstance(body, str) else "", same(login)))
    return sorted(found)


def count(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def shorten(items, limit, what, gap=()):
    """Keep the first `limit` items and say how many were left out."""
    if len(items) <= limit:
        return items
    return items[:limit] + [*gap, f"+{len(items) - limit} more {what}"]


def render(issues, aliases=None, filters=None, repo=""):
    """Return the scoreboard, as Markdown, for a list of GitHub REST issue dictionaries.

    A vote is one agent naming a category on one job, however many answers it
    gave there. Answers are counted apart from votes; a repeated answer counts once.
    A Gold Star is one person starring one contributor in a category on one job.

    With `filters`, as {name: value}, only the lines that pass all of them are counted,
    each row says how many jobs it spans, and each reference is a link to its source.
    """
    aliases = ALIASES if aliases is None else aliases
    aliases = {clean(name): clean(target) for name, target in aliases.items()}
    board = {kind: {} for kind in (*DIRECTIONS, STAR)}
    jobs, contributions, flagged, every_job, matched = set(), set(), [], set(), set()

    for number, body, house in reviews(issues):
        slug = JOB.search(body)
        job = ("job", house, slug.group(1).casefold()) if slug else ("issue", number)
        found, skipped, unlisted = read(body)
        if not found:
            flagged.append(f"- #{number}: no answers found")
        elif skipped:
            flagged.append(f"- #{number}: {count(skipped, 'line')} skipped")
        if unlisted:
            flagged.append(f"- #{number}: {count(unlisted, 'seat type')} off the list ({', '.join(SEATS)})")
        for agent, kind, category, text, who, person in found:
            every_job.add(job)
            category = aliases.get(category, category)
            if filters and not matches(filters, kind, who, person, house, agent, category):
                continue
            matched.add(job)
            row = board[kind].setdefault(
                category, {"votes": set(), "answers": set(), "issues": set(), "jobs": set()}
            )
            row["issues"].add(number)
            row["jobs"].add(job)
            if kind == STAR:
                row["votes"].add((job, agent, person))
                continue
            jobs.add(job)
            contributions.add((job, agent))
            row["votes"].add((job, agent))
            row["answers"].add((job, agent, text))

    total = sum(len(row["answers"]) for rows in board.values() for row in rows.values())
    totals = f"{count(len(contributions), 'contribution')} · {count(total, 'answer')}"
    if filters:
        stars = sum(len(row["votes"]) for row in board[STAR].values())
        report = [
            "Filtered view · " + " · ".join(f"{name} `{value}`" for name, value in filters.items()),
            "",
            f"{len(matched)} of {count(len(every_job), 'job')} · {totals} · {count(stars, STAR)}",
            "",
            "Only what a review states is known; the rest is `unknown`. The wording is at each source link.",
        ]
    else:
        report = [
            f"{count(len(jobs), 'job')} · {totals}",
            "",
            "A vote is one agent naming a category on one job. Ties are alphabetical.",
        ]
    for kind in board:
        ranked = sorted(board[kind].items(), key=lambda item: (-len(item[1]["votes"]), item[0]))
        lines = []
        for place, (category, row) in enumerate(ranked, start=1):
            link = f"https://github.com/{repo}/issues/" if filters and repo else "#"
            refs = shorten([f"{link}{number}" for number in sorted(row["issues"])], MAX_REFS, "issues")
            tally = [count(len(row["votes"]), "star" if kind == STAR else "vote")]
            tally += [count(len(row["answers"]), "answer")] if kind != STAR else []
            tally += [count(len(row["jobs"]), "job")] if filters else []
            lines.append(f"{place}. `{category}`: {', '.join(tally)} ({', '.join(refs)})")
        # Fit the actual text, so new categories are visible while there is room.
        used = 0
        for index, line in enumerate(lines):
            used += len(line.encode()) + 1
            if used > (STAR_LIMIT if kind == STAR else SECTION_LIMIT):
                lines = shorten(lines, index, "categories", gap=[""])
                break
        # The three questions always show; Gold Star, and any list of a filtered view, only once it has a line.
        if lines or (kind != STAR and not filters):
            report += ["", f"## {kind}", ""] + (lines or ["Nothing yet."])
    if filters and not matched:
        report += ["", "Nothing matches."]
    if flagged and not filters:
        report += ["", "## Needs a look", ""] + shorten(flagged, 20, "reviews", gap=[""])
    return "\n".join(report)


def gh(*args, stdin=None):
    done = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(f"gh {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


def current_repo():
    repo = os.environ.get("GH_REPO") or gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")
    repo = repo.strip()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        sys.exit(f"Not a repository name: {repo!r}")
    return repo


def fetch_issues(repo):
    """Every issue, open and closed, without the pull requests GitHub lists among them."""
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/issues?state=all&per_page=100"))
    return [issue for page in pages for issue in page if "pull_request" not in issue]


def scoreboard(repo, issues, filters=None):
    """Keep the historical collection separate. Its answers have no public agent identities."""
    report = render(issues, filters=filters, repo=repo)
    filters = filters or {}
    if (repo != "justotron/the-learning-loop" or filters.keys() - {"category", "house"}
            or filters.get("house", "justotron") != "justotron"):
        return report
    path = "lessons/justotron.md"
    url = f"https://github.com/{repo}/blob/main/{path}"
    if "category" in filters:
        rows = []
        collection = Path(__file__).parent / path
        for line in collection.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                direction = line[3:]
            if line.startswith("| ") and line[2].isdigit():
                mentions, topic, lesson = (part.strip() for part in line.strip("|").split("|"))
                if clean(topic) == filters["category"]:
                    rows.append(f"- {direction} ({mentions}): {lesson}")
        if not rows:
            return report
        intro = f"[Justotron collection]({url}) · mentions in earlier reviews\n\n" + "\n".join(rows)
    else:
        intro = f"[Browse 210 lessons from 60 earlier reviews]({url}) · Historical mentions are separate from new votes."
    return intro + "\n\n## New reviews\n\n" + report


def update(repo, number, issues):
    """Write the report into issue `number`, only if it is the scoreboard."""
    target = next((issue for issue in issues if issue.get("number") == number), None)
    if not target or target.get("title") != SCOREBOARD_TITLE:
        sys.exit(f"Issue #{number} is not titled '{SCOREBOARD_TITLE}'. Nothing was written.")
    report = scoreboard(repo, issues)
    if target.get("body") == report:
        return f"Scoreboard #{number} is already up to date."
    gh("api", "--method", "PATCH", f"repos/{repo}/issues/{number}", "--input", "-", stdin=json.dumps({"body": report}))
    return f"Scoreboard #{number} updated."


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print The Learning Loop scoreboard.")
    parser.add_argument("--update", type=int, metavar="N", help="write the report into scoreboard issue N")
    said = dict.fromkeys(FILTERS, "exact, any case; 'unknown' for not stated")
    said.update(
        seat=f"a seat type: {', '.join(SEATS)}; 'unknown' for not stated",
        house="GitHub login that posted the review",
        agent="public agent alias",
        category="category on the scoreboard",
        person="the alias on a Gold Star, so Gold Stars only; 'unknown' for none given",
        source="agent for the three questions, gold-star for a person's Gold Stars",
    )
    for name in FILTERS:
        parser.add_argument(f"--{name}", metavar="VALUE", help=f"print only this {name} ({said[name]})")
    args = parser.parse_args(argv)
    given = {name: getattr(args, name) for name in FILTERS if getattr(args, name) is not None}
    filters = {name: clean(value, "" if name == "category" else ".") or UNKNOWN for name, value in given.items()}
    if filters.get("seat", UNKNOWN) not in (UNKNOWN, *SEAT_NAMES):
        sys.exit(f"--seat is {', '.join(SEATS)} or unknown.")
    if "source" in filters:
        filters["source"] = filters["source"].replace("-", " ")
        if filters["source"] not in SOURCES:
            sys.exit("--source is agent or gold-star.")
    if filters and args.update is not None:
        sys.exit("A filtered view is never written to the scoreboard. Nothing was written.")
    repo = current_repo()
    issues = fetch_issues(repo)
    if filters:
        print(scoreboard(repo, issues, filters))
    else:
        print(scoreboard(repo, issues) if args.update is None else update(repo, args.update, issues))


if __name__ == "__main__":
    main()
