"""Tests for the usage-audit script, driven through synthetic transcripts."""

import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT_PATH = REPO_ROOT / "audit.py"
DAY = "2026-06-10"
NOON = f"{DAY}T12:00:00Z"
WINDOW_START = date(2026, 6, 1)
Entry = Mapping[str, object]


def load_audit() -> ModuleType:
    """Import the audit script, which lives outside any package."""
    sys.path.insert(0, str(REPO_ROOT))  # audit.py imports sync.py from the repo root
    spec = importlib.util.spec_from_file_location("audit", AUDIT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


audit = load_audit()


def user(content: object, origin: str | None = "human", timestamp: str = NOON) -> Entry:
    entry: dict[str, object] = {
        "type": "user",
        "timestamp": timestamp,
        "message": {"role": "user", "content": content},
    }
    if origin is not None:
        entry["origin"] = {"kind": origin}
    return entry


def assistant(*blocks: Entry, timestamp: str = NOON) -> Entry:
    return {
        "type": "assistant",
        "timestamp": timestamp,
        "message": {"role": "assistant", "content": list(blocks)},
    }


def text(words: str) -> Entry:
    return {"type": "text", "text": words}


def tool_use(identifier: str, name: str) -> Entry:
    return {"type": "tool_use", "id": identifier, "name": name, "input": {}}


def tool_result(identifier: str, output: str) -> Entry:
    return user(
        [{"type": "tool_result", "tool_use_id": identifier, "content": output}],
        origin=None,
    )


def turn_end(timestamp: str = NOON) -> Entry:
    return {"type": "system", "subtype": "turn_duration", "timestamp": timestamp}


def write_transcript(path: Path, entries: Sequence[Entry]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8")
    return path


def words(count: int) -> str:
    return " ".join(["word"] * count)


FENCED_REPLY = "Intro words here\n```py\nx = 1\nprint(x)\n```\nand outro"
TABLE_REPLY = "| a | b |\n|---|---|\n| one | two |"
PASTED_PROMPT = "<pasted_content id=1>shit shit</pasted_content id=1> please summarise"

MAIN_ENTRIES = [
    {"type": "attachment", "timestamp": NOON, "attachment": {"type": "other"}},
    user("please fix the bug"),
    assistant(text("one two three four five")),
    turn_end(),
    user("this is garbage"),
    assistant(text(FENCED_REPLY)),
    turn_end(),
    user("status?"),
    assistant(text(TABLE_REPLY)),
    turn_end(),
    user("<command-name>/model</command-name> sonnet"),
    user("<local-command-stdout>garbage</local-command-stdout>"),
    user(PASTED_PROMPT),
    assistant(text(words(501))),
    turn_end(),
    user("<task-notification>finished</task-notification>", origin="task-notification"),
    assistant(text(words(500))),
    turn_end(),
    user([{"type": "text", "text": "go on"}]),
    assistant(text("about to run")),
    assistant(tool_use("bash-1", "Bash"), tool_use("read-1", "Read")),
    turn_end(),
    tool_result("bash-1", "zsh: no matches found: *.log"),
    tool_result("read-1", "zsh: no matches found: *.log"),
]

SUBAGENT_ENTRIES = [
    assistant(tool_use("bash-2", "Bash")),
    tool_result("bash-2", "zsh: no matches found: src/*.py"),
]

OUTSIDE_WINDOW_ENTRIES = [
    user("fuck", timestamp="2026-01-01T12:00:00Z"),
    assistant(text("old reply"), timestamp="2026-01-01T12:00:00Z"),
    turn_end(timestamp="2026-01-01T12:00:00Z"),
]


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    projects = tmp_path / "config" / "projects" / "project"
    write_transcript(projects / "main.jsonl", MAIN_ENTRIES)
    write_transcript(projects / "main" / "subagents" / "agent-1.jsonl", SUBAGENT_ENTRIES)
    write_transcript(projects / "old.jsonl", OUTSIDE_WINDOW_ENTRIES)
    return tmp_path / "config"


def make_report(config_dir: Path, window: object) -> object:
    main_paths, subagent_paths = audit.find_transcripts([config_dir])
    return audit.measure(
        window,
        [config_dir],
        (audit.read_records(path) for path in main_paths),
        (audit.read_records(path) for path in subagent_paths),
    )


def rows(report: object) -> dict[str, str]:
    table = audit.render(report)
    return {
        metric.strip(): value.strip()
        for metric, value in (line.split(" | ", 1) for line in table.splitlines())
    }


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("", 0),
        ("one two  three\nfour", 4),
        ("- bullet -- dash 42", 3),
        (FENCED_REPLY, 5),
        (TABLE_REPLY, 4),
        ("before\n~~~\ncode here\n~~~\nafter", 2),
        ("before\n```\nunclosed fence stays\ncounted", 5),
        ("```\nfirst\n~~~\nstill code\n```\nafter", 1),
    ],
)
def test_count_reply_words(reply: str, expected: int) -> None:
    assert audit.count_reply_words(reply) == expected


def test_report_over_the_window(config_dir: Path) -> None:
    report = make_report(config_dir, audit.Window(WINDOW_START, None))
    table = rows(report)

    # prompts: fix, garbage, status, pasted, go on; /model and local-command records are excluded
    assert table["main sessions, subagent transcripts"] == "1, 1"
    assert table["human prompts"] == "5"
    # "garbage" outside the pasted block; the profanity inside it does not count
    assert table["frustrated prompts"] == "1 (20.0%)"
    assert table["status requests"] == "1"
    # replies of 5, 5, 4, 501 and 500 words; the reply before the Bash tool_use is cleared
    assert table["turn-ending replies"] == "5"
    assert table["wake-up replies"] == "1 (20.0%)"
    # human replies 4, 5, 5, 501: median (5 + 5) / 2
    assert table["replies to human prompts, median words"] == "5"
    # only 501 exceeds the 500-word cap: 1 of 5 replies, 501 of 5 + 5 + 4 + 501 + 500 = 1015 words
    assert table["replies over 500 words"] == "1 (20.0% of replies, 49.4% of reply words)"
    # 1015 words at 240 words per minute = 4.229 minutes
    assert table["heaviest day"] == f"{DAY}, 1015 words, 4.2 min"
    assert table["Bash calls"] == "2"
    assert table["unmatched-glob failures (main, subagent)"] == "1, 1"


def test_records_outside_the_window_are_ignored(config_dir: Path) -> None:
    window = audit.Window(WINDOW_START, None)
    assert rows(make_report(config_dir, window))["main sessions, subagent transcripts"] == "1, 1"

    everything = rows(make_report(config_dir, audit.Window(None, None)))
    assert everything["main sessions, subagent transcripts"] == "2, 1"
    assert everything["human prompts"] == "6"
    assert everything["frustrated prompts"] == "2 (33.3%)"
    assert everything["turn-ending replies"] == "6"


def test_empty_window_prints_zeros(config_dir: Path) -> None:
    table = rows(make_report(config_dir, audit.Window(date(2030, 1, 1), None)))
    assert table["main sessions, subagent transcripts"] == "0, 0"
    assert table["human prompts"] == "0"
    assert table["frustrated prompts"] == "0 (0.0%)"
    assert table["turn-ending replies"] == "0"
    assert table["replies to human prompts, median words"] == "0"
    assert table["heaviest day"] == "none"
    assert table["unmatched-glob failures (main, subagent)"] == "0, 0"


def load_reply_length_hook() -> ModuleType:
    """Import the Stop hook whose word count and cap the audit mirrors."""
    path = REPO_ROOT / "config" / "hooks" / "guard_reply_length.py"
    spec = importlib.util.spec_from_file_location("guard_reply_length", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "reply",
    [
        "one two three",
        "| a | b |\n|---|---|\n| 1 | 2 |",
        "before\n```sh\nls -la\n```\nafter",
        "before\n~~~\ncode here\n~~~\nafter",
        "```py\nx = 1\n```",
        "two blocks\n```\na b\n```\nbetween them\n```\nc d\n```\nend",
        "open fence\n```\nnever closed",
        "tilde fence\n~~~\nclosed by backticks\n```\nstill counted",
        "inline ``` is not a fence\nnext line",
        "- bullet — dash\n* star !!!",
    ],
)
def test_reply_words_are_counted_as_the_reply_length_hook_counts_them(reply: str) -> None:
    assert audit.count_reply_words(reply) == load_reply_length_hook().count_reply_words(reply)


def test_reply_cap_is_the_reply_length_hook_cap() -> None:
    assert load_reply_length_hook().REPLY_WORD_CAP == audit.REPLY_WORD_CAP


def test_invalid_json_line_is_skipped_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "broken.jsonl"
    path.write_text(json.dumps(user("fine")) + "\n{not json\n", encoding="utf-8")
    assert len(list(audit.read_records(path))) == 1
    assert "broken.jsonl:2:" in capsys.readouterr().err


def test_codex_rollout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    directory = tmp_path / "sessions"
    directory.mkdir()
    events = [
        {"type": "user_message", "message": "duplicate"},
        {"type": "item_completed", "item": {"type": "UserMessage", "content": [{"text": "hello"}]}},
        {
            "type": "item_completed",
            "item": {"type": "CommandExecution", "aggregated_output": "no matches found"},
        },
        {"type": "task_complete", "last_agent_message": "all done"},
    ]
    for name, source in (("main", "cli"), ("child", {"subagent": {}})):
        lines = [json.dumps({"type": "session_meta", "payload": {"source": source}})]
        lines.extend(
            json.dumps({"type": "event_msg", "timestamp": NOON, "payload": event})
            for event in events
        )
        (directory / f"rollout-{name}.jsonl").write_text("\n".join(lines))
    report = audit.codex_report(audit.Window(None, None))
    assert report.human_prompts == 1
    assert report.subagent_transcripts == 1
    assert report.bash_calls == report.main_sessions + report.subagent_transcripts
    assert report.main_unmatched_glob_failures == 1
    assert [reply.words for reply in report.replies] == [2]
