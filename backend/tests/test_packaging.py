import io
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tomllib

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def deb_payload(tmp_path_factory):
    project_root = tmp_path_factory.mktemp("deb-project")
    for relative_path in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy2(ROOT / relative_path, project_root / relative_path)
    shutil.copytree(ROOT / "backend", project_root / "backend")
    shutil.copytree(ROOT / "packaging", project_root / "packaging")
    (project_root / "scripts").mkdir()
    shutil.copy2(
        ROOT / "scripts" / "build-deb.sh",
        project_root / "scripts" / "build-deb.sh",
    )
    (project_root / "node_modules").mkdir()

    fake_bin = project_root / "test-bin"
    fake_bin.mkdir()
    fake_npm = fake_bin / "npm"
    fake_npm.write_text(
        """#!/usr/bin/env bash
set -Eeuo pipefail
if [[ "$1" == "run" && "$2" == "build" ]]; then
  mkdir -p dist/assets
  printf '<!doctype html><title>PaperWeave</title>\n' > dist/index.html
  printf 'console.log("PaperWeave")\n' > dist/assets/app.js
  exit 0
fi
echo "Unexpected npm invocation: $*" >&2
exit 1
""",
        encoding="utf-8",
    )
    fake_npm.chmod(0o755)
    environment = os.environ.copy()
    environment["PATH"] = f"{fake_bin}:{environment['PATH']}"

    subprocess.run(
        ["bash", "scripts/build-deb.sh"],
        cwd=project_root,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    packages = list((project_root / "build" / "packages").glob("*.deb"))
    assert len(packages) == 1
    data_tar = subprocess.run(
        ["dpkg-deb", "--fsys-tarfile", str(packages[0])],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(data_tar), mode="r:*") as archive:
        return {
            member.name.removeprefix("./").rstrip("/"): (
                member,
                archive.extractfile(member).read() if member.isfile() else None,
            )
            for member in archive.getmembers()
        }


def test_deb_control_does_not_require_system_pip() -> None:
    control_template = Path("packaging/deb/control.in").read_text(encoding="utf-8")

    assert "python3-venv" in control_template
    assert "python3-pip" not in control_template
    assert "\nHomepage:" not in control_template


def test_httpx_is_a_runtime_dependency() -> None:
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert any(dependency.startswith("httpx") for dependency in project["project"]["dependencies"])
    assert not any(
        dependency.startswith("httpx")
        for dependency in project["project"]["optional-dependencies"]["dev"]
    )


def test_packaged_launcher_refreshes_existing_runtime_after_app_update() -> None:
    launcher = Path("packaging/deb/paperweave").read_text(encoding="utf-8")

    assert 'INSTALL_STAMP="$RUNTIME_DIR/install.stamp"' in launcher
    assert '"$APP_DIR/pyproject.toml" -nt "$INSTALL_STAMP"' in launcher
    assert 'pip install --upgrade "$APP_DIR"' in launcher


def test_packaged_defaults_do_not_auto_analyze_on_import() -> None:
    packaged_env = Path("packaging/deb/paperweave.env").read_text(encoding="utf-8")

    assert "PAPERWEAVE_AI_AUTO_ANALYZE_ON_IMPORT=false" in packaged_env


def test_deb_payload_is_owned_by_root(deb_payload) -> None:
    non_root_entries = [
        (path, member.uid, member.gid)
        for path, (member, _content) in deb_payload.items()
        if (member.uid, member.gid) != (0, 0)
    ]

    assert non_root_entries == []


def test_deb_payload_installs_verbatim_mit_license(deb_payload) -> None:
    _member, content = deb_payload["usr/share/doc/paperweave/copyright"]

    assert content is not None
    assert content.decode("utf-8") == (ROOT / "LICENSE").read_text(encoding="utf-8")


def test_deb_payload_uses_normalized_installation_modes(deb_payload) -> None:
    wrong_modes = []
    for path, (member, _content) in deb_payload.items():
        if not path or path == ".":
            continue
        if member.isdir():
            expected_mode = 0o755
        elif member.isfile():
            expected_mode = 0o755 if path == "usr/bin/paperweave" else 0o644
        else:
            continue
        actual_mode = stat.S_IMODE(member.mode)
        if actual_mode != expected_mode:
            wrong_modes.append((path, oct(actual_mode), oct(expected_mode)))

    assert wrong_modes == []


def _run_packaged_launcher(
    tmp_path: Path,
    *arguments: str,
    user_config: str | None = None,
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    runtime_python = tmp_path / "runtime-python"
    runtime_python.write_text(
        """#!/usr/bin/env bash
set -Eeuo pipefail
if [[ "${1:-}" == "-m" && "${2:-}" == "uvicorn" ]]; then
  printf '%s\n' "$@" > "$PAPERWEAVE_LAUNCH_CAPTURE"
fi
exit 0
""",
        encoding="utf-8",
    )
    runtime_python.chmod(0o755)
    fake_python = fake_bin / "python3"
    fake_python.write_text(
        """#!/usr/bin/env bash
set -Eeuo pipefail
if [[ "${1:-}" == "-m" && "${2:-}" == "venv" ]]; then
  mkdir -p "$3/bin"
  cp "$PAPERWEAVE_FAKE_RUNTIME" "$3/bin/python"
  chmod 0755 "$3/bin/python"
  exit 0
fi
exit 1
""",
        encoding="utf-8",
    )
    fake_python.chmod(0o755)

    home = tmp_path / "home"
    config_home = tmp_path / "config"
    data_home = tmp_path / "state"
    home.mkdir()
    if user_config is not None:
        config_dir = config_home / "paperweave"
        config_dir.mkdir(parents=True)
        (config_dir / "paperweave.env").write_text(user_config, encoding="utf-8")
    capture_path = tmp_path / "uvicorn-arguments"
    environment = os.environ.copy()
    for name in (
        "PAPERWEAVE_HOST",
        "PAPERWEAVE_PORT",
        "PAPERWEAVE_BACKEND_PORT",
        "PAPERWEAVE_DATA_ROOT",
        "PAPERWEAVE_DATABASE_PATH",
        "PAPERWEAVE_FRONTEND_DIST",
    ):
        environment.pop(name, None)
    environment.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(config_home),
            "XDG_DATA_HOME": str(data_home),
            "PATH": f"{fake_bin}:/usr/bin:/bin",
            "PAPERWEAVE_FAKE_RUNTIME": str(runtime_python),
            "PAPERWEAVE_LAUNCH_CAPTURE": str(capture_path),
        }
    )

    result = subprocess.run(
        ["bash", str(ROOT / "packaging" / "deb" / "paperweave"), *arguments],
        env=environment,
        capture_output=True,
        text=True,
    )
    captured_arguments = (
        capture_path.read_text(encoding="utf-8").splitlines()
        if capture_path.exists()
        else []
    )
    return result, captured_arguments


def test_packaged_launcher_rejects_non_loopback_cli_host(tmp_path: Path) -> None:
    result, uvicorn_arguments = _run_packaged_launcher(
        tmp_path, "--host", "0.0.0.0", "--no-open"
    )

    assert result.returncode == 2
    assert "only accepts loopback hosts" in result.stderr
    assert uvicorn_arguments == []


def test_packaged_launcher_rejects_non_loopback_config_host(tmp_path: Path) -> None:
    result, uvicorn_arguments = _run_packaged_launcher(
        tmp_path,
        "--no-open",
        user_config="PAPERWEAVE_HOST=192.168.1.25\n",
    )

    assert result.returncode == 2
    assert "only accepts loopback hosts" in result.stderr
    assert uvicorn_arguments == []


def test_packaged_launcher_cli_host_and_port_override_user_config(
    tmp_path: Path,
) -> None:
    result, uvicorn_arguments = _run_packaged_launcher(
        tmp_path,
        "--host",
        "127.0.0.1",
        "--port",
        "9411",
        "--no-open",
        user_config="PAPERWEAVE_HOST=localhost\nPAPERWEAVE_PORT=9311\n",
    )

    assert result.returncode == 0, result.stderr
    assert uvicorn_arguments == [
        "-m",
        "uvicorn",
        "paperweave.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "9411",
    ]


@pytest.mark.parametrize(
    ("host", "url_host"),
    [
        ("127.0.0.1", "127.0.0.1"),
        ("localhost", "localhost"),
        ("::1", "[::1]"),
    ],
)
def test_packaged_launcher_accepts_loopback_hosts(
    tmp_path: Path, host: str, url_host: str
) -> None:
    result, uvicorn_arguments = _run_packaged_launcher(
        tmp_path, "--host", host, "--port", "8765", "--no-open"
    )

    assert result.returncode == 0, result.stderr
    assert f"Starting PaperWeave at http://{url_host}:8765/" in result.stdout
    assert uvicorn_arguments == [
        "-m",
        "uvicorn",
        "paperweave.main:app",
        "--host",
        host,
        "--port",
        "8765",
    ]
