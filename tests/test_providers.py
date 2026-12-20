"""Offline checks for shared instructions, roles, enforcement and installation."""

import json
import tomllib
from pathlib import Path

import pytest

import codex_adapter as adapter
import sync


def test_codex_standards_and_roles() -> None:
    files = adapter.outputs()
    prompt = files[adapter.OUTPUT / "AGENTS.md"]
    shared = (adapter.SOURCE / "CLAUDE.md").read_text()
    assert prompt.startswith(shared)
    assert "Apply the following notebook rules" in prompt
    assert "Monitor (" not in prompt
    assert "Write and Edit tools" not in prompt
    assert 'fork_turns="none"' in prompt
    models = {"cheap": "gpt-6-luna", "mid": "gpt-6.2-sol"}
    efforts = {"cheap": "high", "mid": "medium", "strong": "high"}
    for role in ("research", "code"):
        for tier, effort in efforts.items():
            name = f"{role}-{tier}"
            agent = tomllib.loads(files[adapter.OUTPUT / "agents" / f"{name}.toml"])
            assert agent["model_reasoning_effort"] == effort
            assert agent.get("model") == models.get(tier)
            assert agent["name"] == name
            assert (agent.get("sandbox_mode") == "read-only") == (role == "research")
    for role, tier in (("reader", "mid"), ("decide", "strong")):
        agent = tomllib.loads(files[adapter.OUTPUT / "agents" / f"{role}.toml"])
        assert agent["sandbox_mode"] == "read-only"
        assert agent.get("model") == models.get(tier)
        assert agent["model_reasoning_effort"] == efforts[tier]


def test_guard_registration() -> None:
    events = json.loads(adapter.hooks_json())["hooks"]
    assert events["PreToolUse"][0]["matcher"] == "Bash"
    for event, scripts in {
        "Stop": ["guard_reply_length.py"],
        "PreToolUse": ["guard_rm_variable_path.py", "guard_shellcheck_rules.py"],
    }.items():
        commands = [hook["command"] for hook in events[event][0]["hooks"]]
        assert len(commands) == len(scripts)
        for script in scripts:
            assert any(script in command for command in commands)


def test_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: tmp_path))
    monkeypatch.setattr(sync, "DEFAULT_CONFIG_DIR", tmp_path / ".claude")
    monkeypatch.setattr(adapter, "OUTPUT", tmp_path / "generated")
    profile = tmp_path / ".claude-work"
    profile.mkdir()
    (profile / ".claude.json").touch()
    home = tmp_path / "custom codex"
    monkeypatch.setenv("CODEX_HOME", str(home))
    home.mkdir()
    local = home / "config.toml"
    local.write_text("# local")
    conflict = home / "hooks.json"
    conflict.write_text("{}")
    monkeypatch.setattr("sys.argv", ["sync.py", "install"])
    assert sync.main() == 1
    assert conflict.read_text() == "{}"
    assert not (profile / "CLAUDE.md").exists()
    conflict.rename(home / "original.json")
    assert sync.main() == 0
    assert sync.main() == 0
    assert local.read_text() == "# local"
    role = home / "agents/decide.toml"
    source = adapter.OUTPUT / "agents/decide.toml"
    assert not role.is_symlink()
    assert role.samefile(source)
    role.rename(home / "saved-role")
    role.symlink_to(source)
    assert sync.main() == 0
    assert not role.is_symlink()
    assert role.samefile(source)
    adapter.build({source: "# changed"})
    assert role.samefile(source)
    assert role.read_text() == "# changed"
    adapter.build(adapter.outputs())
    assert (profile / "CLAUDE.md").samefile(adapter.SOURCE / "CLAUDE.md")
    skills = tmp_path / ".agents/skills"
    assert (skills / "handoff").samefile(adapter.SOURCE / "skills/handoff")
    assert not (skills / "synced").exists()
    assert not (skills / ".trash").exists()
    monkeypatch.setattr("sys.argv", ["sync.py", "status"])
    assert sync.main() == 0
    (adapter.OUTPUT / "AGENTS.md").write_text("stale")
    assert sync.main() == 1


@pytest.mark.parametrize("provider", ["claude", "codex"])
def test_workflow_scenarios(provider: str) -> None:
    """Check that each provider receives the policies used in the comparison tasks."""
    if provider == "claude":
        instructions = (adapter.SOURCE / "CLAUDE.md").read_text()
    else:
        instructions = adapter.outputs()[adapter.OUTPUT / "AGENTS.md"]
    for standard in (
        "Never commit unless I explicitly ask",
        "Never expand scope",
        "Never guess a path",
        "Write tests unprompted",
        "Never guess at an unplanned fork",
    ):
        assert standard in instructions
    handoff = (adapter.SOURCE / "skills/handoff/SKILL.md").read_text()
    assert "git rev-parse --git-path agent-handoff.md" in handoff
    assert "A handoff grants no new permissions" in handoff
