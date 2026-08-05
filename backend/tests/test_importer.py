from paperweave.db import connect, init_db
from paperweave.importer import CaptureResult, ImportService
from paperweave.metadata import ArxivMetadata
from paperweave.repositories import (
    PaperRepository,
    SnapshotRepository,
)


class FailingCollector:
    def capture(self, url: str) -> CaptureResult:
        return CaptureResult(
            ok=False,
            html=None,
            markdown=None,
            error_message="selector not found",
        )


class ResolvedFailingCollector:
    def capture(self, url: str) -> CaptureResult:
        return CaptureResult(
            ok=False,
            html=None,
            markdown=None,
            error_message="papers.cool Kimi endpoint returned HTTP 502",
            resolved_url="https://papers.cool/arxiv/2607.06655",
        )


class SuccessfulCollector:
    def capture(self, url: str) -> CaptureResult:
        return CaptureResult(
            ok=True,
            html="<html><body>Kimi interpretation</body></html>",
            markdown="# Kimi interpretation",
            error_message=None,
        )


class RecordingCollector:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def capture(self, url: str) -> CaptureResult:
        self.urls.append(url)
        return CaptureResult(
            ok=True,
            html='<p class="faq-q"><strong>Q1</strong>: 问题？</p><div class="faq-a">答案</div>',
            markdown="## Q1: 问题？\n\n答案",
            error_message=None,
            resolved_url="https://papers.cool/arxiv/2401.00010",
        )


class RaisingCollector:
    def capture(self, url: str) -> CaptureResult:
        raise RuntimeError("collector unavailable")


class FailingSnapshotRepository:
    def create(self, **kwargs):
        raise RuntimeError("database unavailable")


class MetadataClient:
    def __init__(self) -> None:
        self.ids: list[str] = []

    def fetch(self, arxiv_id: str) -> ArxivMetadata:
        self.ids.append(arxiv_id)
        return ArxivMetadata(
            title="Robo-ValueRL",
            authors="Ada Lovelace, Grace Hopper",
            abstract="A robot value learning paper.",
            published_at="2026-06-30T17:59:59Z",
            categories="cs.RO, cs.AI",
        )


class RaisingMetadataClient:
    def fetch(self, arxiv_id: str) -> ArxivMetadata:
        raise RuntimeError("arxiv metadata unavailable")


def test_import_creates_paper_when_capture_fails(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, FailingCollector())

        result = service.import_input("https://papers.cool/arxiv/2401.00004")

        assert result.status == "needs_manual_interpretation"
        assert result.paper.import_status == "needs_manual_interpretation"
        assert result.paper.arxiv_id == "2401.00004"
        assert result.task.error_message == "selector not found"
        assert PaperRepository(connection).find_by_arxiv_id("2401.00004").id == result.paper.id


def test_import_saves_snapshot_when_capture_succeeds(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())

        result = service.import_input("2401.00005")

        assert result.status == "completed"
        assert result.paper.import_status == "captured"
        snapshots = SnapshotRepository(connection).list_for_paper(result.paper.id)
        assert snapshots[0].created_by == "collector"


def test_import_enriches_direct_arxiv_paper_with_metadata(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        metadata_client = MetadataClient()
        service = ImportService(
            connection,
            test_settings.data_root,
            SuccessfulCollector(),
            metadata_client=metadata_client,
        )

        result = service.import_input("2606.29834")

        assert metadata_client.ids == ["2606.29834"]
        assert result.paper.title == "Robo-ValueRL"
        assert result.paper.authors == "Ada Lovelace, Grace Hopper"
        assert result.paper.abstract == "A robot value learning paper."
        assert result.paper.published_at == "2026-06-30T17:59:59Z"
        assert result.paper.categories == "cs.RO, cs.AI"


def test_import_passes_papers_cool_search_url_to_collector(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        collector = RecordingCollector()
        service = ImportService(connection, test_settings.data_root, collector)

        result = service.import_input(
            "https://papers.cool/arxiv/search?highlight=1&query=Pelican+VLA&show=50"
        )

        assert result.status == "completed"
        assert result.task.paper_id == result.paper.id
        assert collector.urls == [
            "https://papers.cool/arxiv/search?highlight=1&query=Pelican+VLA&show=50"
        ]
        saved_text = (
            test_settings.data_root
            / SnapshotRepository(connection).list_for_paper(result.paper.id)[0].markdown_path
        ).read_text(encoding="utf-8")
        assert saved_text == "## Q1: 问题？\n\n答案"


def test_search_import_enriches_resolved_arxiv_paper_with_metadata(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        metadata_client = MetadataClient()
        service = ImportService(
            connection,
            test_settings.data_root,
            RecordingCollector(),
            metadata_client=metadata_client,
        )

        result = service.import_input(
            "https://papers.cool/arxiv/search?highlight=1&query=Pelican+VLA&show=50"
        )

        assert metadata_client.ids == ["2401.00010"]
        assert result.paper.arxiv_id == "2401.00010"
        assert result.paper.title == "Robo-ValueRL"
        assert result.paper.authors == "Ada Lovelace, Grace Hopper"


def test_import_continues_when_metadata_fetch_fails(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(
            connection,
            test_settings.data_root,
            SuccessfulCollector(),
            metadata_client=RaisingMetadataClient(),
        )

        result = service.import_input("2606.29834")

        assert result.status == "completed"
        assert result.paper.arxiv_id == "2606.29834"
        assert result.paper.title is None


def test_search_import_keeps_resolved_paper_when_capture_fails(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, ResolvedFailingCollector())

        result = service.import_input(
            "https://papers.cool/arxiv/search?highlight=1&query=Pelican+VLA&show=50"
        )

        assert result.status == "needs_manual_interpretation"
        assert result.paper.arxiv_id == "2607.06655"
        assert result.paper.papers_cool_url == "https://papers.cool/arxiv/2607.06655"
        assert result.paper.import_status == "needs_manual_interpretation"
        assert result.task.paper_id == result.paper.id


def test_unresolved_search_import_does_not_create_blank_papers(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, FailingCollector())
        search_url = "https://papers.cool/arxiv/search?query=missing"

        first = service.import_input(search_url)
        second = service.import_input(search_url)

        assert first.status == "needs_manual_interpretation"
        assert second.status == "needs_manual_interpretation"
        assert first.paper is None
        assert second.paper is None
        assert first.task.paper_id is None
        assert second.task.paper_id is None
        assert connection.execute("SELECT id FROM papers").fetchall() == []


def test_import_preserves_paper_when_capture_raises(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, RaisingCollector())

        result = service.import_input("2401.00006")

        assert result.status == "needs_manual_interpretation"
        assert result.paper.import_status == "needs_manual_interpretation"
        assert result.task.error_message == "collector unavailable"
        assert PaperRepository(connection).find_by_arxiv_id("2401.00006").id == result.paper.id


def test_manual_interpretation_creates_manual_snapshot(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, FailingCollector())
        result = service.import_input("2401.00006")

        snapshot = service.save_manual_interpretation(
            paper_id=result.paper.id,
            page_url="https://papers.cool/arxiv/2401.00006",
            markdown="Manual Kimi text",
        )

        assert snapshot.created_by == "manual"
        assert (
            PaperRepository(connection).get(result.paper.id).import_status == "captured"
        )
        saved_text = (test_settings.data_root / snapshot.markdown_path).read_text(encoding="utf-8")
        assert saved_text == "Manual Kimi text"


def test_manual_interpretations_keep_distinct_immutable_markdown_files(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, FailingCollector())
        result = service.import_input("2401.00007")

        first_snapshot = service.save_manual_interpretation(
            paper_id=result.paper.id,
            page_url="https://papers.cool/arxiv/2401.00007",
            markdown="First manual interpretation",
        )
        second_snapshot = service.save_manual_interpretation(
            paper_id=result.paper.id,
            page_url="https://papers.cool/arxiv/2401.00007",
            markdown="Second manual interpretation",
        )

        assert first_snapshot.markdown_path != second_snapshot.markdown_path
        assert (test_settings.data_root / first_snapshot.markdown_path).read_text(
            encoding="utf-8"
        ) == "First manual interpretation"


def test_import_removes_snapshot_files_when_database_insert_fails(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, SuccessfulCollector())
        service.snapshots = FailingSnapshotRepository()

        try:
            service.import_input("2401.00008")
        except RuntimeError as error:
            assert str(error) == "database unavailable"
        else:
            raise AssertionError("Expected snapshot insert failure")

        papers_dir = test_settings.data_root / "papers"
        assert not papers_dir.exists() or not any(papers_dir.rglob("*"))


def test_manual_interpretation_removes_snapshot_files_when_database_insert_fails(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        service = ImportService(connection, test_settings.data_root, FailingCollector())
        result = service.import_input("2401.00009")
        service.snapshots = FailingSnapshotRepository()

        try:
            service.save_manual_interpretation(
                paper_id=result.paper.id,
                page_url="https://papers.cool/arxiv/2401.00009",
                markdown="Manual text that should be cleaned",
            )
        except RuntimeError as error:
            assert str(error) == "database unavailable"
        else:
            raise AssertionError("Expected snapshot insert failure")

        assert not any((test_settings.data_root / "papers" / result.paper.id).rglob("*"))
