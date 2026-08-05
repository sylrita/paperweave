from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import sqlite3
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from paperweave.db import connect, init_db


class BackupRestoreError(ValueError):
    pass


REQUIRED_TABLES = {
    "papers",
    "interpretation_snapshots",
    "personal_notes",
    "paper_relations",
    "import_tasks",
}


def create_backup(connection: sqlite3.Connection, data_root: Path) -> Path:
    exports_dir = data_root / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = (exports_dir / f"paperweave-backup-{timestamp}.zip").resolve()
    temporary_backup_path = backup_path.with_suffix(".zip.tmp")

    try:
        with NamedTemporaryFile(suffix=".sqlite3") as database_file:
            with sqlite3.connect(database_file.name) as backup_connection:
                connection.backup(backup_connection)

            with ZipFile(temporary_backup_path, "w", compression=ZIP_DEFLATED) as archive:
                archive.write(database_file.name, "paperweave.sqlite3")
                for table in (
                    "papers",
                    "personal_notes",
                    "paper_relations",
                    "relation_analysis_tasks",
                    "relation_analysis_results",
                    "app_settings",
                ):
                    rows = connection.execute(f"SELECT * FROM {table}").fetchall()
                    export_name = {
                        "papers": "papers.json",
                        "personal_notes": "notes.json",
                        "paper_relations": "relations.json",
                        "relation_analysis_tasks": "relation_analysis_tasks.json",
                        "relation_analysis_results": "relation_analysis_results.json",
                        "app_settings": "app_settings.json",
                    }[table]
                    archive.writestr(f"export/{export_name}", json.dumps([dict(row) for row in rows]))

                snapshot_rows = connection.execute(
                    """
                    SELECT raw_html_path, markdown_path
                    FROM interpretation_snapshots
                    ORDER BY captured_at, id
                    """
                ).fetchall()
                exported_paths: set[str] = set()
                for snapshot in snapshot_rows:
                    for relative_path in (snapshot["raw_html_path"], snapshot["markdown_path"]):
                        if relative_path is None or relative_path in exported_paths:
                            continue
                        _write_snapshot_file(archive, data_root, relative_path)
                        exported_paths.add(relative_path)
        os.replace(temporary_backup_path, backup_path)
    except Exception:
        temporary_backup_path.unlink(missing_ok=True)
        raise

    return backup_path


def _write_snapshot_file(archive: ZipFile, data_root: Path, relative_path: str) -> None:
    source_path = data_root / relative_path
    if not source_path.is_file():
        raise FileNotFoundError(f"Snapshot file referenced by database is missing: {relative_path}")
    archive.write(source_path, relative_path)


def restore_backup(backup_zip: Path, data_root: Path, database_path: Path) -> Path:
    data_root.mkdir(parents=True, exist_ok=True)
    imports_dir = data_root / "imports"
    imports_dir.mkdir(parents=True, exist_ok=True)
    try:
        with ZipFile(backup_zip) as archive:
            _validate_archive_entries(archive)
            with TemporaryDirectory(dir=imports_dir) as temporary_dir:
                staging_root = Path(temporary_dir)
                archive.extractall(staging_root)
                staged_database = staging_root / "paperweave.sqlite3"
                _validate_database(staged_database, staging_root / "papers")
                staged_imported_papers = _stage_imported_papers(staging_root, data_root)
                try:
                    restore_point = _create_restore_point(database_path, data_root)
                    _replace_active_library(staged_database, staged_imported_papers, data_root, database_path)
                    with connect(database_path) as connection:
                        init_db(connection)
                except Exception:
                    if staged_imported_papers.exists():
                        _remove_path(staged_imported_papers)
                    raise
                return restore_point
    except BadZipFile as error:
        raise BackupRestoreError("Backup file is not a valid zip archive.") from error
    except sqlite3.DatabaseError as error:
        raise BackupRestoreError("Backup database is not a valid PaperWeave database.") from error


def _validate_archive_entries(archive: ZipFile) -> None:
    names = archive.namelist()
    if "paperweave.sqlite3" not in names:
        raise BackupRestoreError("Backup zip is missing paperweave.sqlite3.")
    for name in names:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise BackupRestoreError(f"Backup zip contains unsafe path: {name}")
        if name == "paperweave.sqlite3":
            continue
        if not (name.startswith("papers/") or name.startswith("export/")):
            raise BackupRestoreError(f"Backup zip contains unsupported path: {name}")


def _validate_database(database_path: Path, staged_papers_root: Path) -> None:
    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        missing = REQUIRED_TABLES - tables
        if missing:
            raise BackupRestoreError(f"Backup database is missing required tables: {', '.join(sorted(missing))}")
        snapshot_paths = connection.execute(
            """
            SELECT raw_html_path, markdown_path
            FROM interpretation_snapshots
            """
        ).fetchall()

    for snapshot in snapshot_paths:
        for snapshot_path in snapshot:
            _validate_snapshot_path(snapshot_path, staged_papers_root)


def _validate_snapshot_path(snapshot_path: str | None, staged_papers_root: Path) -> None:
    if snapshot_path is None:
        return
    path = PurePosixPath(snapshot_path)
    if (
        not path.parts
        or path.is_absolute()
        or PureWindowsPath(snapshot_path).is_absolute()
        or ".." in path.parts
        or path.parts[0] != "papers"
    ):
        raise BackupRestoreError(f"Backup database contains unsafe snapshot path: {snapshot_path}")

    staged_path = staged_papers_root.joinpath(*path.parts[1:])
    if not staged_path.is_file():
        raise BackupRestoreError(f"Backup database references missing snapshot file: {snapshot_path}")


def _create_restore_point(database_path: Path, data_root: Path) -> Path:
    if not database_path.exists():
        data_root.mkdir(parents=True, exist_ok=True)
        exports_dir = data_root / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        restore_point = (exports_dir / f"restore-point-{timestamp}.zip").resolve()
        with ZipFile(restore_point, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("paperweave.sqlite3", b"")
        return restore_point
    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row
        backup_path = create_backup(connection, data_root)
    restore_point = backup_path.with_name(backup_path.name.replace("paperweave-backup-", "restore-point-", 1))
    os.replace(backup_path, restore_point)
    return restore_point


def _stage_imported_papers(staging_root: Path, data_root: Path) -> Path:
    staged_papers = staging_root / "papers"
    temporary_papers = data_root / "papers.importing-new"
    if temporary_papers.exists():
        _remove_path(temporary_papers)
    try:
        if staged_papers.exists():
            shutil.copytree(staged_papers, temporary_papers)
        else:
            temporary_papers.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        if temporary_papers.exists():
            _remove_path(temporary_papers)
        raise BackupRestoreError("Could not restore backup: failed to stage papers directory.") from error
    return temporary_papers


def _replace_active_library(
    staged_database: Path,
    staged_imported_papers: Path,
    data_root: Path,
    database_path: Path,
) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_database = database_path.with_suffix(".sqlite3.importing")
    old_database = database_path.with_suffix(".sqlite3.importing-old")
    active_papers = data_root / "papers"
    old_papers = data_root / "papers.importing-old"

    for path in (temporary_database, old_database, old_papers):
        if path.exists():
            _remove_path(path)

    try:
        shutil.copy2(staged_database, temporary_database)
    except OSError as error:
        if temporary_database.exists():
            _remove_path(temporary_database)
        raise BackupRestoreError("Could not restore backup: failed to stage database.") from error

    active_papers_moved = False
    imported_papers_installed = False
    active_database_moved = False
    try:
        if active_papers.exists():
            os.replace(active_papers, old_papers)
            active_papers_moved = True
        os.replace(staged_imported_papers, active_papers)
        imported_papers_installed = True
        if database_path.exists():
            os.replace(database_path, old_database)
            active_database_moved = True
        os.replace(temporary_database, database_path)
    except OSError as error:
        try:
            _rollback_active_replacement(
                database_path=database_path,
                old_database=old_database,
                temporary_database=temporary_database,
                active_database_moved=active_database_moved,
                active_papers=active_papers,
                old_papers=old_papers,
                active_papers_moved=active_papers_moved,
                imported_papers_installed=imported_papers_installed,
            )
        except OSError as rollback_error:
            raise BackupRestoreError("Could not restore backup and rollback failed.") from rollback_error
        raise BackupRestoreError("Could not restore backup; active library was left unchanged.") from error

    for path in (old_papers, old_database, temporary_database):
        if path.exists():
            _remove_path(path)


def _rollback_active_replacement(
    *,
    database_path: Path,
    old_database: Path,
    temporary_database: Path,
    active_database_moved: bool,
    active_papers: Path,
    old_papers: Path,
    active_papers_moved: bool,
    imported_papers_installed: bool,
) -> None:
    if active_database_moved:
        if database_path.exists():
            _remove_path(database_path)
        if old_database.exists():
            os.replace(old_database, database_path)
    if temporary_database.exists():
        _remove_path(temporary_database)

    if imported_papers_installed and active_papers.exists():
        _remove_path(active_papers)
    if active_papers_moved and old_papers.exists():
        os.replace(old_papers, active_papers)


def _remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)
