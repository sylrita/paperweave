import { FormEvent, useEffect, useMemo, useState } from "react";
import type { AiRelationSettings, PaperGraph, PaperRelation, PaperSummary, RelationAnalysisResult } from "../types";

export interface RelationWorkbenchLabels {
  heading: string;
  targetPaper: string;
  selectPaper: string;
  relationType: string;
  relatedTo: string;
  buildsOn: string;
  contrastsWith: string;
  usesMethod: string;
  explanation: string;
  evidence: string;
  add: string;
  adding: string;
  edit: string;
  delete: string;
  editRelationType: string;
  editExplanation: string;
  editEvidence: string;
  save: string;
  relationSummary: string;
  selectedRelation: string;
  openPaper: string;
  makeCenter: string;
  aiAnalyzeCurrent: string;
  aiAnalyzeSelected: string;
  aiAnalyzeSelection: string;
  aiNotConfigured: string;
  aiReady: string;
  aiRunning: string;
  aiFailed: string;
  topK: string;
  autoAnalyzeOnImport: string;
  lockedRelation: string;
  aiRelationControls: string;
  aiSuggestion: string;
  manualCorrection: string;
  showManualCorrection: string;
  hideManualCorrection: string;
  selectedSet: string;
  selectedSetCount: (count: number) => string;
  analysisSummary: string;
  relationTargetRequired: string;
  relationExplanationRequired: string;
  relationDetail: string;
  relationScore: string;
  relationConfidence: string;
  problemOverlap: string;
  methodSimilarity: string;
  lineageStrength: string;
}

interface RelationWorkbenchProps {
  paperId: string;
  papers: PaperSummary[];
  relations: PaperRelation[];
  graph: PaperGraph | null;
  selectedNodeId: string | null;
  selectedPaperIds?: string[];
  selectedEdgeId: string | null;
  createRelation: (input: Omit<PaperRelation, "id" | "created_at" | "updated_at" | "created_by" | "is_deleted" | "ai_score" | "ai_confidence" | "ai_model" | "ai_generated_at" | "problem_overlap" | "method_similarity" | "lineage_strength" | "generation_status" | "user_locked">) => Promise<PaperRelation>;
  updateRelation: (id: string, input: Partial<Pick<PaperRelation, "relation_type" | "explanation" | "evidence_text">>) => Promise<PaperRelation>;
  deleteRelation: (id: string) => Promise<unknown>;
  onChanged: () => void;
  onSelectEdge: (edgeId: string | null) => void;
  onOpenPaper: (paperId: string) => void;
  aiSettings: AiRelationSettings | null;
  topK: number;
  analysisStatus: "idle" | "running" | "failed";
  analysisError: string | null;
  analysisResults: RelationAnalysisResult[];
  onTopKChange: (topK: number) => void;
  onAutoAnalyzeChange: (autoAnalyzeOnImport: boolean) => void;
  onAnalyzeCurrent: () => void;
  onAnalyzeSelected: () => void;
  onAnalyzeSelection?: () => void;
  labels: RelationWorkbenchLabels;
}

const relationTypeLabels = (labels: RelationWorkbenchLabels) => ({
  RELATED_TO: labels.relatedTo,
  BUILDS_ON: labels.buildsOn,
  CONTRASTS_WITH: labels.contrastsWith,
  USES_METHOD: labels.usesMethod,
});

function scoreLabel(label: string, value: number | null) {
  return value === null ? null : `${label} ${value.toFixed(2)}`;
}

export function RelationWorkbench({
  paperId,
  papers,
  relations,
  graph,
  selectedNodeId,
  selectedPaperIds,
  selectedEdgeId,
  createRelation,
  updateRelation,
  deleteRelation,
  onChanged,
  onSelectEdge,
  onOpenPaper,
  aiSettings,
  topK,
  analysisStatus,
  analysisError,
  analysisResults,
  onTopKChange,
  onAutoAnalyzeChange,
  onAnalyzeCurrent,
  onAnalyzeSelected,
  onAnalyzeSelection,
  labels,
}: RelationWorkbenchProps) {
  const [targetPaperId, setTargetPaperId] = useState("");
  const [relationType, setRelationType] = useState("RELATED_TO");
  const [explanation, setExplanation] = useState("");
  const [evidenceText, setEvidenceText] = useState("");
  const [editingRelationId, setEditingRelationId] = useState<string | null>(selectedEdgeId);
  const [editRelationType, setEditRelationType] = useState("RELATED_TO");
  const [editExplanation, setEditExplanation] = useState("");
  const [editEvidenceText, setEditEvidenceText] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isManualFormOpen, setIsManualFormOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const typeLabels = relationTypeLabels(labels);
  const editingRelation = relations.find((relation) => relation.id === editingRelationId) ?? null;
  const selectedPaper = selectedNodeId ? papers.find((paper) => paper.id === selectedNodeId) ?? null : null;
  const selectedPaperSet = useMemo(() => {
    const ids = selectedPaperIds && selectedPaperIds.length > 0 ? selectedPaperIds : [paperId];
    return ids.map((id) => papers.find((paper) => paper.id === id)).filter((paper): paper is PaperSummary => Boolean(paper));
  }, [paperId, papers, selectedPaperIds]);
  const focusedRelation = useMemo(() => {
    const selectedRelation = relations.find((relation) => relation.id === selectedEdgeId);
    if (selectedRelation) return selectedRelation;
    if (selectedNodeId && selectedNodeId !== paperId) {
      return relations.find((relation) => (
        [relation.source_paper_id, relation.target_paper_id].includes(paperId)
        && [relation.source_paper_id, relation.target_paper_id].includes(selectedNodeId)
      )) ?? null;
    }
    return editingRelation;
  }, [editingRelation, paperId, relations, selectedEdgeId, selectedNodeId]);
  const aiAvailable = Boolean(aiSettings?.enabled);
  const isAnalyzing = analysisStatus === "running";
  const aiStatusLabel = analysisStatus === "running"
    ? labels.aiRunning
    : analysisStatus === "failed"
      ? labels.aiFailed
      : aiAvailable
        ? `${labels.aiReady} · ${aiSettings?.provider ?? "ai"} · ${aiSettings?.model ?? ""}`
        : labels.aiNotConfigured;
  const latestSuggestion = [...analysisResults].reverse().find((result) => {
    if (result.result_status !== "suggested_for_locked_relation" || !editingRelation) return false;
    return new Set([result.source_paper_id, result.target_paper_id]).size === 2
      && [result.source_paper_id, result.target_paper_id].includes(editingRelation.source_paper_id)
      && [result.source_paper_id, result.target_paper_id].includes(editingRelation.target_paper_id);
  });

  useEffect(() => {
    if (selectedNodeId && selectedNodeId !== paperId) {
      setTargetPaperId(selectedNodeId);
    }
  }, [paperId, selectedNodeId]);

  useEffect(() => {
    if (!selectedEdgeId) {
      setEditingRelationId(null);
      return;
    }
    const relation = relations.find((candidate) => candidate.id === selectedEdgeId);
    if (!relation) {
      setEditingRelationId(null);
      return;
    }
    setEditingRelationId(relation.id);
    setEditRelationType(relation.relation_type);
    setEditExplanation(relation.explanation);
    setEditEvidenceText(relation.evidence_text ?? "");
  }, [relations, selectedEdgeId]);

  const relationCounts = useMemo(() => Object.entries(graph?.relation_counts ?? {}), [graph]);
  const analysisSummary = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const result of analysisResults) {
      counts[result.result_status] = (counts[result.result_status] ?? 0) + 1;
    }
    return Object.entries(counts);
  }, [analysisResults]);

  function paperLabel(paper: PaperSummary | undefined) {
    return paper?.title || paper?.arxiv_id || "Untitled paper";
  }

  function relatedPaperId(relation: PaperRelation) {
    return relation.source_paper_id === paperId ? relation.target_paper_id : relation.source_paper_id;
  }

  function beginEdit(relation: PaperRelation) {
    onSelectEdge(relation.id);
    setEditingRelationId(relation.id);
    setEditRelationType(relation.relation_type);
    setEditExplanation(relation.explanation);
    setEditEvidenceText(relation.evidence_text ?? "");
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!targetPaperId) {
      setError(labels.relationTargetRequired);
      return;
    }
    if (!explanation.trim()) {
      setError(labels.relationExplanationRequired);
      return;
    }
    setIsSubmitting(true);
    try {
      await createRelation({
        source_paper_id: paperId,
        target_paper_id: targetPaperId,
        relation_type: relationType,
        explanation: explanation.trim(),
        evidence_text: evidenceText.trim() || null,
      });
      setTargetPaperId("");
      setExplanation("");
      setEvidenceText("");
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to add relation.");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingRelation || !editExplanation.trim()) return;
    setError(null);
    try {
      await updateRelation(editingRelation.id, {
        relation_type: editRelationType,
        explanation: editExplanation.trim(),
        evidence_text: editEvidenceText.trim() || null,
      });
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to update relation.");
    }
  }

  async function handleDelete(relationId: string) {
    setError(null);
    try {
      await deleteRelation(relationId);
      onSelectEdge(null);
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to delete relation.");
    }
  }

  return (
    <aside className="relation-workbench" aria-labelledby="relation-workbench-heading">
      <header className="relation-workbench-header">
        <h3 id="relation-workbench-heading">{labels.heading}</h3>
        {selectedPaper && selectedPaper.id !== paperId && (
          <div className="selected-node-actions">
            <span>{paperLabel(selectedPaper)}</span>
            <button type="button" className="secondary-button compact-button" onClick={() => onOpenPaper(selectedPaper.id)}>{labels.openPaper}</button>
            <button type="button" className="secondary-button compact-button" onClick={() => onOpenPaper(selectedPaper.id)}>{labels.makeCenter}</button>
          </div>
        )}
      </header>

      <section className="relation-summary" aria-label={labels.relationSummary}>
        <strong>{labels.relationSummary}</strong>
        {relationCounts.length === 0 ? <span>0</span> : relationCounts.map(([type, count]) => (
          <span key={type}>{type}: {count}</span>
        ))}
      </section>

      <section className="ai-relation-controls" aria-label={labels.aiRelationControls}>
        <div className="ai-relation-control-row">
          <label className="field ai-top-k-field">{labels.topK}
            <input type="number" min="1" max="20" value={topK} onChange={(event) => onTopKChange(Number(event.target.value))} />
          </label>
          <span className="status-chip" aria-live="polite">{aiStatusLabel}</span>
        </div>
        <label className="checkbox-field">
          <input type="checkbox" checked={aiSettings?.auto_analyze_on_import ?? false} disabled={!aiSettings} onChange={(event) => onAutoAnalyzeChange(event.target.checked)} />
          {labels.autoAnalyzeOnImport}
        </label>
        {analysisError && <p className="form-error compact-error" role="alert">{analysisError}</p>}
        <div className="selected-paper-set" aria-label={labels.selectedSet}>
          <div>
            <strong>{labels.selectedSet}</strong>
            <span>{labels.selectedSetCount(selectedPaperSet.length)}</span>
          </div>
          {selectedPaperSet.length > 0 && (
            <ol>
              {selectedPaperSet.map((paper) => <li key={paper.id}>{paperLabel(paper)}</li>)}
            </ol>
          )}
        </div>
        <div className="ai-relation-actions">
          <button type="button" className="secondary-button compact-button" disabled={!aiAvailable || isAnalyzing} onClick={onAnalyzeCurrent}>{labels.aiAnalyzeCurrent}</button>
          <button
            type="button"
            className="primary-button compact-button"
            disabled={!aiAvailable || isAnalyzing || selectedPaperSet.length < 2 || !onAnalyzeSelection}
            onClick={onAnalyzeSelection}
          >
            {labels.aiAnalyzeSelection}
          </button>
          <button type="button" className="secondary-button compact-button" disabled={!aiAvailable || isAnalyzing || !focusedRelation} onClick={onAnalyzeSelected}>{labels.aiAnalyzeSelected}</button>
        </div>
      </section>

      {latestSuggestion && (
        <section className="ai-relation-suggestion" aria-live="polite">
          <strong>{labels.aiSuggestion}</strong>
          <span>{latestSuggestion.relation_type}: {latestSuggestion.explanation}</span>
        </section>
      )}

      {analysisSummary.length > 0 && (
        <section className="relation-summary" aria-label={labels.analysisSummary}>
          <strong>{labels.analysisSummary}</strong>
          {analysisSummary.map(([status, count]) => (
            <span key={status}>{status}: {count}</span>
          ))}
        </section>
      )}

      <ul className="relation-card-list">
        {relations.map((relation) => {
          const target = papers.find((paper) => paper.id === relatedPaperId(relation));
          const problemScore = scoreLabel(labels.problemOverlap, relation.problem_overlap);
          const methodScore = scoreLabel(labels.methodSimilarity, relation.method_similarity);
          const lineageScore = scoreLabel(labels.lineageStrength, relation.lineage_strength);
          return (
            <li key={relation.id} className={relation.id === selectedEdgeId ? "relation-card selected" : "relation-card"}>
              <button type="button" className="relation-card-main" onClick={() => beginEdit(relation)}>
                <strong>{paperLabel(target)}</strong>
                <span>{relation.relation_type}: {relation.explanation}</span>
                {relation.evidence_text && <small>{relation.evidence_text}</small>}
                <span className="relation-ai-metadata">
                  <span>{relation.generation_status}</span>
                  {relation.ai_score !== null && <span>{relation.ai_score.toFixed(2)}</span>}
                  {relation.ai_confidence !== null && <span>{relation.ai_confidence.toFixed(2)}</span>}
                  {relation.ai_model && <span>{relation.ai_model}</span>}
                  {problemScore && <span>{problemScore}</span>}
                  {methodScore && <span>{methodScore}</span>}
                  {lineageScore && <span>{lineageScore}</span>}
                  {relation.user_locked && <span>{labels.lockedRelation}</span>}
                </span>
              </button>
              <div className="relation-card-actions">
                <button type="button" className="secondary-button compact-button" onClick={() => beginEdit(relation)}>{labels.edit}</button>
                <button type="button" className="secondary-button compact-button" onClick={() => { void handleDelete(relation.id); }}>{labels.delete}</button>
              </div>
            </li>
          );
        })}
      </ul>

      {isManualFormOpen && editingRelation && (
        <form className="form-grid selected-relation-card" onSubmit={handleUpdate} aria-label={labels.selectedRelation}>
          <label className="field">{labels.editRelationType}
            <select value={editRelationType} onChange={(event) => setEditRelationType(event.target.value)}>
              {Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="field">{labels.editExplanation}
            <textarea value={editExplanation} onChange={(event) => setEditExplanation(event.target.value)} />
          </label>
          <label className="field">{labels.editEvidence}
            <textarea value={editEvidenceText} onChange={(event) => setEditEvidenceText(event.target.value)} />
          </label>
          <button type="submit" className="primary-button">{labels.save}</button>
        </form>
      )}

      <button
        type="button"
        className="secondary-button compact-button"
        onClick={() => setIsManualFormOpen((value) => !value)}
      >
        {isManualFormOpen ? labels.hideManualCorrection : labels.showManualCorrection}
      </button>
      {isManualFormOpen && (
        <form className="form-grid" onSubmit={handleCreate} noValidate>
          <label className="field">{labels.targetPaper}
            <select required value={targetPaperId} onChange={(event) => { setTargetPaperId(event.target.value); setError(null); }}>
              <option value="">{labels.selectPaper}</option>
              {papers.filter((paper) => paper.id !== paperId).map((paper) => (
                <option key={paper.id} value={paper.id}>{paperLabel(paper)}</option>
              ))}
            </select>
          </label>
          <label className="field">{labels.relationType}
            <select value={relationType} onChange={(event) => setRelationType(event.target.value)}>
              {Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="field">{labels.explanation}
            <textarea required value={explanation} onChange={(event) => { setExplanation(event.target.value); setError(null); }} />
          </label>
          <label className="field">{labels.evidence}
            <textarea value={evidenceText} onChange={(event) => setEvidenceText(event.target.value)} />
          </label>
          <button type="submit" className="primary-button" disabled={isSubmitting}>{isSubmitting ? labels.adding : labels.add}</button>
        </form>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
    </aside>
  );
}
