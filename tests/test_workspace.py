"""Exercise workspace ownership and handoffs through independent CLI invocations."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX workspace locking")
SCRIPT = Path(__file__).resolve().parents[1] / "config/skills/tidy/workspace.py"
CHILD = (sys.executable, "-c")
ROOT_ENV = "TIDY_WORKSPACE_ROOT"
FUTURE = "9999-12-31"
PAST = "0001-01-01"


def _cli(
    root: Path, *arguments: str, success: bool = True, as_json: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(root),
            *(["--json"] if as_json else []),
            *arguments,
        ],
        cwd=root.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) == success, result
    return result


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Use an absolute store with spaces and SQLite URI punctuation."""
    store = tmp_path / "store ?#"
    _cli(store, "init")
    _cli(store, "new", "work", "--done-by", FUTURE, "--purpose", "fit a model")
    return store


def test_explicit_empty_private_directory_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ROOT_ENV, raising=False)
    result = subprocess.run(  # noqa: S603
        [str(SCRIPT), "init"], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert ROOT_ENV in result.stderr
    store = tmp_path / "store"
    _cli(store, "status", success=False)
    assert not store.exists()
    store.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(store)
    _cli(alias, "init", success=False)
    store.chmod(0o777)
    _cli(store, "init", success=False)
    store.chmod(0o700)
    (store / "existing").touch()
    _cli(store, "init", success=False)
    assert list(store.iterdir()) == [store / "existing"]


def test_store_is_bound_to_its_path_and_database(root: Path) -> None:
    _cli(root, "init", success=False)
    db = root / ".workspace.sqlite3"
    original = db.rename(root / "original")
    _cli(root, "status", success=False)
    assert not db.exists()
    shutil.copyfile(original, db)
    _cli(root, "new", "second", "--done-by", FUTURE, success=False)
    assert not (root / "second").exists()
    db.rename(root / "copy")
    db.symlink_to(original)
    _cli(root, "status", success=False)
    db.rename(root / "link")
    original.rename(db)
    _cli(root.rename(root.parent / "elsewhere"), "status", success=False)


def test_launch_root_rejects_replacements_and_unsafe_paths(root: Path) -> None:
    alias = root.parent / "alias"
    alias.symlink_to(root)
    _cli(alias, "launch-root", success=False)
    root.chmod(0o777)
    _cli(root, "launch-root", success=False)
    root.chmod(0o700)
    moved = root.rename(root.parent / "elsewhere")
    result = _cli(moved, "launch-root", success=False)
    assert "Wrong workspace store" in result.stderr
    database = moved / ".workspace.sqlite3"
    database.write_bytes(b"invalid registry")
    result = _cli(moved, "launch-root", success=False)
    assert "not a database" in result.stderr
    assert database.read_bytes() == b"invalid registry"


@pytest.mark.parametrize("table", ["workspace", "protection"])
def test_launch_root_requires_the_registry_tables(root: Path, table: str) -> None:
    with closing(sqlite3.connect(root / ".workspace.sqlite3")) as db, db:
        db.execute("DROP TABLE workspace" if table == "workspace" else "DROP TABLE protection")
    result = _cli(root, "launch-root", success=False)
    assert f"no such table: {table}" in result.stderr
    assert not result.stdout


@pytest.mark.parametrize("name", ["..", "../outside", "/absolute", "a/b", ".hidden", "two words"])
def test_workspace_names_are_single_slugs(root: Path, name: str) -> None:
    _cli(root, "new", name, "--done-by", FUTURE, success=False)
    assert not (root.parent / "outside").exists()


@pytest.mark.parametrize("invalid", ["", "2025-02-29", "2026-1-01", "20260101", "2026-W01-1"])
def test_creation_and_reschedule_require_valid_calendar_dates(root: Path, invalid: str) -> None:
    arguments = ["--done-by", invalid] if invalid else []
    result = _cli(root, "new", "bad", *arguments, success=False)
    assert "--done-by" in result.stderr
    assert not (root / "bad").exists()
    _cli(root, "reschedule", "work", *([invalid] if invalid else []), success=False)
    work = json.loads(_cli(root, "status", "work").stdout)["workspaces"][0]
    assert work["done_by"] == FUTURE


def test_due_dates_report_overdue_open_work_and_preserve_holds(root: Path) -> None:
    _cli(root, "reschedule", "work", PAST)
    _cli(root, "hold", "work", "queued")
    _cli(root, "new", "finished", "--done-by", PAST)
    _cli(root, "finish", "finished")
    _cli(root, "new", "retired", "--done-by", PAST)
    _cli(root, "finish", "retired")
    _cli(root, "retire", "retired")
    for name in ("finished", "retired"):
        _cli(root, "reschedule", name, FUTURE, success=False)
    _cli(root, "status", "work", "--overdue", success=False)
    (root / "work/scratch").rename(root / "work/moved")
    report = json.loads(_cli(root, "status", "--overdue", success=False).stdout)
    (work,) = report["workspaces"]
    assert work["name"] == "work"
    assert work["done_by"] == PAST
    assert work["overdue"] is True
    assert work["owner"] == str(root.parent)
    assert work["purpose"] == "fit a model"
    assert work["holds"] == ["queued"]
    assert work["runs"] == []
    assert work["issue"]
    text = _cli(root, "status", "work", success=False, as_json=False).stdout
    assert f"done by: {PAST} (overdue)" in text
    assert "problem:" in text
    (root / "work/moved").rename(root / "work/scratch")
    _cli(root, "reschedule", "work", FUTURE)
    assert json.loads(_cli(root, "status", "--overdue").stdout)["workspaces"] == []
    status = json.loads(_cli(root, "status").stdout)["workspaces"]
    assert all(not item["overdue"] for item in status)
    assert status[-1]["holds"] == ["queued"]
    assert status[-1]["done_by"] == FUTURE


@pytest.mark.parametrize("action", ["new", "reschedule"])
def test_legacy_store_status_stays_read_only_and_dates_upgrade_on_write(
    root: Path, action: str
) -> None:
    database = root / ".workspace.sqlite3"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("DROP INDEX workspace_open_dates")
        db.execute("ALTER TABLE workspace DROP COLUMN done_by")
    before_status = database.read_bytes()
    assert _cli(root, "launch-root", as_json=False).stdout == f"{root}\n"
    undated = json.loads(_cli(root, "status", "work").stdout)["workspaces"][0]
    assert undated["done_by"] is None
    assert undated["overdue"] is False
    assert json.loads(_cli(root, "status", "--overdue").stdout)["workspaces"] == []
    assert database.read_bytes() == before_status
    if action == "new":
        _cli(root, "new", "other", "--done-by", FUTURE)
        assert json.loads(_cli(root, "status", "work").stdout)["workspaces"][0] == undated
    _cli(root, "reschedule", "work", PAST)
    (dated,) = json.loads(_cli(root, "status", "--overdue").stdout)["workspaces"]
    assert dated == {**undated, "done_by": PAST, "overdue": True}


def test_creation_reports_space_and_only_notices_overdue_open_work(root: Path) -> None:
    _cli(root, "new", "finished", "--done-by", PAST)
    _cli(root, "finish", "finished")
    (line,) = _cli(root, "new", "next", "--done-by", FUTURE, as_json=False).stdout.splitlines()
    assert line.startswith(f"Created {root / 'next'}, due {FUTURE}, ")
    assert line.endswith("GiB available")
    _cli(root, "reschedule", "work", PAST)
    result = _cli(root, "new", "later", "--done-by", FUTURE, as_json=False)
    line, notice = result.stdout.splitlines()
    assert line.startswith(f"Created {root / 'later'}, due {FUTURE}, ")
    assert line.endswith("GiB available")
    assert notice == "Overdue open workspaces: 1. See status --overdue."
    report = json.loads(_cli(root, "new", "another", "--done-by", FUTURE).stdout)
    assert report["overdue_count"] == 1


def test_retire_only_approved_scratch_after_all_consumers_release(root: Path) -> None:
    folder = root / "work"
    (folder / "scratch/data").write_text("temporary")
    (folder / "keep/data").write_text("evidence")
    _cli(root, "new", "work", "--done-by", FUTURE, success=False)
    _cli(root, "retire", "work", success=False)
    _cli(root, "hold", "work", "queued")
    held = _cli(root, "hold", "work", "paused")
    work = json.loads(held.stdout)["workspaces"][0]
    assert work["holds"] == ["paused", "queued"]
    assert work["owner"] == str(root.parent)
    assert work["purpose"] == "fit a model"
    assert not work["ready_to_review"]
    _cli(root, "hold", "work", "queued", success=False)
    _cli(root, "release", "work", "queued")
    _cli(root, "release", "work", "queued", success=False)
    _cli(root, "finish", "work", success=False)
    _cli(root, "release", "work", "paused")
    finished = _cli(root, "finish", "work")
    assert json.loads(finished.stdout)["workspaces"][0]["ready_to_review"]
    _cli(root, "hold", "work", "late", success=False)
    _cli(root, "run", "work", "--", *CHILD, "print(1)", success=False)
    retired = json.loads(_cli(root, "retire", "work").stdout)["workspaces"][0]
    assert retired["state"] == "retired"
    assert not retired["ready_to_review"]
    assert Path(retired["scratch"]) == folder / "retired"
    assert not (folder / "scratch").exists()
    assert (folder / "retired/data").read_text() == "temporary"
    assert (folder / "keep/data").read_text() == "evidence"
    (folder / "retired").rename(root.parent / "removed")
    assert json.loads(_cli(root, "status").stdout)["workspaces"][0]["scratch"] is None
    _cli(root, "new", "work", "--done-by", FUTURE, success=False)


@pytest.mark.parametrize("target", ["keep", "scratch", "retired"])
def test_replacement_or_collision_blocks_retirement_and_preserves_other_status(
    root: Path,
    target: str,
) -> None:
    folder = root / "work"
    _cli(root, "finish", "work")
    _cli(root, "new", "other", "--done-by", FUTURE)
    _cli(root, "hold", "other", "job-5")
    path = folder / target
    if target != "retired":
        path.rename(folder / "original")
    if target == "scratch":
        path.symlink_to(folder / "original")
    else:
        path.mkdir()
    result = _cli(root, "status", success=False)
    other, work = json.loads(result.stdout)["workspaces"]
    assert other["holds"] == ["job-5"]
    assert work["issue"]
    assert not work["ready_to_review"]
    _cli(root, "retire", "work", success=False)
    assert (folder / "scratch").is_dir()
    assert path.is_dir()


def test_run_preserves_argv_output_exit_status_and_cwd_and_sets_writer_paths(root: Path) -> None:
    scratch = root / "work/scratch"
    keep = root / "work/keep"
    exit_code = 23
    program = f"""
import os, pathlib, sys
for key in ('WORKSPACE_SCRATCH', 'WORKSPACE_KEEP', 'TMPDIR', 'TMP', 'TEMP', 'TIDY_WORKSPACE_ROOT'):
    print(os.environ[key])
print(pathlib.Path.cwd(), sys.argv[1])
sys.exit({exit_code})
"""
    arg = "$(touch unexpected)"
    result = _cli(root, "run", "work", "--", *CHILD, program, arg, success=False)
    assert result.returncode == exit_code
    assert result.stdout.splitlines() == [
        *map(str, [scratch, keep, scratch, scratch, scratch, root]),
        f"{root.parent} {arg}",
    ]
    assert not (root.parent / "unexpected").exists()
    _cli(root, "run", "--scratch-cwd", "work", "--", *CHILD, "open('relative', 'x').close()")
    assert (scratch / "relative").is_file()
    _cli(root, "run", "work", "--", "./missing", success=False)
    _cli(root, "finish", "work")


def test_forecast_is_checked_at_creation_and_launch(root: Path) -> None:
    report = json.loads(_cli(root, "status", "work").stdout)
    space = report["capacity"]
    assert space["measured_path"] == str(root)
    impossible = str(space["total_bytes"] + 1)
    _cli(root, "new", "large", "--done-by", FUTURE, "--need-bytes", impossible, success=False)
    assert not (root / "large").exists()
    command = (*CHILD, "open('started', 'x').close()")
    _cli(root, "run", "--need-bytes", impossible, "work", "--", *command, success=False)
    assert not (root.parent / "started").exists()
    _cli(root, "run", "--need-bytes", "1", "work", "--", *command)
    assert (root.parent / "started").is_file()


def test_launch_and_status_do_not_enumerate_payloads(root: Path) -> None:
    (root / "work/scratch/nested").mkdir()
    observer = """
import pathlib, runpy, sys
script, store = map(pathlib.Path, sys.argv[1:3])
action = sys.argv[3]
sys.argv = [str(script), '--json', action]
if action == 'launch-root':
    lstat = pathlib.Path.lstat
    def observe_lstat(path):
        assert not path.is_relative_to(store / 'work'), f'launch visited {path}'
        return lstat(path)
    pathlib.Path.lstat = observe_lstat
def observe(event, args):
    if event in {'os.scandir', 'os.listdir'}:
        if isinstance(args[0], int) or pathlib.Path(args[0]).is_relative_to(store):
            raise RuntimeError(f'{action} enumerated the store')
    if event in {'os.system', 'subprocess.Popen'}:
        raise RuntimeError(f'{action} launched an external command')
sys.addaudithook(observe)
runpy.run_path(str(script), run_name='__main__')
"""
    command = [*CHILD, observer, str(SCRIPT), str(root)]
    env = {**os.environ, ROOT_ENV: str(root)}
    launched = subprocess.check_output([*command, "launch-root"], env=env, text=True)  # noqa: S603
    assert json.loads(launched) == {"root": str(root)}
    data = subprocess.check_output([*command, "status"], env=env)  # noqa: S603
    report = json.loads(data)
    counters = os.statvfs(root)
    assert report["capacity"]["total_bytes"] == counters.f_blocks * counters.f_frsize
    assert report["workspaces"][0]["name"] == "work"


def test_overdue_status_and_creation_only_check_selected_workspace_paths(root: Path) -> None:
    _cli(root, "new", "late", "--done-by", "2024-02-29")
    _cli(root, "new", "today", "--done-by", "2024-03-01")
    observer = """
import datetime, os, pathlib, runpy, sys
script, store, action, allowed, *arguments = sys.argv[1:]
store = pathlib.Path(store)
lstat = pathlib.Path.lstat
statvfs = os.statvfs
measurements = 0
class FixedDate(datetime.date):
    @classmethod
    def today(cls):
        return cls(2024, 3, 1)
def observe_lstat(path):
    if path.is_relative_to(store) and path not in {store, store / '.workspace.sqlite3'}:
        assert path.is_relative_to(store / allowed), f'{action} checked unrelated path {path}'
    return lstat(path)
def observe_statvfs(path):
    global measurements
    measurements += 1
    assert measurements == 1, f'{action} measured space twice'
    return statvfs(path)
pathlib.Path.lstat = observe_lstat
os.statvfs = observe_statvfs
datetime.date = FixedDate
sys.argv = [script, '--root', str(store), '--json', action, *arguments]
try:
    runpy.run_path(script, run_name='__main__')
finally:
    assert measurements == 1, f'{action} omitted the space measurement'
"""
    status = subprocess.check_output(  # noqa: S603
        [*CHILD, observer, str(SCRIPT), str(root), "status", "late", "--overdue"]
    )
    assert [work["name"] for work in json.loads(status)["workspaces"]] == ["late"]
    created = subprocess.check_output(  # noqa: S603
        [
            *CHILD,
            observer,
            str(SCRIPT),
            str(root),
            "new",
            "next",
            "next",
            "--done-by",
            FUTURE,
            "--need-bytes",
            "1",
        ]
    )
    assert json.loads(created)["overdue_count"] == 1


def test_crashed_wrapper_cannot_release_its_still_running_child(root: Path) -> None:
    command = [sys.executable, str(SCRIPT), "--root", str(root), "run", "work", "--", *CHILD]
    # The pipe keeps the child alive across independent invocations and wrapper death.
    with subprocess.Popen(  # noqa: S603
        [*command, "print('ready', flush=True); input(); print('done')"],
        cwd=root.parent,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as wrapper:
        assert wrapper.stdout is not None
        assert wrapper.stdin is not None
        assert wrapper.stdout.readline() == "ready\n"
        runs = json.loads(_cli(root, "status").stdout)["workspaces"][0]["runs"]
        (run_id,) = runs
        _cli(root, "reschedule", "work", PAST)
        report = json.loads(_cli(root, "status", "--overdue").stdout)
        assert report["workspaces"][0]["runs"] == [run_id]
        _cli(root, "release", "work", run_id, success=False)
        _cli(root, "run", "work", "--", *CHILD, "print('concurrent')")
        _cli(root, "finish", "work", success=False)
        wrapper.kill()
        wrapper.wait()
        _cli(root, "recover", "work", run_id, success=False)
        _cli(root, "finish", "work", success=False)
        wrapper.stdin.write("\n")
        wrapper.stdin.flush()
        assert wrapper.stdout.read() == "done\n"
    _cli(root, "recover", "work", run_id)
    _cli(root, "finish", "work")
