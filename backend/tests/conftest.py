from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from paperweave.api import create_app
from paperweave.config import Settings
from paperweave.importer import CaptureResult
from paperweave.metadata import NullMetadataClient


class NullCollector:
    def capture(self, url: str) -> CaptureResult:
        return CaptureResult(
            ok=True,
            html="<html><body>Test interpretation</body></html>",
            markdown="# Test interpretation",
            error_message=None,
            resolved_url=url,
        )


@pytest.fixture(autouse=True)
def isolate_external_ai_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("PAPERWEAVE_AI_RELATIONS_ENABLED", "false")


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_root=tmp_path / "data",
        database_path=tmp_path / "data" / "paperweave.sqlite3",
        host="127.0.0.1",
        port=8765,
    )


@pytest.fixture()
def test_client(test_settings: Settings) -> TestClient:
    return TestClient(
        create_app(
            test_settings,
            metadata_client=NullMetadataClient(),
            collector=NullCollector(),
        )
    )
