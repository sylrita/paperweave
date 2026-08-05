from pathlib import Path
from dataclasses import dataclass
import sqlite3

from paperweave.ai_relations import PaperRelationContext, RelationDecision, RelationJudge
from paperweave.relation_candidates import select_relation_candidates
from paperweave.relation_digest import build_relation_digest
from paperweave.repositories import (
    NoteRepository,
    PaperRepository,
    RelationAnalysisResultRepository,
    RelationAnalysisTask,
    RelationAnalysisTaskRepository,
    RelationRepository,
)


@dataclass(frozen=True)
class _TargetOutcome:
    analyzed: bool
    failed: bool
    error_message: str | None = None


def _latest_kimi_markdown(
    connection: sqlite3.Connection, paper_id: str, data_root: Path
) -> str | None:
    row = connection.execute(
        """
        SELECT markdown_path FROM interpretation_snapshots
        WHERE paper_id = ? AND source = 'papers.cool/Kimi'
          AND capture_status = 'captured' AND markdown_path IS NOT NULL
        ORDER BY captured_at DESC, id DESC
        LIMIT 1
        """,
        (paper_id,),
    ).fetchone()
    if row is None:
        return None
    try:
        path = (data_root / row["markdown_path"]).resolve()
        root = data_root.resolve()
        if root != path and root not in path.parents:
            return None
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def _context_for_paper(
    connection: sqlite3.Connection, data_root: Path, paper_id: str
) -> PaperRelationContext:
    paper = PaperRepository(connection).get(paper_id)
    if paper is None:
        raise KeyError(f"Paper not found: {paper_id}")
    markdown = _latest_kimi_markdown(connection, paper_id, data_root)
    notes = NoteRepository(connection).list_for_paper(paper_id)
    notes_excerpt = "\n".join(note.raw_text for note in notes)[:2000] or None
    fallback_text = "\n\n".join(
        value for value in [paper.title, paper.abstract, paper.categories] if value
    )
    digest = build_relation_digest(markdown, fallback_text=fallback_text)
    return PaperRelationContext(
        paper_id=paper.id,
        title=paper.title,
        arxiv_id=paper.arxiv_id,
        abstract=paper.abstract,
        categories=paper.categories,
        relation_digest=digest.as_prompt_dict(),
        notes_excerpt=notes_excerpt,
        interpretation_excerpt=None,
    )


class RelationAnalysisService:
    def __init__(
        self, connection: sqlite3.Connection, data_root: Path, judge: RelationJudge
    ) -> None:
        self.connection = connection
        self.data_root = data_root
        self.judge = judge
        self.tasks = RelationAnalysisTaskRepository(connection)
        self.results = RelationAnalysisResultRepository(connection)
        self.relations = RelationRepository(connection)

    def analyze_pair(
        self, source_paper_id: str, target_paper_id: str, force: bool = False
    ) -> RelationAnalysisTask:
        task = self.tasks.create(source_paper_id, target_paper_id, "pair", 1)
        outcome = self._analyze_target(
            task.id, source_paper_id, target_paper_id, force
        )
        if outcome.failed:
            return self.tasks.update_status(
                task.id, "failed", "analyze pair", outcome.error_message
            )
        current_step = (
            "saved relation decision" if outcome.analyzed else "existing relation retained"
        )
        return self.tasks.update_status(task.id, "completed", current_step)

    def analyze_paper_topk(
        self, paper_id: str, top_k: int, force: bool = False
    ) -> RelationAnalysisTask:
        task = self.tasks.create(paper_id, None, "paper_topk", top_k)
        try:
            candidates = select_relation_candidates(
                self.connection,
                paper_id,
                self.data_root,
                top_k,
                include_existing_pairs=force,
            )
        except Exception as error:
            return self.tasks.update_status(
                task.id, "failed", "select relation candidates", str(error)
            )

        outcomes = [
            self._analyze_target(task.id, paper_id, candidate.paper_id, force)
            for candidate in candidates
        ]
        failed = [outcome for outcome in outcomes if outcome.failed]
        completed = [outcome for outcome in outcomes if outcome.analyzed and not outcome.failed]
        if failed and not completed and len(failed) == len(outcomes):
            return self.tasks.update_status(
                task.id,
                "failed",
                "all candidate analyses failed",
                failed[0].error_message,
            )
        current_step = f"saved {len(completed)} relation decisions"
        if failed:
            current_step += f"; {len(failed)} failed"
        return self.tasks.update_status(task.id, "completed", current_step)

    def _analyze_target(
        self, task_id: str, source_paper_id: str, target_paper_id: str, force: bool
    ) -> _TargetOutcome:
        try:
            decision = self.judge.judge(
                _context_for_paper(self.connection, self.data_root, source_paper_id),
                _context_for_paper(self.connection, self.data_root, target_paper_id),
            )
        except Exception as error:
            message = str(error) or error.__class__.__name__
            failed_decision = RelationDecision(
                False,
                "RELATED_TO",
                0.0,
                0.0,
                f"Relation analysis failed: {message}",
                None,
            )
            self.results.create(
                task_id,
                source_paper_id,
                target_paper_id,
                failed_decision,
                "failed",
            )
            return _TargetOutcome(analyzed=True, failed=True, error_message=message)
        result_status = self._apply_decision(
            source_paper_id, target_paper_id, decision, force
        )
        self.results.create(
            task_id, source_paper_id, target_paper_id, decision, result_status
        )
        return _TargetOutcome(analyzed=True, failed=False)

    def _apply_decision(
        self,
        source_paper_id: str,
        target_paper_id: str,
        decision: RelationDecision,
        force: bool,
    ) -> str:
        if not decision.should_create_relation:
            self.relations.deactivate_unlocked_ai_relation(
                source_paper_id, target_paper_id
            )
            protected_relation_remains = any(
                relation.user_locked or relation.created_by != "ai"
                for relation in self.relations.active_for_pair(
                    source_paper_id, target_paper_id
                )
            )
            if protected_relation_remains:
                return "suggested_for_locked_relation"
            return "skipped_low_score"
        existing_ai = next(
            (
                relation
                for relation in self.relations.active_for_pair(
                    source_paper_id, target_paper_id
                )
                if relation.created_by == "ai" and not relation.user_locked
            ),
            None,
        )
        if force and existing_ai is not None:
            self.relations.deactivate_unlocked_ai_relation(
                source_paper_id, target_paper_id
            )
        relation = self.relations.upsert_ai_relation(
            source_paper_id,
            target_paper_id,
            decision.relation_type,
            decision.explanation,
            decision.evidence_text,
            decision.score,
            decision.confidence,
            self.judge.model,
            decision.problem_overlap,
            decision.method_similarity,
            decision.lineage_strength,
            decision.comparison_sections,
        )
        if relation is None:
            return "suggested_for_locked_relation"
        return "updated_relation" if existing_ai is not None else "created_relation"
