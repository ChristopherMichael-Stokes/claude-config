#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Track ownership and protect scratch used by foreground, queued and paused work."""

import argparse
import fcntl
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
from collections.abc import Generator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from uuid import uuid4

DATABASE = ".workspace.sqlite3"
ROOT_ENV = "TIDY_WORKSPACE_ROOT"
SLUG = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*")
GIB = 1024**3


class WorkspaceError(Exception):
    """An operation cannot proceed safely."""


def _require(condition: bool, message: str) -> None:  # noqa: FBT001
    if not condition:
        raise WorkspaceError(message)


def _identity(path: Path, device: int, *, file: bool = False) -> str:
    info = path.lstat()
    valid = (
        stat.S_ISREG(info.st_mode) and info.st_nlink == 1 if file else stat.S_ISDIR(info.st_mode)
    )
    _require(valid and info.st_dev == device, f"Unexpected file, link or mount at {path}")
    # Device numbers can change after a remount. Compare them only within this invocation.
    return str(info.st_ino)


def _has_done_by(db: sqlite3.Connection) -> bool:
    return any(column[1] == "done_by" for column in db.execute("PRAGMA table_info(workspace)"))


def _add_done_by(db: sqlite3.Connection) -> None:
    db.execute("ALTER TABLE workspace ADD COLUMN done_by TEXT")
    db.execute("CREATE INDEX workspace_open_dates ON workspace (done_by) WHERE state = 'open'")


@contextmanager
def _transaction(
    root: Path, *, init: bool = False, read_only: bool = False
) -> Generator[sqlite3.Connection, None, None]:
    database = root / DATABASE
    info = root.lstat()
    _require(
        info.st_uid == os.getuid() and not info.st_mode & (stat.S_IWGRP | stat.S_IWOTH),
        f"Expected an owned directory without group or other write access at {root}",
    )
    device = info.st_dev
    directory = _identity(root, device)
    if init:
        with os.scandir(root) as entries:
            _require(next(entries, None) is None, f"Expected an empty directory at {root}")
        database.touch(mode=0o600, exist_ok=False)
    identity = (str(root), directory, _identity(database, device, file=True))
    # Opening an absent database must never recreate it on an unmounted path.
    mode = "ro" if read_only else "rw"
    with closing(sqlite3.connect(f"{database.as_uri()}?mode={mode}", uri=True)) as db, db:
        db.execute("BEGIN" if read_only else "BEGIN IMMEDIATE")
        if init:
            db.execute("CREATE TABLE store (path, directory, database_id)")
            db.execute("INSERT INTO store VALUES (?, ?, ?)", identity)
            db.execute(
                "CREATE TABLE workspace (name TEXT PRIMARY KEY, owner, purpose, state, "
                "directory, scratch, keep, marker)"
            )
            db.execute(
                "CREATE TABLE protection (name, kind, consumer, PRIMARY KEY(name, kind, consumer))"
            )
            _add_done_by(db)
        _require(
            db.execute("SELECT * FROM store").fetchall() == [identity],
            f"Wrong workspace store at {root}",
        )
        yield db


@dataclass(frozen=True)
class Workspace:
    """One registered workspace as reported to the operator."""

    name: str
    owner: str
    purpose: str
    state: str
    scratch: str | None
    keep: str
    holds: list[str]
    runs: list[str]
    issue: str | None
    ready_to_review: bool
    done_by: str | None
    overdue: bool


def _check_directory(path: Path, device: int, expected: str) -> None:
    _require(_identity(path, device) == expected, f"Replaced directory at {path}")


def _present(path: Path) -> bool:
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _read(db: sqlite3.Connection, root: Path, name: str, today: str) -> Workspace:
    _require(bool(SLUG.fullmatch(name)), f"Invalid workspace name {name!r}")
    row = db.execute("SELECT * FROM workspace WHERE name = ?", (name,)).fetchone()
    if row is None:
        message = f"Unknown workspace {name!r}"
        raise WorkspaceError(message)
    _, owner, purpose, state, directory, scratch_id, keep_id, marker, *dates = row
    done_by = dates[0] if dates else None
    _require(bool(re.fullmatch(r"\.workspace-[0-9a-f]{32}", marker)), "Invalid ownership marker")
    protections = db.execute(
        "SELECT kind, consumer FROM protection WHERE name = ? ORDER BY consumer", (name,)
    ).fetchall()
    holds = [who for kind, who in protections if kind == "hold"]
    runs = [who for kind, who in protections if kind == "run"]
    folder = root / name
    keep = folder / "keep"
    scratch = folder / ("retired" if state == "retired" else "scratch")
    issue = None
    scratch_path = str(scratch)
    try:
        device = root.lstat().st_dev
        _check_directory(folder, device, directory)
        _check_directory(keep, device, keep_id)
        _identity(keep / marker, device, file=True)
        other = folder / ("scratch" if state == "retired" else "retired")
        _require(not _present(other), f"Unexpected path at {other}")
        if state == "retired" and not _present(scratch):
            scratch_path = None
        else:
            _check_directory(scratch, device, scratch_id)
            _identity(scratch / marker, device, file=True)
    except (OSError, WorkspaceError) as error:
        issue = str(error)
    ready = state == "finished" and not protections and not issue
    overdue = state == "open" and done_by is not None and done_by < today
    return Workspace(
        name,
        owner,
        purpose,
        state,
        scratch_path,
        str(keep),
        holds,
        runs,
        issue,
        ready,
        done_by,
        overdue,
    )


@dataclass(frozen=True)
class Capacity:
    """Space reported at the destination, which can reflect inherited quotas."""

    available_bytes: int
    total_bytes: int
    measured_path: str
    scope: str = "filesystem"


def _capacity(path: Path) -> Capacity:
    usage = shutil.disk_usage(path)
    # Reserved blocks can make total minus used larger than the caller can allocate.
    return Capacity(usage.free, usage.total, str(path))


def _check_space(path: Path, need: int | None) -> Capacity | None:
    if need is None:
        return None
    space = _capacity(path)
    available = space.available_bytes
    _require(0 <= need <= available, f"Requested {need} bytes, available {available} at {path}")
    return space


def _new(db: sqlite3.Connection, root: Path, args: argparse.Namespace) -> Capacity | None:
    space = _check_space(root, args.need_bytes)
    folder = root / args.name
    exists = db.execute("SELECT 1 FROM workspace WHERE name = ?", (args.name,)).fetchone()
    _require(exists is None, f"Name already registered: {args.name}")
    if not _has_done_by(db):
        _add_done_by(db)
    folder.mkdir(mode=0o700)
    device = root.lstat().st_dev
    # Inodes can be reused after an empty directory is removed.
    marker = f".workspace-{uuid4().hex}"
    for path in (folder / "scratch", folder / "keep"):
        path.mkdir(mode=0o700)
        (path / marker).touch(mode=0o600, exist_ok=False)
    db.execute(
        "INSERT INTO workspace (name, owner, purpose, state, directory, scratch, keep, marker, "
        "done_by) VALUES (?, ?, ?, 'open', ?, ?, ?, ?, ?)",
        (
            args.name,
            str(Path.cwd()),
            args.purpose,
            _identity(folder, device),
            _identity(folder / "scratch", device),
            _identity(folder / "keep", device),
            marker,
            args.done_by,
        ),
    )
    return space


@contextmanager
def _lock(folder: Path, mode: int, *, wait: bool = False) -> Generator[int, None, None]:
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, mode if wait else mode | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def _launch_root(root: Path, *, default: bool) -> None:
    # Shell command substitution strips trailing newlines from the granted path.
    _require(not str(root).endswith("\n"), f"Invalid workspace root {root!r}")
    if default:
        # Other first launches must wait until the new registry has committed.
        with _lock(root.parent, fcntl.LOCK_EX, wait=True):
            if not _present(root):
                root.mkdir(mode=0o700)
                with _transaction(root, init=True):
                    pass
    with _transaction(root, read_only=True) as db:
        db.execute(
            "SELECT name, owner, purpose, state, directory, scratch, keep, marker "
            "FROM workspace LIMIT 0"
        )
        db.execute("SELECT name, kind, consumer FROM protection LIMIT 0")


def _release(db: sqlite3.Connection, name: str, kind: str, consumer: str) -> None:
    result = db.execute(
        "DELETE FROM protection WHERE name = ? AND kind = ? AND consumer = ?",
        (name, kind, consumer),
    )
    _require(result.rowcount == 1, f"No {kind} for {consumer!r} in {name}")


def _checked(db: sqlite3.Connection, root: Path, name: str, today: str) -> Workspace:
    work = _read(db, root, name, today)
    if work.issue:
        raise WorkspaceError(work.issue)
    return work


def _change(db: sqlite3.Connection, root: Path, args: argparse.Namespace, today: str) -> None:
    name = args.name
    work = _checked(db, root, name, today)
    folder = root / name
    if args.action == "retire":
        _require(work.ready_to_review, f"{name} must be finished and free of holds and runs")
        with _lock(folder, fcntl.LOCK_EX) as fd:
            # Make SQLite open its journal before the rename in case the volume is full.
            db.execute("UPDATE workspace SET state = 'retired' WHERE name = ?", (name,))
            os.rename("scratch", "retired", src_dir_fd=fd, dst_dir_fd=fd)
        return
    _require(work.state == "open", f"{name} is {work.state}")
    match args.action:
        case "hold":
            db.execute("INSERT INTO protection VALUES (?, 'hold', ?)", (name, args.consumer))
        case "release":
            _release(db, name, "hold", args.consumer)
        case "recover":
            with _lock(folder, fcntl.LOCK_EX):
                _release(db, name, "run", args.run_id)
        case "finish":
            _require(not work.holds and not work.runs, f"{name} has holds or active runs")
            db.execute("UPDATE workspace SET state = 'finished' WHERE name = ?", (name,))
        case "reschedule":
            if not _has_done_by(db):
                _add_done_by(db)
            db.execute("UPDATE workspace SET done_by = ? WHERE name = ?", (args.done_by, name))


def _end_run(root: Path, name: str, run_id: str) -> None:
    with _transaction(root) as db:
        _release(db, name, "run", run_id)


def _run(root: Path, args: argparse.Namespace, today: str) -> int:
    name = args.name
    run_id = uuid4().hex
    with _lock(root / name, fcntl.LOCK_SH) as fd:
        with _transaction(root) as db:
            work = _checked(db, root, name, today)
            if work.state != "open" or work.scratch is None:
                message = f"{name} is {work.state}"
                raise WorkspaceError(message)
            scratch = work.scratch
            _check_space(Path(scratch), args.need_bytes)
            db.execute("INSERT INTO protection VALUES (?, 'run', ?)", (name, run_id))
        env = dict(
            os.environ,
            TIDY_WORKSPACE_ROOT=str(root),
            WORKSPACE_SCRATCH=scratch,
            WORKSPACE_KEEP=work.keep,
            TMPDIR=scratch,
            TMP=scratch,
            TEMP=scratch,
        )
        # Keep the durable row on interruption. The child inherits the lock if the wrapper dies.
        try:
            child = subprocess.Popen(  # noqa: S603
                args.command,
                cwd=scratch if args.scratch_cwd else None,
                env=env,
                pass_fds=(fd,),
            )
        except OSError:
            _end_run(root, name, run_id)
            raise
        with child:
            code = child.wait()
        _end_run(root, name, run_id)
    return code if code >= 0 else 128 - code


def _report_json(
    root: Path, space: Capacity, workspaces: list[Workspace], *, overdue_count: int | None = None
) -> None:
    report = {
        "root": str(root),
        "capacity": asdict(space),
        "workspaces": [asdict(work) for work in workspaces],
    }
    if overdue_count is not None:
        report["overdue_count"] = overdue_count
    print(json.dumps(report))


def _report_status(space: Capacity, workspaces: list[Workspace]) -> None:
    print(
        f"Filesystem at {space.measured_path}: {space.available_bytes / GIB:,.2f} GiB "
        f"available of {space.total_bytes / GIB:,.2f} GiB. Hard limit unverified."
    )
    for work in workspaces:
        print(f"{work.name} ({work.state}) owner={work.owner} purpose={work.purpose}")
        overdue = " (overdue)" if work.overdue else ""
        print(f"  done by: {work.done_by or 'unset'}{overdue}")
        print(f"  scratch: {work.scratch or 'removed'}")
        print(f"  keep: {work.keep}")
        print(f"  holds: {', '.join(work.holds) or 'none'}")
        print(f"  runs: {', '.join(work.runs) or 'none'}")
        if work.ready_to_review:
            print("  Ready for retirement review")
        if work.issue:
            print(f"  problem: {work.issue}")


def _create(root: Path, args: argparse.Namespace, today: str) -> None:
    with _transaction(root) as db:
        space = _new(db, root, args)
        work = _checked(db, root, args.name, today)
        count = db.execute(
            "SELECT COUNT(*) FROM workspace WHERE state = 'open' AND done_by < ?", (today,)
        ).fetchone()[0]
    space = space or _capacity(root)
    if args.json:
        _report_json(root, space, [work], overdue_count=count)
        return
    print(
        f"Created {root / work.name}, due {work.done_by}, "
        f"{space.available_bytes / GIB:,.2f} GiB available"
    )
    if count:
        print(f"Overdue open workspaces: {count}. See status --overdue.")


def _status(
    db: sqlite3.Connection, root: Path, args: argparse.Namespace, today: str
) -> list[Workspace]:
    if args.name:
        return [_read(db, root, args.name, today)]
    if args.overdue:
        if not _has_done_by(db):
            return []
        rows = db.execute(
            "SELECT name FROM workspace WHERE state = 'open' AND done_by < ? ORDER BY done_by",
            (today,),
        )
    else:
        rows = db.execute("SELECT name FROM workspace ORDER BY name")
    return [_read(db, root, name, today) for (name,) in rows]


def _slug(value: str) -> str:
    if not SLUG.fullmatch(value):
        message = "Use letters or digits first, then letters, digits, dots, underscores or hyphens"
        raise argparse.ArgumentTypeError(message)
    return value


def _date(value: str) -> str:
    message = "Use a valid date in YYYY-MM-DD format"
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(message) from error
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError(message)
    return value


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=os.getenv(ROOT_ENV), help=f"defaults to ${ROOT_ENV}")
    parser.add_argument("--json", action="store_true", help="machine-readable reports")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("init", help="register an empty dedicated directory")
    actions.add_parser("launch-root", help="prepare and print the validated root for a launcher")
    status = actions.add_parser("status", help="show space, owners, protections and review status")
    selection = status.add_mutually_exclusive_group()
    selection.add_argument("name", type=_slug, nargs="?", help="omit for all workspaces")
    selection.add_argument(
        "--overdue", action="store_true", help="show only overdue open workspaces"
    )
    new = actions.add_parser("new", help="create private scratch and keep directories")
    new.add_argument("name", type=_slug)
    new.add_argument(
        "--done-by",
        type=_date,
        required=True,
        metavar="YYYY-MM-DD",
        help="expected completion date",
    )
    new.add_argument("--purpose", default="", help="what this workspace is for")
    reschedule = actions.add_parser("reschedule", help="change an open workspace's completion date")
    reschedule.add_argument("name", type=_slug)
    reschedule.add_argument("done_by", type=_date, metavar="YYYY-MM-DD")
    run = actions.add_parser(
        "run",
        help="protect a foreground command and direct temporary files to scratch",
        usage="%(prog)s [options] NAME -- COMMAND ...",
    )
    run.add_argument(
        "--scratch-cwd", action="store_true", help="run in scratch for relative writes"
    )
    run.add_argument("name", type=_slug)
    run.add_argument("command", nargs="+")
    for command in (new, run):
        command.add_argument("--need-bytes", type=int, help="check available bytes before starting")
    changes = {
        "hold": "reserve a workspace for a queued or paused consumer",
        "release": "remove one hold after the consumer's last use",
        "finish": "close an idle workspace to new runs and holds",
        "retire": "after approval move finished scratch to NAME/retired without deleting it",
        "recover": "clear an interrupted run only after checking all consumers have stopped",
    }
    for action, help_text in changes.items():
        command = actions.add_parser(action, help=help_text, description=help_text)
        command.add_argument("name", type=_slug)
        if action in {"hold", "release"}:
            command.add_argument("consumer", type=_slug)
        if action == "recover":
            command.add_argument("run_id", help="only after confirming the interrupted run is idle")
    args = parser.parse_args()
    args.default_root = args.action == "launch-root" and args.root is None
    if args.default_root:
        args.root = Path.home() / ".tidy-workspaces"
    if not args.root or not Path(args.root).is_absolute():
        parser.error(f"an absolute path via --root or {ROOT_ENV} is required")
    return args


def _manage(root: Path, args: argparse.Namespace, today: str) -> int:
    if args.action == "init":
        root.mkdir(mode=0o700, exist_ok=True)
    with _transaction(root, init=args.action == "init", read_only=args.action == "status") as db:
        if args.action == "status":
            workspaces = _status(db, root, args, today)
        elif args.action == "init":
            workspaces = []
        else:
            _change(db, root, args, today)
            workspaces = [_checked(db, root, args.name, today)]
    if args.json:
        _report_json(root, _capacity(root), workspaces)
    elif args.action == "status":
        _report_status(_capacity(root), workspaces)
    elif args.action == "init":
        print(f"Initialized {root}")
    else:
        (work,) = workspaces
        match args.action:
            case "reschedule":
                print(f"Rescheduled {work.name} to {work.done_by}")
            case "retire":
                print(f"Retired {work.scratch}")
            case action:
                print(f"{action} {work.name}")
    return int(any(work.issue for work in workspaces))


def main() -> int:
    """Prepare a launcher, manage workspaces or run a protected command."""
    args = _arguments()
    root = Path(args.root)
    root = root.parent.resolve(strict=True) / root.name
    if args.action == "launch-root":
        _launch_root(root, default=args.default_root)
        print(json.dumps({"root": str(root)}) if args.json else root)
        return 0
    today = date.today().isoformat()  # noqa: DTZ011 -- Due dates use the local calendar.
    if args.action == "run":
        return _run(root, args, today)
    if args.action == "new":
        _create(root, args, today)
        return 0
    return _manage(root, args, today)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, sqlite3.Error, WorkspaceError) as error:
        sys.exit(f"workspace: {error}")
