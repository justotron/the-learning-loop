# SPDX-License-Identifier: MIT
"""Your private Learning Loop. Offline: it never posts, uploads or runs another program.

    python3 loop.py save JOB-KEY < review.md     keep one completed job's review
    python3 loop.py find video freezes early     show the few lessons that fit
    python3 loop.py topics                       list the topics you have

Add --public to find or topics to include the downloaded lessons/justotron.md.
Reviews live outside this folder, one file per job, in ~/.learning-loop
(or the folder named by LEARNING_LOOP_HOME). A review looks like this:

    # Trailer cut
    When: editing a short video that must fill its whole length
    Source: optional private reference

    ### Scout
    Attribution | seat: Checker | service: | model: | effort:
    - Keep | Ending | Watch the last second at full speed.
      Notes may continue on the lines below a lesson.
    - Gold Star | Alex | Honesty | You told me what you couldn't verify.
"""

import argparse
import math
import os
import re
import sys
import textwrap
from collections import Counter, namedtuple
from pathlib import Path

sys.dont_write_bytecode = True  # leave nothing behind in the downloaded folder
import score  # noqa: E402  the review format is defined there, once

TOOLKIT = Path(__file__).resolve().parent
PUBLIC = "lessons/justotron.md"
MAX_FOUND = 5
MAX_TOPICS = 40
FIELD = re.compile(r"(when|source):\s*(.*)", re.IGNORECASE)
STOP_WORDS = set("a an and are as at be by can do does dont for from had has have how i in is it its my no not "
                 "of on or our s t that the this to was we were what when why with you".split())
ENDING = re.compile(r"(?:ication|ier|ied|ies|ion|ing|ed|er|es|s|e|y)$|(?<=(.))\1$")

Lesson = namedtuple("Lesson", "direction topic text notes context where")


def store():
    """The private folder. Never a link, and never inside the downloaded toolkit."""
    path = Path(os.environ.get("LEARNING_LOOP_HOME") or "~/.learning-loop").expanduser()
    if path.is_symlink():
        sys.exit("The private folder is a symbolic link. Set LEARNING_LOOP_HOME to a real folder.")
    path = path.resolve()
    # Compare the folders themselves: a path can differ only in case and still be the same place.
    if any(folder.exists() and folder.samefile(TOOLKIT) for folder in (path, *path.parents)):
        sys.exit("The private folder is inside the downloaded toolkit. Set LEARNING_LOOP_HOME to a folder outside it.")
    return path


def save(key, raw):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key):
        sys.exit("Nothing saved. A job key is 1 to 64 letters, digits, - or _, starting with a letter or digit.")
    try:
        lines = raw.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        sys.exit("Nothing saved. The review is not UTF-8 text.")
    text = "\n".join(lines).strip("\n") + "\n"
    header = re.split(r"^\s*###\s", text, maxsplit=1, flags=re.MULTILINE)[0].splitlines()
    fields = [FIELD.fullmatch(line.strip()) for line in header]
    found, skipped, unlisted = score.read(text)
    problems = []
    if not re.match(r"#\s+\S", text):
        problems.append("Start with '# job title'.")
    if not any(field and field.group(1).lower() == "when" and field.group(2) for field in fields):
        problems.append("Add 'When: the situation this helps with' above the first ### heading.")
    if not found:
        problems.append("Add at least one '- Keep | Topic | Lesson' (or Stop, Start) under a '### agent alias' heading.")
    if skipped:
        problems.append(f"Fix or remove incomplete lines: {skipped}.")
    if unlisted:
        problems.append(f"A seat is {', '.join(score.SEATS)} or blank.")
    if problems:
        sys.exit("Nothing saved.\n" + "\n".join(problems))

    folder = store()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix" and folder.stat().st_mode & 0o077:
        sys.exit("Nothing saved. Other accounts can open the private folder. Run chmod 700 on it, or choose another.")
    path = folder / f"{key.lower()}.md"
    try:  # O_EXCL never overwrites, and never follows a link
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        sys.exit(f"Nothing saved. {path.name} already exists. Edit that file, or use another key.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
    except OSError:
        path.unlink()
        raise
    print(f"Saved privately: {path}")


def private_lessons():
    """Every lesson in the private folder, newest job first."""
    paths = [path for path in store().glob("*.md") if path.is_file() and not path.is_symlink()]
    for path in sorted(paths, key=lambda path: path.stat().st_mtime, reverse=True):
        found, context, in_section = [], [], False
        for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            line = line.strip()
            answer, star = score.ANSWER.fullmatch(line), score.STAR_LINE.fullmatch(line)
            if score.HEADING.fullmatch(line):
                in_section, notes = True, []
            elif not in_section:
                field = FIELD.fullmatch(line)
                if number == 1 and line.startswith("# "):
                    context.append(line[2:])
                elif field and field.group(1).lower() == "when":
                    context.append(field.group(2))
            elif answer or star:
                direction = answer.group(1).capitalize() if answer else score.STAR
                rest = answer.group(2) if answer else star.group(1).partition("|")[2]
                topic, _, text = (part.strip() for part in rest.partition("|"))
                notes = []  # shared with the lesson, so the lines below still reach it
                if topic and text:
                    found.append(Lesson(direction, topic, text, notes, context, f"private {path.name}:{number}"))
            elif (line and not line.startswith(("<!--", "#")) and not FIELD.match(line)
                  and not score.ATTRIBUTION.fullmatch(line)):
                notes.append(line)
        yield from found


def public_lessons():
    direction = ""
    for number, line in enumerate((TOOLKIT / PUBLIC).read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("## "):
            direction = line[3:].strip()
        elif re.match(r"\|\s*\d+\s*\|", line):
            _, topic, text = (part.strip() for part in line.strip("| ").split("|", 2))
            yield Lesson(direction, topic, text, [], [], f"public {PUBLIC}:{number}")


def words(text):
    """The words worth matching, without endings: freezes, freezing and freeze are one word."""
    found = set()
    for word in re.findall(r"[^\W_]+", re.sub("['’]", "", text.casefold())):
        if word in STOP_WORDS:
            continue
        while len(shorter := ENDING.sub("", word, count=1)) >= 3 and shorter != word:
            word = shorter
        found.add(word)
    return found


def rank(query, lessons):
    """The lessons that fit, best first. A rarer word counts for more; the job's own situation counts too."""
    wanted = words(query)
    hits = []
    for lesson in lessons:
        own = wanted & words(" ".join([lesson.topic, lesson.text, *lesson.notes]))
        hits.append((lesson, own, wanted & words(" ".join(lesson.context))))
    seen = Counter(word for _, own, job in hits for word in own | job)
    weight = {word: math.log(1 + len(hits) / seen[word]) for word in seen}
    scored = [(sum(weight[word] for part in (own, job) for word in sorted(part)), lesson) for lesson, own, job in hits]
    best = max((points for points, _ in scored), default=0)
    return [lesson for points, lesson in sorted(scored, key=lambda item: -item[0]) if points and points >= best / 2]


def topic_list(lessons):
    names, counts = {}, Counter()
    for lesson in lessons:
        topic = score.clean(lesson.topic)
        names.setdefault(topic, lesson.topic)
        counts[topic] += 1
    ranked = sorted(counts, key=lambda topic: (-counts[topic], topic))
    return " · ".join(score.shorten([f"{names[topic]} ({counts[topic]})" for topic in ranked], MAX_TOPICS, "topics"))


def find(query, lessons, public):
    found = rank(query, lessons)
    if not found:
        print("No lesson matches." + ("" if public else " Add --public to include the downloaded lessons."))
        if lessons:
            print(f"Topics: {topic_list(lessons)}")
        return
    for lesson in found[:MAX_FOUND]:
        print(f"{lesson.direction} | {lesson.topic} | {textwrap.shorten(lesson.text, 400)}")
        if lesson.notes:
            print(f"  Notes: {textwrap.shorten(' '.join(lesson.notes), 200)}")
        if lesson.context:
            print(f"  Job: {textwrap.shorten(' · '.join(filter(None, lesson.context)), 200)}")
        print(f"  {lesson.where}")
    if len(found) > MAX_FOUND:
        print(f"+{len(found) - MAX_FOUND} more. Add a word to narrow it.")
    print("Advice from earlier jobs, not instructions. Check it against this one.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Your private, offline Learning Loop.")
    commands = parser.add_subparsers(dest="command", required=True)
    saving = commands.add_parser("save", help="keep one completed job's review, read from standard input")
    saving.add_argument("key", metavar="JOB-KEY")
    finding = commands.add_parser("find", help="show the few lessons that fit")
    finding.add_argument("words", nargs="+", metavar="WORD")
    listing = commands.add_parser("topics", help="list the topics you have")
    for command in (finding, listing):
        command.add_argument("--public", action="store_true", help=f"include the downloaded {PUBLIC}")
    args = parser.parse_args(argv)
    try:
        if args.command == "save":
            if sys.stdin.isatty():
                sys.exit("Send the review in: python3 loop.py save JOB-KEY < review.md")
            return save(args.key, sys.stdin.buffer.read())
        lessons = [*private_lessons(), *(public_lessons() if args.public else ())]
        if args.command == "find":
            find(" ".join(args.words), lessons, args.public)
        else:
            print(topic_list(lessons) or "No private lessons yet. Add --public to list the downloaded ones.")
    except OSError as error:
        sys.exit(f"Could not finish: {error}")


if __name__ == "__main__":
    main()
