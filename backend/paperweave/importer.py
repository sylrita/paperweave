from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Protocol

from paperweave.models import ImportTask, InterpretationSnapshot, Paper
from paperweave.metadata import ArxivMetadata, NullMetadataClient
from paperweave.parsing import parse_paper_input
from paperweave.repositories import (
    ImportTaskRepository,
    PaperRepository,
    SnapshotRepository,
)
from paperweave.snapshots import remove_snapshot_files, save_snapshot_files


@dataclass(frozen=True)
class CaptureResult:
    ok: bool
    html: str | None
    markdown: str | None
    error_message: str | None
    resolved_url: str | None = None


@dataclass(frozen=True)
class ImportResult:
    status: str
    paper: Paper | None
    task: ImportTask


@dataclass(frozen=True)
class RecaptureResult:
    paper: Paper
    snapshot: InterpretationSnapshot


class PaperCollector(Protocol):
    def capture(self, url: str) -> CaptureResult: ...


class MetadataClient(Protocol):
    def fetch(self, arxiv_id: str) -> ArxivMetadata | None: ...


class ImportService:
    def __init__(
        self,
        connection: sqlite3.Connection,
        data_root: Path,
        collector: PaperCollector,
        metadata_client: MetadataClient | None = None,
    ) -> None:
        self.connection = connection
        self.data_root = data_root
        self.collector = collector
        self.metadata_client = metadata_client or NullMetadataClient()
        self.papers = PaperRepository(connection)
        self.snapshots = SnapshotRepository(connection)
        self.tasks = ImportTaskRepository(connection)

    def import_input(self, input_text: str) -> ImportResult:
        task = self.tasks.create(input_text)
        try:
            parsed = parse_paper_input(input_text)
        except ValueError as error:
            self.tasks.update_status(
                task.id,
                status="failed",
                current_step="parse input",
                error_message=str(error),
            )
            raise

        paper = None
        if parsed.arxiv_id is not None:
            metadata = self._fetch_metadata(parsed.arxiv_id)
            paper = self.papers.create_or_update_from_import(
                arxiv_id=parsed.arxiv_id,
                title=metadata.title if metadata is not None else None,
                papers_cool_url=parsed.papers_cool_url,
                arxiv_url=parsed.arxiv_url,
                pdf_url=parsed.pdf_url,
                authors=metadata.authors if metadata is not None else None,
                abstract=metadata.abstract if metadata is not None else None,
                published_at=metadata.published_at if metadata is not None else None,
                categories=metadata.categories if metadata is not None else None,
            )
        task = self.tasks.update_status(
            task.id,
            status="capturing",
            current_step="capture interpretation",
            paper_id=paper.id if paper is not None else None,
            arxiv_id=parsed.arxiv_id,
            normalized_url=parsed.normalized_url,
        )
        try:
            capture = self.collector.capture(
                parsed.papers_cool_url or parsed.normalized_url or ""
            )
        except Exception as error:
            capture = CaptureResult(
                ok=False,
                html=None,
                markdown=None,
                error_message=str(error),
            )

        resolved_url = capture.resolved_url or parsed.papers_cool_url
        resolved_arxiv_id = parsed.arxiv_id
        if resolved_arxiv_id is None and resolved_url is not None:
            try:
                resolved_arxiv_id = parse_paper_input(resolved_url).arxiv_id
            except ValueError:
                resolved_arxiv_id = None

        if paper is None and resolved_arxiv_id is not None:
            metadata = self._fetch_metadata(resolved_arxiv_id)
            paper = self.papers.create_or_update_from_import(
                arxiv_id=resolved_arxiv_id,
                title=metadata.title if metadata is not None else None,
                papers_cool_url=resolved_url,
                arxiv_url=(
                    f"https://arxiv.org/abs/{resolved_arxiv_id}"
                    if resolved_arxiv_id
                    else None
                ),
                pdf_url=(
                    f"https://arxiv.org/pdf/{resolved_arxiv_id}"
                    if resolved_arxiv_id
                    else None
                ),
                authors=metadata.authors if metadata is not None else None,
                abstract=metadata.abstract if metadata is not None else None,
                published_at=metadata.published_at if metadata is not None else None,
                categories=metadata.categories if metadata is not None else None,
            )
            task = self.tasks.update_status(
                task.id,
                status="capturing",
                current_step="capture interpretation",
                paper_id=paper.id,
                arxiv_id=resolved_arxiv_id,
            )

        if paper is None:
            task = self.tasks.update_status(
                task.id,
                status="needs_manual_interpretation",
                current_step="capture interpretation",
                error_message=capture.error_message,
            )
            return ImportResult(status=task.status, paper=None, task=task)

        if not capture.ok:
            paper = self.papers.update_import_status(
                paper.id, "needs_manual_interpretation"
            )
            task = self.tasks.update_status(
                task.id,
                status="needs_manual_interpretation",
                current_step="capture interpretation",
                error_message=capture.error_message,
            )
            return ImportResult(status=task.status, paper=paper, task=task)

        saved_snapshot = save_snapshot_files(
            self.data_root,
            paper.id,
            capture.html,
            capture.markdown or "",
        )
        try:
            self.snapshots.create(
                paper_id=paper.id,
                source="papers.cool/Kimi",
                raw_html_path=saved_snapshot.raw_html_path,
                markdown_path=saved_snapshot.markdown_path,
                content_hash=saved_snapshot.content_hash,
                page_url=resolved_url,
                capture_status="captured",
                capture_error=None,
                created_by="collector",
            )
        except Exception:
            remove_snapshot_files(self.data_root, saved_snapshot)
            raise
        paper = self.papers.update_import_status(paper.id, "captured")
        task = self.tasks.update_status(
            task.id,
            status="completed",
            current_step="saved snapshot",
        )
        return ImportResult(status=task.status, paper=paper, task=task)

    def save_manual_interpretation(
        self, paper_id: str, page_url: str, markdown: str
    ) -> InterpretationSnapshot:
        saved_snapshot = save_snapshot_files(self.data_root, paper_id, None, markdown)
        try:
            snapshot = self.snapshots.create(
                paper_id=paper_id,
                source="papers.cool/Kimi",
                raw_html_path=saved_snapshot.raw_html_path,
                markdown_path=saved_snapshot.markdown_path,
                content_hash=saved_snapshot.content_hash,
                page_url=page_url,
                capture_status="captured",
                capture_error=None,
                created_by="manual",
            )
        except Exception:
            remove_snapshot_files(self.data_root, saved_snapshot)
            raise
        self.papers.update_import_status(paper_id, "captured")
        return snapshot

    def recapture_paper(self, paper_id: str) -> RecaptureResult:
        paper = self.papers.get(paper_id)
        if paper is None:
            raise KeyError(f"Paper not found: {paper_id}")
        capture_url = (
            paper.papers_cool_url
            or (f"https://papers.cool/arxiv/{paper.arxiv_id}" if paper.arxiv_id else None)
            or paper.arxiv_url
        )
        if capture_url is None:
            self._mark_recapture_failed(paper_id)
            raise RuntimeError("Paper does not have a recapture URL")

        try:
            capture = self.collector.capture(capture_url)
        except Exception as error:
            self._mark_recapture_failed(paper_id)
            raise RuntimeError(str(error)) from error

        if not capture.ok:
            self._mark_recapture_failed(paper_id)
            raise RuntimeError(capture.error_message or "Capture failed")

        saved_snapshot = save_snapshot_files(
            self.data_root,
            paper_id,
            capture.html,
            capture.markdown or "",
        )
        try:
            snapshot = self.snapshots.create(
                paper_id=paper_id,
                source="papers.cool/Kimi",
                raw_html_path=saved_snapshot.raw_html_path,
                markdown_path=saved_snapshot.markdown_path,
                content_hash=saved_snapshot.content_hash,
                page_url=capture.resolved_url or capture_url,
                capture_status="captured",
                capture_error=None,
                created_by="collector",
            )
        except Exception:
            remove_snapshot_files(self.data_root, saved_snapshot)
            raise
        updated_paper = self.papers.update_import_status(paper_id, "captured")
        return RecaptureResult(paper=updated_paper, snapshot=snapshot)

    def _mark_recapture_failed(self, paper_id: str) -> None:
        if self.snapshots.list_for_paper(paper_id):
            return
        self.papers.update_import_status(paper_id, "needs_manual_interpretation")

    def _fetch_metadata(self, arxiv_id: str) -> ArxivMetadata | None:
        try:
            return self.metadata_client.fetch(arxiv_id)
        except Exception:
            return None
