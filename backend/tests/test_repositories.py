from paperweave.ai_relations import RelationDecision
from paperweave.db import connect, init_db
from paperweave.repositories import (
    ImportTaskRepository,
    NoteRepository,
    PaperRepository,
    RelationAnalysisResultRepository,
    RelationAnalysisTaskRepository,
    RelationRepository,
    SnapshotRepository,
)


def test_init_db_adds_ai_relation_columns_and_analysis_tables(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)

        relation_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(paper_relations)")
        }
        assert {
            "ai_score",
            "ai_confidence",
            "ai_model",
            "ai_generated_at",
            "generation_status",
            "user_locked",
        }.issubset(relation_columns)
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'relation_analysis_tasks'"
        ).fetchone()
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'relation_analysis_results'"
        ).fetchone()
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'app_settings'"
        ).fetchone()


def test_init_db_adds_relevance_subscore_columns(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)

        relation_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(paper_relations)")
        }
        result_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(relation_analysis_results)")
        }

        assert {"problem_overlap", "method_similarity", "lineage_strength"}.issubset(
            relation_columns
        )
        assert {"problem_overlap", "method_similarity", "lineage_strength"}.issubset(
            result_columns
        )
        assert "comparison_sections" in relation_columns
        assert "comparison_sections" in result_columns


def test_upsert_ai_relation_persists_relevance_subscores(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.30001", "Source", None, None, None)
        target = papers.create_or_update_from_import("2401.30002", "Target", None, None, None)

        relation = RelationRepository(connection).upsert_ai_relation(
            source.id,
            target.id,
            "RELATED_TO",
            "AI explanation.",
            "AI evidence.",
            0.75,
            0.8,
            "gpt-test",
            problem_overlap=0.7,
            method_similarity=0.8,
            lineage_strength=0.6,
            comparison_sections={
                "problem_comparison": "Both discuss robot task generalization.",
                "method_comparison": "Both compare policy learning methods.",
            },
        )

        assert relation is not None
        assert relation.problem_overlap == 0.7
        assert relation.method_similarity == 0.8
        assert relation.lineage_strength == 0.6
        assert relation.comparison_sections == {
            "problem_comparison": "Both discuss robot task generalization.",
            "method_comparison": "Both compare policy learning methods.",
        }
        edge = RelationRepository(connection).graph_for_paper(source.id).edges[0]
        assert edge.problem_overlap == 0.7
        assert edge.method_similarity == 0.8
        assert edge.lineage_strength == 0.6
        assert edge.comparison_sections == relation.comparison_sections


def test_relation_analysis_result_persists_relevance_subscores(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.30003", "Source", None, None, None)
        target = papers.create_or_update_from_import("2401.30004", "Target", None, None, None)
        task = RelationAnalysisTaskRepository(connection).create(source.id, target.id, "pair", 1)
        decision = RelationDecision(
            True,
            "RELATED_TO",
            0.75,
            0.8,
            "Explanation.",
            "Evidence.",
            problem_overlap=0.7,
            method_similarity=0.8,
            lineage_strength=0.6,
            comparison_sections={
                "overall_judgment": "The papers should be connected.",
            },
        )

        result = RelationAnalysisResultRepository(connection).create(
            task.id, source.id, target.id, decision, "created_relation"
        )

        assert result.problem_overlap == 0.7
        assert result.method_similarity == 0.8
        assert result.lineage_strength == 0.6
        assert result.comparison_sections == {
            "overall_judgment": "The papers should be connected.",
        }


def test_user_update_locks_relation_against_ai_overwrite(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.10001", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2401.10002", "Robot B", None, None, None)
        relations = RelationRepository(connection)
        relation = relations.create(
            source.id,
            target.id,
            "RELATED_TO",
            "Manual explanation.",
            "Manual evidence.",
            "user",
        )

        locked = relations.lock_relation(relation.id)

        assert locked.user_locked is True
        assert locked.generation_status == "manual"


def test_upsert_ai_relation_creates_ai_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.10003", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2401.10004", "Robot B", None, None, None)

        relation = RelationRepository(connection).upsert_ai_relation(
            source.id,
            target.id,
            "RELATED_TO",
            "AI explanation.",
            "AI evidence.",
            0.8,
            0.9,
            "gpt-test",
        )

        assert relation is not None
        assert relation.created_by == "ai"
        assert relation.generation_status == "ai_generated"
        assert relation.user_locked is False
        assert relation.ai_score == 0.8
        assert relation.ai_confidence == 0.9
        assert relation.ai_model == "gpt-test"
        assert relation.ai_generated_at is not None


def test_upsert_ai_relation_updates_existing_unlocked_ai_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.10005", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2401.10006", "Robot B", None, None, None)
        relations = RelationRepository(connection)
        created = relations.upsert_ai_relation(
            source.id, target.id, "RELATED_TO", "First.", None, 0.7, 0.8, "gpt-first"
        )

        updated = relations.upsert_ai_relation(
            target.id,
            source.id,
            "EXTENDS",
            "Updated.",
            "Updated evidence.",
            0.9,
            0.95,
            "gpt-updated",
        )

        assert created is not None
        assert updated is not None
        assert updated.id == created.id
        assert updated.source_paper_id == target.id
        assert updated.target_paper_id == source.id
        assert updated.relation_type == "EXTENDS"
        assert updated.explanation == "Updated."
        assert updated.ai_score == 0.9
        assert updated.ai_confidence == 0.95
        assert updated.ai_model == "gpt-updated"
        assert connection.execute("SELECT COUNT(*) FROM paper_relations").fetchone()[0] == 1


def test_graph_top_k_prioritizes_manual_and_locked_relations_over_scored_ai(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.10100", "Source", None, None, None)
        manual_target = papers.create_or_update_from_import(
            "2401.10101", "Manual", None, None, None
        )
        locked_target = papers.create_or_update_from_import(
            "2401.10102", "Locked", None, None, None
        )
        high_score_target = papers.create_or_update_from_import(
            "2401.10103", "High score", None, None, None
        )
        second_high_score_target = papers.create_or_update_from_import(
            "2401.10104", "Second high score", None, None, None
        )
        second_manual_target = papers.create_or_update_from_import(
            "2401.10105", "Second manual", None, None, None
        )
        relations = RelationRepository(connection)
        manual = relations.create(
            source.id, manual_target.id, "RELATED_TO", "Manual relation.", None, "user"
        )
        second_manual = relations.create(
            source.id,
            second_manual_target.id,
            "RELATED_TO",
            "Second manual relation.",
            None,
            "manual",
        )
        locked = relations.upsert_ai_relation(
            source.id, locked_target.id, "RELATED_TO", "Locked relation.", None, 0.1, 0.9, "gpt-test"
        )
        assert locked is not None
        relations.lock_relation(locked.id)
        high_score = relations.upsert_ai_relation(
            source.id, high_score_target.id, "RELATED_TO", "High score.", None, 0.99, 0.9, "gpt-test"
        )
        second_high_score = relations.upsert_ai_relation(
            source.id, second_high_score_target.id, "RELATED_TO", "Second high score.", None, 0.98, 0.9, "gpt-test"
        )

        graph = relations.graph_for_paper(source.id, top_k=1, sort="score")

        assert high_score is not None
        assert second_high_score is not None
        assert {edge.id for edge in graph.edges} == {
            manual.id,
            second_manual.id,
            locked.id,
            high_score.id,
        }
        assert second_high_score.id not in {edge.id for edge in graph.edges}


def test_upsert_ai_relation_returns_none_when_relation_is_locked(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2401.10007", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2401.10008", "Robot B", None, None, None)
        relations = RelationRepository(connection)
        relation = relations.create(
            source.id, target.id, "RELATED_TO", "Manual explanation.", None, "user"
        )
        relations.lock_relation(relation.id)

        result = relations.upsert_ai_relation(
            source.id, target.id, "EXTENDS", "AI explanation.", None, 0.8, 0.9, "gpt-test"
        )

        assert result is None
        stored = connection.execute(
            "SELECT relation_type, explanation, created_by FROM paper_relations WHERE id = ?",
            (relation.id,),
        ).fetchone()
        assert dict(stored) == {
            "relation_type": "RELATED_TO",
            "explanation": "Manual explanation.",
            "created_by": "user",
        }


def test_create_or_update_from_import_deduplicates_by_arxiv_id(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)

        first = papers.create_or_update_from_import(
            arxiv_id="2401.00001",
            title="First Title",
            papers_cool_url="https://papers.cool/arxiv/2401.00001",
            arxiv_url="https://arxiv.org/abs/2401.00001",
            pdf_url="https://arxiv.org/pdf/2401.00001",
        )
        second = papers.create_or_update_from_import(
            arxiv_id="2401.00001",
            title="Updated Title",
            papers_cool_url="https://papers.cool/arxiv/2401.00001",
            arxiv_url="https://arxiv.org/abs/2401.00001",
            pdf_url="https://arxiv.org/pdf/2401.00001",
        )

        assert second.id == first.id
        assert papers.get(first.id).title == "Updated Title"


def test_create_or_update_from_import_handles_duplicate_key_conflict(
    test_settings, monkeypatch
):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        first = papers.create_or_update_from_import(
            arxiv_id="2401.00004",
            title="First Title",
            papers_cool_url="https://papers.cool/arxiv/2401.00004",
            arxiv_url="https://arxiv.org/abs/2401.00004",
            pdf_url="https://arxiv.org/pdf/2401.00004",
        )

        monkeypatch.setattr(papers, "find_by_arxiv_id", lambda _: None)
        second = papers.create_or_update_from_import(
            arxiv_id="2401.00004",
            title="Updated After Conflict",
            papers_cool_url="https://papers.cool/arxiv/2401.00004",
            arxiv_url="https://arxiv.org/abs/2401.00004",
            pdf_url="https://arxiv.org/pdf/2401.00004",
        )

        assert second.id == first.id
        assert second.title == "Updated After Conflict"


def test_duplicate_import_preserves_existing_metadata_and_updates_last_read_at(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        first = papers.create_or_update_from_import(
            arxiv_id="2401.00006",
            title="Embodied Memory",
            papers_cool_url="https://papers.cool/arxiv/2401.00006",
            arxiv_url="https://arxiv.org/abs/2401.00006",
            pdf_url="https://arxiv.org/pdf/2401.00006",
        )

        second = papers.create_or_update_from_import(
            arxiv_id="2401.00006",
            title=None,
            papers_cool_url=None,
            arxiv_url=None,
            pdf_url=None,
        )

        assert second.id == first.id
        assert second.title == "Embodied Memory"
        assert second.papers_cool_url == "https://papers.cool/arxiv/2401.00006"
        assert second.arxiv_url == "https://arxiv.org/abs/2401.00006"
        assert second.pdf_url == "https://arxiv.org/pdf/2401.00006"
        assert second.last_read_at is not None


def test_create_or_update_from_import_updates_arxiv_metadata_fields(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)

        first = papers.create_or_update_from_import(
            arxiv_id="2606.29834",
            title="Robo-ValueRL",
            authors="Ada Lovelace, Grace Hopper",
            abstract="A robot value learning paper.",
            published_at="2026-06-30T17:59:59Z",
            categories="cs.RO, cs.AI",
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )

        second = papers.create_or_update_from_import(
            arxiv_id="2606.29834",
            title=None,
            authors=None,
            abstract=None,
            published_at=None,
            categories=None,
            papers_cool_url=None,
            arxiv_url=None,
            pdf_url=None,
        )

        assert second.id == first.id
        assert second.title == "Robo-ValueRL"
        assert second.authors == "Ada Lovelace, Grace Hopper"
        assert second.abstract == "A robot value learning paper."
        assert second.published_at == "2026-06-30T17:59:59Z"
        assert second.categories == "cs.RO, cs.AI"


def test_delete_many_removes_papers_by_id(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        first = papers.create_or_update_from_import(
            arxiv_id="2606.29834",
            title="Delete Me",
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )
        second = papers.create_or_update_from_import(
            arxiv_id="2606.29835",
            title="Keep Me",
            papers_cool_url="https://papers.cool/arxiv/2606.29835",
            arxiv_url="https://arxiv.org/abs/2606.29835",
            pdf_url="https://arxiv.org/pdf/2606.29835",
        )

        deleted_ids = papers.delete_many([first.id])

        assert deleted_ids == [first.id]
        assert papers.get(first.id) is None
        assert papers.get(second.id).id == second.id


def test_create_snapshot_note_relation_and_task(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2401.00002",
            title="Robot Paper",
            papers_cool_url="https://papers.cool/arxiv/2401.00002",
            arxiv_url="https://arxiv.org/abs/2401.00002",
            pdf_url="https://arxiv.org/pdf/2401.00002",
        )
        other = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2401.00003",
            title="Memory Paper",
            papers_cool_url="https://papers.cool/arxiv/2401.00003",
            arxiv_url="https://arxiv.org/abs/2401.00003",
            pdf_url="https://arxiv.org/pdf/2401.00003",
        )

        snapshot = SnapshotRepository(connection).create(
            paper_id=paper.id,
            source="papers.cool/Kimi",
            raw_html_path="papers/2401.00002/papers_cool.html",
            markdown_path="papers/2401.00002/interpretation.md",
            content_hash="abc123",
            page_url="https://papers.cool/arxiv/2401.00002",
            capture_status="captured",
            capture_error=None,
            created_by="collector",
        )
        note = NoteRepository(connection).create(
            paper_id=paper.id,
            raw_text="Could help failure recovery.",
            note_type="project",
            source_context="initial import",
        )
        relation = RelationRepository(connection).create(
            source_paper_id=paper.id,
            target_paper_id=other.id,
            relation_type="COMPLEMENTS",
            explanation="Memory module complements policy control.",
            evidence_text="Both discuss memory-guided manipulation.",
            created_by="manual",
        )
        task = ImportTaskRepository(connection).create("https://papers.cool/arxiv/2401.00002")
        updated = ImportTaskRepository(connection).update_status(
            task.id,
            status="completed",
            current_step="saved snapshot",
            paper_id=paper.id,
            arxiv_id="2401.00002",
            normalized_url="https://papers.cool/arxiv/2401.00002",
        )

        assert snapshot.paper_id == paper.id
        assert note.raw_text == "Could help failure recovery."
        assert relation.relation_type == "COMPLEMENTS"
        assert updated.status == "completed"


def test_update_status_preserves_omitted_metadata(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2401.00005",
            title="Task Paper",
            papers_cool_url="https://papers.cool/arxiv/2401.00005",
            arxiv_url="https://arxiv.org/abs/2401.00005",
            pdf_url="https://arxiv.org/pdf/2401.00005",
        )
        tasks = ImportTaskRepository(connection)
        task = tasks.create("https://papers.cool/arxiv/2401.00005")
        tasks.update_status(
            task.id,
            status="failed",
            current_step="download failed",
            error_message="Network error",
            paper_id=paper.id,
            arxiv_id="2401.00005",
            normalized_url="https://papers.cool/arxiv/2401.00005",
        )

        preserved = tasks.update_status(
            task.id,
            status="retrying",
            current_step="retry queued",
        )

        assert preserved.normalized_url == "https://papers.cool/arxiv/2401.00005"
        assert preserved.arxiv_id == "2401.00005"
        assert preserved.paper_id == paper.id
        assert preserved.error_message == "Network error"

        cleared = tasks.update_status(
            task.id,
            status="retrying",
            current_step="retry queued",
            error_message=None,
        )

        assert cleared.error_message is None
