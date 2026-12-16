"""Build the gallery: one page with every model in this repository, its example run for real.

uv run python gallery/build.py [--open]      writes gallery/dist/index.html
"""

from __future__ import annotations

import argparse
import html
import importlib
import json
import sys
import tomllib
import webbrowser
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT / "validators")]

import rebase as rb  # noqa: E402
from examples import EXAMPLES  # noqa: E402
from models import model_folders, read_manifest  # noqa: E402


def describe(folder: Path) -> dict[str, Any]:
    manifest = read_manifest(folder)
    example = EXAMPLES[manifest["name"]]
    kind = getattr(importlib.import_module(folder.name), manifest["class"])
    model = kind(**example.settings)
    outcome = rb.ModelChain([model], quantity="wind-speed").run(example.series)[0]
    if outcome.result is None:
        raise SystemExit(f"{manifest['name']}: the example did not run: {outcome.reason}")
    flags = {
        time.strftime("%H:%M"): reason
        for time, reason in outcome.result.flags.select("valid_time", "reason").iter_rows()
    }
    given = ", ".join(f"{name}={value}" for name, value in example.settings.items())
    return {
        "name": manifest["name"],
        "class": manifest["class"],
        "type": manifest["type"],
        "version": manifest["version"],
        "description": manifest["description"],
        "problem": example.problem,
        "call": f"{manifest['class']}({given})",
        "times": [time.strftime("%H:%M") for time in example.series["valid_time"]],
        "before": example.series["value"].to_list(),
        "after": outcome.result.cleaned["value"].to_list(),
        "flags": flags,
        "settings": [
            {"name": name, "default": item.default, "text": item.description} for name, item in kind.parameters.items()
        ],
        "code": (folder / "model.py").read_text(encoding="utf-8"),
        "folder": folder.relative_to(ROOT).as_posix(),
    }


def build() -> Path:
    folders = model_folders(ROOT)
    missing = [read_manifest(folder)["name"] for folder in folders if read_manifest(folder)["name"] not in EXAMPLES]
    if missing:
        raise SystemExit(f"no example in gallery/examples.py for {', '.join(missing)}")
    order = list(EXAMPLES)
    models = sorted((describe(folder) for folder in folders), key=lambda item: order.index(item["name"]))
    # "<" is escaped so that nothing in the code shown can end the script element.
    data = json.dumps(models, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    page = (HERE / "template.html").read_text(encoding="utf-8")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["description"]
    target = HERE / "dist" / "index.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        page.replace("{{description}}", html.escape(version)).replace("{{models}}", data), encoding="utf-8"
    )
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the gallery page.")
    parser.add_argument("--open", action="store_true", help="open it in the browser")
    args = parser.parse_args()
    made = build()
    print(f"Built {made.relative_to(ROOT)}")
    if args.open:
        webbrowser.open(made.as_uri())
