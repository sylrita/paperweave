import pytest
from fastapi.testclient import TestClient

from paperweave.api import create_app
from paperweave.config import Settings
from paperweave.db import connect, init_db
from paperweave.metadata import ArxivMetadata, NullMetadataClient
from paperweave.importer import CaptureResult
from paperweave.repositories import (
    NoteRepository,
    PaperRepository,
    RelationRepository,
    SettingRepository,
    SnapshotRepository,
)


class ApiMetadataClient:
    def __init__(self) -> None:
        self.ids: list[str] = []

    def fetch(self, arxiv_id: str) -> ArxivMetadata:
        self.ids.append(arxiv_id)
        return ArxivMetadata(
            title="STEAM",
            authors="Zhihao Liu, Qiuyi Gu",
            abstract="A robot learning paper.",
            published_at="2026-06-29T06:19:35Z",
            categories="cs.RO",
        )


class ApiCollector:
    def __init__(self, result: CaptureResult | None = None) -> None:
        self.urls: list[str] = []
        self.result = result or CaptureResult(
            ok=True,
            html="<html>Kimi</html>",
            markdown="## Fresh Kimi\n\nUpdated interpretation",
            error_message=None,
            resolved_url="https://papers.cool/arxiv/2606.29834",
        )

    def capture(self, url: str) -> CaptureResult:
        self.urls.append(url)
        return self.result


class ApiRelationJudge:
    model = "fake-model"

    def judge(self, source, target):
        from paperweave.ai_relations import RelationDecision

        return RelationDecision(True, "RELATED_TO", 0.88, 0.77, "Both discuss robot VLA.", "robot VLA")


class RecordingApiRelationJudge(ApiRelationJudge):
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def judge(self, source, target):
        self.calls.append((source.paper_id, target.paper_id))
        return super().judge(source, target)


class RecordingOllamaJudge(ApiRelationJudge):
    configs: list[tuple[str, str]] = []
    models: list[str] = []

    def __init__(self, base_url: str, model: str, **_kwargs) -> None:
        self.base_url = base_url
        self.model = model
        self.configs.append((base_url, model))
        self.models.append(model)


def test_health_returns_status_and_database_path(test_client: TestClient):
    response = test_client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"].endswith("paperweave.sqlite3")
    assert response.json()["data_root"].endswith("data")


def test_serves_built_frontend_when_dist_index_exists(test_settings: Settings, tmp_path):
    frontend_dist = tmp_path / "dist"
    frontend_dist.mkdir()
    (frontend_dist / "index.html").write_text("<!doctype html><title>PaperWeave</title>", encoding="utf-8")
    client = TestClient(
        create_app(
            Settings(
                data_root=test_settings.data_root,
                database_path=test_settings.database_path,
                host=test_settings.host,
                port=test_settings.port,
                frontend_dist_path=frontend_dist,
            ),
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
        )
    )

    response = client.get("/")

    assert response.status_code == 200
    assert "PaperWeave" in response.text
    assert client.get("/api/health").status_code == 200


def test_import_endpoint_creates_paper_record(test_client: TestClient):
    response = test_client.post("/api/imports", json={"input_text": "2401.00007"})

    assert response.status_code == 200
    body = response.json()
    assert body["paper"]["arxiv_id"] == "2401.00007"
    assert body["status"] in {"completed", "needs_manual_interpretation"}


def test_import_succeeds_with_malformed_ai_relation_top_k(test_client, test_settings):
    with connect(test_settings.database_path) as connection:
        SettingRepository(connection).set("ai_relation_top_k", "malformed")

    response = test_client.post("/api/imports", json={"input_text": "2401.00007"})

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_analyze_paper_relations_endpoint_creates_relation(test_settings):
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
            relation_judge=ApiRelationJudge(),
        )
    )
    first = client.post("/api/imports", json={"input_text": "2606.30001"}).json()["paper"]
    client.post("/api/imports", json={"input_text": "2606.30002"})

    response = client.post(f"/api/papers/{first['id']}/relations/analyze", json={"top_k": 5, "force": True})

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    detail = client.get(f"/api/papers/{first['id']}").json()
    assert detail["relations"][0]["ai_score"] == 0.88


def test_force_topk_reanalyzes_existing_and_new_relation_pairs(test_settings):
    judge = RecordingApiRelationJudge()
    client = TestClient(create_app(test_settings, relation_judge=judge))
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.30101", "Robot Policy", None, None, None
        )
        existing_target = papers.create_or_update_from_import(
            "2606.30102", "Robot Policy Existing", None, None, None
        )
        new_target = papers.create_or_update_from_import(
            "2606.30103", "Robot Policy Novel", None, None, None
        )
        old_relation = RelationRepository(connection).upsert_ai_relation(
            source.id,
            existing_target.id,
            "RELATED_TO",
            "Old model decision.",
            None,
            0.4,
            0.5,
            "old-model",
        )
        assert old_relation is not None

    response = client.post(
        f"/api/papers/{source.id}/relations/analyze",
        json={"top_k": 2, "force": True},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert {result["target_paper_id"] for result in response.json()["results"]} == {
        existing_target.id,
        new_target.id,
    }
    assert set(judge.calls) == {
        (source.id, existing_target.id),
        (source.id, new_target.id),
    }
    with connect(test_settings.database_path) as connection:
        replaced = connection.execute(
            "SELECT is_deleted FROM paper_relations WHERE id = ?",
            (old_relation.id,),
        ).fetchone()
        active_for_existing_pair = RelationRepository(connection).active_for_pair(
            source.id, existing_target.id
        )
    assert replaced["is_deleted"] == 1
    assert len(active_for_existing_pair) == 1
    assert active_for_existing_pair[0].id != old_relation.id


def test_analyze_endpoint_uses_ollama_without_api_key(test_settings, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("paperweave.api.OllamaRelationJudge", RecordingOllamaJudge)
    RecordingOllamaJudge.configs = []
    RecordingOllamaJudge.models = []
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
        )
    )
    imported = client.post("/api/imports", json={"input_text": "2606.30003"}).json()["paper"]

    response = client.post(f"/api/papers/{imported['id']}/relations/analyze", json={"top_k": 5})

    assert response.status_code == 200
    assert RecordingOllamaJudge.configs == [("http://127.0.0.1:11434", "qwen3:14b")]


def test_analyze_endpoint_reports_judge_initialization_error(test_settings, monkeypatch):
    def failing_judge(*_args, **_kwargs):
        raise RuntimeError("model client unavailable")

    monkeypatch.setattr("paperweave.api.OllamaRelationJudge", failing_judge)
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
        )
    )
    imported = client.post("/api/imports", json={"input_text": "2606.30004"}).json()["paper"]

    response = client.post(f"/api/papers/{imported['id']}/relations/analyze", json={"top_k": 5})

    assert response.status_code == 400
    assert "model client unavailable" in response.text


def test_manual_analysis_uses_persisted_model_override(test_settings, monkeypatch):
    monkeypatch.setattr("paperweave.api.OllamaRelationJudge", RecordingOllamaJudge)
    RecordingOllamaJudge.configs = []
    RecordingOllamaJudge.models = []
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
        )
    )
    client.patch("/api/settings/ai-relations", json={"model": "qwen3-persisted"})
    with connect(test_settings.database_path) as connection:
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.30010", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2606.30011", "Robot B", None, None, None)

    response = client.post(
        "/api/relations/analyze-pair",
        json={
            "source_paper_id": source.id,
            "target_paper_id": target.id,
            "force": True,
        },
    )

    assert response.status_code == 200
    assert RecordingOllamaJudge.models == ["qwen3-persisted"]


def test_auto_analysis_uses_persisted_model_override(test_settings, monkeypatch):
    monkeypatch.setenv("PAPERWEAVE_AI_RELATIONS_ENABLED", "true")
    monkeypatch.setattr("paperweave.api.OllamaRelationJudge", RecordingOllamaJudge)
    RecordingOllamaJudge.configs = []
    RecordingOllamaJudge.models = []
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=ApiCollector(),
        )
    )
    client.patch(
        "/api/settings/ai-relations",
        json={
            "enabled": True,
            "auto_analyze_on_import": True,
            "model": "qwen3-auto-persisted",
        },
    )

    client.post("/api/imports", json={"input_text": "2606.30020"})
    response = client.post("/api/imports", json={"input_text": "2606.30021"})

    assert response.status_code == 200
    assert RecordingOllamaJudge.models
    assert set(RecordingOllamaJudge.models) == {"qwen3-auto-persisted"}


def test_locked_relation_suggestion_is_returned_with_task_results(test_settings):
    client = TestClient(create_app(test_settings, relation_judge=ApiRelationJudge()))
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.30030", "Robot A", None, None, None)
        target = papers.create_or_update_from_import("2606.30031", "Robot B", None, None, None)
        RelationRepository(connection).create(
            source.id, target.id, "CONTRASTS_WITH", "Manual relation.", None, "manual"
        )

    response = client.post(
        "/api/relations/analyze-pair",
        json={
            "source_paper_id": source.id,
            "target_paper_id": target.id,
            "force": True,
        },
    )

    assert response.status_code == 200
    task = response.json()
    assert task["results"][0]["result_status"] == "suggested_for_locked_relation"
    assert task["results"][0]["explanation"] == "Both discuss robot VLA."
    status = client.get(f"/api/relation-analysis-tasks/{task['id']}")
    assert status.json()["results"] == task["results"]


def test_manual_interpretation_note_and_relation_endpoints(test_client: TestClient):
    imported = test_client.post("/api/imports", json={"input_text": "2401.00008"}).json()
    other = test_client.post("/api/imports", json={"input_text": "2401.00009"}).json()
    paper_id = imported["paper"]["id"]

    snapshot_response = test_client.post(
        f"/api/papers/{paper_id}/interpretation",
        json={"page_url": "https://papers.cool/arxiv/2401.00008", "markdown": "Manual Kimi interpretation"},
    )
    note_response = test_client.post(
        f"/api/papers/{paper_id}/notes",
        json={"raw_text": "Useful for bin picking.", "note_type": "project", "source_context": "detail page"},
    )
    relation_response = test_client.post(
        "/api/relations",
        json={
            "source_paper_id": paper_id,
            "target_paper_id": other["paper"]["id"],
            "relation_type": "RELATED_TO",
            "explanation": "Both target manipulation.",
            "evidence_text": "Manipulation benchmark overlap.",
        },
    )
    detail_response = test_client.get(f"/api/papers/{paper_id}")

    assert snapshot_response.status_code == 200
    assert note_response.json()["raw_text"] == "Useful for bin picking."
    assert relation_response.json()["relation_type"] == "RELATED_TO"
    assert detail_response.json()["notes"][0]["raw_text"] == "Useful for bin picking."
    manual_snapshots = [
        snapshot for snapshot in detail_response.json()["snapshots"]
        if snapshot["created_by"] == "manual"
    ]
    assert manual_snapshots
    assert manual_snapshots[0]["markdown"] == "Manual Kimi interpretation"


def test_paper_search_matches_note_and_interpretation(test_client: TestClient):
    imported = test_client.post("/api/imports", json={"input_text": "2401.00010"}).json()
    paper_id = imported["paper"]["id"]
    test_client.post(
        f"/api/papers/{paper_id}/interpretation",
        json={"page_url": "https://papers.cool/arxiv/2401.00010", "markdown": "retrieval memory agent"},
    )
    test_client.post(
        f"/api/papers/{paper_id}/notes",
        json={"raw_text": "Check failure recovery.", "note_type": "idea", "source_context": None},
    )

    by_interpretation = test_client.get("/api/papers", params={"q": "retrieval"}).json()
    by_note = test_client.get("/api/papers", params={"q": "failure"}).json()

    assert by_interpretation["items"][0]["id"] == paper_id
    assert by_note["items"][0]["id"] == paper_id


def test_list_papers_backfills_missing_arxiv_metadata(test_settings):
    metadata_client = ApiMetadataClient()
    client = TestClient(create_app(test_settings, metadata_client=metadata_client))
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2606.29834",
            title=None,
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )

    response = client.get("/api/papers")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert metadata_client.ids == ["2606.29834"]
    assert item["id"] == paper.id
    assert item["title"] == "STEAM"
    assert item["authors"] == "Zhihao Liu, Qiuyi Gu"


def test_recapture_endpoint_saves_new_snapshot_without_removing_old_one(test_settings):
    collector = ApiCollector()
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=collector,
        )
    )
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2606.29834",
            title="STEAM",
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )
        old_snapshot = SnapshotRepository(connection).create(
            paper_id=paper.id,
            source="papers.cool/Kimi",
            raw_html_path=None,
            markdown_path="papers/old.md",
            content_hash="old",
            page_url="https://papers.cool/arxiv/2606.29834",
            capture_status="captured",
            capture_error=None,
            created_by="manual",
        )

    response = client.post(f"/api/papers/{paper.id}/recapture")

    assert response.status_code == 200
    body = response.json()
    assert collector.urls == ["https://papers.cool/arxiv/2606.29834"]
    assert body["paper"]["import_status"] == "captured"
    assert body["snapshot"]["created_by"] == "collector"
    assert body["snapshot"]["markdown"] == "## Fresh Kimi\n\nUpdated interpretation"
    with connect(test_settings.database_path) as connection:
        snapshots = SnapshotRepository(connection).list_for_paper(paper.id)
    assert [snapshot.id for snapshot in snapshots][0] == old_snapshot.id
    assert len(snapshots) == 2


def test_recapture_endpoint_preserves_existing_snapshot_when_capture_fails(test_settings):
    collector = ApiCollector(
        CaptureResult(
            ok=False,
            html=None,
            markdown=None,
            error_message="papers.cool unavailable",
            resolved_url="https://papers.cool/arxiv/2606.29834",
        )
    )
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=collector,
        )
    )
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2606.29834",
            title="STEAM",
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )
        PaperRepository(connection).update_import_status(paper.id, "captured")
        SnapshotRepository(connection).create(
            paper_id=paper.id,
            source="papers.cool/Kimi",
            raw_html_path=None,
            markdown_path="papers/old.md",
            content_hash="old",
            page_url="https://papers.cool/arxiv/2606.29834",
            capture_status="captured",
            capture_error=None,
            created_by="manual",
        )

    response = client.post(f"/api/papers/{paper.id}/recapture")

    assert response.status_code == 502
    assert "papers.cool unavailable" in response.text
    with connect(test_settings.database_path) as connection:
        paper_after = PaperRepository(connection).get(paper.id)
        snapshots = SnapshotRepository(connection).list_for_paper(paper.id)
    assert paper_after.import_status == "captured"
    assert len(snapshots) == 1


def test_recapture_endpoint_marks_empty_paper_manual_when_capture_fails(test_settings):
    collector = ApiCollector(
        CaptureResult(
            ok=False,
            html=None,
            markdown=None,
            error_message="papers.cool unavailable",
            resolved_url="https://papers.cool/arxiv/2606.29834",
        )
    )
    client = TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=collector,
        )
    )
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        paper = PaperRepository(connection).create_or_update_from_import(
            arxiv_id="2606.29834",
            title="STEAM",
            papers_cool_url="https://papers.cool/arxiv/2606.29834",
            arxiv_url="https://arxiv.org/abs/2606.29834",
            pdf_url="https://arxiv.org/pdf/2606.29834",
        )

    response = client.post(f"/api/papers/{paper.id}/recapture")

    assert response.status_code == 502
    with connect(test_settings.database_path) as connection:
        paper_after = PaperRepository(connection).get(paper.id)
        snapshots = SnapshotRepository(connection).list_for_paper(paper.id)
    assert paper_after.import_status == "needs_manual_interpretation"
    assert snapshots == []


def test_recapture_auto_analysis_targets_only_current_paper(test_settings, monkeypatch):
    from paperweave.ai_relations import RelationDecision

    class RecordingJudge:
        model = "fake-model"
        calls = []

        def judge(self, source, target):
            self.__class__.calls.append((source.paper_id, target.paper_id))
            return RelationDecision(True, "RELATED_TO", 0.7, 0.8, "Relation.", None)

    from dataclasses import replace

    monkeypatch.setenv("PAPERWEAVE_AI_RELATIONS_ENABLED", "true")
    monkeypatch.setattr(
        "paperweave.api.OllamaRelationJudge", lambda *_args, **_kwargs: RecordingJudge()
    )
    app_settings = replace(
        test_settings,
        ai_relations_enabled=True,
    )
    collector = ApiCollector()
    app = create_app(
        app_settings,
        metadata_client=ApiMetadataClient(),
        collector=collector,
    )
    client = TestClient(app)
    client.patch("/api/settings/ai-relations", json={"auto_analyze_on_import": False})
    second = client.post("/api/imports", json={"input_text": "2606.34102"}).json()
    client.post("/api/imports", json={"input_text": "2606.34101"})
    current_id = second["paper"]["id"]
    RecordingJudge.calls = []
    client.patch("/api/settings/ai-relations", json={"auto_analyze_on_import": True})

    response = client.post(f"/api/papers/{current_id}/recapture")

    assert response.status_code == 200
    assert collector.urls[-1] == "https://papers.cool/arxiv/2606.34102"
    assert RecordingJudge.calls
    assert all(call[0] == current_id for call in RecordingJudge.calls)


def test_delete_papers_endpoint_removes_selected_papers_and_files(test_settings):
    client = TestClient(create_app(test_settings, metadata_client=NullMetadataClient()))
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
        NoteRepository(connection).create(first.id, "remove note", "idea", None)
        snapshot_dir = test_settings.data_root / "papers" / first.id
        snapshot_dir.mkdir(parents=True)
        markdown_path = snapshot_dir / "interpretation.md"
        markdown_path.write_text("old", encoding="utf-8")
        legacy_path = test_settings.data_root / "papers" / "legacy.md"
        legacy_path.write_text("legacy", encoding="utf-8")
        SnapshotRepository(connection).create(
            paper_id=first.id,
            source="papers.cool/Kimi",
            raw_html_path=str(legacy_path.relative_to(test_settings.data_root)),
            markdown_path=str(markdown_path.relative_to(test_settings.data_root)),
            content_hash="old",
            page_url="https://papers.cool/arxiv/2606.29834",
            capture_status="captured",
            capture_error=None,
            created_by="manual",
        )

    response = client.request("DELETE", "/api/papers", json={"paper_ids": [first.id]})

    assert response.status_code == 200
    assert response.json() == {"deleted_ids": [first.id], "deleted_count": 1}
    with connect(test_settings.database_path) as connection:
        assert PaperRepository(connection).get(first.id) is None
        assert PaperRepository(connection).get(second.id).id == second.id
    assert not snapshot_dir.exists()
    assert not legacy_path.exists()


def test_duplicate_scan_groups_matching_normalized_titles(test_settings):
    client = TestClient(create_app(test_settings, metadata_client=NullMetadataClient()))
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        first = papers.create_or_update_from_import(
            arxiv_id=None,
            title="  Robot Skill Mining  ",
            papers_cool_url="https://papers.cool/arxiv/one",
            arxiv_url=None,
            pdf_url="https://arxiv.org/pdf/one",
        )
        second = papers.create_or_update_from_import(
            arxiv_id=None,
            title="robot skill mining",
            papers_cool_url="https://papers.cool/arxiv/two",
            arxiv_url=None,
            pdf_url="https://arxiv.org/pdf/two",
        )

    response = client.get("/api/papers/duplicates")

    assert response.status_code == 200
    groups = response.json()["groups"]
    assert groups == [
        {
            "key": "title:robot skill mining",
            "reason": "normalized_title",
            "papers": [
                {"id": first.id, "title": "  Robot Skill Mining  ", "arxiv_id": None},
                {"id": second.id, "title": "robot skill mining", "arxiv_id": None},
            ],
        }
    ]


def test_recent_notes_endpoint_returns_latest_notes(test_client: TestClient):
    first = test_client.post("/api/imports", json={"input_text": "2401.00021"}).json()
    second = test_client.post("/api/imports", json={"input_text": "2401.00022"}).json()
    test_client.post(
        f"/api/papers/{first['paper']['id']}/notes",
        json={"raw_text": "Older idea", "note_type": "idea", "source_context": "detail page"},
    )
    test_client.post(
        f"/api/papers/{second['paper']['id']}/notes",
        json={"raw_text": "Latest failure note", "note_type": "idea", "source_context": "detail page"},
    )

    response = test_client.get("/api/notes/recent")

    assert response.status_code == 200
    assert response.json()["items"][0]["raw_text"] == "Latest failure note"


def test_relation_patch_allows_null_evidence_and_delete_hides_from_paper_detail(
    test_client: TestClient,
):
    source = test_client.post("/api/imports", json={"input_text": "2401.00011"}).json()
    target = test_client.post("/api/imports", json={"input_text": "2401.00012"}).json()
    relation = test_client.post(
        "/api/relations",
        json={
            "source_paper_id": source["paper"]["id"],
            "target_paper_id": target["paper"]["id"],
            "relation_type": "RELATED_TO",
            "explanation": "Shares a benchmark.",
            "evidence_text": "Benchmark results overlap.",
        },
    ).json()

    patch_response = test_client.patch(
        f"/api/relations/{relation['id']}", json={"evidence_text": None}
    )
    delete_response = test_client.delete(f"/api/relations/{relation['id']}")
    detail_response = test_client.get(f"/api/papers/{source['paper']['id']}")

    assert patch_response.status_code == 200
    assert patch_response.json()["evidence_text"] is None
    assert delete_response.status_code == 200
    assert detail_response.json()["relations"] == []


def test_relation_patch_locks_ai_relation_against_future_ai_overwrite(
    test_client: TestClient, test_settings
):
    source = test_client.post("/api/imports", json={"input_text": "2401.00031"}).json()
    target = test_client.post("/api/imports", json={"input_text": "2401.00032"}).json()
    with connect(test_settings.database_path) as connection:
        relation = RelationRepository(connection).upsert_ai_relation(
            source["paper"]["id"],
            target["paper"]["id"],
            "RELATED_TO",
            "AI explanation.",
            "AI evidence.",
            0.8,
            0.9,
            "gpt-test",
        )

    response = test_client.patch(
        f"/api/relations/{relation.id}", json={"explanation": "User explanation."}
    )

    assert response.status_code == 200
    assert response.json()["user_locked"] is True
    assert response.json()["generation_status"] == "manual"
    with connect(test_settings.database_path) as connection:
        overwrite = RelationRepository(connection).upsert_ai_relation(
            source["paper"]["id"],
            target["paper"]["id"],
            "EXTENDS",
            "Overwritten AI explanation.",
            None,
            0.7,
            0.8,
            "gpt-next",
        )
        stored = connection.execute(
            "SELECT explanation FROM paper_relations WHERE id = ?", (relation.id,)
        ).fetchone()

    assert overwrite is None
    assert stored["explanation"] == "User explanation."


@pytest.mark.parametrize("field", ["relation_type", "explanation"])
def test_relation_patch_rejects_null_required_fields(
    test_client: TestClient, test_settings, field: str
):
    source = test_client.post("/api/imports", json={"input_text": "2401.00013"}).json()
    target = test_client.post("/api/imports", json={"input_text": "2401.00014"}).json()
    relation = test_client.post(
        "/api/relations",
        json={
            "source_paper_id": source["paper"]["id"],
            "target_paper_id": target["paper"]["id"],
            "relation_type": "RELATED_TO",
            "explanation": "Shares a benchmark.",
        },
    ).json()

    client_without_server_exceptions = TestClient(
        create_app(test_settings, metadata_client=NullMetadataClient()),
        raise_server_exceptions=False,
    )
    response = client_without_server_exceptions.patch(
        f"/api/relations/{relation['id']}", json={field: None}
    )

    assert response.status_code == 422


def test_paper_graph_endpoint_returns_one_hop_nodes_edges_and_counts(test_client: TestClient):
    source = test_client.post("/api/imports", json={"input_text": "2401.00101"}).json()
    target = test_client.post("/api/imports", json={"input_text": "2401.00102"}).json()
    unrelated = test_client.post("/api/imports", json={"input_text": "2401.00103"}).json()
    relation = test_client.post(
        "/api/relations",
        json={
            "source_paper_id": source["paper"]["id"],
            "target_paper_id": target["paper"]["id"],
            "relation_type": "RELATED_TO",
            "explanation": "Shares a benchmark.",
            "evidence_text": "Benchmark overlap.",
        },
    ).json()

    response = test_client.get(f"/api/papers/{source['paper']['id']}/graph")

    assert response.status_code == 200
    body = response.json()
    assert body["center_paper_id"] == source["paper"]["id"]
    assert body["graph_scope"] == "local_1hop"
    assert body["relation_counts"] == {"RELATED_TO": 1}
    assert {node["paper_id"] for node in body["nodes"]} == {
        source["paper"]["id"],
        target["paper"]["id"],
    }
    assert unrelated["paper"]["id"] not in {node["paper_id"] for node in body["nodes"]}
    center = next(node for node in body["nodes"] if node["is_center"])
    assert center["paper_id"] == source["paper"]["id"]
    assert center["degree"] == 1
    assert body["edges"] == [
        {
            "id": relation["id"],
            "source": source["paper"]["id"],
            "target": target["paper"]["id"],
            "relation_type": "RELATED_TO",
            "explanation": "Shares a benchmark.",
            "evidence_text": "Benchmark overlap.",
            "created_by": "manual",
            "updated_at": relation["updated_at"],
            "direction": "outgoing",
            "ai_score": None,
            "ai_confidence": None,
            "ai_model": None,
            "ai_generated_at": None,
            "problem_overlap": None,
            "method_similarity": None,
            "lineage_strength": None,
            "comparison_sections": None,
            "generation_status": "manual",
            "user_locked": False,
        }
    ]


def test_paper_graph_endpoint_returns_relevance_subscores(test_client: TestClient, test_settings):
    first = test_client.post("/api/imports", json={"input_text": "2606.33001"}).json()
    second = test_client.post("/api/imports", json={"input_text": "2606.33002"}).json()
    source_id = first["paper"]["id"]
    target_id = second["paper"]["id"]
    with connect(test_settings.database_path) as connection:
        RelationRepository(connection).upsert_ai_relation(
            source_id,
            target_id,
            "RELATED_TO",
            "AI relation.",
            "Evidence.",
            0.75,
            0.8,
            "gpt-test",
            problem_overlap=0.7,
            method_similarity=0.8,
            lineage_strength=0.6,
        )

    body = test_client.get(f"/api/papers/{source_id}/graph").json()

    edge = body["edges"][0]
    assert edge["problem_overlap"] == 0.7
    assert edge["method_similarity"] == 0.8
    assert edge["lineage_strength"] == 0.6


def test_paper_graph_endpoint_returns_center_only_when_no_relations(test_client: TestClient):
    imported = test_client.post("/api/imports", json={"input_text": "2401.00104"}).json()

    response = test_client.get(f"/api/papers/{imported['paper']['id']}/graph")

    assert response.status_code == 200
    body = response.json()
    assert body["center_paper_id"] == imported["paper"]["id"]
    assert body["edges"] == []
    assert body["relation_counts"] == {}
    assert body["nodes"] == [
        {
            "id": imported["paper"]["id"],
            "paper_id": imported["paper"]["id"],
            "title": imported["paper"]["title"],
            "arxiv_id": imported["paper"]["arxiv_id"],
            "import_status": imported["paper"]["import_status"],
            "is_center": True,
            "degree": 0,
        }
    ]


def test_paper_graph_endpoint_hides_deleted_relations(test_client: TestClient):
    source = test_client.post("/api/imports", json={"input_text": "2401.00105"}).json()
    target = test_client.post("/api/imports", json={"input_text": "2401.00106"}).json()
    relation = test_client.post(
        "/api/relations",
        json={
            "source_paper_id": source["paper"]["id"],
            "target_paper_id": target["paper"]["id"],
            "relation_type": "CONTRASTS_WITH",
            "explanation": "Different training strategy.",
        },
    ).json()
    test_client.delete(f"/api/relations/{relation['id']}")

    response = test_client.get(f"/api/papers/{source['paper']['id']}/graph")

    assert response.status_code == 200
    body = response.json()
    assert body["edges"] == []
    assert [node["paper_id"] for node in body["nodes"]] == [source["paper"]["id"]]


def test_ai_relation_settings_report_local_ollama_defaults(test_settings, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("PAPERWEAVE_OLLAMA_MODEL", "qwen3:14b")
    client = TestClient(create_app(test_settings, metadata_client=NullMetadataClient()))

    response = client.get("/api/settings/ai-relations")

    assert response.status_code == 200
    assert response.json()["provider"] == "ollama"
    assert response.json()["api_key_configured"] is True
    assert response.json()["model"] == "qwen3:14b"
    assert response.json()["auto_analyze_on_import"] is False


def test_ai_relation_settings_can_update_topk_and_auto_analyze(test_client):
    response = test_client.patch(
        "/api/settings/ai-relations",
        json={"top_k": 7, "auto_analyze_on_import": False},
    )

    assert response.status_code == 200
    assert response.json()["top_k"] == 7
    assert response.json()["auto_analyze_on_import"] is False


def test_ai_relation_settings_persist_enabled_and_model_overrides(test_client):
    response = test_client.patch(
        "/api/settings/ai-relations",
        json={"enabled": False, "model": "qwen3-persisted"},
    )

    assert response.status_code == 200
    assert response.json()["enabled"] is False
    assert response.json()["model"] == "qwen3-persisted"

    persisted = test_client.get("/api/settings/ai-relations")

    assert persisted.status_code == 200
    assert persisted.json()["enabled"] is False
    assert persisted.json()["model"] == "qwen3-persisted"


@pytest.mark.parametrize("field", ["top_k", "model"])
def test_ai_relation_settings_reject_null_values(test_client, field):
    response = test_client.patch(
        "/api/settings/ai-relations",
        json={field: None},
    )

    assert response.status_code == 422
