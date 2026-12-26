"""Tests for the agent docs index, run as a project's commit check runs it."""

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "config/skills/settle-docs/index_agent_docs.py"
INDEX = """\
# Agent docs

- **mapping**
  - [Does it keep scale?](mapping/decisions.md#does-it-keep-scale)
  - **matching** · [in flight](mapping/matching/status.md) · \
[lab notes, not settled](mapping/matching/lab-notes.md)
    - [Which matcher, and why?](mapping/matching/decisions.md#which-matcher-and-why)
"""


def run_script(repo: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [str(SCRIPT), *arguments], cwd=repo, capture_output=True, text=True, check=False
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Provide a repository with one line of work holding one unsettled part."""
    part = tmp_path / "agent-docs/mapping/matching"
    part.mkdir(parents=True)
    (part.parent / "decisions.md").write_text("# Mapping\n\n### Does it keep scale?\n\nNo.\n")
    (part / "decisions.md").write_text("# Matching\n\n### Which matcher, and why?\n\nA.\n")
    (part / "status.md").write_text("# Matching\n")
    (part / "lab-notes.md").write_text("# Matching\n\n### Not a settled question\n")
    return tmp_path


def test_index_nests_parts_and_marks_unsettled_ones(repo: Path) -> None:
    assert run_script(repo).returncode == 0
    assert (repo / "agent-docs/README.md").read_text() == INDEX
    assert run_script(repo, "--check").returncode == 0


def test_check_fails_until_a_new_question_is_indexed(repo: Path) -> None:
    assert run_script(repo, "--check").returncode == 1
    run_script(repo)
    with (repo / "agent-docs/mapping/decisions.md").open("a") as decisions:
        decisions.write("\n### Is it fast enough?\n\nYes.\n")
    stale = run_script(repo, "--check")
    assert stale.returncode == 1
    assert "out of date" in stale.stderr
    assert "fast enough" not in (repo / "agent-docs/README.md").read_text()
