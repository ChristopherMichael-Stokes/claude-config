"""Build Codex files from the shared prompts and hook definitions."""

import json
import os
import shlex
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "config"
PROVIDER = ROOT / "providers" / "codex"
OUTPUT = ROOT / ".generated" / "codex"
EFFORT = {"cheap": "high", "mid": "medium", "strong": "high"}
MODEL = {"cheap": "gpt-6-luna", "mid": "gpt-6.2-sol"}
ROLES = {"reader": "mid", "decide": "strong", "second-look": "strong"}


def codex_home() -> Path:
    """Resolve the active Codex profile independently of personal skill discovery."""
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()


def agent_toml(path: Path) -> str:
    """Read the folded description and role body from a shared agent definition."""
    _, metadata, body = path.read_text(encoding="utf-8").split("---\n", 2)
    name = path.stem
    description = metadata.split("description: >-\n", 1)[1].split("\nmodel:", 1)[0]
    tier = ROLES.get(name, name.rsplit("-", 1)[-1])
    fields = {
        "name": name,
        "description": " ".join(description.split()),
        "model_reasoning_effort": EFFORT[tier],
        "developer_instructions": body.strip().replace("Monitor", "process monitoring"),
    }
    if tier in MODEL:
        fields["model"] = MODEL[tier]
    if not name.startswith("code-"):
        fields["sandbox_mode"] = "read-only"
        fields["developer_instructions"] += (
            "\nThis role runs read-only. Skip scratch and log writes. "
            "Return progress and findings to the caller directly."
        )
    result = "".join(
        f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items()
    )
    tomllib.loads(result)
    return result.replace("CLAUDE.md", "AGENTS.md")


def hooks_json() -> str:
    """Use the same hook contracts with checkout-local executable paths."""
    settings = json.loads((SOURCE / "settings.json").read_text(encoding="utf-8"))
    events = {}
    for event in ("PreToolUse", "Stop", "SubagentStart"):
        groups = settings["hooks"][event]
        for group in groups:
            for hook in group["hooks"]:
                script = SOURCE / "hooks" / Path(hook["command"].strip('"')).name
                if not script.is_file():
                    raise FileNotFoundError(script)
                hook["command"] = shlex.join(["uv", "run", "--script", str(script)])
        events[event] = groups
    return json.dumps({"hooks": events}, indent=2) + "\n"


def outputs() -> dict[Path, str]:
    """Render every generated file without modifying the checkout."""
    standards = (SOURCE / "CLAUDE.md").read_text(encoding="utf-8")
    tools = (PROVIDER / "instructions.md").read_text(encoding="utf-8")
    notebooks = (SOURCE / "rules/notebooks.md").read_text(encoding="utf-8").split("---\n", 2)[2]
    files = {
        OUTPUT / "AGENTS.md": standards + "\n" + tools + notebooks,
        OUTPUT / "hooks.json": hooks_json(),
    }
    for path in sorted((SOURCE / "agents").glob("*.md")):
        files[OUTPUT / "agents" / path.with_suffix(".toml").name] = agent_toml(path)
    return files


def replace_role_link(source: Path, target: Path) -> None:
    """Publish a regular file for Codex's no-follow role loader."""
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        link = Path(directory) / target.name
        link.hardlink_to(source)
        link.replace(target)


def build(files: dict[Path, str]) -> None:
    """Replace changed outputs atomically so active links never point at partial files."""
    for path, content in files.items():
        if path.is_file() and path.read_text(encoding="utf-8") == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        if path.parent == OUTPUT / "agents":
            target = codex_home() / "agents" / path.name
            if (
                path.exists()
                and not target.is_symlink()
                and target.exists()
                and target.samefile(path)
            ):
                replace_role_link(temporary, target)
        temporary.replace(path)


def links(files: dict[Path, str]) -> dict[Path, Path]:
    """Map owned files and individual skills to destinations."""
    home = codex_home()
    result = {path: home / path.relative_to(OUTPUT) for path in files}
    result[PROVIDER / "git.rules"] = home / "rules/claude-config.rules"
    for skill in sorted((SOURCE / "skills").iterdir()):
        if skill.name.startswith(".") or skill.name == "synced":
            continue
        if (skill / "SKILL.md").is_file():
            result[skill] = Path.home() / ".agents/skills" / skill.name
    return result
