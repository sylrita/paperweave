from dataclasses import asdict, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from paperweave.ai_relations import OllamaRelationJudge, RelationJudge
from paperweave.backup import BackupRestoreError, create_backup, restore_backup
from paperweave.collector import PapersCoolCollector
from paperweave.config import Settings, get_settings
from paperweave.db import connect, init_db
from paperweave.importer import ImportService, MetadataClient, PaperCollector
from paperweave.metadata import ArxivMetadataClient
from paperweave.repositories import (
    NoteRepository,
    PaperRepository,
    RelationRepository,
    RelationAnalysisResultRepository,
    RelationAnalysisTaskRepository,
    SettingRepository,
    SnapshotRepository,
)
from paperweave.relation_analysis import RelationAnalysisService
from paperweave.search import search_papers


class ImportRequest(BaseModel):
    input_text: str


class ManualInterpretationRequest(BaseModel):
    page_url: str
    markdown: str


class PaperDeleteRequest(BaseModel):
    paper_ids: list[str]


class NoteRequest(BaseModel):
    raw_text: str
    note_type: str
    source_context: str | None = None


class RelationRequest(BaseModel):
    source_paper_id: str
    target_paper_id: str
    relation_type: str
    explanation: str
    evidence_text: str | None = None


class RelationUpdateRequest(BaseModel):
    relation_type: str = None
    explanation: str = None
    evidence_text: str | None = None


class AiRelationSettingsPatch(BaseModel):
    top_k: int | None = None
    auto_analyze_on_import: bool | None = None
    enabled: bool | None = None
    model: str | None = None


class AnalyzePaperRelationsRequest(BaseModel):
    top_k: int | None = None
    force: bool = False
    output_language: str | None = "zh"


class AnalyzePairRequest(BaseModel):
    source_paper_id: str
    target_paper_id: str
    force: bool = False
    output_language: str | None = "zh"


def create_app(
    settings: Settings | None = None,
    metadata_client: MetadataClient | None = None,
    collector: PaperCollector | None = None,
    relation_judge: RelationJudge | None = None,
) -> FastAPI:
    environment_settings = get_settings()
    app_settings = settings or environment_settings
    if settings is not None:
        app_settings = replace(
            settings,
            openai_api_key=environment_settings.openai_api_key,
            ai_provider=environment_settings.ai_provider,
            ollama_base_url=environment_settings.ollama_base_url,
            ollama_model=environment_settings.ollama_model,
            ai_relation_top_k=environment_settings.ai_relation_top_k,
            ai_relations_enabled=environment_settings.ai_relations_enabled,
        )
    app_metadata_client = metadata_client or ArxivMetadataClient()
    app_collector = collector or PapersCoolCollector()
    app_settings.data_root.mkdir(parents=True, exist_ok=True)
    with connect(app_settings.database_path) as connection:
        init_db(connection)

    app = FastAPI(title="PaperWeave", version="0.1.0")
    app.state.settings = app_settings

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "database": str(app_settings.database_path),
            "data_root": str(app_settings.data_root),
        }

    @app.get("/api/settings/ai-relations")
    def get_ai_relation_settings() -> dict:
        with connect(app_settings.database_path) as connection:
            return _ai_relation_settings_payload(connection, app_settings)

    @app.patch("/api/settings/ai-relations")
    def update_ai_relation_settings(request: AiRelationSettingsPatch) -> dict:
        updates = request.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(status_code=422, detail="Provide an AI relation setting to update")
        if any(value is None for value in updates.values()):
            raise HTTPException(status_code=422, detail="AI relation settings cannot be null")
        with connect(app_settings.database_path) as connection:
            store = SettingRepository(connection)
            if "top_k" in updates:
                store.set("ai_relation_top_k", str(max(1, updates["top_k"])))
            if "auto_analyze_on_import" in updates:
                store.set(
                    "ai_auto_analyze_on_import",
                    str(updates["auto_analyze_on_import"]).lower(),
                )
            if "enabled" in updates:
                store.set("ai_relations_enabled", str(updates["enabled"]).lower())
            if "model" in updates:
                store.set("ai_model", updates["model"])
            return _ai_relation_settings_payload(connection, app_settings)

    @app.post("/api/backups")
    def create_backup_export() -> dict[str, str]:
        with connect(app_settings.database_path) as connection:
            backup_path = create_backup(connection, app_settings.data_root)
        return {"path": str(backup_path)}

    @app.post("/api/backups/import")
    def import_backup(file: UploadFile = File(...)) -> dict[str, object]:
        suffix = Path(file.filename or "").suffix
        if suffix.lower() != ".zip":
            raise HTTPException(status_code=400, detail="Backup import requires a .zip file.")
        with NamedTemporaryFile(suffix=".zip") as temporary_file:
            while chunk := file.file.read(1024 * 1024):
                temporary_file.write(chunk)
            temporary_file.flush()
            try:
                restore_point = restore_backup(
                    Path(temporary_file.name),
                    app_settings.data_root,
                    app_settings.database_path,
                )
            except BackupRestoreError as error:
                raise HTTPException(status_code=400, detail=str(error)) from error
        return {"imported": True, "restore_point": str(restore_point)}

    @app.post("/api/imports")
    def create_import(request: ImportRequest) -> dict:
        with connect(app_settings.database_path) as connection:
            service = ImportService(
                connection,
                app_settings.data_root,
                app_collector,
                metadata_client=app_metadata_client,
            )
            try:
                result = service.import_input(request.input_text)
            except ValueError as error:
                raise HTTPException(status_code=422, detail=str(error)) from error
            if result.paper is not None and result.status == "completed":
                _maybe_auto_analyze(
                    connection, result.paper.id, app_settings, relation_judge
                )
        return {
            "status": result.status,
            "paper": _serialize(result.paper),
            "task": _serialize(result.task),
        }

    @app.post("/api/papers/{paper_id}/interpretation")
    def save_manual_interpretation(
        paper_id: str, request: ManualInterpretationRequest
    ) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, paper_id)
            service = ImportService(connection, app_settings.data_root, app_collector)
            snapshot = service.save_manual_interpretation(
                paper_id, request.page_url, request.markdown
            )
        return _serialize_snapshot(snapshot, app_settings.data_root)

    @app.post("/api/papers/{paper_id}/recapture")
    def recapture_paper(paper_id: str) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, paper_id)
            service = ImportService(connection, app_settings.data_root, app_collector)
            try:
                result = service.recapture_paper(paper_id)
            except RuntimeError as error:
                raise HTTPException(status_code=502, detail=str(error)) from error
            if result.paper.import_status == "captured":
                _maybe_auto_analyze(
                    connection, result.paper.id, app_settings, relation_judge
                )
        return {
            "paper": _serialize(result.paper),
            "snapshot": _serialize_snapshot(result.snapshot, app_settings.data_root),
        }

    @app.get("/api/papers")
    def list_papers(q: str | None = None, status: str | None = None) -> dict:
        with connect(app_settings.database_path) as connection:
            _backfill_missing_metadata(connection, app_metadata_client)
            papers = search_papers(connection, app_settings.data_root, q, status)
        return {"items": [_serialize(paper) for paper in papers]}

    @app.delete("/api/papers")
    def delete_papers(request: PaperDeleteRequest) -> dict:
        with connect(app_settings.database_path) as connection:
            snapshot_paths = _snapshot_paths_for_papers(
                connection,
                request.paper_ids,
                app_settings.data_root,
            )
            deleted_ids = PaperRepository(connection).delete_many(request.paper_ids)
        try:
            _remove_snapshot_paths(
                app_settings.data_root,
                [
                    path
                    for paper_id in deleted_ids
                    for path in snapshot_paths.get(paper_id, [])
                ],
            )
        except OSError as error:
            raise HTTPException(
                status_code=500,
                detail=f"Deleted database rows but could not remove snapshot file: {error}",
            ) from error
        return {"deleted_ids": deleted_ids, "deleted_count": len(deleted_ids)}

    @app.get("/api/papers/duplicates")
    def list_duplicate_papers() -> dict:
        with connect(app_settings.database_path) as connection:
            rows = connection.execute(
                """
                SELECT id, arxiv_id, title, pdf_url
                FROM papers
                ORDER BY updated_at DESC, id DESC
                """
            ).fetchall()
        return {"groups": _duplicate_groups(rows)}

    @app.get("/api/notes/recent")
    def list_recent_notes(limit: int = 5) -> dict:
        with connect(app_settings.database_path) as connection:
            notes = NoteRepository(connection).list_recent(limit)
        return {"items": [_serialize(note) for note in notes]}

    @app.get("/api/papers/{paper_id}/graph")
    def get_paper_graph(
        paper_id: str, top_k: int | None = None, sort: str = "score"
    ) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, paper_id)
            graph = RelationRepository(connection).graph_for_paper(paper_id, top_k, sort)
        return _serialize(graph)

    @app.post("/api/papers/{paper_id}/relations/analyze")
    def analyze_paper_relations(
        paper_id: str, request: AnalyzePaperRelationsRequest
    ) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, paper_id)
            payload = _ai_relation_settings_payload(connection, app_settings)
            top_k = request.top_k or int(payload["top_k"])
            task = RelationAnalysisService(
                connection,
                app_settings.data_root,
                _relation_judge(
                    app_settings,
                    relation_judge,
                    str(payload["model"]),
                    request.output_language,
                ),
            ).analyze_paper_topk(paper_id, top_k, request.force)
            serialized = _serialize_analysis_task(connection, task)
        return serialized

    @app.post("/api/relations/analyze-pair")
    def analyze_relation_pair(request: AnalyzePairRequest) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, request.source_paper_id)
            _require_paper(connection, request.target_paper_id)
            payload = _ai_relation_settings_payload(connection, app_settings)
            task = RelationAnalysisService(
                connection,
                app_settings.data_root,
                _relation_judge(
                    app_settings,
                    relation_judge,
                    str(payload["model"]),
                    request.output_language,
                ),
            ).analyze_pair(
                request.source_paper_id, request.target_paper_id, request.force
            )
            serialized = _serialize_analysis_task(connection, task)
        return serialized

    @app.get("/api/relation-analysis-tasks/{task_id}")
    def get_relation_analysis_task(task_id: str) -> dict:
        with connect(app_settings.database_path) as connection:
            task = RelationAnalysisTaskRepository(connection).get(task_id)
            if task is None:
                raise HTTPException(status_code=404, detail="Relation analysis task not found")
            serialized = _serialize_analysis_task(connection, task)
        return serialized

    @app.get("/api/papers/{paper_id}")
    def get_paper(paper_id: str) -> dict:
        with connect(app_settings.database_path) as connection:
            paper = _require_paper(connection, paper_id)
            snapshots = SnapshotRepository(connection).list_for_paper(paper_id)
            notes = connection.execute(
                "SELECT * FROM personal_notes WHERE paper_id = ? ORDER BY created_at", (paper_id,)
            ).fetchall()
            relations = connection.execute(
                """
                SELECT * FROM paper_relations
                WHERE (source_paper_id = ? OR target_paper_id = ?) AND is_deleted = 0
                ORDER BY created_at
                """,
                (paper_id, paper_id),
            ).fetchall()
        return {
            **_serialize(paper),
            "snapshots": [
                _serialize_snapshot(snapshot, app_settings.data_root)
                for snapshot in snapshots
            ],
            "notes": [dict(note) for note in notes],
            "relations": [_serialize_relation(relation) for relation in relations],
        }

    @app.post("/api/papers/{paper_id}/notes")
    def create_note(paper_id: str, request: NoteRequest) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, paper_id)
            note = NoteRepository(connection).create(
                paper_id, request.raw_text, request.note_type, request.source_context
            )
        return _serialize(note)

    @app.post("/api/relations")
    def create_relation(request: RelationRequest) -> dict:
        with connect(app_settings.database_path) as connection:
            _require_paper(connection, request.source_paper_id)
            _require_paper(connection, request.target_paper_id)
            relation = RelationRepository(connection).create(
                request.source_paper_id,
                request.target_paper_id,
                request.relation_type,
                request.explanation,
                request.evidence_text,
                "manual",
            )
        return _serialize(relation)

    @app.patch("/api/relations/{relation_id}")
    def update_relation(relation_id: str, request: RelationUpdateRequest) -> dict:
        updates = request.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(status_code=422, detail="Provide a relation field to update")
        updates["user_locked"] = 1
        updates["generation_status"] = "manual"
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()
        assignments = ", ".join(f"{column} = ?" for column in updates)
        with connect(app_settings.database_path) as connection:
            cursor = connection.execute(
                f"UPDATE paper_relations SET {assignments} WHERE id = ? AND is_deleted = 0",
                [*updates.values(), relation_id],
            )
            connection.commit()
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Relation not found")
            relation = connection.execute(
                "SELECT * FROM paper_relations WHERE id = ?", (relation_id,)
            ).fetchone()
        return _serialize_relation(relation)

    @app.delete("/api/relations/{relation_id}")
    def delete_relation(relation_id: str) -> dict:
        with connect(app_settings.database_path) as connection:
            cursor = connection.execute(
                """
                UPDATE paper_relations SET is_deleted = 1, updated_at = ?
                WHERE id = ? AND is_deleted = 0
                """,
                (datetime.now(timezone.utc).isoformat(), relation_id),
            )
            connection.commit()
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Relation not found")
        return {"id": relation_id, "deleted": True}

    _mount_frontend(app, app_settings.frontend_dist_path)
    return app


def _mount_frontend(app: FastAPI, frontend_dist_path: Path) -> None:
    index_path = frontend_dist_path / "index.html"
    if index_path.exists():
        app.mount("/", StaticFiles(directory=frontend_dist_path, html=True), name="frontend")


def _require_paper(connection, paper_id: str):
    paper = PaperRepository(connection).get(paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


def _relation_judge(
    settings: Settings,
    injected: RelationJudge | None,
    model: str | None = None,
    output_language: str | None = "zh",
) -> RelationJudge:
    if injected is not None:
        return injected
    try:
        if settings.ai_provider == "ollama":
            return OllamaRelationJudge(
                settings.ollama_base_url,
                model or settings.ollama_model,
                output_language=output_language,
            )
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported AI provider: {settings.ai_provider}",
        )
    except Exception as error:
        if isinstance(error, HTTPException):
            raise
        message = str(error) or error.__class__.__name__
        raise HTTPException(status_code=400, detail=f"AI relation setup failed: {message}") from error


def _maybe_auto_analyze(
    connection, paper_id: str, settings: Settings, injected_judge: RelationJudge | None
) -> None:
    if not paper_id:
        return
    try:
        payload = _ai_relation_settings_payload(connection, settings)
        if not payload["enabled"] or not payload["auto_analyze_on_import"]:
            return
        judge = _relation_judge(settings, injected_judge, str(payload["model"]))
        RelationAnalysisService(connection, settings.data_root, judge).analyze_paper_topk(
            paper_id,
            int(payload["top_k"]),
        )
    except Exception:
        return


def _ai_relation_settings_payload(connection, settings):
    store = SettingRepository(connection)
    top_k = int(store.get("ai_relation_top_k") or settings.ai_relation_top_k)
    auto = (store.get("ai_auto_analyze_on_import") or str(settings.ai_auto_analyze_on_import)).lower() == "true"
    enabled = (store.get("ai_relations_enabled") or str(settings.ai_relations_enabled)).lower() == "true"
    model = store.get("ai_model") or settings.ollama_model
    return {
        "enabled": enabled,
        "provider": settings.ai_provider,
        "model": model,
        "top_k": top_k,
        "auto_analyze_on_import": auto,
        "api_key_configured": True,
    }


def _serialize(value) -> dict | None:
    return asdict(value) if value is not None else None


def _serialize_analysis_task(connection, task) -> dict:
    serialized = _serialize(task)
    serialized["results"] = [
        _serialize(result)
        for result in RelationAnalysisResultRepository(connection).list_for_task(task.id)
    ]
    return serialized


def _snapshot_paths_for_papers(connection, paper_ids: list[str], data_root: Path) -> dict[str, list[Path]]:
    if not paper_ids:
        return {}
    placeholders = ", ".join("?" for _ in paper_ids)
    rows = connection.execute(
        f"""
        SELECT paper_id, raw_html_path, markdown_path
        FROM interpretation_snapshots
        WHERE paper_id IN ({placeholders})
        """,
        paper_ids,
    ).fetchall()
    data_root_resolved = data_root.resolve()
    paths: dict[str, list[Path]] = {}
    for row in rows:
        for column in ("raw_html_path", "markdown_path"):
            relative_path = row[column]
            if not relative_path:
                continue
            path = (data_root / relative_path).resolve()
            if path == data_root_resolved or data_root_resolved not in path.parents:
                raise OSError(f"snapshot path escapes data root: {relative_path}")
            paths.setdefault(row["paper_id"], []).append(path)
    return paths


def _remove_snapshot_paths(data_root: Path, paths: list[Path]) -> None:
    touched_dirs: set[Path] = set()
    for path in paths:
        try:
            path.unlink()
        except FileNotFoundError:
            continue
        touched_dirs.add(path.parent)

    stop = (data_root / "papers").resolve()
    for directory in sorted(touched_dirs, key=lambda item: len(item.parts), reverse=True):
        current = directory
        while current == stop or stop in current.parents:
            try:
                current.rmdir()
            except OSError:
                break
            if current == stop:
                break
            current = current.parent


def _duplicate_groups(rows) -> list[dict]:
    buckets: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        paper = {"id": row["id"], "title": row["title"], "arxiv_id": row["arxiv_id"]}
        values = [
            ("arxiv_id", row["arxiv_id"]),
            ("pdf_url", row["pdf_url"]),
            ("normalized_title", _normalize_duplicate_title(row["title"])),
        ]
        for reason, value in values:
            if not value:
                continue
            buckets.setdefault((reason, value), []).append(paper)

    groups = []
    for (reason, value), papers in buckets.items():
        if len(papers) < 2:
            continue
        key_prefix = "title" if reason == "normalized_title" else reason
        papers = sorted(papers, key=lambda paper: (paper["title"] or "", paper["arxiv_id"] or "", paper["id"]))
        groups.append(
            {
                "key": f"{key_prefix}:{value}",
                "reason": reason,
                "papers": papers,
            }
        )
    return sorted(groups, key=lambda group: (group["reason"], group["key"]))


def _normalize_duplicate_title(title: str | None) -> str | None:
    if title is None:
        return None
    normalized = re.sub(r"\s+", " ", title).strip().lower()
    return normalized or None


def _backfill_missing_metadata(
    connection,
    metadata_client: MetadataClient,
    limit: int = 8,
) -> None:
    rows = connection.execute(
        """
        SELECT arxiv_id FROM papers
        WHERE arxiv_id IS NOT NULL AND title IS NULL
        ORDER BY updated_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    if not rows:
        return

    papers = PaperRepository(connection)
    for row in rows:
        arxiv_id = row["arxiv_id"]
        try:
            metadata = metadata_client.fetch(arxiv_id)
        except Exception:
            continue
        if metadata is None:
            continue
        papers.update_metadata(
            arxiv_id=arxiv_id,
            title=metadata.title,
            authors=metadata.authors,
            abstract=metadata.abstract,
            published_at=metadata.published_at,
            categories=metadata.categories,
        )


def _serialize_snapshot(snapshot, data_root: Path) -> dict:
    serialized = _serialize(snapshot)
    markdown_path = snapshot.markdown_path
    if markdown_path is None:
        serialized["markdown"] = ""
        return serialized

    try:
        serialized["markdown"] = (data_root / markdown_path).read_text(encoding="utf-8")
    except OSError:
        serialized["markdown"] = ""
    return serialized


def _serialize_relation(row) -> dict:
    relation = dict(row)
    relation["is_deleted"] = bool(relation["is_deleted"])
    relation["user_locked"] = bool(relation["user_locked"])
    relation["comparison_sections"] = _json_object(relation.get("comparison_sections"))
    return relation


def _json_object(value) -> dict | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return None
    return decoded if isinstance(decoded, dict) else None
