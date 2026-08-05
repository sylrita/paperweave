from dataclasses import dataclass


@dataclass(frozen=True)
class Paper:
    id: str
    arxiv_id: str | None
    title: str | None
    authors: str | None
    abstract: str | None
    published_at: str | None
    version: str | None
    categories: str | None
    papers_cool_url: str | None
    arxiv_url: str | None
    pdf_url: str | None
    import_status: str
    created_at: str
    updated_at: str
    last_read_at: str | None


@dataclass(frozen=True)
class InterpretationSnapshot:
    id: str
    paper_id: str
    source: str
    raw_html_path: str | None
    markdown_path: str | None
    content_hash: str
    captured_at: str
    page_url: str
    capture_status: str
    capture_error: str | None
    created_by: str


@dataclass(frozen=True)
class PersonalNote:
    id: str
    paper_id: str
    raw_text: str
    note_type: str
    source_context: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PaperRelation:
    id: str
    source_paper_id: str
    target_paper_id: str
    relation_type: str
    explanation: str
    evidence_text: str | None
    created_at: str
    updated_at: str
    created_by: str
    is_deleted: bool
    ai_score: float | None = None
    ai_confidence: float | None = None
    ai_model: str | None = None
    ai_generated_at: str | None = None
    problem_overlap: float | None = None
    method_similarity: float | None = None
    lineage_strength: float | None = None
    comparison_sections: dict[str, str] | None = None
    generation_status: str = "manual"
    user_locked: bool = False


@dataclass(frozen=True)
class GraphNode:
    id: str
    paper_id: str
    title: str | None
    arxiv_id: str | None
    import_status: str
    is_center: bool
    degree: int


@dataclass(frozen=True)
class GraphEdge:
    id: str
    source: str
    target: str
    relation_type: str
    explanation: str
    evidence_text: str | None
    created_by: str
    updated_at: str
    direction: str
    ai_score: float | None = None
    ai_confidence: float | None = None
    ai_model: str | None = None
    ai_generated_at: str | None = None
    problem_overlap: float | None = None
    method_similarity: float | None = None
    lineage_strength: float | None = None
    comparison_sections: dict[str, str] | None = None
    generation_status: str = "manual"
    user_locked: bool = False


@dataclass(frozen=True)
class PaperGraph:
    center_paper_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    relation_counts: dict[str, int]
    graph_scope: str


@dataclass(frozen=True)
class ImportTask:
    id: str
    input_text: str
    normalized_url: str | None
    arxiv_id: str | None
    paper_id: str | None
    status: str
    current_step: str
    error_message: str | None
    created_at: str
    updated_at: str
