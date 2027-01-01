"""Tests for the hook that hands a subagent the conversation, run as the providers run it."""

import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

HOOK_PATH = Path(__file__).resolve().parent.parent / "config" / "hooks" / "save_conversation.py"
SENT = "2026-01-02T03:04:05.000Z"
HUMAN = {"kind": "human"}
ROOT_ID = "bba25daa-7497-4409-a8bd-76501747429e"
CHILD_ID = "37afe8a5-fb6a-4c23-a96f-d209b92032f4"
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


def write_transcript(path: Path, records: Sequence[Record]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(record) + "\n" for record in records))


def rollout(folder: Path, session_id: str, date: str = "2026-01-02") -> Path:
    day = folder / "sessions" / "2026" / "01" / date[-2:]
    return day / f"rollout-{date}T03-04-05-{session_id}.jsonl"


def session_meta(session_id: str, source: object = "cli") -> Record:
    return {"type": "session_meta", "payload": {"id": session_id, "source": source}}


def run_hook(
    folder: Path, records: Sequence[Record], **fields: object
) -> subprocess.CompletedProcess[str]:
    """Run the hook with an isolated Codex home and temporary directory."""
    transcript = folder / "transcript.jsonl"
    write_transcript(transcript, records)
    payload = {"session_id": "session", "transcript_path": str(transcript), **fields}
    return subprocess.run(  # noqa: S603
        [str(HOOK_PATH)],
        input=json.dumps(payload),
        env={**os.environ, "CODEX_HOME": str(folder), "TMPDIR": str(folder)},
        capture_output=True,
        text=True,
        check=False,
    )


def saved(folder: Path, records: Sequence[Record], **fields: object) -> tuple[str, str]:
    """Return what the user typed and the recent dialogue, as the subagent would read them."""
    result = run_hook(folder, records, **fields)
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


@pytest.mark.parametrize("has_child_path", [True, False])
def test_codex_transcript_keeps_only_the_root_dialogue(
    tmp_path: Path, *, has_child_path: bool
) -> None:
    child = rollout(tmp_path, CHILD_ID)
    write_transcript(
        child,
        [
            session_meta(CHILD_ID, {"subagent": "other"}),
            codex("UserMessage", content="child input"),
        ],
    )
    write_transcript(
        rollout(tmp_path, ROOT_ID),
        [
            session_meta(ROOT_ID),
            codex("UserMessage", content=[{"type": "text", "text": "first request"}]),
            codex("CommandExecution", command="secret-command"),
            codex("AgentMessage", content=[{"type": "Text", "text": "agent reply"}]),
        ],
    )
    typed, recent = saved(
        tmp_path,
        [],
        session_id=ROOT_ID,
        turn_id="turn",
        transcript_path=str(child) if has_child_path else None,
    )
    assert "- 01-02T03:04 first request\n" in typed
    assert "agent reply" not in typed
    assert "### 01-02T03:04 AGENT\n\nagent reply\n" in recent
    for text in ("secret-command", "child input"):
        assert text not in typed + recent


@pytest.mark.parametrize(
    ("root_metadata", "duplicate", "error"),
    [
        (None, False, "not found"),
        (codex("UserMessage", content="root input"), False, "invalid Codex root session metadata"),
        (session_meta(CHILD_ID), False, "invalid Codex root session metadata"),
        (
            session_meta(ROOT_ID, {"subagent": "other"}),
            False,
            "invalid Codex root session metadata",
        ),
        (session_meta(ROOT_ID), True, "multiple Codex root transcripts"),
    ],
)
def test_codex_fails_without_a_unique_root(
    tmp_path: Path, root_metadata: Record | None, error: str, *, duplicate: bool
) -> None:
    if root_metadata is not None:
        write_transcript(
            rollout(tmp_path, ROOT_ID), [root_metadata, codex("UserMessage", content="root input")]
        )
    if duplicate:
        write_transcript(rollout(tmp_path, ROOT_ID, "2026-01-03"), [session_meta(ROOT_ID)])
    result = run_hook(
        tmp_path, [codex("UserMessage", content="child input")], session_id=ROOT_ID, turn_id="turn"
    )
    assert result.returncode != 0
    assert error in result.stderr
    assert not result.stdout


def test_claude_fails_without_a_transcript_path(tmp_path: Path) -> None:
    result = run_hook(tmp_path, [], transcript_path=None)
    assert result.returncode != 0
    assert "Claude SubagentStart requires a transcript path" in result.stderr
    assert not result.stdout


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
