#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Install or inspect shared working standards for Claude Code and Codex."""

import argparse
import difflib
import enum
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import codex_adapter

REPO_CONFIG_DIR = Path(__file__).resolve().parent / "config"
DEFAULT_CONFIG_DIR = Path.home() / ".claude"
PROFILE_CONFIG_DIR_GLOB = ".claude-*"
PROFILE_CONFIG_MARKER = ".claude.json"
MANAGED_ENTRIES = (
    "CLAUDE.md",
    "settings.json",
    "keybindings.json",
    "agents",
    "commands",
    "hooks",
    "rules",
    "skills",
)
LAUNCHERS = {"claude": "cde", "codex": "cdx"}
WINDOWS_PRIVILEGE_NOT_HELD = 1314
WINDOWS_SYMLINK_HINT = (
    "Creating symlinks on Windows needs Developer Mode "
    "(Settings > System > For developers) or an elevated shell."
)


class State(enum.Enum):
    """Relationship between a managed entry's repo copy and its machine path."""

    LINKED = "linked"
    ROLE_SYMLINK = "role requires a hard link"
    ABSENT = "absent from repo and machine"
    NOT_INSTALLED = "in repo, not linked on this machine"
    MACHINE_ONLY = "unmanaged"
    REPLACED = "regular file or directory where the link should be"
    OTHER_LINK = "symlink that does not point at the repo copy"


NEEDS_INSTALL = {State.NOT_INSTALLED, State.REPLACED, State.OTHER_LINK, State.ROLE_SYMLINK}


@dataclass(frozen=True)
class Entry:
    """One managed name, located in the repo and in the Claude config directory."""

    name: str
    repo_path: Path
    machine_path: Path

    @property
    def is_role(self) -> bool:
        """Codex opens role files without following symlinks."""
        return self.repo_path.parent == codex_adapter.OUTPUT / "agents"


def claude_config_dirs() -> list[Path]:
    """Return '~/.claude' and every profile config directory Claude Code has created."""
    profile_dirs = sorted(
        path
        for path in Path.home().glob(PROFILE_CONFIG_DIR_GLOB)
        if path.is_dir() and (path / PROFILE_CONFIG_MARKER).is_file()
    )
    return [DEFAULT_CONFIG_DIR, *profile_dirs]


def managed_entries(config_dir: Path) -> list[Entry]:
    """Return every entry in 'MANAGED_ENTRIES', located in 'config_dir'."""
    return [Entry(name, REPO_CONFIG_DIR / name, config_dir / name) for name in MANAGED_ENTRIES]


def classify(entry: Entry) -> State:
    """Return the current state of 'entry' on this machine."""
    if not entry.repo_path.exists():
        return (
            State.MACHINE_ONLY
            if entry.machine_path.is_symlink() or entry.machine_path.exists()
            else State.ABSENT
        )
    if entry.machine_path.is_symlink():
        points_at_repo = (
            entry.repo_path.exists() and entry.machine_path.resolve() == entry.repo_path.resolve()
        )
        if not points_at_repo:
            return State.OTHER_LINK
        return State.ROLE_SYMLINK if entry.is_role else State.LINKED
    if not entry.machine_path.exists():
        return State.NOT_INSTALLED
    if entry.is_role and entry.machine_path.samefile(entry.repo_path):
        return State.LINKED
    return State.REPLACED


def link_into_place(entry: Entry) -> None:
    """Create a missing link, refusing to overwrite a concurrent change."""
    if entry.is_role:
        if classify(entry) is State.ROLE_SYMLINK:
            codex_adapter.replace_role_link(entry.repo_path, entry.machine_path)
        else:
            entry.machine_path.hardlink_to(entry.repo_path)
        return
    try:
        entry.machine_path.symlink_to(entry.repo_path, target_is_directory=entry.repo_path.is_dir())
    except OSError as error:
        if getattr(error, "winerror", None) == WINDOWS_PRIVILEGE_NOT_HELD:
            raise SystemExit(WINDOWS_SYMLINK_HINT) from error
        raise


def file_diff(repo_path: Path, machine_path: Path) -> str:
    """Return a unified diff from the repo copy to the machine copy."""
    repo_lines = repo_path.read_text(encoding="utf-8").splitlines(keepends=True)
    machine_lines = machine_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = difflib.unified_diff(repo_lines, machine_lines, str(repo_path), str(machine_path))
    return "".join(diff)


def sync(entries: list[Entry], command: str) -> int:
    """Preflight all targets before linking. Leave unrelated files in place."""
    pending = []
    conflict = False
    for entry in entries:
        state = classify(entry)
        if command == "status" or state in NEEDS_INSTALL:
            print(f"{entry.machine_path}: {state.value}")
        if state not in NEEDS_INSTALL:
            continue
        if state in (State.NOT_INSTALLED, State.ROLE_SYMLINK):
            pending.append(entry)
        else:
            conflict = True
            if entry.machine_path.is_file() and entry.repo_path.is_file():
                print(file_diff(entry.repo_path, entry.machine_path))
    if conflict:
        print("Resolve conflicting paths before installation. Existing files preserved.")
        return 1
    if command == "install":
        for entry in pending:
            entry.machine_path.parent.mkdir(parents=True, exist_ok=True)
            link_into_place(entry)
            print(f"linked {entry.machine_path}")
    elif pending:
        return 1
    print(f"{len(entries)} entries checked")
    return 0


def main() -> int:
    """Select provider targets and check generated output before reporting link state."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "install", "status"))
    parser.add_argument("--provider", choices=("all", "claude", "codex"), default="all")
    arguments = parser.parse_args()
    entries = []
    if os.name == "posix":
        entries.extend(
            Entry(name, REPO_CONFIG_DIR / "bin" / name, Path.home() / ".local/bin" / name)
            for provider, name in LAUNCHERS.items()
            if arguments.provider in (provider, "all")
        )
    if arguments.provider in ("claude", "all"):
        for directory in claude_config_dirs():
            entries.extend(managed_entries(directory))
    if arguments.provider in ("codex", "all"):
        files = codex_adapter.outputs()
        if arguments.command == "status":
            stale = [
                path
                for path, content in files.items()
                if not path.is_file() or path.read_text(encoding="utf-8") != content
            ]
            if stale:
                print("Run make build to refresh:", *stale)
                return 1
            print("Codex: review hook trust in /hooks. Git rules match direct prefixes only.")
            if (codex_adapter.codex_home() / "AGENTS.override.md").is_file():
                print("AGENTS.override.md shadows global Codex instructions")
                return 1
        else:
            codex_adapter.build(files)
        entries.extend(
            Entry(target.name, source, target)
            for source, target in codex_adapter.links(files).items()
        )
    if arguments.command == "build":
        return 0
    return sync(entries, arguments.command)


if __name__ == "__main__":
    sys.exit(main())
