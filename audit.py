#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic==2.14.4"]
# ///
"""Measure friction in Claude Code transcripts and Codex rollouts.

Reads '<config dir>/projects/<project>/<session>.jsonl' (main sessions) and
'<config dir>/projects/<project>/<session>/subagents/agent-*.jsonl' (subagent transcripts) from
each directory found by 'sync.claude_config_dirs', and prints one 'metric | value' table so the
same numbers can be compared before and after a configuration change.

Definitions:

- Window: '--since' and '--until' are inclusive local dates. A record counts when its timestamp,
  converted to local time, falls inside the window; a transcript counts as a session when at
  least one of its records does.
- Human prompt: a 'user' record with 'origin.kind == "human"' that is not 'isMeta', whose text
  does not start with '<local-command' and does not contain a '/model' or '/effort' command.
  Its typed text is the text without '<pasted_content>' blocks.
- Frustrated prompt and status request: human prompts whose typed text matches 'FRUSTRATION' or
  'STATUS_REQUEST'. Both are heuristics.
- Turn-ending reply: in a main session, the text of the latest 'assistant' record that has text
  and no 'tool_use' block, taken when a 'turn_duration' record ends the turn; a later 'tool_use'
  record clears it. A reply is a wake-up when the latest 'user' record carrying 'origin' has any
  kind other than 'human': a background task started the turn, not the owner.
- Reply words: whitespace-separated tokens with a letter or digit, outside fenced code blocks.
- Reading minutes: reply words divided by 'READING_WORDS_PER_MINUTE'.
- Unmatched-glob failure: a 'tool_result' answering a 'Bash' call whose text contains
  'no matches found', which zsh prints for a glob that matches nothing.

Usage: ./audit.py [--since YYYY-MM-DD] [--until YYYY-MM-DD]  (Windows: uv run audit.py ...)
"""

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from codex_adapter import codex_home
from sync import claude_config_dirs

PROJECTS_DIRECTORY = "projects"
MAIN_TRANSCRIPT_GLOB = "*/*.jsonl"
SUBAGENT_TRANSCRIPT_GLOB = "*/*/subagents/agent-*.jsonl"
HUMAN_ORIGIN = "human"
LOCAL_COMMAND_PREFIX = "<local-command"
IGNORED_COMMAND_MARKERS = ("<command-name>/model", "<command-name>/effort")
PASTED_CONTENT_BLOCK = re.compile(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", re.DOTALL)
# wording taken from the owner's own corrections
FRUSTRATION = re.compile(r"fuck|shit|moron|garbage|ffs|cunt|!!!", re.IGNORECASE)
# openers the owner types to ask for progress
STATUS_REQUEST = re.compile(
    r"^(done\?|progress report|what is the status|what has been the progress|status\??$)",
    re.IGNORECASE,
)
# a fence line opens a block that the next line starting with the same fence closes
FENCED_BLOCK = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.MULTILINE | re.DOTALL)
# cap enforced by config/hooks/guard_reply_length.py, which counts words the same way
REPLY_WORD_CAP = 500
# nominal silent-reading rate, used only to turn words into minutes
READING_WORDS_PER_MINUTE = 240
BASH_TOOL = "Bash"
UNMATCHED_GLOB_TEXT = "no matches found"
TURN_DURATION_SUBTYPE = "turn_duration"


class _TranscriptModel(BaseModel):
    # Claude Code adds fields between versions, so unknown keys are ignored
    model_config = ConfigDict(frozen=True, extra="ignore")


class Origin(_TranscriptModel):
    """What started a turn."""

    kind: str


class TextPart(_TranscriptModel):
    """One part of a list-valued 'tool_result' content."""

    text: str | None = None


class Block(_TranscriptModel):
    """One content block of a message: text, thinking, 'tool_use' or 'tool_result'."""

    type: str
    text: str | None = None
    id: str | None = None
    name: str | None = None
    tool_use_id: str | None = None
    content: str | list[TextPart] | None = None


class Message(_TranscriptModel):
    """The message of a 'user' or 'assistant' record."""

    content: str | list[Block] = []


class Record(_TranscriptModel):
    """One transcript line, reduced to the fields the audit reads."""

    type: str
    subtype: str | None = None
    timestamp: datetime | None = None
    is_meta: bool = Field(default=False, alias="isMeta")
    origin: Origin | None = None
    message: Message | None = None


@dataclass(frozen=True)
class Window:
    """Inclusive range of local dates; an absent bound is open."""

    since: date | None
    until: date | None

    def contains(self, moment: datetime) -> bool:
        """Return whether 'moment', converted to local time, falls on a date in the window."""
        local_date = moment.astimezone().date()
        return (self.since is None or self.since <= local_date) and (
            self.until is None or local_date <= self.until
        )

    def contains_record(self, record: Record) -> bool:
        """Return whether 'record' has a timestamp inside the window."""
        return record.timestamp is not None and self.contains(record.timestamp)


@dataclass(frozen=True)
class Reply:
    """The reply that ended a turn."""

    moment: datetime
    origin_kind: str | None
    text: str

    @property
    def is_wake_up(self) -> bool:
        """Whether a background task, not the owner, started the turn."""
        return self.origin_kind != HUMAN_ORIGIN

    @property
    def words(self) -> int:
        """Reply words, as counted by 'count_reply_words'."""
        return count_reply_words(self.text)


@dataclass(frozen=True)
class Tally:
    """What one transcript contributes to the report, inside the window."""

    active: bool
    human_prompts: int
    frustrated_prompts: int
    status_requests: int
    replies: tuple[Reply, ...]
    bash_calls: int
    unmatched_glob_failures: int


@dataclass(frozen=True)
class Report:
    """The measurements printed for one window."""

    window: Window
    config_dirs: tuple[Path, ...]
    main_sessions: int
    subagent_transcripts: int
    human_prompts: int
    frustrated_prompts: int
    status_requests: int
    replies: tuple[Reply, ...]
    bash_calls: int
    main_unmatched_glob_failures: int
    subagent_unmatched_glob_failures: int


def read_records(path: Path) -> Iterator[Record]:
    """Yield the records of one transcript; a line that does not parse is reported on stderr."""
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                yield Record.model_validate_json(line)
            except ValidationError as error:
                # Claude Code can leave a record cut off mid-string when a write is interrupted
                print(f"skipped {path}:{line_number}: {error.errors()[0]['msg']}", file=sys.stderr)


def find_transcripts(config_dirs: Iterable[Path]) -> tuple[list[Path], list[Path]]:
    """Return the main-session and subagent transcript paths under 'config_dirs'."""
    projects = [config_dir / PROJECTS_DIRECTORY for config_dir in config_dirs]
    main = sorted(path for root in projects for path in root.glob(MAIN_TRANSCRIPT_GLOB))
    subagent = sorted(path for root in projects for path in root.glob(SUBAGENT_TRANSCRIPT_GLOB))
    return main, subagent


def count_reply_words(reply: str) -> int:
    """Count whitespace-separated tokens with a letter or digit, outside fenced code blocks."""
    prose = FENCED_BLOCK.sub("", reply)
    return sum(1 for token in prose.split() if any(char.isalnum() for char in token))


def blocks_of(record: Record) -> list[Block]:
    """Return the content blocks of 'record'; string content is one text block."""
    if record.message is None:
        return []
    content = record.message.content
    if isinstance(content, str):
        return [Block(type="text", text=content)]
    return content


def text_of(record: Record) -> str:
    """Return the text blocks of 'record' joined by newlines."""
    return "\n".join(block.text for block in blocks_of(record) if block.text is not None)


def result_text_of(block: Block) -> str:
    """Return the text of a 'tool_result' block."""
    if block.content is None:
        return ""
    if isinstance(block.content, str):
        return block.content
    return "\n".join(part.text for part in block.content if part.text is not None)


def human_prompt_text(record: Record) -> str | None:
    """Return the typed text of a human prompt, or None when 'record' is not one."""
    if record.type != "user" or record.is_meta:
        return None
    if record.origin is None or record.origin.kind != HUMAN_ORIGIN:
        return None
    text = text_of(record).strip()
    if text.startswith(LOCAL_COMMAND_PREFIX):
        return None
    if any(marker in text for marker in IGNORED_COMMAND_MARKERS):
        return None
    return PASTED_CONTENT_BLOCK.sub("", text)


def turn_ending_replies(records: Iterable[Record]) -> list[Reply]:
    """Return the reply that ended each turn of one main-session transcript."""
    replies: list[Reply] = []
    origin_kind: str | None = None
    pending: tuple[datetime, str] | None = None
    for record in records:
        if record.type == "user" and record.origin is not None:
            origin_kind = record.origin.kind
        elif record.type == "assistant" and record.timestamp is not None:
            blocks = blocks_of(record)
            if any(block.type == "tool_use" for block in blocks):
                pending = None
            elif any(block.text is not None for block in blocks):
                pending = (record.timestamp, text_of(record))
        elif record.type == "system" and record.subtype == TURN_DURATION_SUBTYPE and pending:
            replies.append(Reply(pending[0], origin_kind, pending[1]))
            pending = None
    return replies


def tally_transcript(records: Iterable[Record], window: Window) -> Tally:
    """Return the in-window contributions of one transcript."""
    records = list(records)
    bash_call_ids = {
        block.id
        for record in records
        if record.type == "assistant"
        for block in blocks_of(record)
        if block.type == "tool_use" and block.name == BASH_TOOL
    }
    in_window = [record for record in records if window.contains_record(record)]
    prompts = [text for record in in_window if (text := human_prompt_text(record)) is not None]
    unmatched_globs = sum(
        1
        for record in in_window
        if record.type == "user"
        for block in blocks_of(record)
        if block.type == "tool_result"
        and block.tool_use_id in bash_call_ids
        and UNMATCHED_GLOB_TEXT in result_text_of(block)
    )
    return Tally(
        active=bool(in_window),
        human_prompts=len(prompts),
        frustrated_prompts=sum(1 for text in prompts if FRUSTRATION.search(text)),
        status_requests=sum(1 for text in prompts if STATUS_REQUEST.search(text.strip())),
        replies=tuple(
            reply for reply in turn_ending_replies(records) if window.contains(reply.moment)
        ),
        bash_calls=sum(
            1
            for record in in_window
            if record.type == "assistant"
            for block in blocks_of(record)
            if block.type == "tool_use" and block.name == BASH_TOOL
        ),
        unmatched_glob_failures=unmatched_globs,
    )


def measure(
    window: Window,
    config_dirs: Iterable[Path],
    main_transcripts: Iterable[Iterable[Record]],
    subagent_transcripts: Iterable[Iterable[Record]],
) -> Report:
    """Combine the tallies of every transcript into one report.

    Prompts and replies come from main sessions only; Bash calls come from both kinds.
    """
    main = [tally_transcript(records, window) for records in main_transcripts]
    subagent = [tally_transcript(records, window) for records in subagent_transcripts]
    return Report(
        window=window,
        config_dirs=tuple(config_dirs),
        main_sessions=sum(tally.active for tally in main),
        subagent_transcripts=sum(tally.active for tally in subagent),
        human_prompts=sum(tally.human_prompts for tally in main),
        frustrated_prompts=sum(tally.frustrated_prompts for tally in main),
        status_requests=sum(tally.status_requests for tally in main),
        replies=tuple(reply for tally in main for reply in tally.replies),
        bash_calls=sum(tally.bash_calls for tally in [*main, *subagent]),
        main_unmatched_glob_failures=sum(tally.unmatched_glob_failures for tally in main),
        subagent_unmatched_glob_failures=sum(tally.unmatched_glob_failures for tally in subagent),
    )


def share(part: int, whole: int) -> str:
    """Format 'part' of 'whole' as a percentage; an empty whole is 0.0%."""
    return f"{part / whole if whole else 0:.1%}"


def describe_window(window: Window) -> str:
    """Format the window bounds, naming an open bound 'start' or 'end'."""
    since = window.since.isoformat() if window.since else "start"
    until = window.until.isoformat() if window.until else "end"
    return f"{since} to {until}"


def heaviest_day(replies: Iterable[Reply]) -> tuple[date, int] | None:
    """Return the local date with the most reply words and its word count."""
    words_by_day = Counter[date]()
    for reply in replies:
        words_by_day[reply.moment.astimezone().date()] += reply.words
    return words_by_day.most_common(1)[0] if words_by_day else None


def render(report: Report) -> str:
    """Format 'report' as a 'metric | value' table."""
    replies = report.replies
    word_counts = [reply.words for reply in replies]
    human_reply_words = [reply.words for reply in replies if not reply.is_wake_up]
    wake_ups = sum(reply.is_wake_up for reply in replies)
    over_cap = [words for words in word_counts if words > REPLY_WORD_CAP]
    over_cap_text = (
        f"{len(over_cap)} ({share(len(over_cap), len(replies))} of replies, "
        f"{share(sum(over_cap), sum(word_counts))} of reply words)"
    )
    frustrated = report.frustrated_prompts
    busiest = heaviest_day(replies)
    busiest_text = (
        f"{busiest[0]}, {busiest[1]} words, {busiest[1] / READING_WORDS_PER_MINUTE:.1f} min"
        if busiest
        else "none"
    )
    rows = [
        ("window", describe_window(report.window)),
        ("config directories", ", ".join(str(path) for path in report.config_dirs)),
        (
            "main sessions, subagent transcripts",
            f"{report.main_sessions}, {report.subagent_transcripts}",
        ),
        ("human prompts", str(report.human_prompts)),
        ("frustrated prompts", f"{frustrated} ({share(frustrated, report.human_prompts)})"),
        ("status requests", str(report.status_requests)),
        ("turn-ending replies", str(len(replies))),
        ("wake-up replies", f"{wake_ups} ({share(wake_ups, len(replies))})"),
        (
            "replies to human prompts, median words",
            f"{statistics.median(human_reply_words) if human_reply_words else 0:.0f}",
        ),
        (f"replies over {REPLY_WORD_CAP} words", over_cap_text),
        ("heaviest day", busiest_text),
        ("Bash calls", str(report.bash_calls)),
        (
            "unmatched-glob failures (main, subagent)",
            f"{report.main_unmatched_glob_failures}, {report.subagent_unmatched_glob_failures}",
        ),
    ]
    width = max(len(metric) for metric, _ in rows)
    return "\n".join(f"{metric:<{width}} | {value}" for metric, value in rows)


class CodexItem(_TranscriptModel):
    """Completed UI item from a Codex rollout."""

    type: str
    content: list[TextPart] = []
    aggregated_output: str | None = None


class CodexEvent(_TranscriptModel):
    """Event fields that contribute to shared metrics."""

    type: str
    item: CodexItem | None = None
    message: str | None = None
    last_agent_message: str | None = None
    aggregated_output: str | None = None


def codex_events(path: Path) -> Iterator[tuple[datetime, CodexEvent]]:
    """Ignore model context and intermediate messages, keeping only measured events."""
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            try:
                raw = json.loads(line)
                if raw.get("type") != "event_msg":
                    continue
                data = raw["payload"]
                if data.get("type") not in {
                    "item_completed",
                    "task_complete",
                    "user_message",
                    "exec_command_end",
                }:
                    continue
                if data.get("type") == "item_completed" and data.get("item", {}).get(
                    "type"
                ) not in {"UserMessage", "CommandExecution"}:
                    continue
                event = CodexEvent.model_validate(data)
                moment = datetime.fromisoformat(raw["timestamp"])
            except (ValueError, KeyError, AttributeError, TypeError):
                print(f"skipped {path}:{number}: invalid Codex event", file=sys.stderr)
                continue
            yield moment, event


def codex_records(path: Path, *, subagent: bool) -> Iterator[Record]:
    """Use completed items, falling back to legacy events without counting both."""
    prompts = []
    commands = []
    legacy_prompts = []
    legacy_commands = []
    replies = []
    for moment, event in codex_events(path):
        if event.item and event.item.type == "UserMessage":
            prompts.append((moment, "".join(part.text or "" for part in event.item.content)))
        elif event.item:
            commands.append((moment, event.item.aggregated_output))
        elif event.type == "user_message":
            legacy_prompts.append((moment, event.message or ""))
        elif event.type == "exec_command_end":
            legacy_commands.append((moment, event.aggregated_output))
        elif event.last_agent_message:
            replies.append((moment, event.last_agent_message))
    records = []
    for moment, text in prompts or legacy_prompts:
        records.append(
            Record(
                type="user",
                timestamp=moment,
                origin=Origin(kind="subagent" if subagent else HUMAN_ORIGIN),
                message=Message(content=text),
            )
        )
    for index, (moment, output) in enumerate(commands or legacy_commands):
        call = Block(type="tool_use", id=str(index), name=BASH_TOOL)
        result = Block(type="tool_result", tool_use_id=str(index), content=output)
        records.extend(
            [
                Record(type="assistant", timestamp=moment, message=Message(content=[call])),
                Record(type="user", timestamp=moment, message=Message(content=[result])),
            ]
        )
    for moment, text in replies:
        records.extend(
            [
                Record(type="assistant", timestamp=moment, message=Message(content=text)),
                Record(type="system", timestamp=moment, subtype=TURN_DURATION_SUBTYPE),
            ]
        )
    yield from sorted(
        records, key=lambda record: record.timestamp or datetime.min.replace(tzinfo=UTC)
    )


def codex_report(window: Window) -> Report:
    """Separate nested rollouts by their session metadata."""
    directory = codex_home()
    main = []
    nested = []
    for path in (directory / "sessions").rglob("rollout-*.jsonl"):
        with path.open(encoding="utf-8") as handle:
            try:
                source = json.loads(handle.readline())["payload"].get("source")
            except (ValueError, KeyError, TypeError, AttributeError):
                print(f"skipped {path}: invalid session metadata", file=sys.stderr)
                continue
        subagent = isinstance(source, dict) and "subagent" in source
        target = nested if subagent else main
        target.append(codex_records(path, subagent=subagent))
    return measure(window, [directory], main, nested)


def main() -> int:
    """Print the audit table for the requested window."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--since", type=date.fromisoformat, help="first local date, YYYY-MM-DD")
    parser.add_argument("--until", type=date.fromisoformat, help="last local date, YYYY-MM-DD")
    parser.add_argument("--provider", choices=("all", "claude", "codex"), default="all")
    arguments = parser.parse_args()
    if arguments.provider in {"all", "codex"}:
        print("Codex")
        print(render(codex_report(Window(arguments.since, arguments.until))))
        if arguments.provider == "codex":
            return 0
    print("Claude Code")
    config_dirs = claude_config_dirs()
    main_paths, subagent_paths = find_transcripts(config_dirs)
    report = measure(
        Window(arguments.since, arguments.until),
        config_dirs,
        (read_records(path) for path in main_paths),
        (read_records(path) for path in subagent_paths),
    )
    print(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
