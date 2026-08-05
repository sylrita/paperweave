import type {
  AiRelationSettings,
  ImportResult,
  InterpretationSnapshot,
  ListPapersParams,
  DuplicatePaperGroup,
  PaperDetail,
  PaperGraph,
  PaperRelation,
  PaperSummary,
  PersonalNote,
  RelationAnalysisTask,
} from "./types";

export async function fetchJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });

  if (!response.ok) {
    const body = await response.text();
    let message = body;
    try {
      const parsed = JSON.parse(body) as { detail?: unknown };
      if (typeof parsed.detail === "string" && parsed.detail.trim()) {
        message = parsed.detail;
      }
    } catch {
      message = body;
    }
    throw new Error(message || `Request failed with ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export const ApiClient = {
  createImport(inputText: string) {
    return fetchJson<ImportResult>("/api/imports", {
      method: "POST",
      body: JSON.stringify({ input_text: inputText }),
    });
  },
  listPapers(params: ListPapersParams = {}) {
    const query = new URLSearchParams();
    if (params.q) query.set("q", params.q);
    if (params.status) query.set("status", params.status);
    const suffix = query.size ? `?${query}` : "";
    return fetchJson<{ items: PaperSummary[] }>(`/api/papers${suffix}`);
  },
  listRecentNotes() {
    return fetchJson<{ items: PersonalNote[] }>("/api/notes/recent");
  },
  getPaper(id: string) {
    return fetchJson<PaperDetail>(`/api/papers/${id}`);
  },
  getPaperGraph(id: string, topK?: number) {
    const suffix = topK === undefined ? "" : `?top_k=${topK}&sort=score`;
    return fetchJson<PaperGraph>(`/api/papers/${id}/graph${suffix}`);
  },
  getAiRelationSettings() {
    return fetchJson<AiRelationSettings>("/api/settings/ai-relations");
  },
  updateAiRelationSettings(input: Partial<Pick<AiRelationSettings, "top_k" | "auto_analyze_on_import" | "enabled" | "model">>) {
    return fetchJson<AiRelationSettings>("/api/settings/ai-relations", {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  },
  analyzePaperRelations(id: string, input: { top_k: number; force?: boolean; output_language?: "zh" | "en" }) {
    return fetchJson<RelationAnalysisTask>(`/api/papers/${id}/relations/analyze`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
  analyzeRelationPair(input: { source_paper_id: string; target_paper_id: string; force?: boolean; output_language?: "zh" | "en" }) {
    return fetchJson<RelationAnalysisTask>("/api/relations/analyze-pair", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
  getRelationAnalysisTask(id: string) {
    return fetchJson<RelationAnalysisTask>(`/api/relation-analysis-tasks/${id}`);
  },
  addNote(paperId: string, input: Omit<PersonalNote, "id" | "created_at" | "updated_at" | "paper_id">) {
    return fetchJson<PersonalNote>(`/api/papers/${paperId}/notes`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
  saveManualInterpretation(paperId: string, input: { page_url: string; markdown: string }) {
    return fetchJson<InterpretationSnapshot>(`/api/papers/${paperId}/interpretation`, {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
  createRelation(input: Omit<PaperRelation, "id" | "created_at" | "updated_at" | "created_by" | "is_deleted" | "ai_score" | "ai_confidence" | "ai_model" | "ai_generated_at" | "problem_overlap" | "method_similarity" | "lineage_strength" | "generation_status" | "user_locked">) {
    return fetchJson<PaperRelation>("/api/relations", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },
  updateRelation(id: string, input: Partial<Pick<PaperRelation, "relation_type" | "explanation" | "evidence_text">>) {
    return fetchJson<PaperRelation>(`/api/relations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    });
  },
  deleteRelation(id: string) {
    return fetchJson<{ id: string; deleted: boolean }>(`/api/relations/${id}`, { method: "DELETE" });
  },
  recapturePaper(id: string) {
    return fetchJson<{ paper: PaperSummary; snapshot: InterpretationSnapshot }>(`/api/papers/${id}/recapture`, { method: "POST" });
  },
  deletePapers(paperIds: string[]) {
    return fetchJson<{ deleted_ids: string[]; deleted_count: number }>("/api/papers", {
      method: "DELETE",
      body: JSON.stringify({ paper_ids: paperIds }),
    });
  },
  listDuplicates() {
    return fetchJson<{ groups: DuplicatePaperGroup[] }>("/api/papers/duplicates");
  },
  createBackup() {
    return fetchJson<{ path: string }>("/api/backups", { method: "POST" });
  },
  async importBackup(file: File) {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch("/api/backups/import", {
      method: "POST",
      body,
    });
    if (!response.ok) {
      const responseBody = await response.text();
      throw new Error(responseBody || `Request failed with ${response.status}`);
    }
    return response.json() as Promise<{ imported: boolean; restore_point: string }>;
  },
};
