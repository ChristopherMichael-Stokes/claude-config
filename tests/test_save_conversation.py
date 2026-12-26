"""Tests for the hook that hands a subagent the conversation, run as the providers run it."""

import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

HOOK_PATH = Path(__file__).resolve().parent.parent / "config" / "hooks" / "save_conversation.py"
SENT = "2026-01-02T03:04:05.000Z"
HUMAN = {"kind": "human"}
# more words than the recent part of the file holds
LONG_REPLY = " ".join(["word"] * 5000)

type Record = Mapping[str, object]


def claude(kind: str, content: object, **fields: object) -> Record:
    return {"type": kind, "timestamp": SENT, "message": {"content": content}, **fields}


def codex(kind: str, **item: object) -> Record:
    payload = {"type": "item_completed", "item": {"type": kind, **item}}
    return {"type": "event_msg", "timestamp": SENT, "payload": payload}


def queued(origin: Record, prompt: object) -> Record:
    attachment = {"type": "queued_command", "origin": origin, "prompt": prompt}
    return {"type": "attachment", "timestamp": SENT, "attachment": attachment}


def run_hook(folder: Path, records: Sequence[Record]) -> subprocess.CompletedProcess[str]:
    """Run the hook on a transcript holding 'records', keeping its output in 'folder'."""
    transcript = folder / "transcript.jsonl"
    transcript.write_text("".join(json.dumps(record) + "\n" for record in records))
    payload = {"session_id": "session", "transcript_path": str(transcript)}
    return subprocess.run(  # noqa: S603
        [str(HOOK_PATH)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )


def saved(folder: Path, records: Sequence[Record]) -> tuple[str, str]:
    """Return what the user typed and the recent dialogue, as the subagent would read them."""
    result = run_hook(folder, records)
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "SubagentStart"
    match = re.search(r"is in (\S+\.md)\.", output["additionalContext"])
    assert match is not None
    typed, recent = Path(match[1]).read_text().split("# The latest part of the conversation")
    return typed, recent


def test_claude_transcript_keeps_only_the_dialogue(tmp_path: Path) -> None:
    question = {"type": "tool_use", "id": "q", "name": "AskUserQuestion", "input": {"ask": "which"}}
    command = {
        "type": "tool_use",
        "id": "c",
        "name": "Bash",
        "input": {"command": "secret-command"},
    }
    typed, recent = saved(
        tmp_path,
        [
            claude("user", "first request", origin=HUMAN),
            claude("assistant", [{"type": "text", "text": "agent reply"}, command, question]),
            claude("user", [{"type": "tool_result", "tool_use_id": "c", "content": "tool-output"}]),
            claude("user", [{"type": "tool_result", "tool_use_id": "q", "content": "the answer"}]),
            queued(HUMAN, "typed while busy"),
            queued({"kind": "peer"}, "subagent-report"),
            claude("user", "context-summary"),
        ],
    )
    for text in ("first request", "the answer", "typed while busy"):
        assert text in typed
        assert text in recent
    assert "agent reply" not in typed
    assert "agent reply" in recent
    assert "which" in recent
    for text in ("secret-command", "tool-output", "subagent-report", "context-summary"):
        assert text not in typed + recent


def test_codex_transcript_keeps_only_the_dialogue(tmp_path: Path) -> None:
    typed, recent = saved(
        tmp_path,
        [
            codex("UserMessage", content=[{"type": "text", "text": "first request"}]),
            codex("CommandExecution", command="secret-command"),
            codex("AgentMessage", content=[{"type": "Text", "text": "agent reply"}]),
        ],
    )
    assert "first request" in typed
    assert "agent reply" not in typed
    assert "agent reply" in recent
    assert "secret-command" not in typed + recent


def test_early_requests_survive_a_long_session(tmp_path: Path) -> None:
    typed, recent = saved(
        tmp_path,
        [
            claude("user", "early request", origin=HUMAN),
            claude("assistant", [{"type": "text", "text": LONG_REPLY}]),
            claude("user", "late request", origin=HUMAN),
        ],
    )
    assert "early request" in typed
    assert "early request" not in recent
    assert "late request" in recent


@pytest.mark.parametrize("records", [[], [claude("user", "context-summary")]])
def test_transcript_without_a_typed_message_fails(tmp_path: Path, records: list[Record]) -> None:
    result = run_hook(tmp_path, records)
    assert result.returncode != 0
    assert "no typed message" in result.stderr
    assert not result.stdout
