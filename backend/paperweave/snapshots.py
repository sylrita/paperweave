from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class SavedSnapshot:
    raw_html_path: str | None
    markdown_path: str
    content_hash: str


def save_snapshot_files(data_root: Path, paper_id: str, html: str | None, markdown: str) -> SavedSnapshot:
    paper_dir = data_root / "papers" / paper_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    snapshot_id = uuid4().hex
    raw_html_path = None
    if html is not None:
        html_file = paper_dir / f"papers_cool_{snapshot_id}.html"
        html_file.write_text(html, encoding="utf-8")
        raw_html_path = str(html_file.relative_to(data_root))
    markdown_file = paper_dir / f"interpretation_{snapshot_id}.md"
    markdown_file.write_text(markdown, encoding="utf-8")
    return SavedSnapshot(
        raw_html_path=raw_html_path,
        markdown_path=str(markdown_file.relative_to(data_root)),
        content_hash=sha256(markdown.encode("utf-8")).hexdigest(),
    )


def remove_snapshot_files(data_root: Path, saved_snapshot: SavedSnapshot) -> None:
    paths = [saved_snapshot.raw_html_path, saved_snapshot.markdown_path]
    touched_dirs: list[Path] = []
    for relative_path in paths:
        if relative_path is None:
            continue
        path = data_root / relative_path
        touched_dirs.append(path.parent)
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    for directory in touched_dirs:
        current = directory
        stop = data_root / "papers"
        while current == stop or stop in current.parents:
            try:
                current.rmdir()
            except OSError:
                break
            if current == stop:
                break
            current = current.parent
