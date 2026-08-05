export interface PaperSummary {
  id: string;
  arxiv_id: string | null;
  title: string | null;
  import_status: string;
}

export interface ImportTask {
  id: string;
  status: string;
  current_step: string;
  input_text?: string;
  normalized_url?: string | null;
  arxiv_id?: string | null;
  paper_id?: string | null;
  error_message?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface ImportResult {
  status: string;
  paper: PaperSummary | null;
  task: ImportTask;
}

export interface PersonalNote {
  id: string;
  paper_id?: string;
  raw_text: string;
  note_type: string;
  source_context?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface InterpretationSnapshot {
  id: string;
  paper_id: string;
  source: string;
  raw_html_path: string | null;
  markdown_path: string | null;
  content_hash: string;
  captured_at: string;
  page_url: string;
  capture_status: string;
  capture_error: string | null;
  created_by: string;
  markdown: string;
}

export interface PaperRelation {
  id: string;
  source_paper_id: string;
  target_paper_id: string;
  relation_type: string;
  explanation: string;
  evidence_text: string | null;
  created_at: string;
  updated_at: string;
  created_by: string;
  is_deleted: boolean;
  ai_score: number | null;
  ai_confidence: number | null;
  ai_model: string | null;
  ai_generated_at: string | null;
  problem_overlap: number | null;
  method_similarity: number | null;
  lineage_strength: number | null;
  comparison_sections?: Record<string, string> | null;
  generation_status: string;
  user_locked: boolean;
}

export interface GraphNode {
  id: string;
  paper_id: string;
  title: string | null;
  arxiv_id: string | null;
  import_status: string;
  is_center: boolean;
  degree: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relation_type: string;
  explanation: string;
  evidence_text: string | null;
  created_by: string;
  updated_at: string;
  direction: "outgoing" | "incoming";
  ai_score: number | null;
  ai_confidence: number | null;
  ai_model: string | null;
  ai_generated_at: string | null;
  problem_overlap: number | null;
  method_similarity: number | null;
  lineage_strength: number | null;
  comparison_sections?: Record<string, string> | null;
  generation_status: string;
  user_locked: boolean;
}

export interface AiRelationSettings {
  enabled: boolean;
  provider: string;
  model: string;
  top_k: number;
  auto_analyze_on_import: boolean;
  api_key_configured: boolean;
}

export interface RelationAnalysisTask {
  id: string;
  source_paper_id: string;
  target_paper_id: string | null;
  mode: string;
  top_k: number;
  status: string;
  current_step: string;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  results?: RelationAnalysisResult[];
}

export interface RelationAnalysisResult {
  id: string;
  task_id: string;
  source_paper_id: string;
  target_paper_id: string;
  should_create_relation: boolean;
  relation_type: string;
  score: number;
  confidence: number;
  explanation: string;
  evidence_text: string | null;
  problem_overlap: number | null;
  method_similarity: number | null;
  lineage_strength: number | null;
  comparison_sections?: Record<string, string> | null;
  result_status: "created_relation" | "updated_relation" | "skipped_low_score" | "suggested_for_locked_relation" | "failed";
  created_at: string;
}

export interface PaperGraph {
  center_paper_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  relation_counts: Record<string, number>;
  graph_scope: "local_1hop";
}

export interface PaperDetail extends PaperSummary {
  authors: string | null;
  abstract: string | null;
  published_at: string | null;
  version: string | null;
  categories: string | null;
  papers_cool_url: string | null;
  arxiv_url: string | null;
  pdf_url: string | null;
  created_at: string;
  updated_at: string;
  last_read_at: string | null;
  snapshots: InterpretationSnapshot[];
  notes: PersonalNote[];
  relations: PaperRelation[];
}

export interface ListPapersParams {
  q?: string;
  status?: string;
}

export interface DuplicatePaperSummary {
  id: string;
  title: string | null;
  arxiv_id: string | null;
}

export interface DuplicatePaperGroup {
  key: string;
  reason: string;
  papers: DuplicatePaperSummary[];
}
