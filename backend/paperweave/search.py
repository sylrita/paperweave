from pathlib import Path
import sqlite3

from paperweave.models import Paper


def search_papers(
    connection: sqlite3.Connection,
    data_root: Path,
    query: str | None,
    status: str | None,
) -> list[Paper]:
    clauses: list[str] = []
    values: list[str] = []
    if status:
        clauses.append("import_status = ?")
        values.append(status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = connection.execute(
        f"SELECT * FROM papers {where} ORDER BY updated_at DESC", values
    ).fetchall()
    if not query:
        return [Paper(**dict(row)) for row in rows]

    lowered_query = query.lower()
    return [
        Paper(**dict(row))
        for row in rows
        if lowered_query in _paper_search_text(connection, data_root, row["id"], row).lower()
    ]


def _paper_search_text(
    connection: sqlite3.Connection,
    data_root: Path,
    paper_id: str,
    paper: sqlite3.Row,
) -> str:
    text = [paper["title"] or "", paper["abstract"] or "", paper["arxiv_id"] or ""]
    snapshots = connection.execute(
        "SELECT markdown_path FROM interpretation_snapshots WHERE paper_id = ?", (paper_id,)
    ).fetchall()
    for snapshot in snapshots:
        markdown_path = snapshot["markdown_path"]
        if markdown_path:
            try:
                text.append((data_root / markdown_path).read_text(encoding="utf-8"))
            except OSError:
                pass
    notes = connection.execute(
        "SELECT raw_text FROM personal_notes WHERE paper_id = ?", (paper_id,)
    ).fetchall()
    text.extend(note["raw_text"] for note in notes)
    return "\n".join(text)
