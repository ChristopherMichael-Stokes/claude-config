"""Tests for the reply length guard hook."""

import importlib.util
import json
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

import pytest

HOOK_PATH = Path(__file__).resolve().parent.parent / "config" / "hooks" / "guard_reply_length.py"


def load_hook() -> ModuleType:
    """Import the hook script, which lives outside any package."""
    spec = importlib.util.spec_from_file_location("guard_reply_length", HOOK_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


hook = load_hook()

CAP = 500
TARGET = 180
LONG_WORDS = 1000


def words(count: int) -> str:
    """Return a reply of exactly 'count' words."""
    return " ".join(["word"] * count)


def review(reply: str | None, *, stop_hook_active: bool = False) -> str | None:
    payload = hook.HookPayload(stop_hook_active=stop_hook_active, last_assistant_message=reply)
    return hook.review_reply(payload)


def test_cap_is_five_hundred_words() -> None:
    assert hook.REPLY_WORD_CAP == CAP


def test_reply_of_exactly_the_cap_is_allowed() -> None:
    assert review(words(CAP)) is None


def test_reply_over_the_cap_is_blocked_naming_only_the_target() -> None:
    reason = review(words(CAP + 1))
    assert reason is not None
    assert f"{CAP + 1} words" in reason
    assert f"the target is {TARGET}." in reason
    assert f"{CAP} " not in reason


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_fenced_block_is_not_counted(fence: str) -> None:
    prose_words = 100
    reply = f"{words(prose_words)}\n{fence}python\n{words(LONG_WORDS)}\n{fence}\n"
    assert hook.count_reply_words(reply) == prose_words
    assert review(reply) is None


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_text_after_a_closed_block_is_counted(fence: str) -> None:
    before, after = 10, 20
    reply = f"{words(before)}\n{fence}\n{words(LONG_WORDS)}\n{fence}\n{words(after)}"
    assert hook.count_reply_words(reply) == before + after


def test_tilde_fence_is_not_closed_by_backticks() -> None:
    after = 7
    reply = f"~~~\n{words(LONG_WORDS)}\n```\n{words(5)}\n~~~\n{words(after)}"
    assert hook.count_reply_words(reply) == after


def test_two_blocks_are_both_removed() -> None:
    between = 3
    reply = f"```\n{words(50)}\n```\n{words(between)}\n~~~\n{words(50)}\n~~~"
    assert hook.count_reply_words(reply) == between


def test_unclosed_fence_counts_its_words() -> None:
    before, inside = 10, 20
    reply = f"{words(before)}\n```\n{words(inside)}"
    assert hook.count_reply_words(reply) == before + inside


def test_markdown_table_counts_cell_words_only() -> None:
    table = "| name | size |\n| --- | --- |\n| alpha | 10 |\n| beta | 20 |"
    cells = ["name", "size", "alpha", "10", "beta", "20"]
    assert hook.count_reply_words(table) == len(cells)


def test_punctuation_only_tokens_are_not_words() -> None:
    expected = ["a1", "b."]
    assert hook.count_reply_words("- * # --- | a1 b.") == len(expected)


def test_long_reply_is_allowed_when_a_stop_hook_already_continued_the_turn() -> None:
    assert review(words(LONG_WORDS), stop_hook_active=True) is None


def test_absent_message_is_allowed() -> None:
    assert hook.HookPayload.model_validate_json("{}").last_assistant_message is None
    assert review(None) is None


def test_null_message_is_allowed() -> None:
    payload = hook.HookPayload.model_validate_json('{"last_assistant_message": null}')
    assert hook.review_reply(payload) is None


def run_hook(stdin: str) -> subprocess.CompletedProcess[str]:
    """Run the hook script with 'stdin' as its standard input."""
    return subprocess.run(  # noqa: S603
        ["uv", "run", "--script", str(HOOK_PATH)],  # noqa: S607  # uv on PATH, as the shebang assumes
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def run_hook_with(payload: Mapping[str, object]) -> subprocess.CompletedProcess[str]:
    return run_hook(json.dumps(payload))


def test_end_to_end_blocks_long_reply() -> None:
    result = run_hook_with({"last_assistant_message": words(CAP + 50), "stop_hook_active": False})
    assert result.returncode == 0, result.stderr
    decision = json.loads(result.stdout)
    assert set(decision) == {"decision", "reason"}
    assert decision["decision"] == "block"
    assert f"{CAP + 50} words" in decision["reason"]


def test_end_to_end_allows_short_reply() -> None:
    result = run_hook_with({"last_assistant_message": words(10)})
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""


def test_end_to_end_allows_long_reply_when_stop_hook_active() -> None:
    result = run_hook_with({"last_assistant_message": words(CAP + 50), "stop_hook_active": True})
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""


def test_end_to_end_ignores_other_payload_fields() -> None:
    result = run_hook_with({"session_id": "abc", "hook_event_name": "Stop"})
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""


def test_end_to_end_non_json_stdin_fails() -> None:
    result = run_hook("not json")
    assert result.returncode != 0
