from dataclasses import dataclass
import os
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        return max(1, int(value))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    data_root: Path = Path("data")
    database_path: Path = Path("data/paperweave.sqlite3")
    frontend_dist_path: Path = Path("dist")
    host: str = "127.0.0.1"
    port: int = 8765
    openai_api_key: str | None = None
    ai_provider: str = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:14b"
    ai_relation_top_k: int = 5
    ai_relations_enabled: bool = True
    ai_auto_analyze_on_import: bool = False


def get_settings() -> Settings:
    provider = os.environ.get("PAPERWEAVE_AI_PROVIDER", "ollama").strip().lower()
    if provider != "ollama":
        provider = "ollama"
    return Settings(
        openai_api_key=os.environ.get("OPENAI_API_KEY") or None,
        ai_provider=provider,
        ollama_base_url=os.environ.get(
            "PAPERWEAVE_OLLAMA_BASE_URL", "http://127.0.0.1:11434"
        ),
        ollama_model=os.environ.get("PAPERWEAVE_OLLAMA_MODEL", "qwen3:14b"),
        ai_relation_top_k=_env_int("PAPERWEAVE_AI_RELATION_TOP_K", 5),
        ai_relations_enabled=_env_bool("PAPERWEAVE_AI_RELATIONS_ENABLED", True),
        ai_auto_analyze_on_import=_env_bool("PAPERWEAVE_AI_AUTO_ANALYZE_ON_IMPORT", False),
        data_root=Path(os.environ.get("PAPERWEAVE_DATA_ROOT", "data")),
        database_path=Path(os.environ.get("PAPERWEAVE_DATABASE_PATH", "data/paperweave.sqlite3")),
        frontend_dist_path=Path(os.environ.get("PAPERWEAVE_FRONTEND_DIST", "dist")),
    )
