import pytest

from paperweave.ai_relations import RelationDecision
from paperweave.db import connect, init_db
from paperweave.relation_analysis import RelationAnalysisService
from paperweave.relation_candidates import RelationCandidate
from paperweave.repositories import PaperRepository, RelationRepository, SnapshotRepository


class FakeJudge:
    model = "fake-model"

    def __init__(self, decision):
        self.decision = decision
        self.calls = []

    def judge(self, source, target):
        self.calls.append((source.paper_id, target.paper_id))
        return self.decision


class PerTargetJudge:
    model = "fake-model"

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    def judge(self, source, target):
        self.calls.append((source.paper_id, target.paper_id))
        outcome = self.outcomes[target.paper_id]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_relation_context_uses_structured_kimi_digest(test_settings):
    class RecordingJudge:
        model = "fake-model"

        def __init__(self):
            self.contexts = []

        def judge(self, source, target):
            self.contexts.append((source, target))
            return RelationDecision(
                True,
                "RELATED_TO",
                0.75,
                0.8,
                "Structured digest relation.",
                "Q6 and Q3 evidence.",
                problem_overlap=0.7,
                method_similarity=0.8,
                lineage_strength=0.6,
            )

    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.31001", "Source", None, None, None, abstract="source abstract"
        )
        target = papers.create_or_update_from_import(
            "2606.31002", "Target", None, None, None, abstract="target abstract"
        )
        for paper, label in [(source, "source"), (target, "target")]:
            relative_path = f"papers/{paper.id}/interpretation.md"
            path = test_settings.data_root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                f"## Q6: \u603b\u7ed3\u4e00\u4e0b\u8bba\u6587\u7684\u4e3b\u8981\u5185\u5bb9\n{label} summary\n\n"
                f"## Q3: \u8bba\u6587\u5982\u4f55\u89e3\u51b3\u8fd9\u4e2a\u95ee\u9898\uff1f\n{label} method\n",
                encoding="utf-8",
            )
            snapshots = SnapshotRepository(connection)
            snapshots.create(
                paper.id,
                "papers.cool/Kimi",
                None,
                relative_path,
                f"hash-{label}",
                f"https://papers.cool/arxiv/{paper.arxiv_id}",
                "captured",
                None,
                "collector",
            )
            newer_relative_path = f"papers/{paper.id}/newer-interpretation.md"
            newer_path = test_settings.data_root / newer_relative_path
            newer_path.write_text(
                f"## Q6: \u603b\u7ed3\u4e00\u4e0b\u8bba\u6587\u7684\u4e3b\u8981\u5185\u5bb9\nnewer {label} summary\n\n"
                f"## Q3: \u8bba\u6587\u5982\u4f55\u89e3\u51b3\u8fd9\u4e2a\u95ee\u9898\uff1f\nnewer {label} method\n",
                encoding="utf-8",
            )
            newer_snapshot = snapshots.create(
                paper.id,
                "other-source",
                None,
                newer_relative_path,
                f"newer-hash-{label}",
                f"https://example.com/{paper.arxiv_id}",
                "captured",
                None,
                "collector",
            )
            connection.execute(
                "UPDATE interpretation_snapshots SET captured_at = ? WHERE id = ?",
                ("9999-12-31T23:59:59+00:00", newer_snapshot.id),
            )
            connection.commit()
        judge = RecordingJudge()

        RelationAnalysisService(
            connection, test_settings.data_root, judge
        ).analyze_pair(source.id, target.id)

        source_context, target_context = judge.contexts[0]
        assert source_context.relation_digest["q6_summary"] == "source summary"
        assert source_context.relation_digest["q3_solution"] == "source method"
        assert target_context.relation_digest["q6_summary"] == "target summary"
        assert target_context.relation_digest["q3_solution"] == "target method"
        assert source_context.interpretation_excerpt is None


def test_analyze_pair_creates_ai_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20001", "Robot VLA", None, None, None, abstract="robot vla", categories="cs.RO")
        target = papers.create_or_update_from_import("2606.20002", "Robot Generalization", None, None, None, abstract="robot vla", categories="cs.RO")
        judge = FakeJudge(RelationDecision(True, "RELATED_TO", 0.9, 0.8, "Both study robot VLA.", "robot vla"))

        task = RelationAnalysisService(connection, test_settings.data_root, judge).analyze_pair(source.id, target.id)

        relations = RelationRepository(connection).graph_for_paper(source.id).edges
        assert task.status == "completed"
        assert relations[0].relation_type == "RELATED_TO"
        assert relations[0].ai_score == 0.9
        assert judge.calls == [(source.id, target.id)]
        result = connection.execute(
            "SELECT result_status FROM relation_analysis_results WHERE task_id = ?", (task.id,)
        ).fetchone()
        assert result["result_status"] == "created_relation"


def test_analyze_pair_persists_relevance_subscores_on_updated_ai_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.20050", "Robot VLA", None, None, None
        )
        target = papers.create_or_update_from_import(
            "2606.20051", "Robot Generalization", None, None, None
        )
        relations = RelationRepository(connection)
        existing = relations.upsert_ai_relation(
            source.id,
            target.id,
            "RELATED_TO",
            "Initial analysis.",
            None,
            0.5,
            0.7,
            "old-model",
        )
        assert existing is not None
        decision = RelationDecision(
            True,
            "BUILDS_ON",
            0.9,
            0.8,
            "Updated analysis.",
            "shared method",
            problem_overlap=0.7,
            method_similarity=0.8,
            lineage_strength=0.9,
        )

        RelationAnalysisService(
            connection, test_settings.data_root, FakeJudge(decision)
        ).analyze_pair(source.id, target.id)

        edge = relations.graph_for_paper(source.id).edges[0]
        assert edge.id == existing.id
        assert edge.problem_overlap == 0.7
        assert edge.method_similarity == 0.8
        assert edge.lineage_strength == 0.9


def test_analyze_pair_preserves_user_locked_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20003", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2606.20004", "Robot B", None, None, None)
        relations = RelationRepository(connection)
        manual = relations.create(source.id, target.id, "CONTRASTS_WITH", "Manual.", None, "user")
        relations.lock_relation(manual.id)
        judge = FakeJudge(RelationDecision(True, "RELATED_TO", 0.95, 0.8, "AI disagrees.", "evidence"))

        RelationAnalysisService(connection, test_settings.data_root, judge).analyze_pair(source.id, target.id, force=True)

        graph = RelationRepository(connection).graph_for_paper(source.id)
        assert graph.edges[0].relation_type == "CONTRASTS_WITH"
        result = connection.execute("SELECT * FROM relation_analysis_results").fetchone()
        assert result["result_status"] == "suggested_for_locked_relation"


def test_analyze_topk_persists_candidate_failure_and_continues(
    test_settings, monkeypatch
):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20010", "Robot", None, None, None)
        failed = papers.create_or_update_from_import("2606.20011", "Robot failed", None, None, None)
        created = papers.create_or_update_from_import("2606.20012", "Robot created", None, None, None)
        monkeypatch.setattr(
            "paperweave.relation_analysis.select_relation_candidates",
            lambda *_args, **_kwargs: [
                RelationCandidate(failed.id, 0.9, ["title"]),
                RelationCandidate(created.id, 0.8, ["title"]),
            ],
        )
        judge = PerTargetJudge(
            {
                failed.id: RuntimeError("judge unavailable"),
                created.id: RelationDecision(
                    True, "RELATED_TO", 0.9, 0.8, "Created relation.", "evidence"
                ),
            }
        )

        task = RelationAnalysisService(
            connection, test_settings.data_root, judge
        ).analyze_paper_topk(source.id, 2, force=True)

        results = connection.execute(
            "SELECT target_paper_id, result_status FROM relation_analysis_results ORDER BY created_at, id"
        ).fetchall()
        assert task.status == "completed"
        assert [(row["target_paper_id"], row["result_status"]) for row in results] == [
            (failed.id, "failed"),
            (created.id, "created_relation"),
        ]
        assert [edge.target for edge in RelationRepository(connection).graph_for_paper(source.id).edges] == [created.id]


def test_analyze_pair_persists_failed_result_when_judge_raises(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20020", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2606.20021", "Robot B", None, None, None)
        judge = PerTargetJudge({target.id: RuntimeError("bad response")})

        task = RelationAnalysisService(
            connection, test_settings.data_root, judge
        ).analyze_pair(source.id, target.id, force=True)

        result = connection.execute(
            "SELECT * FROM relation_analysis_results WHERE task_id = ?", (task.id,)
        ).fetchone()
        assert task.status == "failed"
        assert result["target_paper_id"] == target.id
        assert result["result_status"] == "failed"
        assert "bad response" in result["explanation"]


def test_analyze_topk_marks_task_failed_when_every_candidate_fails(
    test_settings, monkeypatch
):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20025", "Robot", None, None, None)
        target = papers.create_or_update_from_import("2606.20026", "Robot failed", None, None, None)
        monkeypatch.setattr(
            "paperweave.relation_analysis.select_relation_candidates",
            lambda *_args, **_kwargs: [RelationCandidate(target.id, 0.9, ["title"])],
        )

        task = RelationAnalysisService(
            connection,
            test_settings.data_root,
            PerTargetJudge({target.id: RuntimeError("judge unavailable")}),
        ).analyze_paper_topk(source.id, 1, force=True)

        assert task.status == "failed"
        assert task.current_step == "all candidate analyses failed"
        assert connection.execute(
            "SELECT result_status FROM relation_analysis_results WHERE task_id = ?",
            (task.id,),
        ).fetchone()["result_status"] == "failed"


def test_negative_reanalysis_deactivates_only_unlocked_ai_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20030", "Robot A", None, None, None)
        ai_target = papers.create_or_update_from_import("2606.20031", "Robot B", None, None, None)
        manual_target = papers.create_or_update_from_import("2606.20032", "Robot C", None, None, None)
        locked_target = papers.create_or_update_from_import("2606.20033", "Robot D", None, None, None)
        relations = RelationRepository(connection)
        ai_relation = relations.upsert_ai_relation(
            source.id, ai_target.id, "RELATED_TO", "Old AI.", None, 0.8, 0.8, "old-model"
        )
        manual_relation = relations.create(
            source.id, manual_target.id, "RELATED_TO", "Manual.", None, "manual"
        )
        locked_relation = relations.upsert_ai_relation(
            source.id, locked_target.id, "RELATED_TO", "Locked AI.", None, 0.8, 0.8, "old-model"
        )
        assert ai_relation is not None
        assert locked_relation is not None
        relations.lock_relation(locked_relation.id)
        negative = RelationDecision(False, "RELATED_TO", 0.1, 0.9, "No relation.", None)

        task = RelationAnalysisService(
            connection, test_settings.data_root, FakeJudge(negative)
        ).analyze_pair(source.id, ai_target.id)

        stored = {
            row["id"]: row
            for row in connection.execute("SELECT id, is_deleted FROM paper_relations")
        }
        result = connection.execute(
            "SELECT result_status FROM relation_analysis_results WHERE task_id = ?", (task.id,)
        ).fetchone()
        assert task.status == "completed"
        assert stored[ai_relation.id]["is_deleted"] == 1
        assert stored[manual_relation.id]["is_deleted"] == 0
        assert stored[locked_relation.id]["is_deleted"] == 0
        assert result["result_status"] == "skipped_low_score"


@pytest.mark.parametrize("protected_kind", ["manual", "locked_ai"])
def test_negative_reanalysis_suggests_when_protected_relation_remains(
    test_settings, protected_kind
):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.20034", "Robot A", None, None, None
        )
        target = papers.create_or_update_from_import(
            "2606.20035", "Robot B", None, None, None
        )
        relations = RelationRepository(connection)
        unlocked_ai = relations.upsert_ai_relation(
            source.id,
            target.id,
            "RELATED_TO",
            "Old AI.",
            None,
            0.8,
            0.8,
            "old-model",
        )
        assert unlocked_ai is not None
        if protected_kind == "manual":
            protected = relations.create(
                source.id,
                target.id,
                "CONTRASTS_WITH",
                "Manual relation.",
                None,
                "manual",
            )
        else:
            protected = relations.lock_relation(unlocked_ai.id)

        negative = RelationDecision(
            False, "RELATED_TO", 0.1, 0.9, "No relation remains.", None
        )
        task = RelationAnalysisService(
            connection, test_settings.data_root, FakeJudge(negative)
        ).analyze_pair(source.id, target.id)

        active = relations.active_for_pair(source.id, target.id)
        result = connection.execute(
            "SELECT result_status FROM relation_analysis_results WHERE task_id = ?",
            (task.id,),
        ).fetchone()
        assert [relation.id for relation in active] == [protected.id]
        assert result["result_status"] == "suggested_for_locked_relation"


def test_force_replaces_unlocked_ai_relation_but_never_manual_relation(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.20040", "Robot A", None, None, None)
        ai_target = papers.create_or_update_from_import("2606.20041", "Robot B", None, None, None)
        manual_target = papers.create_or_update_from_import("2606.20042", "Robot C", None, None, None)
        relations = RelationRepository(connection)
        old_ai = relations.upsert_ai_relation(
            source.id, ai_target.id, "RELATED_TO", "Old AI.", None, 0.4, 0.5, "old-model"
        )
        manual = relations.create(
            source.id, manual_target.id, "CONTRASTS_WITH", "Manual.", None, "manual"
        )
        update = RelationDecision(True, "BUILDS_ON", 0.8, 0.8, "Updated in place.", None)
        replacement = RelationDecision(
            True, "USES_METHOD", 0.9, 0.9, "Replacement.", None
        )
        judge = FakeJudge(update)

        service = RelationAnalysisService(connection, test_settings.data_root, judge)
        service.analyze_pair(source.id, ai_target.id, force=False)
        updated = connection.execute(
            "SELECT relation_type, is_deleted FROM paper_relations WHERE id = ?", (old_ai.id,)
        ).fetchone()
        assert updated["relation_type"] == "BUILDS_ON"
        assert updated["is_deleted"] == 0

        judge.decision = replacement
        service.analyze_pair(source.id, ai_target.id, force=True)
        service.analyze_pair(source.id, manual_target.id, force=True)
        active = connection.execute(
            "SELECT * FROM paper_relations WHERE is_deleted = 0 ORDER BY created_at, id"
        ).fetchall()
        replaced = connection.execute(
            "SELECT is_deleted FROM paper_relations WHERE id = ?", (old_ai.id,)
        ).fetchone()
        assert replaced["is_deleted"] == 1
        assert not any(row["id"] == old_ai.id for row in active)
        assert any(
            row["id"] != old_ai.id
            and row["relation_type"] == "USES_METHOD"
            and {row["source_paper_id"], row["target_paper_id"]}
            == {source.id, ai_target.id}
            for row in active
        )
        assert any(row["id"] == manual.id and row["relation_type"] == "CONTRASTS_WITH" for row in active)
        assert len([row for row in active if {row["source_paper_id"], row["target_paper_id"]} == {source.id, manual_target.id}]) == 1
        statuses = [
            row["result_status"]
            for row in connection.execute(
                """
                SELECT result_status FROM relation_analysis_results
                WHERE target_paper_id = ? ORDER BY created_at, id
                """,
                (ai_target.id,),
            )
        ]
        assert statuses == ["updated_relation", "updated_relation"]
        protected_result = connection.execute(
            """
            SELECT result_status FROM relation_analysis_results
            WHERE target_paper_id = ? ORDER BY created_at DESC, id DESC LIMIT 1
            """,
            (manual_target.id,),
        ).fetchone()
        assert protected_result["result_status"] == "suggested_for_locked_relation"


def test_analyze_new_paper_topk_does_not_reanalyze_old_old_pairs(
    test_settings, monkeypatch
):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        old_a = papers.create_or_update_from_import("2606.34001", "Old A", None, None, None)
        old_b = papers.create_or_update_from_import("2606.34002", "Old B", None, None, None)
        new_paper = papers.create_or_update_from_import("2606.34003", "New", None, None, None)
        RelationRepository(connection).upsert_ai_relation(
            old_a.id,
            old_b.id,
            "RELATED_TO",
            "Stable old relation.",
            None,
            0.9,
            0.9,
            "old-model",
        )
        monkeypatch.setattr(
            "paperweave.relation_analysis.select_relation_candidates",
            lambda *_args, **_kwargs: [
                RelationCandidate(old_a.id, 0.9, ["title"]),
                RelationCandidate(old_b.id, 0.8, ["graph"]),
            ],
        )
        judge = FakeJudge(
            RelationDecision(True, "RELATED_TO", 0.7, 0.8, "New relation.", None)
        )

        RelationAnalysisService(
            connection, test_settings.data_root, judge
        ).analyze_paper_topk(new_paper.id, 2)

        assert judge.calls == [(new_paper.id, old_a.id), (new_paper.id, old_b.id)]
        old_old_count = connection.execute(
            """
            SELECT COUNT(*) FROM paper_relations
            WHERE ((source_paper_id = ? AND target_paper_id = ?)
               OR (source_paper_id = ? AND target_paper_id = ?))
              AND is_deleted = 0
            """,
            (old_a.id, old_b.id, old_b.id, old_a.id),
        ).fetchone()[0]
        assert old_old_count == 1
