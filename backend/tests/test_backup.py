from pathlib import Path
import sqlite3
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from paperweave.backup import BackupRestoreError, create_backup, restore_backup
from paperweave.db import connect, init_db
from paperweave.importer import CaptureResult, ImportService


class SuccessfulCollector:
    def capture(self, url: str) -> CaptureResult:
        return CaptureResult(
            ok=True,
            html="<html><body>Captured interpretation</body></html>",
            markdown="# Captured interpretation",
            error_message=None,
        )


def test_shared_test_client_neutralizes_external_ai_configuration(test_client):
    response = test_client.get("/api/settings/ai-relations")

    assert response.status_code == 200
    assert response.json()["provider"] == "ollama"
    assert response.json()["api_key_configured"] is True
    assert response.json()["enabled"] is False


def test_backup_endpoint_exports_database_snapshots_and_json(test_client):
    imported = test_client.post("/api/imports", json={"input_text": "2401.00011"}).json()
    paper_id = imported["paper"]["id"]
    test_client.post(
        f"/api/papers/{paper_id}/interpretation",
        json={"page_url": "https://papers.cool/arxiv/2401.00011", "markdown": "Backup interpretation"},
    )

    response = test_client.post("/api/backups")

    assert response.status_code == 200
    backup_path = response.json()["path"]
    snapshots = test_client.get(f"/api/papers/{paper_id}").json()["snapshots"]
    snapshot_paths = {
        path
        for snapshot in snapshots
        for path in (snapshot["raw_html_path"], snapshot["markdown_path"])
        if path is not None
    }
    with ZipFile(backup_path) as archive:
        names = archive.namelist()
        assert "paperweave.sqlite3" in names
        assert "export/papers.json" in names
        assert snapshot_paths <= set(names)


def test_backup_exports_c2_analysis_and_settings_json(test_settings, monkeypatch):
    local_model = "qwen3-backup"
    monkeypatch.setenv("PAPERWEAVE_OLLAMA_MODEL", local_model)
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        connection.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES ('ai_model', 'qwen3-backup', '2026-07-17T00:00:00Z')
            """
        )
        connection.commit()

        backup_path = create_backup(connection, test_settings.data_root)

    with ZipFile(backup_path) as archive:
        assert {
            "export/relation_analysis_tasks.json",
            "export/relation_analysis_results.json",
            "export/app_settings.json",
        }.issubset(archive.namelist())
        assert archive.read("export/app_settings.json") == (
            b'[{"key": "ai_model", "value": "qwen3-backup", '
            b'"updated_at": "2026-07-17T00:00:00Z"}]'
        )
        assert all(b"OPENAI_API_KEY" not in archive.read(name) for name in archive.namelist())


def test_backup_preserves_collector_html_after_manual_interpretation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        imported = service.import_input("2401.00012")
        service.save_manual_interpretation(
            paper_id=imported.paper.id,
            page_url="https://papers.cool/arxiv/2401.00012",
            markdown="Manual interpretation",
        )
        snapshots = connection.execute(
            "SELECT raw_html_path, markdown_path FROM interpretation_snapshots WHERE paper_id = ?",
            (imported.paper.id,),
        ).fetchall()

        backup_path = create_backup(connection, test_settings.data_root)

    with ZipFile(backup_path) as archive:
        names = archive.namelist()
        assert snapshots[0]["raw_html_path"] in names
        assert snapshots[0]["markdown_path"] in names
        assert snapshots[1]["markdown_path"] in names


def test_backup_exports_all_snapshot_files_at_database_paths(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        imported = service.import_input("2401.00015")
        service.save_manual_interpretation(
            paper_id=imported.paper.id,
            page_url="https://papers.cool/arxiv/2401.00015",
            markdown="First manual backup interpretation",
        )
        service.save_manual_interpretation(
            paper_id=imported.paper.id,
            page_url="https://papers.cool/arxiv/2401.00015",
            markdown="Second manual backup interpretation",
        )
        snapshots = connection.execute(
            "SELECT raw_html_path, markdown_path FROM interpretation_snapshots WHERE paper_id = ?",
            (imported.paper.id,),
        ).fetchall()

        backup_path = create_backup(connection, test_settings.data_root)

    expected_paths = {
        path
        for snapshot in snapshots
        for path in (snapshot["raw_html_path"], snapshot["markdown_path"])
        if path is not None
    }
    with ZipFile(backup_path) as archive:
        names = set(archive.namelist())
        assert expected_paths <= names


def test_backup_missing_snapshot_file_fails_without_partial_archive(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        imported = service.import_input("2401.00016")
        snapshot = connection.execute(
            "SELECT markdown_path FROM interpretation_snapshots WHERE paper_id = ?",
            (imported.paper.id,),
        ).fetchone()
        (test_settings.data_root / snapshot["markdown_path"]).unlink()

        with pytest.raises(FileNotFoundError):
            create_backup(connection, test_settings.data_root)

    exports_dir = test_settings.data_root / "exports"
    assert not exports_dir.exists() or not any(exports_dir.glob("paperweave-backup-*.zip"))


def _paper_count(database_path: Path) -> int:
    with sqlite3.connect(database_path) as connection:
        return connection.execute("SELECT COUNT(*) FROM papers").fetchone()[0]


def _paper_arxiv_ids(database_path: Path) -> set[str]:
    with sqlite3.connect(database_path) as connection:
        return {
            row[0]
            for row in connection.execute("SELECT arxiv_id FROM papers")
        }


def _paper_file_contents(data_root: Path) -> dict[str, str]:
    papers_root = data_root / "papers"
    if not papers_root.exists():
        return {}
    return {
        str(path.relative_to(papers_root)): path.read_text(encoding="utf-8")
        for path in papers_root.rglob("*")
        if path.is_file()
    }


def _write_backup_zip(
    data_root: Path,
    name: str,
    *,
    arxiv_id: str = "2401.00999",
    raw_html_path: str | None = None,
    markdown_path: str | None = "papers/2401.00999/interpretation.md",
    files: dict[str, str] | None = None,
) -> Path:
    data_root.mkdir(parents=True, exist_ok=True)
    source_database = data_root / f"{name}.sqlite3"
    with connect(source_database) as connection:
        init_db(connection)
        paper_id = f"paper-{arxiv_id}"
        connection.execute(
            """
            INSERT INTO papers (
                id, arxiv_id, title, authors, abstract, published_at, version,
                categories, papers_cool_url, arxiv_url, pdf_url, import_status,
                created_at, updated_at, last_read_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                paper_id,
                arxiv_id,
                "Backup paper",
                "Author",
                "Abstract",
                "2024-01-01",
                "v1",
                "cs.AI",
                None,
                None,
                None,
                "completed",
                "2024-01-01T00:00:00Z",
                "2024-01-01T00:00:00Z",
                None,
            ),
        )
        if raw_html_path is not None or markdown_path is not None:
            connection.execute(
                """
                INSERT INTO interpretation_snapshots (
                    id, paper_id, source, raw_html_path, markdown_path, content_hash,
                    captured_at, page_url, capture_status, capture_error, created_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"snapshot-{arxiv_id}",
                    paper_id,
                    "papers.cool",
                    raw_html_path,
                    markdown_path,
                    "hash",
                    "2024-01-01T00:00:00Z",
                    f"https://papers.cool/arxiv/{arxiv_id}",
                    "success",
                    None,
                    "test",
                ),
            )
        connection.commit()

    backup_zip = data_root / f"{name}.zip"
    with ZipFile(backup_zip, "w", compression=ZIP_DEFLATED) as archive:
        archive.write(source_database, "paperweave.sqlite3")
        for relative_path, contents in (files or {}).items():
            archive.writestr(relative_path, contents)
    return backup_zip


def test_restore_backup_replaces_database_and_papers_directory(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        original = service.import_input("2401.00021")
        service.save_manual_interpretation(
            paper_id=original.paper.id,
            page_url="https://papers.cool/arxiv/2401.00021",
            markdown="Original library interpretation",
        )
        source_backup = create_backup(connection, test_settings.data_root)

    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        replacement = service.import_input("2401.00022")
        service.save_manual_interpretation(
            paper_id=replacement.paper.id,
            page_url="https://papers.cool/arxiv/2401.00022",
            markdown="Replacement library interpretation",
        )
        replacement_backup = create_backup(connection, test_settings.data_root)

    restore_point = restore_backup(source_backup, test_settings.data_root, test_settings.database_path)

    assert restore_point.name.startswith("restore-point-")
    assert restore_point.is_file()
    assert _paper_count(test_settings.database_path) == 1
    with connect(test_settings.database_path) as connection:
        restored_arxiv_ids = {
            row["arxiv_id"]
            for row in connection.execute("SELECT arxiv_id FROM papers")
        }
    assert restored_arxiv_ids == {"2401.00021"}
    assert any((test_settings.data_root / "papers").rglob("*.md"))
    with ZipFile(replacement_backup) as archive:
        assert "paperweave.sqlite3" in archive.namelist()


def test_restore_backup_accepts_legacy_database_and_migrates_c2_tables(test_settings):
    legacy_backup = _write_backup_zip(
        test_settings.data_root,
        "legacy-pre-c2",
        markdown_path=None,
    )
    with ZipFile(legacy_backup) as archive:
        legacy_database = test_settings.data_root / "legacy-pre-c2.sqlite3"
        legacy_database.write_bytes(archive.read("paperweave.sqlite3"))

    with connect(legacy_database) as connection:
        connection.executescript(
            """
            DROP TABLE relation_analysis_results;
            DROP TABLE relation_analysis_tasks;
            DROP TABLE app_settings;
            """
        )

    with ZipFile(legacy_backup, "w", compression=ZIP_DEFLATED) as archive:
        archive.write(legacy_database, "paperweave.sqlite3")

    restore_backup(legacy_backup, test_settings.data_root, test_settings.database_path)

    with connect(test_settings.database_path) as connection:
        tables = {
            row["name"]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {
            "relation_analysis_tasks",
            "relation_analysis_results",
            "app_settings",
        }.issubset(tables)


def test_restore_backup_rejects_zip_without_database(test_settings):
    invalid_zip = test_settings.data_root / "invalid.zip"
    invalid_zip.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(invalid_zip, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("export/papers.json", "[]")

    with pytest.raises(BackupRestoreError, match="paperweave.sqlite3"):
        restore_backup(invalid_zip, test_settings.data_root, test_settings.database_path)


def test_restore_backup_rejects_path_traversal(test_settings):
    invalid_zip = test_settings.data_root / "traversal.zip"
    invalid_zip.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(invalid_zip, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("paperweave.sqlite3", b"not a database")
        archive.writestr("../escape.txt", "bad")

    with pytest.raises(BackupRestoreError, match="unsafe"):
        restore_backup(invalid_zip, test_settings.data_root, test_settings.database_path)


def test_restore_backup_failure_leaves_active_library_unchanged(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        service.import_input("2401.00023")

    invalid_zip = test_settings.data_root / "invalid.sqlite.zip"
    with ZipFile(invalid_zip, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("paperweave.sqlite3", b"not a sqlite database")

    with pytest.raises(BackupRestoreError):
        restore_backup(invalid_zip, test_settings.data_root, test_settings.database_path)

    assert _paper_count(test_settings.database_path) == 1


def test_restore_backup_papers_copy_failure_leaves_active_library_unchanged(test_settings, monkeypatch):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        original = service.import_input("2401.00024")
        service.save_manual_interpretation(
            paper_id=original.paper.id,
            page_url="https://papers.cool/arxiv/2401.00024",
            markdown="Original library interpretation",
        )

    original_arxiv_ids = _paper_arxiv_ids(test_settings.database_path)
    original_paper_files = _paper_file_contents(test_settings.data_root)
    replacement_backup = _write_backup_zip(
        test_settings.data_root,
        "replacement-copy-failure",
        arxiv_id="2401.00025",
        markdown_path="papers/2401.00025/interpretation.md",
        files={"papers/2401.00025/interpretation.md": "Replacement interpretation"},
    )

    def fail_copytree(*args, **kwargs):
        raise OSError("simulated papers copy failure")

    monkeypatch.setattr("paperweave.backup.shutil.copytree", fail_copytree)

    with pytest.raises(BackupRestoreError, match="restore"):
        restore_backup(replacement_backup, test_settings.data_root, test_settings.database_path)

    assert _paper_arxiv_ids(test_settings.database_path) == original_arxiv_ids
    assert _paper_file_contents(test_settings.data_root) == original_paper_files


@pytest.mark.parametrize(
    "snapshot_path",
    [
        "/tmp/escape.md",
        "../escape.md",
        "papers/../escape.md",
        "export/escape.md",
    ],
)
def test_restore_backup_rejects_unsafe_snapshot_paths_from_database(test_settings, snapshot_path):
    unsafe_backup = _write_backup_zip(
        test_settings.data_root,
        f"unsafe-snapshot-{abs(hash(snapshot_path))}",
        markdown_path=snapshot_path,
    )

    with pytest.raises(BackupRestoreError, match="snapshot path"):
        restore_backup(unsafe_backup, test_settings.data_root, test_settings.database_path)


def test_restore_backup_rejects_missing_snapshot_file_referenced_by_database(test_settings):
    missing_file_backup = _write_backup_zip(
        test_settings.data_root,
        "missing-snapshot-file",
        markdown_path="papers/2401.00999/missing.md",
    )

    with pytest.raises(BackupRestoreError, match="snapshot file"):
        restore_backup(missing_file_backup, test_settings.data_root, test_settings.database_path)


def test_backup_import_endpoint_restores_uploaded_zip(test_client, test_settings):
    imported = test_client.post("/api/imports", json={"input_text": "2401.00031"}).json()
    backup_response = test_client.post("/api/backups")
    backup_path = backup_response.json()["path"]

    test_client.request("DELETE", "/api/papers", json={"paper_ids": [imported["paper"]["id"]]})

    with open(backup_path, "rb") as backup_file:
        response = test_client.post(
            "/api/backups/import",
            files={"file": ("paperweave.zip", backup_file, "application/zip")},
        )

    assert response.status_code == 200
    assert response.json()["imported"] is True
    assert response.json()["restore_point"].endswith(".zip")
    papers = test_client.get("/api/papers").json()["items"]
    assert [paper["arxiv_id"] for paper in papers] == ["2401.00031"]
