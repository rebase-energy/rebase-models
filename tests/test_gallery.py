from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_the_gallery_has_every_model_and_each_example_finds_something() -> None:
    script = (
        "import sys; sys.path.insert(0, 'gallery')\n"
        "import build\n"
        "found = [build.describe(folder) for folder in build.model_folders(build.ROOT)]\n"
        "assert found and all(item['flags'] for item in found)\n"
        "print(build.build())\n"
    )
    done = subprocess.run([sys.executable, "-c", script], cwd=REPO, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    page = Path(done.stdout.strip()).read_text(encoding="utf-8")
    assert "{{" not in page
    assert page.count("</script>") == 2
