from pathlib import Path
import sqlite3


def connect(database_path: Path) -> sqlite3.Connection:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _columns(connection: sqlite3.Connection, table_name: str) -> set[str]:
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table_name})")}


def _add_column_if_missing(
    connection: sqlite3.Connection,
    table_name: str,
    column_name: str,
    definition: str,
) -> None:
    if column_name not in _columns(connection, table_name):
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def init_db(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS papers (
          id TEXT PRIMARY KEY,
          arxiv_id TEXT UNIQUE,
          title TEXT,
          authors TEXT,
          abstract TEXT,
          published_at TEXT,
          version TEXT,
          categories TEXT,
          papers_cool_url TEXT,
          arxiv_url TEXT,
          pdf_url TEXT,
          import_status TEXT NOT NULL,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          last_read_at TEXT
        );

        CREATE TABLE IF NOT EXISTS interpretation_snapshots (
          id TEXT PRIMARY KEY,
          paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          source TEXT NOT NULL,
          raw_html_path TEXT,
          markdown_path TEXT,
          content_hash TEXT NOT NULL,
          captured_at TEXT NOT NULL,
          page_url TEXT NOT NULL,
          capture_status TEXT NOT NULL,
          capture_error TEXT,
          created_by TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS personal_notes (
          id TEXT PRIMARY KEY,
          paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          raw_text TEXT NOT NULL,
          note_type TEXT NOT NULL,
          source_context TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS paper_relations (
          id TEXT PRIMARY KEY,
          source_paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          target_paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          relation_type TEXT NOT NULL,
          explanation TEXT NOT NULL,
          evidence_text TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          created_by TEXT NOT NULL,
          is_deleted INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS import_tasks (
          id TEXT PRIMARY KEY,
          input_text TEXT NOT NULL,
          normalized_url TEXT,
          arxiv_id TEXT,
          paper_id TEXT REFERENCES papers(id) ON DELETE SET NULL,
          status TEXT NOT NULL,
          current_step TEXT NOT NULL,
          error_message TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        """
    )
    _add_column_if_missing(connection, "paper_relations", "ai_score", "REAL")
    _add_column_if_missing(connection, "paper_relations", "ai_confidence", "REAL")
    _add_column_if_missing(connection, "paper_relations", "ai_model", "TEXT")
    _add_column_if_missing(connection, "paper_relations", "ai_generated_at", "TEXT")
    _add_column_if_missing(connection, "paper_relations", "problem_overlap", "REAL")
    _add_column_if_missing(connection, "paper_relations", "method_similarity", "REAL")
    _add_column_if_missing(connection, "paper_relations", "lineage_strength", "REAL")
    _add_column_if_missing(connection, "paper_relations", "comparison_sections", "TEXT")
    _add_column_if_missing(
        connection,
        "paper_relations",
        "generation_status",
        "TEXT NOT NULL DEFAULT 'manual'",
    )
    _add_column_if_missing(
        connection,
        "paper_relations",
        "user_locked",
        "INTEGER NOT NULL DEFAULT 0",
    )
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS relation_analysis_tasks (
          id TEXT PRIMARY KEY,
          source_paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          target_paper_id TEXT REFERENCES papers(id) ON DELETE CASCADE,
          mode TEXT NOT NULL,
          top_k INTEGER NOT NULL,
          status TEXT NOT NULL,
          current_step TEXT NOT NULL,
          error_message TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS relation_analysis_results (
          id TEXT PRIMARY KEY,
          task_id TEXT NOT NULL REFERENCES relation_analysis_tasks(id) ON DELETE CASCADE,
          source_paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          target_paper_id TEXT NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
          should_create_relation INTEGER NOT NULL,
          relation_type TEXT NOT NULL,
          score REAL NOT NULL,
          confidence REAL NOT NULL,
          explanation TEXT NOT NULL,
          evidence_text TEXT,
          result_status TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS app_settings (
          key TEXT PRIMARY KEY,
          value TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        """
    )
    _add_column_if_missing(connection, "relation_analysis_results", "problem_overlap", "REAL")
    _add_column_if_missing(connection, "relation_analysis_results", "method_similarity", "REAL")
    _add_column_if_missing(connection, "relation_analysis_results", "lineage_strength", "REAL")
    _add_column_if_missing(connection, "relation_analysis_results", "comparison_sections", "TEXT")
    connection.commit()
