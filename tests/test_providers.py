"""Offline checks for shared instructions, roles, enforcement and installation."""

import json
import os
import shutil
import stat
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import codex_adapter as adapter
import sync

ROOT_ENV = "TIDY_WORKSPACE_ROOT"
DEFAULT_ROOT = ".tidy-workspaces"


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
    for role, tier in (("reader", "mid"), ("decide", "strong"), ("second-look", "strong")):
        agent = tomllib.loads(files[adapter.OUTPUT / "agents" / f"{role}.toml"])
        assert agent["sandbox_mode"] == "read-only"
        assert agent.get("model") == models.get(tier)
        assert agent["model_reasoning_effort"] == efforts[tier]


def test_guard_registration() -> None:
    events = json.loads(adapter.hooks_json())["hooks"]
    assert events["PreToolUse"][0]["matcher"] == "Bash"
    assert events["SubagentStart"][0]["matcher"] == "second-look"
    for event, scripts in {
        "Stop": ["guard_reply_length.py"],
        "SubagentStart": ["save_conversation.py"],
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
    if os.name == "posix":
        for name in ("cde", "cdx"):
            launcher = tmp_path / ".local/bin" / name
            assert launcher.samefile(adapter.SOURCE / "bin" / name)
            assert os.access(launcher, os.X_OK)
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


@pytest.fixture(params=(".codex", "custom codex"))
def launcher_environment(tmp_path: Path, request: pytest.FixtureRequest) -> dict[str, str]:
    """Provide isolated CLI executables that expose their environment and arguments."""
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude-main").mkdir()
    (tmp_path / ".claude-main/.cde-use-default").touch()
    (tmp_path / ".claude/skills").symlink_to(adapter.SOURCE / "skills")
    (tmp_path / ".agents/skills").mkdir(parents=True)
    (tmp_path / ".agents/skills/tidy").symlink_to(adapter.SOURCE / "skills/tidy")
    uv = shutil.which("uv")
    assert uv
    (tmp_path / "uv").symlink_to(uv)
    for program in ("claude", "codex"):
        executable = tmp_path / program
        executable.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$CLAUDE_CONFIG_DIR" "$TIDY_WORKSPACE_ROOT" "$@"\n'
        )
        executable.chmod(0o755)
    env = {"HOME": str(tmp_path), "PATH": str(tmp_path), "UV_PYTHON": sys.executable}
    codex_home = tmp_path / request.param
    codex_home.mkdir()
    if request.param != ".codex":
        env["CODEX_HOME"] = str(codex_home)
    for alias in ("sample", "example-2_A"):
        (codex_home / f"{alias}.config.toml").touch()
    return env


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize(
    ("launcher", "arguments", "expected"),
    [
        ("cde", [], [".claude"]),
        ("cde", ["main"], [".claude"]),
        ("cde", ["main", "resume"], [".claude", "--resume"]),
        ("cde", ["resume"], [".claude", "--resume"]),
        ("cde", ["--resume", "session name"], [".claude", "--resume", "session name"]),
        (
            "cde",
            ["sample", "resume", "session name"],
            [".claude-sample", "--resume", "session name"],
        ),
        ("cde", ["sample", "--", "resume"], [".claude-sample", "--", "resume"]),
        ("cde", ["sample", "exec", "a prompt"], [".claude-sample", "exec", "a prompt"]),
        ("cde", ["sample", "a prompt"], [".claude-sample", "a prompt"]),
        ("cde", ["--", "--help"], [".claude", "--", "--help"]),
        ("cde", ["--add-dir", "another dir"], [".claude", "--add-dir", "another dir"]),
        ("cde", ["example-2_A"], [".claude-example-2_A"]),
        ("cdx", [], [""]),
        ("cdx", ["sample", "exec", "a prompt"], ["", "--profile=sample", "exec", "a prompt"]),
        ("cdx", ["sample", "exec", "resume"], ["", "--profile=sample", "exec", "resume"]),
        ("cdx", ["sample", "--", "resume"], ["", "--profile=sample", "--", "resume"]),
        ("cdx", ["--", "--version"], ["", "--", "--version"]),
        ("cdx", ["--add-dir=another dir"], ["", "--add-dir=another dir"]),
        ("cdx", ["--sandbox", "read-only"], ["", "--sandbox", "read-only"]),
        ("cdx", ["example-2_A"], ["", "--profile=example-2_A"]),
    ],
)
def test_launchers(
    tmp_path: Path,
    launcher_environment: dict[str, str],
    launcher: str,
    arguments: list[str],
    expected: list[str],
) -> None:
    env = launcher_environment
    config_dir, *forwarded = expected
    command = [str(adapter.SOURCE / "bin" / launcher), *arguments]
    result = subprocess.run(command, env=env, check=True, capture_output=True, text=True)  # noqa: S603
    root = tmp_path / DEFAULT_ROOT
    assert result.stdout.splitlines() == [
        str(tmp_path / config_dir) if config_dir else "",
        str(root),
        f"--add-dir={root}",
        *forwarded,
    ]
    assert not result.stderr
    if launcher == "cde" and config_dir != ".claude":
        assert not (tmp_path / config_dir).exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize(
    ("arguments", "config_dir", "target"),
    [
        (["attach", "1234abcd"], ".claude", "1234abcd"),
        (["main", "attach", "1234abcd"], ".claude", "1234abcd"),
        (["sample", "attach", "session name"], ".claude-sample", "session name"),
    ],
)
def test_cde_attach(
    tmp_path: Path,
    launcher_environment: dict[str, str],
    arguments: list[str],
    config_dir: str,
    target: str,
) -> None:
    command = [str(adapter.SOURCE / "bin/cde"), *arguments]
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == [str(tmp_path / config_dir), "", "attach", target]
    assert not (tmp_path / DEFAULT_ROOT).exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize(
    ("arguments", "forwarded"),
    [
        (["sample", "resume"], ["--profile=sample", "resume"]),
        (["sample", "resume", "--last"], ["--profile=sample", "resume", "--last"]),
        (
            ["--profile", "sample", "resume", "session name"],
            ["--profile", "sample", "resume", "session name"],
        ),
    ],
)
def test_cdx_resume_reuses_saved_permissions(
    tmp_path: Path, launcher_environment: dict[str, str], arguments: list[str], forwarded: list[str]
) -> None:
    command = [str(adapter.SOURCE / "bin/cdx"), *arguments]
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines() == ["", str(tmp_path / DEFAULT_ROOT), *forwarded]
    assert not result.stderr


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize(
    ("launcher", "arguments", "forwarded"),
    [
        ("cde", ["--help"], ["--help"]),
        ("cde", ["sample", "-v"], ["-v"]),
        ("cde", ["--version"], ["--version"]),
        ("cdx", ["--help"], ["--help"]),
        ("cdx", ["-V"], ["-V"]),
        ("cdx", ["sample", "exec", "-h"], ["--profile=sample", "exec", "-h"]),
        ("cdx", ["sample", "resume", "--help"], ["--profile=sample", "resume", "--help"]),
        ("cdx", ["--version"], ["--version"]),
    ],
)
def test_launcher_information_skips_setup(
    tmp_path: Path,
    launcher_environment: dict[str, str],
    launcher: str,
    arguments: list[str],
    forwarded: list[str],
) -> None:
    command = [str(adapter.SOURCE / "bin" / launcher), *arguments]
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, capture_output=True, text=True, check=True
    )
    assert result.stdout.splitlines()[1:] == ["", *forwarded]
    assert not result.stderr
    assert not (tmp_path / DEFAULT_ROOT).exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
def test_launchers_share_one_private_registry_across_projects(
    tmp_path: Path, launcher_environment: dict[str, str]
) -> None:
    root = tmp_path / DEFAULT_ROOT
    database = root / ".workspace.sqlite3"

    def launch(launcher: str) -> None:
        result = subprocess.run(  # noqa: S603
            [str(adapter.SOURCE / "bin" / launcher)],
            env=launcher_environment,
            cwd=tmp_path / launcher,
            capture_output=True,
            text=True,
            check=True,
        )
        assert result.stdout.splitlines()[1:] == [str(root), f"--add-dir={root}"]
        assert not result.stderr

    launchers = ["cde", "cdx"]
    for name in launchers:
        (tmp_path / name).mkdir()
    with ThreadPoolExecutor() as pool:
        list(pool.map(launch, launchers))
    assert stat.S_IMODE(root.stat().st_mode) == stat.S_IRWXU
    assert stat.S_IMODE(database.stat().st_mode) == stat.S_IRUSR | stat.S_IWUSR
    initial = database.stat().st_ino
    launch("cdx")
    assert database.stat().st_ino == initial
    custom = tmp_path / "private space ?#"
    tool = adapter.SOURCE / "skills/tidy/workspace.py"
    subprocess.run(  # noqa: S603
        [sys.executable, str(tool), "--root", str(custom), "init"], check=True
    )
    launcher_environment[ROOT_ENV] = str(custom)
    root = custom
    for name in launchers:
        launch(name)


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize("launcher", ["cde", "cdx"])
def test_launchers_never_grant_an_unregistered_root(
    tmp_path: Path, launcher_environment: dict[str, str], launcher: str
) -> None:
    command = [str(adapter.SOURCE / "bin" / launcher)]
    custom = tmp_path / "missing"
    default = tmp_path / DEFAULT_ROOT
    env = {**launcher_environment, ROOT_ENV: str(custom)}
    result = subprocess.run(command, env=env, capture_output=True, text=True, check=False)  # noqa: S603
    assert result.returncode != 0
    assert str(custom) in result.stderr
    assert not result.stdout
    assert not custom.exists()
    assert not default.exists()
    default.mkdir()
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert str(default) in result.stderr
    assert not result.stdout
    assert not list(default.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
@pytest.mark.parametrize("launcher", ["cde", "cdx"])
@pytest.mark.parametrize("alias", ["", "../sample", "sample/name", "sample name"])
def test_launchers_reject_invalid_aliases(
    launcher_environment: dict[str, str], launcher: str, alias: str
) -> None:
    command = [str(adapter.SOURCE / "bin" / launcher), alias]
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, check=False, capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "Usage:" in result.stderr
    assert not result.stdout
    assert not (Path(launcher_environment["HOME"]) / DEFAULT_ROOT).exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX launchers")
def test_cdx_requires_profile_file(tmp_path: Path, launcher_environment: dict[str, str]) -> None:
    command = [str(adapter.SOURCE / "bin/cdx"), "missing"]
    result = subprocess.run(  # noqa: S603
        command, env=launcher_environment, check=False, capture_output=True, text=True
    )
    profile = Path(launcher_environment.get("CODEX_HOME", str(tmp_path / ".codex")))
    profile /= "missing.config.toml"
    assert result.returncode == 1
    assert result.stderr == f"Codex profile file missing: {profile}\n"
    assert not result.stdout
    assert not profile.exists()
    assert not (tmp_path / DEFAULT_ROOT).exists()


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
