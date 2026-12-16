from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("models_tool", REPO / "tools" / "models.py")
assert spec is not None and spec.loader is not None
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

MANIFEST = """name = "a-check"
type = "validator"
version = "{version}"
title = "A check"
description = "Checks."
class = "ACheck"
access = "{access}"
toolkit = ">=0.11"
dependencies = []
"""


def git(root: Path, *args: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    return subprocess.run(
        ["git", *identity, *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()


def write_model(root: Path, version: str = "1.0.0", access: str = "open", body: str = "") -> Path:
    folder = root / "validators" / "a_check"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("__init__.py", "README.md", "test_model.py"):
        (folder / name).write_text("# a\n")
    (folder / "model.py").write_text(f"class ACheck:\n    pass\n{body}")
    (folder / "model.toml").write_text(MANIFEST.format(version=version, access=access))
    return folder


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "ours"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "pyproject.toml").write_text('[tool.rebase-models]\naccess = ["open"]\n')
    (root / "releases.json").write_text("{}\n")
    write_model(root)
    commit(root)
    return root


def commit(root: Path) -> None:
    git(root, "add", "-A")
    git(root, "commit", "-qm", "x")


def test_this_repository_has_no_problems() -> None:
    assert tool.check(REPO) == []


def test_the_fingerprint_is_gits_own(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    folder = tmp_path / "m"
    # Names chosen for Git's order: a folder sorts as if its name ended in "/".
    for name in ("a/x.py", "a.py", "a-b.py", "Z.md", "deep/er/y.py", "å.txt"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(name)
    (folder / "run.sh").write_text("true\n")
    (folder / "run.sh").chmod(0o755)
    commit(tmp_path)
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "x.pyc").write_bytes(b"1")
    (folder / "empty").mkdir()
    assert tool.fingerprint(folder) == git(tmp_path, "rev-parse", "HEAD:m")


def test_release_records_and_tags_each_version_once(repo: Path) -> None:
    assert tool.release(repo) == ["a-check/v1.0.0"]
    item = tool.read_releases(repo)["a-check"]["1.0.0"]
    assert item["fingerprint"] == git(repo, "rev-parse", "a-check/v1.0.0:validators/a_check")
    assert item["commit"] == git(repo, "rev-parse", "HEAD")
    assert tool.release(repo) == []


def test_a_released_version_cannot_change(repo: Path) -> None:
    tool.release(repo)
    write_model(repo, body="# new\n")
    assert tool.check(repo) == [
        "validators/a_check: changed since 1.0.0 was released: give it a new version in model.toml"
    ]
    write_model(repo, version="0.9.0", body="# new\n")
    assert tool.check(repo) == ["validators/a_check: version 0.9.0 is older than 1.0.0, which is released"]
    write_model(repo, version="1.0.1", body="# new\n")
    assert tool.check(repo) == []


def test_only_committed_files_are_released(repo: Path) -> None:
    write_model(repo, body="# not committed\n")
    with pytest.raises(SystemExit, match="commit them first"):
        tool.release(repo)
    assert tool.read_releases(repo) == {}


def test_access_this_repository_does_not_take_is_refused(repo: Path) -> None:
    write_model(repo, access="other")
    assert tool.check(repo) == ['validators/a_check: model.toml: "access" must be open in this repository']


def test_an_incomplete_folder_is_named(repo: Path) -> None:
    (repo / "validators" / "a_check" / "README.md").unlink()
    assert tool.check(repo) == ["validators/a_check: has no README.md"]


def test_the_four_answers(repo: Path, tmp_path: Path) -> None:
    tool.release(repo)
    copy = tmp_path / "theirs" / "models" / "a_check"
    shutil.copytree(repo / "validators" / "a_check", copy)
    releases = tool.read_releases(repo)
    assert tool.status(copy, releases) == ("supported", "a-check 1.0.0, unchanged")

    old = json.loads(json.dumps(releases))
    old["a-check"]["1.0.0"]["supported"] = False
    assert tool.status(copy, old)[0] == "outdated"

    original = (copy / "model.py").read_text()
    (copy / "model.py").write_text(original + "# mine\n")
    assert tool.status(copy, releases) == ("modified", "started as a-check 1.0.0, and was changed")
    (copy / "model.py").write_text(original)
    assert tool.status(copy, releases)[0] == "supported"

    own = tmp_path / "theirs" / "models" / "own"
    own.mkdir()
    (own / "model.py").write_text("x = 1\n")
    assert tool.status(own, releases) == ("custom", "not one of our models")
