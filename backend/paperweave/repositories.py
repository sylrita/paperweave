from datetime import datetime, timezone
from dataclasses import dataclass
import json
import sqlite3
import uuid

from paperweave.ai_relations import RelationDecision
from paperweave.models import (
    GraphEdge,
    GraphNode,
    ImportTask,
    InterpretationSnapshot,
    Paper,
    PaperGraph,
    PaperRelation,
    PersonalNote,
)


@dataclass(frozen=True)
class RelationAnalysisTask:
    id: str
    source_paper_id: str
    target_paper_id: str | None
    mode: str
    top_k: int
    status: str
    current_step: str
    error_message: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class RelationAnalysisResult:
    id: str
    task_id: str
    source_paper_id: str
    target_paper_id: str
    should_create_relation: bool
    relation_type: str
    score: float
    confidence: float
    explanation: str
    evidence_text: str | None
    result_status: str
    created_at: str
    problem_overlap: float | None = None
    method_similarity: float | None = None
    lineage_strength: float | None = None
    comparison_sections: dict[str, str] | None = None


class _Unset:
    pass


_UNSET = _Unset()


def _new_id() -> str:
    return uuid.uuid4().hex


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _paper_from_row(row: sqlite3.Row) -> Paper:
    return Paper(**dict(row))


def _snapshot_from_row(row: sqlite3.Row) -> InterpretationSnapshot:
    return InterpretationSnapshot(**dict(row))


def _note_from_row(row: sqlite3.Row) -> PersonalNote:
    return PersonalNote(**dict(row))


def _relation_from_row(row: sqlite3.Row) -> PaperRelation:
    values = dict(row)
    values["is_deleted"] = bool(values["is_deleted"])
    values["user_locked"] = bool(values.get("user_locked", 0))
    values["generation_status"] = values.get("generation_status") or "manual"
    values["comparison_sections"] = _json_dict(values.get("comparison_sections"))
    return PaperRelation(**values)


def _task_from_row(row: sqlite3.Row) -> ImportTask:
    return ImportTask(**dict(row))


def _relation_analysis_task_from_row(row: sqlite3.Row) -> RelationAnalysisTask:
    return RelationAnalysisTask(**dict(row))


def _relation_analysis_result_from_row(row: sqlite3.Row) -> RelationAnalysisResult:
    values = dict(row)
    values["should_create_relation"] = bool(values["should_create_relation"])
    values["comparison_sections"] = _json_dict(values.get("comparison_sections"))
    return RelationAnalysisResult(**values)


def _json_dict(value: object) -> dict[str, str] | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return None
    if not isinstance(decoded, dict):
        return None
    normalized = {
        str(key): str(item)
        for key, item in decoded.items()
        if item is not None and str(item).strip()
    }
    return normalized or None


def _json_text(value: dict[str, str] | None) -> str | None:
    if not value:
        return None
    return json.dumps(value, ensure_ascii=False)


class SettingRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def get(self, key: str) -> str | None:
        row = self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?", (key,)
        ).fetchone()
        return None if row is None else row["value"]

    def set(self, key: str, value: str) -> None:
        now = _now()
        self.connection.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, value, now),
        )
        self.connection.commit()


class PaperRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create_or_update_from_import(
        self,
        arxiv_id: str | None,
        title: str | None,
        papers_cool_url: str | None,
        arxiv_url: str | None,
        pdf_url: str | None,
        authors: str | None = None,
        abstract: str | None = None,
        published_at: str | None = None,
        categories: str | None = None,
    ) -> Paper:
        now = _now()
        paper_id = _new_id()
        self.connection.execute(
            """
            INSERT INTO papers (
                id, arxiv_id, title, authors, abstract, published_at, version, categories,
                papers_cool_url, arxiv_url, pdf_url, import_status, created_at, updated_at,
                last_read_at
            ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, NULL)
            ON CONFLICT(arxiv_id) DO UPDATE SET
                title = COALESCE(excluded.title, papers.title),
                authors = COALESCE(excluded.authors, papers.authors),
                abstract = COALESCE(excluded.abstract, papers.abstract),
                published_at = COALESCE(excluded.published_at, papers.published_at),
                categories = COALESCE(excluded.categories, papers.categories),
                papers_cool_url = COALESCE(excluded.papers_cool_url, papers.papers_cool_url),
                arxiv_url = COALESCE(excluded.arxiv_url, papers.arxiv_url),
                pdf_url = COALESCE(excluded.pdf_url, papers.pdf_url),
                updated_at = excluded.updated_at,
                last_read_at = excluded.updated_at
            """,
            (
                paper_id,
                arxiv_id,
                title,
                authors,
                abstract,
                published_at,
                categories,
                papers_cool_url,
                arxiv_url,
                pdf_url,
                "pending",
                now,
                now,
            ),
        )
        self.connection.commit()
        if arxiv_id is not None:
            row = self.connection.execute(
                "SELECT * FROM papers WHERE arxiv_id = ?", (arxiv_id,)
            ).fetchone()
            if row is not None:
                return _paper_from_row(row)
        return self._get_required(paper_id)

    def get(self, paper_id: str) -> Paper | None:
        row = self.connection.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        return _paper_from_row(row) if row is not None else None

    def find_by_arxiv_id(self, arxiv_id: str) -> Paper | None:
        row = self.connection.execute(
            "SELECT * FROM papers WHERE arxiv_id = ?", (arxiv_id,)
        ).fetchone()
        return _paper_from_row(row) if row is not None else None

    def update_metadata(
        self,
        arxiv_id: str,
        title: str | None,
        authors: str | None,
        abstract: str | None,
        published_at: str | None,
        categories: str | None,
    ) -> Paper | None:
        self.connection.execute(
            """
            UPDATE papers SET
                title = COALESCE(?, title),
                authors = COALESCE(?, authors),
                abstract = COALESCE(?, abstract),
                published_at = COALESCE(?, published_at),
                categories = COALESCE(?, categories),
                updated_at = ?
            WHERE arxiv_id = ?
            """,
            (title, authors, abstract, published_at, categories, _now(), arxiv_id),
        )
        self.connection.commit()
        return self.find_by_arxiv_id(arxiv_id)

    def delete_many(self, paper_ids: list[str]) -> list[str]:
        if not paper_ids:
            return []
        placeholders = ", ".join("?" for _ in paper_ids)
        rows = self.connection.execute(
            f"SELECT id FROM papers WHERE id IN ({placeholders})",
            paper_ids,
        ).fetchall()
        existing_ids = {row["id"] for row in rows}
        ordered_existing_ids = [paper_id for paper_id in paper_ids if paper_id in existing_ids]
        if not ordered_existing_ids:
            return []
        delete_placeholders = ", ".join("?" for _ in ordered_existing_ids)
        self.connection.execute(
            f"DELETE FROM papers WHERE id IN ({delete_placeholders})",
            ordered_existing_ids,
        )
        self.connection.commit()
        return ordered_existing_ids

    def update_import_status(self, paper_id: str, import_status: str) -> Paper:
        self.connection.execute(
            "UPDATE papers SET import_status = ?, updated_at = ? WHERE id = ?",
            (import_status, _now(), paper_id),
        )
        self.connection.commit()
        return self._get_required(paper_id)

    def _get_required(self, paper_id: str) -> Paper:
        paper = self.get(paper_id)
        if paper is None:
            raise KeyError(f"Paper not found: {paper_id}")
        return paper


class SnapshotRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(
        self,
        paper_id: str,
        source: str,
        raw_html_path: str | None,
        markdown_path: str | None,
        content_hash: str,
        page_url: str,
        capture_status: str,
        capture_error: str | None,
        created_by: str,
    ) -> InterpretationSnapshot:
        snapshot_id = _new_id()
        captured_at = _now()
        self.connection.execute(
            """
            INSERT INTO interpretation_snapshots (
                id, paper_id, source, raw_html_path, markdown_path, content_hash, captured_at,
                page_url, capture_status, capture_error, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot_id, paper_id, source, raw_html_path, markdown_path, content_hash,
                captured_at, page_url, capture_status, capture_error, created_by,
            ),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM interpretation_snapshots WHERE id = ?", (snapshot_id,)
        ).fetchone()
        return _snapshot_from_row(row)

    def list_for_paper(self, paper_id: str) -> list[InterpretationSnapshot]:
        rows = self.connection.execute(
            "SELECT * FROM interpretation_snapshots WHERE paper_id = ? ORDER BY captured_at",
            (paper_id,),
        ).fetchall()
        return [_snapshot_from_row(row) for row in rows]


class NoteRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(
        self, paper_id: str, raw_text: str, note_type: str, source_context: str | None
    ) -> PersonalNote:
        note_id = _new_id()
        now = _now()
        self.connection.execute(
            """
            INSERT INTO personal_notes (
                id, paper_id, raw_text, note_type, source_context, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (note_id, paper_id, raw_text, note_type, source_context, now, now),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM personal_notes WHERE id = ?", (note_id,)
        ).fetchone()
        return _note_from_row(row)

    def list_recent(self, limit: int = 5) -> list[PersonalNote]:
        rows = self.connection.execute(
            """
            SELECT * FROM personal_notes
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [_note_from_row(row) for row in rows]

    def list_for_paper(self, paper_id: str) -> list[PersonalNote]:
        rows = self.connection.execute(
            """
            SELECT * FROM personal_notes
            WHERE paper_id = ?
            ORDER BY created_at, id
            """,
            (paper_id,),
        ).fetchall()
        return [_note_from_row(row) for row in rows]


class RelationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(
        self,
        source_paper_id: str,
        target_paper_id: str,
        relation_type: str,
        explanation: str,
        evidence_text: str | None,
        created_by: str,
    ) -> PaperRelation:
        relation_id = _new_id()
        now = _now()
        self.connection.execute(
            """
            INSERT INTO paper_relations (
                id, source_paper_id, target_paper_id, relation_type, explanation, evidence_text,
                created_at, updated_at, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                relation_id, source_paper_id, target_paper_id, relation_type, explanation,
                evidence_text, now, now, created_by,
            ),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM paper_relations WHERE id = ?", (relation_id,)
        ).fetchone()
        return _relation_from_row(row)

    def lock_relation(self, relation_id: str) -> PaperRelation:
        now = _now()
        self.connection.execute(
            """
            UPDATE paper_relations
            SET user_locked = 1, generation_status = 'manual', updated_at = ?
            WHERE id = ? AND is_deleted = 0
            """,
            (now, relation_id),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM paper_relations WHERE id = ?", (relation_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Relation not found: {relation_id}")
        return _relation_from_row(row)

    def upsert_ai_relation(
        self,
        source_paper_id: str,
        target_paper_id: str,
        relation_type: str,
        explanation: str,
        evidence_text: str | None,
        ai_score: float,
        ai_confidence: float,
        ai_model: str,
        problem_overlap: float | None = None,
        method_similarity: float | None = None,
        lineage_strength: float | None = None,
        comparison_sections: dict[str, str] | None = None,
    ) -> PaperRelation | None:
        rows = self.active_for_pair(source_paper_id, target_paper_id)
        if any(relation.user_locked or relation.created_by != "ai" for relation in rows):
            return None

        now = _now()
        ai_relation = next((relation for relation in rows if relation.created_by == "ai"), None)
        if ai_relation is not None:
            self.connection.execute(
                """
                UPDATE paper_relations
                SET source_paper_id = ?, target_paper_id = ?, relation_type = ?, explanation = ?,
                    evidence_text = ?, ai_score = ?, ai_confidence = ?, ai_model = ?,
                    ai_generated_at = ?, problem_overlap = ?, method_similarity = ?,
                    lineage_strength = ?, comparison_sections = ?,
                    generation_status = 'ai_generated', updated_at = ?
                WHERE id = ?
                """,
                (
                    source_paper_id,
                    target_paper_id,
                    relation_type,
                    explanation,
                    evidence_text,
                    ai_score,
                    ai_confidence,
                    ai_model,
                    now,
                    problem_overlap,
                    method_similarity,
                    lineage_strength,
                    _json_text(comparison_sections),
                    now,
                    ai_relation.id,
                ),
            )
            relation_id = ai_relation.id
        else:
            relation_id = _new_id()
            self.connection.execute(
                """
                INSERT INTO paper_relations (
                    id, source_paper_id, target_paper_id, relation_type, explanation,
                    evidence_text, created_at, updated_at, created_by, ai_score,
                    ai_confidence, ai_model, ai_generated_at, problem_overlap, method_similarity,
                    lineage_strength, comparison_sections, generation_status, user_locked
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ai', ?, ?, ?, ?, ?, ?, ?, ?, 'ai_generated', 0)
                """,
                (
                    relation_id,
                    source_paper_id,
                    target_paper_id,
                    relation_type,
                    explanation,
                    evidence_text,
                    now,
                    now,
                    ai_score,
                    ai_confidence,
                    ai_model,
                    now,
                    problem_overlap,
                    method_similarity,
                    lineage_strength,
                    _json_text(comparison_sections),
                ),
            )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM paper_relations WHERE id = ?", (relation_id,)
        ).fetchone()
        return _relation_from_row(row)

    def active_for_pair(
        self, source_paper_id: str, target_paper_id: str
    ) -> list[PaperRelation]:
        rows = self.connection.execute(
            """
            SELECT * FROM paper_relations
            WHERE is_deleted = 0
              AND (
                (source_paper_id = ? AND target_paper_id = ?)
                OR (source_paper_id = ? AND target_paper_id = ?)
              )
            ORDER BY created_at, id
            """,
            (source_paper_id, target_paper_id, target_paper_id, source_paper_id),
        ).fetchall()
        return [_relation_from_row(row) for row in rows]

    def deactivate_unlocked_ai_relation(
        self, source_paper_id: str, target_paper_id: str
    ) -> int:
        cursor = self.connection.execute(
            """
            UPDATE paper_relations
            SET is_deleted = 1, generation_status = 'ai_generated', updated_at = ?
            WHERE is_deleted = 0 AND created_by = 'ai' AND user_locked = 0
              AND (
                (source_paper_id = ? AND target_paper_id = ?)
                OR (source_paper_id = ? AND target_paper_id = ?)
              )
            """,
            (
                _now(),
                source_paper_id,
                target_paper_id,
                target_paper_id,
                source_paper_id,
            ),
        )
        self.connection.commit()
        return cursor.rowcount

    def graph_for_paper(
        self, paper_id: str, top_k: int | None = None, sort: str = "score"
    ) -> PaperGraph:
        order_by = (
            "CASE WHEN created_by != 'ai' OR user_locked = 1 THEN 0 ELSE 1 END, "
            "COALESCE(ai_score, 0) DESC, created_at, id"
            if sort == "score"
            else "created_at, id"
        )
        relation_rows = self.connection.execute(
            f"""
            SELECT * FROM paper_relations
            WHERE (source_paper_id = ? OR target_paper_id = ?) AND is_deleted = 0
            ORDER BY {order_by}
            """,
            (paper_id, paper_id),
        ).fetchall()
        if top_k is not None:
            preserved_rows = [
                row
                for row in relation_rows
                if row["created_by"] != "ai" or bool(row["user_locked"])
            ]
            ai_rows = [
                row
                for row in relation_rows
                if row["created_by"] == "ai" and not bool(row["user_locked"])
            ]
            relation_rows = preserved_rows + ai_rows[: max(0, top_k)]
        related_paper_ids = {paper_id}
        for row in relation_rows:
            related_paper_ids.add(row["source_paper_id"])
            related_paper_ids.add(row["target_paper_id"])

        papers = self._papers_by_id(related_paper_ids)
        if paper_id not in papers:
            return PaperGraph(paper_id, [], [], {}, "local_1hop")

        edges: list[GraphEdge] = []
        relation_counts: dict[str, int] = {}
        degree_by_paper_id = {candidate_id: 0 for candidate_id in papers}
        for row in relation_rows:
            source_id = row["source_paper_id"]
            target_id = row["target_paper_id"]
            if source_id not in papers or target_id not in papers:
                continue
            degree_by_paper_id[source_id] += 1
            degree_by_paper_id[target_id] += 1
            relation_type = row["relation_type"]
            relation_counts[relation_type] = relation_counts.get(relation_type, 0) + 1
            edges.append(
                GraphEdge(
                    id=row["id"],
                    source=source_id,
                    target=target_id,
                    relation_type=relation_type,
                    explanation=row["explanation"],
                    evidence_text=row["evidence_text"],
                    created_by=row["created_by"],
                    updated_at=row["updated_at"],
                    direction="outgoing" if source_id == paper_id else "incoming",
                    ai_score=row["ai_score"],
                    ai_confidence=row["ai_confidence"],
                    ai_model=row["ai_model"],
                    ai_generated_at=row["ai_generated_at"],
                    problem_overlap=row["problem_overlap"],
                    method_similarity=row["method_similarity"],
                    lineage_strength=row["lineage_strength"],
                    comparison_sections=_json_dict(row["comparison_sections"]),
                    generation_status=row["generation_status"] or "manual",
                    user_locked=bool(row["user_locked"]),
                )
            )

        participating_ids = {paper_id}
        for edge in edges:
            participating_ids.add(edge.source)
            participating_ids.add(edge.target)

        ordered_paper_ids = [paper_id] + sorted(
            participating_ids - {paper_id},
            key=lambda candidate_id: (
                papers[candidate_id].title or "",
                papers[candidate_id].arxiv_id or "",
                candidate_id,
            ),
        )
        nodes = [
            GraphNode(
                id=candidate_id,
                paper_id=candidate_id,
                title=papers[candidate_id].title,
                arxiv_id=papers[candidate_id].arxiv_id,
                import_status=papers[candidate_id].import_status,
                is_center=candidate_id == paper_id,
                degree=degree_by_paper_id.get(candidate_id, 0),
            )
            for candidate_id in ordered_paper_ids
        ]
        return PaperGraph(
            center_paper_id=paper_id,
            nodes=nodes,
            edges=edges,
            relation_counts=relation_counts,
            graph_scope="local_1hop",
        )

    def _papers_by_id(self, paper_ids: set[str]) -> dict[str, Paper]:
        if not paper_ids:
            return {}
        placeholders = ", ".join("?" for _ in paper_ids)
        rows = self.connection.execute(
            f"SELECT * FROM papers WHERE id IN ({placeholders})",
            sorted(paper_ids),
        ).fetchall()
        return {row["id"]: _paper_from_row(row) for row in rows}


class RelationAnalysisTaskRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(
        self,
        source_paper_id: str,
        target_paper_id: str | None,
        mode: str,
        top_k: int,
    ) -> RelationAnalysisTask:
        task_id = _new_id()
        now = _now()
        self.connection.execute(
            """
            INSERT INTO relation_analysis_tasks (
                id, source_paper_id, target_paper_id, mode, top_k, status, current_step,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (task_id, source_paper_id, target_paper_id, mode, top_k, "pending", "queued", now, now),
        )
        self.connection.commit()
        return self._get_required(task_id)

    def update_status(
        self,
        task_id: str,
        status: str,
        current_step: str,
        error_message: str | None = None,
    ) -> RelationAnalysisTask:
        self.connection.execute(
            """
            UPDATE relation_analysis_tasks
            SET status = ?, current_step = ?, error_message = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, current_step, error_message, _now(), task_id),
        )
        self.connection.commit()
        return self._get_required(task_id)

    def get(self, task_id: str) -> RelationAnalysisTask | None:
        row = self.connection.execute(
            "SELECT * FROM relation_analysis_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        return _relation_analysis_task_from_row(row) if row is not None else None

    def _get_required(self, task_id: str) -> RelationAnalysisTask:
        task = self.get(task_id)
        if task is None:
            raise KeyError(f"Relation analysis task not found: {task_id}")
        return task


class RelationAnalysisResultRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(
        self,
        task_id: str,
        source_paper_id: str,
        target_paper_id: str,
        decision: RelationDecision,
        result_status: str,
    ) -> RelationAnalysisResult:
        result_id = _new_id()
        created_at = _now()
        self.connection.execute(
            """
            INSERT INTO relation_analysis_results (
                id, task_id, source_paper_id, target_paper_id, should_create_relation,
                relation_type, score, confidence, explanation, evidence_text, result_status,
                created_at, problem_overlap, method_similarity, lineage_strength,
                comparison_sections
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result_id,
                task_id,
                source_paper_id,
                target_paper_id,
                decision.should_create_relation,
                decision.relation_type,
                decision.score,
                decision.confidence,
                decision.explanation,
                decision.evidence_text,
                result_status,
                created_at,
                decision.problem_overlap,
                decision.method_similarity,
                decision.lineage_strength,
                _json_text(decision.comparison_sections),
            ),
        )
        self.connection.commit()
        row = self.connection.execute(
            "SELECT * FROM relation_analysis_results WHERE id = ?", (result_id,)
        ).fetchone()
        return _relation_analysis_result_from_row(row)

    def list_for_task(self, task_id: str) -> list[RelationAnalysisResult]:
        rows = self.connection.execute(
            """
            SELECT * FROM relation_analysis_results
            WHERE task_id = ? ORDER BY created_at, id
            """,
            (task_id,),
        ).fetchall()
        return [_relation_analysis_result_from_row(row) for row in rows]


class ImportTaskRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def create(self, input_text: str) -> ImportTask:
        task_id = _new_id()
        now = _now()
        self.connection.execute(
            """
            INSERT INTO import_tasks (
                id, input_text, status, current_step, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (task_id, input_text, "pending", "queued", now, now),
        )
        self.connection.commit()
        return self._get_required(task_id)

    def update_status(
        self,
        task_id: str,
        status: str,
        current_step: str,
        error_message: str | None | _Unset = _UNSET,
        paper_id: str | None | _Unset = _UNSET,
        arxiv_id: str | None | _Unset = _UNSET,
        normalized_url: str | None | _Unset = _UNSET,
    ) -> ImportTask:
        assignments = ["status = ?", "current_step = ?"]
        values: list[str | None] = [status, current_step]
        for column, value in (
            ("error_message", error_message),
            ("paper_id", paper_id),
            ("arxiv_id", arxiv_id),
            ("normalized_url", normalized_url),
        ):
            if value is not _UNSET:
                assignments.append(f"{column} = ?")
                values.append(value)
        assignments.append("updated_at = ?")
        values.extend([_now(), task_id])
        self.connection.execute(
            f"UPDATE import_tasks SET {', '.join(assignments)} WHERE id = ?",
            values,
        )
        self.connection.commit()
        return self._get_required(task_id)

    def _get_required(self, task_id: str) -> ImportTask:
        row = self.connection.execute("SELECT * FROM import_tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(f"Import task not found: {task_id}")
        return _task_from_row(row)
