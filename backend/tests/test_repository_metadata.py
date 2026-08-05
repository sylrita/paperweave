import json
import os
from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[2]


def test_public_repository_metadata_is_consistent() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")

    assert project["readme"] == "README.md"
    assert project["license"] == {"file": "LICENSE"}
    assert project["authors"] == [{"name": "sylrita"}]
    assert package["private"] is True
    assert "MIT License" in license_text
    assert "Copyright (c) 2026 sylrita" in license_text


def test_public_scripts_are_executable() -> None:
    for relative_path in (
        "scripts/setup.sh",
        "scripts/start.sh",
        "scripts/build-deb.sh",
        "packaging/deb/paperweave",
    ):
        assert os.access(ROOT / relative_path, os.X_OK), relative_path


def test_environment_example_is_not_ignored() -> None:
    ignore_text = (ROOT / ".gitignore").read_text(encoding="utf-8")

    assert ".env*" in ignore_text
    assert "!.env.example" in ignore_text
