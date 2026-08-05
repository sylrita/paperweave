from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3

from paperweave.relation_digest import build_relation_digest


@dataclass(frozen=True)
class RelationCandidate:
    paper_id: str
    score: float
    reasons: list[str]


TOKEN_PATTERN = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]+|[\u4e00-\u9fff]{2,}")
WEIGHTS = {
    "title": 0.50,
    "abstract": 0.30,
    "categories": 0.08,
    "interpretation": 0.10,
    "notes": 0.02,
}


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    return {
        token.lower()
        for token in TOKEN_PATTERN.findall(text)
        if token.lower() != "fallback"
    }


def _overlap_score(source: set[str], target: set[str], weight: float) -> float:
    if not source or not target:
        return 0.0
    return weight * (len(source & target) / max(1, len(source | target)))


def _latest_kimi_text(
    connection: sqlite3.Connection, paper_id: str, data_root: Path
) -> str | None:
    row = connection.execute(
        """
        SELECT markdown_path FROM interpretation_snapshots
        WHERE paper_id = ? AND source = 'papers.cool/Kimi'
          AND capture_status = 'captured' AND markdown_path IS NOT NULL
        ORDER BY captured_at DESC, id DESC
        LIMIT 1
        """,
        (paper_id,),
    ).fetchone()
    if row is None:
        return None
    try:
        path = (data_root / row["markdown_path"]).resolve()
        root = data_root.resolve()
        if root != path and root not in path.parents:
            return None
        markdown = path.read_text(encoding="utf-8")
        return build_relation_digest(markdown, fallback_text=markdown[:2000]).combined_text()
    except OSError:
        return None


def _notes_text(connection: sqlite3.Connection, paper_id: str) -> str | None:
    rows = connection.execute(
        """
        SELECT raw_text FROM personal_notes
        WHERE paper_id = ? ORDER BY created_at, id
        """,
        (paper_id,),
    ).fetchall()
    return "\n".join(row["raw_text"] for row in rows)[:2000] or None


def _paper_text(
    connection: sqlite3.Connection, row: sqlite3.Row, data_root: Path
) -> dict[str, set[str]]:
    return {
        "title": _tokens(row["title"]),
        "abstract": _tokens(row["abstract"]),
        "categories": _tokens(row["categories"]),
        "interpretation": _tokens(
            _latest_kimi_text(connection, row["id"], data_root)
        ),
        "notes": _tokens(_notes_text(connection, row["id"])),
    }


def _graph_boosts(connection: sqlite3.Connection, source_paper_id: str) -> dict[str, float]:
    rows = connection.execute(
        """
        SELECT source_paper_id, target_paper_id, COALESCE(ai_score, 0.4) AS score,
               created_by, user_locked
        FROM paper_relations
        WHERE is_deleted = 0
        """
    ).fetchall()
    direct_scores: dict[str, float] = {}
    adjacency: dict[str, list[tuple[str, float]]] = {}
    for row in rows:
        left = row["source_paper_id"]
        right = row["target_paper_id"]
        score = float(row["score"] or 0.0)
        if row["created_by"] != "ai" or bool(row["user_locked"]):
            score = max(score, 0.7)
        adjacency.setdefault(left, []).append((right, score))
        adjacency.setdefault(right, []).append((left, score))
    for neighbor, score in adjacency.get(source_paper_id, []):
        direct_scores[neighbor] = max(direct_scores.get(neighbor, 0.0), score * 0.08)
        for second_neighbor, second_score in adjacency.get(neighbor, []):
            if second_neighbor == source_paper_id:
                continue
            direct_scores[second_neighbor] = max(
                direct_scores.get(second_neighbor, 0.0), score * second_score * 0.04
            )
    return direct_scores


def _text_anchor_graph_boosts(
    connection: sqlite3.Connection,
    source_paper_id: str,
    candidate_scores: dict[str, float],
) -> dict[str, float]:
    boosts: dict[str, float] = {}
    rows = connection.execute(
        """
        SELECT source_paper_id, target_paper_id, COALESCE(ai_score, 0.4) AS score,
               created_by, user_locked
        FROM paper_relations
        WHERE is_deleted = 0
        """
    ).fetchall()
    for row in rows:
        score = float(row["score"] or 0.0)
        if row["created_by"] != "ai" or bool(row["user_locked"]):
            score = max(score, 0.7)
        for anchor_id, neighbor_id in (
            (row["source_paper_id"], row["target_paper_id"]),
            (row["target_paper_id"], row["source_paper_id"]),
        ):
            if neighbor_id == source_paper_id or candidate_scores.get(anchor_id, 0.0) <= 0:
                continue
            boosts[neighbor_id] = max(boosts.get(neighbor_id, 0.0), score * 0.04)
    return boosts


def select_relation_candidates(
    connection: sqlite3.Connection,
    source_paper_id: str,
    data_root: Path,
    top_k: int,
    include_existing_pairs: bool = False,
) -> list[RelationCandidate]:
    if top_k <= 0:
        return []

    source = connection.execute(
        "SELECT id, title, abstract, categories, import_status FROM papers WHERE id = ?",
        (source_paper_id,),
    ).fetchone()
    if source is None:
        return []

    source_text = _paper_text(connection, source, data_root)
    graph_boosts = _graph_boosts(connection, source_paper_id)
    candidates: list[tuple[RelationCandidate, str]] = []
    for row in connection.execute(
        """
        SELECT id, title, abstract, categories, import_status
        FROM papers
        WHERE id != ?
          AND (
              ? = 1
              OR NOT EXISTS (
                  SELECT 1
                  FROM paper_relations
                  WHERE is_deleted = 0
                    AND (
                        (source_paper_id = ? AND target_paper_id = papers.id)
                        OR (target_paper_id = ? AND source_paper_id = papers.id)
                    )
              )
          )
        """,
        (
            source_paper_id,
            int(include_existing_pairs),
            source_paper_id,
            source_paper_id,
        ),
    ):
        target_text = _paper_text(connection, row, data_root)
        if row["import_status"] != "captured" and not any(target_text.values()):
            continue
        reasons: list[str] = []
        score = 0.0
        for field, weight in WEIGHTS.items():
            field_score = _overlap_score(source_text[field], target_text[field], weight)
            score += field_score
            if field_score > 0:
                reasons.append(field)
        graph_boost = graph_boosts.get(row["id"], 0.0)
        if graph_boost > 0:
            score += graph_boost
            reasons.append("graph")
        candidates.append((RelationCandidate(row["id"], score, reasons), row["title"] or ""))

    text_anchor_boosts = _text_anchor_graph_boosts(
        connection,
        source_paper_id,
        {candidate.paper_id: candidate.score for candidate, _title in candidates},
    )
    candidates = [
        (
            RelationCandidate(
                candidate.paper_id,
                candidate.score + boost,
                [*candidate.reasons, "graph"],
            ),
            title,
        )
        if (boost := text_anchor_boosts.get(candidate.paper_id, 0.0)) > 0
        else (candidate, title)
        for candidate, title in candidates
    ]
    candidates.sort(key=lambda item: (-item[0].score, item[1], item[0].paper_id))
    return [candidate for candidate, _title in candidates[:top_k]]
