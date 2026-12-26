#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Write agent-docs/README.md: every line of work, its parts and the questions each one answers.

Usage: index_agent_docs.py [--check], from the repository root.

Nested folders become nested entries. A part with working notes is marked as not settled. `--check`
writes nothing and exits 1 if the index is out of date.
"""

import argparse
import re
import sys
from pathlib import Path

DOCS = Path("agent-docs")
INDEX = DOCS / "README.md"
DECISIONS, STATUS, NOTES = "decisions.md", "status.md", "lab-notes.md"
INDENT = "  "


def anchor(heading: str) -> str:
    """Return the link target GitHub gives a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def entries(folder: Path, depth: int = 0) -> list[str]:
    """Return the index lines for a folder, its questions and its parts."""
    title = f"{INDENT * depth}- **{folder.name}**"
    for name, label in ((STATUS, "in flight"), (NOTES, "lab notes, not settled")):
        path = folder / name
        if path.exists():
            title += f" · [{label}]({path.relative_to(DOCS).as_posix()})"
    lines = [title]
    decisions = folder / DECISIONS
    if decisions.exists():
        link = decisions.relative_to(DOCS).as_posix()
        questions = re.findall(r"^### (.+)$", decisions.read_text(encoding="utf-8"), re.MULTILINE)
        lines += [f"{INDENT * (depth + 1)}- [{q}]({link}#{anchor(q)})" for q in questions]
    for part in sorted(path for path in folder.iterdir() if path.is_dir()):
        lines += entries(part, depth + 1)
    return lines


def main() -> None:
    """Write the index, or check it."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="fail if the index is out of date")
    check = parser.parse_args().check
    folders = sorted(path for path in DOCS.iterdir() if path.is_dir())
    text = "\n".join(["# Agent docs", "", *(line for f in folders for line in entries(f)), ""])
    if not check:
        INDEX.write_text(text, encoding="utf-8")
    elif not INDEX.exists() or INDEX.read_text(encoding="utf-8") != text:
        sys.exit(f"{INDEX} is out of date: run {Path(__file__).name}")


if __name__ == "__main__":
    main()
