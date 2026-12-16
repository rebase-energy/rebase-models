"""Check the models in this repository, release them, and tell whose code a copy is.

    python tools/models.py check              every model folder is complete and correct
    python tools/models.py release            record and tag each new version (run by CI)
    python tools/models.py status <folder>    is this copy one of our releases?

A model's fingerprint is the Git tree hash of its folder: it depends on the files alone, not
on the repository or its history, so an unchanged copy has the same one in any repository.

Standard library only, so it runs anywhere Python 3.12 does.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TYPES = {"predictors": "predictor", "validators": "validator", "optimizers": "optimizer", "simulators": "simulator"}
FILES = ("__init__.py", "model.py", "model.toml", "README.md", "test_model.py")
FIELDS = {
    "name": str,
    "type": str,
    "version": str,
    "title": str,
    "description": str,
    "class": str,
    "access": str,
    "toolkit": str,
    "dependencies": list,
}
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
# Made by tools while working, and never part of a model.
IGNORED = {"__pycache__", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints", ".DS_Store"}


# --- Fingerprints


def _git_object(kind: str, content: bytes) -> bytes:
    return hashlib.sha1(f"{kind} {len(content)}\0".encode() + content, usedforsecurity=False).digest()


def _tree(folder: Path) -> bytes | None:
    entries: list[tuple[bytes, bytes]] = []
    for path in folder.iterdir():
        if path.name in IGNORED:
            continue
        name = path.name.encode()
        if path.is_symlink():
            raise ValueError(f"{path} is a link; a model holds plain files")
        if path.is_dir():
            tree = _tree(path)
            if tree is not None:  # Git does not keep empty folders
                entries.append((name + b"/", b"40000 " + name + b"\0" + tree))
        else:
            mode = b"100755" if path.stat().st_mode & 0o100 else b"100644"
            entries.append((name, mode + b" " + name + b"\0" + _git_object("blob", path.read_bytes())))
    if not entries:
        return None
    return _git_object("tree", b"".join(entry for _, entry in sorted(entries)))


def fingerprint(folder: Path) -> str:
    """What ``git rev-parse HEAD:<folder>`` gives for the same files, without needing Git."""
    tree = _tree(folder)
    if tree is None:
        raise ValueError(f"{folder} is empty")
    return tree.hex()


# --- Reading the repository


def model_folders(root: Path) -> list[Path]:
    return sorted(
        path
        for kind in TYPES
        if (root / kind).is_dir()
        for path in (root / kind).iterdir()
        if path.is_dir() and path.name not in IGNORED
    )


def read_manifest(folder: Path) -> dict[str, Any]:
    return tomllib.loads((folder / "model.toml").read_text(encoding="utf-8"))


def read_releases(root: Path) -> dict[str, dict[str, Any]]:
    return json.loads((root / "releases.json").read_text(encoding="utf-8"))


def _allowed_access(root: Path) -> list[str]:
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    return project["tool"]["rebase-models"]["access"]


# --- check


def folder_problems(folder: Path, access: list[str], releases: dict[str, dict[str, Any]]) -> list[str]:
    missing = [name for name in FILES if not (folder / name).is_file()]
    if missing:
        return [f"has no {', '.join(missing)}"]
    try:
        manifest = read_manifest(folder)
    except tomllib.TOMLDecodeError as exc:
        return [f"model.toml cannot be read: {exc}"]
    problems = [f'model.toml has no "{name}"' for name in FIELDS if name not in manifest]
    problems += [f'model.toml has an unknown "{name}"' for name in manifest if name not in FIELDS]
    problems += [
        f'model.toml: "{name}" is empty or not a {kind.__name__}'
        for name, kind in FIELDS.items()
        if name in manifest and (not isinstance(manifest[name], kind) or (kind is str and not manifest[name].strip()))
    ]
    if problems:
        return problems

    if not re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)*", folder.name):
        problems.append("the folder's name must be lowercase words joined by _")
    if manifest["name"] != folder.name.replace("_", "-"):
        problems.append(f'model.toml: "name" must be "{folder.name.replace("_", "-")}", as the folder')
    if manifest["type"] != TYPES[folder.parent.name]:
        problems.append(f'model.toml: "type" must be "{TYPES[folder.parent.name]}" in {folder.parent.name}/')
    if not VERSION.fullmatch(manifest["version"]):
        problems.append('model.toml: "version" must look like 1.2.3')
    if manifest["access"] not in access:
        problems.append(f'model.toml: "access" must be {" or ".join(access)} in this repository')
    tree = ast.parse((folder / "model.py").read_text(encoding="utf-8"))
    if manifest["class"] not in [node.name for node in tree.body if isinstance(node, ast.ClassDef)]:
        problems.append(f"model.py has no class {manifest['class']}")

    released = releases.get(manifest["name"], {})
    known = released.get(manifest["version"])
    if known is not None and known["fingerprint"] != fingerprint(folder):
        problems.append(f"changed since {manifest['version']} was released: give it a new version in model.toml")
    elif known is None and released and VERSION.fullmatch(manifest["version"]):
        latest = max(released, key=_order)
        if _order(manifest["version"]) < _order(latest):
            problems.append(f"version {manifest['version']} is older than {latest}, which is released")
    return problems


def _order(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def check(root: Path) -> list[str]:
    access, releases = _allowed_access(root), read_releases(root)
    folders = model_folders(root)
    problems = [
        f"{folder.relative_to(root)}: {text}"
        for folder in folders
        for text in folder_problems(folder, access, releases)
    ]
    names = [folder.name for folder in folders]
    problems += [f"two models are called {name}" for name in sorted({n for n in names if names.count(n) > 1})]
    return problems


# --- release


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def release(root: Path) -> list[str]:
    """Record every version that is not released yet, in releases.json and as a Git tag on
    the commit that holds it. Returns the tags made. Pushes nothing."""
    problems = check(root)
    if problems:
        raise SystemExit("\n".join(problems))
    releases = read_releases(root)
    commit, date = _git(root, "log", "-1", "--format=%H %cs").split()
    tags: list[str] = []
    for folder in model_folders(root):
        manifest = read_manifest(folder)
        name, version = manifest["name"], manifest["version"]
        if version in releases.get(name, {}):
            continue
        path = folder.relative_to(root).as_posix()
        found = fingerprint(folder)
        if found != _git(root, "rev-parse", f"HEAD:{path}"):
            raise SystemExit(f"{path}: the files differ from the last commit; commit them first")
        releases.setdefault(name, {})[version] = {
            "fingerprint": found,
            "path": path,
            "commit": commit,
            "date": date,
            "supported": True,
        }
        tags.append(f"{name}/v{version}")
    if tags:
        ordered = {
            name: dict(sorted(found.items(), key=lambda v: _order(v[0]))) for name, found in sorted(releases.items())
        }
        (root / "releases.json").write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
        for tag in tags:
            _git(root, "tag", tag, commit)
    return tags


# --- status


def status(folder: Path, releases: dict[str, dict[str, Any]]) -> tuple[str, str]:
    """Whether a copy is one of our releases: its status, and a sentence that says why.
    Goes by the files; model.toml only says what a changed copy started as."""
    found = fingerprint(folder)
    for name, versions in releases.items():
        for version, item in versions.items():
            if item["fingerprint"] == found:
                if item["supported"]:
                    return "supported", f"{name} {version}, unchanged"
                return "outdated", f"{name} {version}, unchanged, but no longer supported"
    try:
        manifest = read_manifest(folder)
    except (OSError, tomllib.TOMLDecodeError):
        manifest = {}
    if manifest.get("name") in releases:
        return "modified", f"started as {manifest['name']} {manifest.get('version', '(no version)')}, and was changed"
    return "custom", "not one of our models"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check, release and recognise the models in this repository.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="every model folder is complete and correct")
    commands.add_parser("release", help="record and tag each version that is not released yet")
    commands.add_parser("status", help="is this copy one of our releases?").add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        problems = check(ROOT)
        print("\n".join(problems) or f"{len(model_folders(ROOT))} model(s), no problems")
        return 1 if problems else 0
    if args.command == "release":
        print("\n".join(release(ROOT)) or "nothing new to release")
        return 0
    found, why = status(args.folder, read_releases(ROOT))
    print(f"{found}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
