#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pydantic==2.14.4",
# ]
# ///
"""SubagentStart hook for Claude Code and Codex: give a subagent the conversation itself.

The hook reads the SubagentStart JSON payload on stdin and resolves the main session transcript.
It writes everything the user typed and the recent dialogue to one Markdown file, then prints its
path as context for the subagent. Subagent reports, tool output and summaries of earlier context
are left out, as neither the user nor the main agent wrote them.

Invalid stdin, an unreadable transcript or one without a typed message raises, so a change in either
tool's transcript format shows up as a failed hook.
"""

import json
import os
import sys
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import NamedTuple
from uuid import UUID

from pydantic import BaseModel, ConfigDict

# The amount the second-look role was tested with.
RECENT_WORDS = 4500
USER, USER_ANSWERS, AGENT, AGENT_ASKS = "USER", "USER ANSWERS", "AGENT", "AGENT ASKS"
CODEX_SPEAKERS = {"UserMessage": USER, "AgentMessage": AGENT}


class HookPayload(BaseModel):
    """The part of the SubagentStart stdin payload this hook reads."""

    model_config = ConfigDict(frozen=True)

    session_id: str
    transcript_path: Path | None
    turn_id: str | None = None

    def conversation_path(self) -> Path:
        """Resolve the main transcript from the provider's SubagentStart payload."""
        if self.turn_id is None:
            if self.transcript_path is None:
                message = "Claude SubagentStart requires a transcript path"
                raise ValueError(message)
            return self.transcript_path

        root_id = str(UUID(self.session_id))
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()
        sessions = home / "sessions"
        matches = list(sessions.rglob(f"rollout-*-{root_id}.jsonl"))
        if not matches:
            message = f"Codex root transcript {root_id} not found under {sessions}"
            raise FileNotFoundError(message)
        if len(matches) > 1:
            message = f"multiple Codex root transcripts found for {root_id} under {sessions}"
            raise ValueError(message)

        path = matches[0]
        with path.open(encoding="utf-8") as transcript:
            metadata = json.loads(transcript.readline())
        match metadata:
            case {"type": "session_meta", "payload": {"id": session_id} as payload} if (
                session_id == root_id
            ):
                source = payload.get("source")
                if not (isinstance(source, dict) and "subagent" in source):
                    return path
        message = f"invalid Codex root session metadata for {root_id} in {path}"
        raise ValueError(message)


class Turn(NamedTuple):
    """One message: its ISO 8601 time, who sent it and its text."""

    sent: str
    speaker: str
    text: str


def plain_text(content: str | list[dict[str, str]]) -> str:
    """Return the text of a message whose content is a string or a list of blocks."""
    if isinstance(content, str):
        return content
    return "\n".join(block["text"] for block in content if "text" in block)


def claude_reply(sent: str, block: dict[str, object]) -> Turn | None:
    """Return the turn in one block of a Claude reply, or None for a tool call or reasoning."""
    match block:
        case {"type": "text", "text": str(text)}:
            return Turn(sent, AGENT, text)
        case {"type": "tool_use", "name": "AskUserQuestion", "input": asked}:
            return Turn(sent, AGENT_ASKS, json.dumps(asked, ensure_ascii=False))
        case _:
            return None


def turns(lines: Iterable[str]) -> Iterator[Turn]:
    """Yield the user's and the main agent's messages in transcript order."""
    questions: set[str] = set()
    for line in lines:
        record = json.loads(line)
        sent = record.get("timestamp", "")
        match record:
            case {
                "type": "attachment",
                "attachment": {
                    "type": "queued_command",
                    "origin": {"kind": "human"},
                    "prompt": content,
                },
            }:
                yield Turn(sent, USER, plain_text(content))
            case {"type": "user", "origin": {"kind": "human"}, "message": {"content": content}}:
                yield Turn(sent, USER, plain_text(content))
            case {"type": "user", "message": {"content": [*blocks]}}:
                answers = [b["content"] for b in blocks if b.get("tool_use_id") in questions]
                yield from (Turn(sent, USER_ANSWERS, plain_text(answer)) for answer in answers)
            case {"type": "assistant", "message": {"content": [*blocks]}}:
                questions |= {b["id"] for b in blocks if b.get("name") == "AskUserQuestion"}
                yield from filter(None, (claude_reply(sent, block) for block in blocks))
            case {
                "type": "event_msg",
                "payload": {
                    "type": "item_completed",
                    "item": {"type": "UserMessage" | "AgentMessage" as kind, "content": content},
                },
            }:
                yield Turn(sent, CODEX_SPEAKERS[kind], plain_text(content))


def latest(dialogue: list[Turn], words: int) -> list[Turn]:
    """Return the most recent turns that fit in 'words', and always the last one."""
    kept: list[Turn] = []
    used = 0
    for turn in reversed(dialogue):
        used += len(turn.text.split())
        if kept and used > words:
            break
        kept.append(turn)
    return kept[::-1]


def minute(turn: Turn) -> str:
    """Return the month, day, hour and minute a turn was sent, in UTC."""
    return turn.sent[5:16]


def render(dialogue: list[Turn]) -> str:
    """Return the Markdown the subagent reads.

    Raises:
        ValueError: if the user typed nothing.
    """
    typed = [turn for turn in dialogue if turn.speaker in {USER, USER_ANSWERS}]
    if not typed:
        message = "no typed message found in the transcript"
        raise ValueError(message)
    said = "\n".join(f"- {minute(turn)} {turn.text}" for turn in typed)
    recent = "\n".join(
        f"### {minute(turn)} {turn.speaker}\n\n{turn.text}\n"
        for turn in latest(dialogue, RECENT_WORDS)
    )
    return (
        f"# Everything the user typed in this session\n\n{said}\n\n"
        f"# The latest part of the conversation\n\n{recent}"
    )


def main() -> None:
    """Write the conversation file and hand its path to the subagent."""
    payload = HookPayload.model_validate_json(sys.stdin.read())
    with payload.conversation_path().open(encoding="utf-8") as transcript:
        text = render(list(turns(transcript)))
    target = Path(tempfile.mkdtemp(prefix="conversation-")) / f"{payload.session_id}.md"
    target.write_text(text, encoding="utf-8")
    context = f"The conversation to check is in {target}. Read all of it before you answer."
    output = {"hookEventName": "SubagentStart", "additionalContext": context}
    print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
