import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiClient } from "../api";
import type { AiRelationSettings, PaperGraph, PaperRelation, PaperSummary, RelationAnalysisResult } from "../types";
import { RelationComparisonReport, type RelationComparisonReportLabels } from "./RelationComparisonReport";
import { RelationsPanel } from "./RelationsPanel";
import type { RelationWorkbenchLabels } from "./RelationWorkbench";

type RelationSortKey = "relevance" | "confidence" | "problem" | "method" | "lineage";

export interface GraphPanelLabels extends RelationWorkbenchLabels, RelationComparisonReportLabels {
  graphTitle: string;
  fitGraph: string;
  zoomIn: string;
  zoomOut: string;
  resetGraph: string;
  centerGraph: string;
  noGraphRelations: string;
  graphLoadError: string;
  relationLibrary: string;
  analyzeAllRelations: string;
  analyzeCurrentPair: string;
  noPairRelation: string;
  sortBy: string;
  sortRelevance: string;
  sortConfidence: string;
  sortProblem: string;
  sortMethod: string;
  sortLineage: string;
}

interface GraphPanelProps {
  paperId: string;
  language?: "zh" | "en";
  papers: PaperSummary[];
  relations: PaperRelation[];
  getPaperGraph: (paperId: string, topK?: number) => Promise<PaperGraph>;
  createRelation: (input: Omit<PaperRelation, "id" | "created_at" | "updated_at" | "created_by" | "is_deleted" | "ai_score" | "ai_confidence" | "ai_model" | "ai_generated_at" | "problem_overlap" | "method_similarity" | "lineage_strength" | "generation_status" | "user_locked">) => Promise<PaperRelation>;
  updateRelation: (id: string, input: Partial<Pick<PaperRelation, "relation_type" | "explanation" | "evidence_text">>) => Promise<PaperRelation>;
  deleteRelation: (id: string) => Promise<unknown>;
  onChanged: () => void;
  onOpenPaper?: (paperId: string) => void;
  labels: GraphPanelLabels;
}

export function GraphPanel({
  paperId,
  language = "zh",
  papers,
  relations,
  getPaperGraph,
  createRelation,
  updateRelation,
  deleteRelation,
  onChanged,
  onOpenPaper,
  labels,
}: GraphPanelProps) {
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [selectedComparePaperId, setSelectedComparePaperId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [aiSettings, setAiSettings] = useState<AiRelationSettings | null>(null);
  const [topKText, setTopKText] = useState("5");
  const [sortKey, setSortKey] = useState<RelationSortKey>("relevance");
  const [analysisStatus, setAnalysisStatus] = useState<"idle" | "running" | "failed">("idle");
  const [analysisTaskId, setAnalysisTaskId] = useState<string | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [analysisResults, setAnalysisResults] = useState<RelationAnalysisResult[]>([]);
  const [isManualCorrectionOpen, setIsManualCorrectionOpen] = useState(false);

  function relationForPaper(candidatePaperId: string) {
    return relations.find((relation) => (
      [relation.source_paper_id, relation.target_paper_id].includes(paperId)
      && [relation.source_paper_id, relation.target_paper_id].includes(candidatePaperId)
    )) ?? null;
  }

  function sortValue(relation: PaperRelation | null, key: RelationSortKey) {
    if (!relation) return -1;
    if (key === "relevance") return relation.ai_score ?? -1;
    if (key === "confidence") return relation.ai_confidence ?? -1;
    if (key === "problem") return relation.problem_overlap ?? -1;
    if (key === "method") return relation.method_similarity ?? -1;
    return relation.lineage_strength ?? -1;
  }

  const relationCandidates = useMemo(() => {
    const candidates = papers.filter((paper) => paper.id !== paperId && paper.import_status === "captured");
    return candidates.sort((left, right) => {
      const leftRelation = relationForPaper(left.id);
      const rightRelation = relationForPaper(right.id);
      const leftScore = sortValue(leftRelation, sortKey);
      const rightScore = sortValue(rightRelation, sortKey);
      if (rightScore !== leftScore) return rightScore - leftScore;
      return (left.title || left.arxiv_id || "").localeCompare(right.title || right.arxiv_id || "");
    });
  }, [paperId, papers, relations, sortKey]);

  const displayTopK = Math.max(1, Math.min(relationCandidates.length || 1, Number(topKText) || 1));
  const displayedRelationCandidates = relationCandidates.slice(0, displayTopK);

  const selectedComparePaper = relationCandidates.find((paper) => paper.id === selectedComparePaperId)
    ?? relationCandidates[0]
    ?? null;

  function analysisFailureMessage(task: { error_message?: string | null; current_step?: string | null }) {
    return task.error_message || task.current_step || labels.aiFailed;
  }

  function caughtFailureMessage(caughtError: unknown) {
    return caughtError instanceof Error ? caughtError.message : labels.aiFailed;
  }

  const keepsSelectedProtectedRelation = useCallback((results: RelationAnalysisResult[]) => {
    const selectedRelation = relations.find((relation) => relation.id === selectedEdgeId);
    if (!selectedRelation || (selectedRelation.created_by === "ai" && !selectedRelation.user_locked)) return false;
    return results.some((result) => (
      result.result_status === "suggested_for_locked_relation"
      && [result.source_paper_id, result.target_paper_id].includes(selectedRelation.source_paper_id)
      && [result.source_paper_id, result.target_paper_id].includes(selectedRelation.target_paper_id)
    ));
  }, [relations, selectedEdgeId]);

  const loadGraph = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      await getPaperGraph(paperId);
    } catch {
      setLoadError(labels.graphLoadError);
    } finally {
      setIsLoading(false);
    }
  }, [getPaperGraph, labels.graphLoadError, paperId]);

  useEffect(() => {
    setSelectedEdgeId(null);
    setSelectedComparePaperId(null);
    setIsManualCorrectionOpen(false);
    void loadGraph();
  }, [loadGraph, paperId]);

  useEffect(() => {
    if (relationCandidates.length === 0) {
      setSelectedComparePaperId(null);
      return;
    }
    setSelectedComparePaperId((currentId) => (
      currentId && relationCandidates.some((paper) => paper.id === currentId)
        ? currentId
        : relationCandidates[0].id
    ));
  }, [relationCandidates]);

  useEffect(() => {
    let active = true;
    void ApiClient.getAiRelationSettings().then((settings) => {
      if (!active) return;
      setAiSettings(settings);
      setTopKText(String(settings.top_k));
    }).catch(() => {
      if (active) setAiSettings(null);
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!analysisTaskId) return;

    let active = true;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const task = await ApiClient.getRelationAnalysisTask(analysisTaskId);
        if (!active) return;
        if (task.status === "completed") {
          const results = task.results ?? [];
          setAnalysisResults(results);
          setAnalysisTaskId(null);
          setAnalysisStatus("idle");
          if (!keepsSelectedProtectedRelation(results)) setSelectedEdgeId(null);
          onChanged();
          await loadGraph();
        } else if (task.status === "failed") {
          setAnalysisResults(task.results ?? []);
          setAnalysisTaskId(null);
          setAnalysisStatus("failed");
          setAnalysisError(analysisFailureMessage(task));
        } else {
          timer = window.setTimeout(poll, 1_000);
        }
      } catch (caughtError) {
        if (!active) return;
        setAnalysisTaskId(null);
        setAnalysisStatus("failed");
        setAnalysisError(caughtFailureMessage(caughtError));
      }
    };

    timer = window.setTimeout(poll, 1_000);
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [analysisTaskId, keepsSelectedProtectedRelation, loadGraph, onChanged]);

  async function runAnalysis(run: () => ReturnType<typeof ApiClient.analyzePaperRelations>) {
    setAnalysisStatus("running");
    setAnalysisError(null);
    setAnalysisResults([]);
    try {
      const task = await run();
      if (task.status === "completed") {
        const results = task.results ?? [];
        setAnalysisResults(results);
        setAnalysisStatus("idle");
        setAnalysisError(null);
        if (!keepsSelectedProtectedRelation(results)) setSelectedEdgeId(null);
        onChanged();
        await loadGraph();
      } else if (task.status === "failed") {
        setAnalysisResults(task.results ?? []);
        setAnalysisStatus("failed");
        setAnalysisError(analysisFailureMessage(task));
      } else {
        setAnalysisTaskId(task.id);
      }
    } catch (caughtError) {
      setAnalysisStatus("failed");
      setAnalysisError(caughtFailureMessage(caughtError));
    }
  }

  function handleAnalyzeAllRelations() {
    const candidateCount = Math.max(1, relationCandidates.length);
    void runAnalysis(() => ApiClient.analyzePaperRelations(paperId, { top_k: candidateCount, force: true, output_language: language }));
  }

  function selectedRelationForAnalysis() {
    return relations.find((candidate) => candidate.id === selectedEdgeId) ?? null;
  }

  function focusedRelation() {
    if (selectedComparePaper) return relationForPaper(selectedComparePaper.id);
    return selectedRelationForAnalysis();
  }

  function handleAnalyzeSelected() {
    const relation = selectedRelationForAnalysis();
    const targetPaperId = selectedComparePaper?.id ?? (relation
      ? relation.source_paper_id === paperId ? relation.target_paper_id : relation.source_paper_id
      : null);
    if (!targetPaperId) return;
    void runAnalysis(() => ApiClient.analyzeRelationPair({
      source_paper_id: paperId,
      target_paper_id: targetPaperId,
      force: true,
      output_language: language,
    }));
  }

  function paperLabel(paper: PaperSummary) {
    return paper.title || paper.arxiv_id || "Untitled paper";
  }

  function relationCardLabel(paper: PaperSummary, relation: PaperRelation | null) {
    return `${paperLabel(paper)} ${relation?.relation_type ?? "NO_ANALYSIS"}`;
  }

  function metricLabel(label: string, value: number | null | undefined) {
    return `${label} ${value === null || value === undefined ? "-" : value.toFixed(2)}`;
  }

  const sortOptions: Array<{ key: RelationSortKey; label: string }> = [
    { key: "relevance", label: labels.sortRelevance },
    { key: "confidence", label: labels.sortConfidence },
    { key: "problem", label: labels.sortProblem },
    { key: "method", label: labels.sortMethod },
    { key: "lineage", label: labels.sortLineage },
  ];

  return (
    <section className="graph-panel" aria-labelledby="graph-panel-heading">
      <div className="section-heading">
        <h3 id="graph-panel-heading">{labels.graphTitle}</h3>
        {isLoading && <span>{labels.graphTitle}</span>}
      </div>
      {loadError && (
        <div className="graph-error-row">
          <p className="form-error" role="alert">{loadError}</p>
          <button type="button" className="secondary-button compact-button" onClick={() => { void loadGraph(); }}>
            {loadError}
          </button>
        </div>
      )}
      <div className="relation-reader-layout">
        <aside className="relation-library-panel" aria-label={labels.relationLibrary}>
          <div className="relation-reader-toolbar">
            <button
              type="button"
              className="primary-button compact-button"
              disabled={!aiSettings?.enabled || analysisStatus === "running" || relationCandidates.length === 0}
              onClick={handleAnalyzeAllRelations}
            >
              {labels.analyzeAllRelations}
            </button>
            <label className="field relation-top-k-field">
              {labels.topK}
              <input
                type="number"
                min="1"
                max={Math.max(1, relationCandidates.length)}
                value={topKText}
                onChange={(event) => setTopKText(event.target.value)}
                onBlur={() => {
                  if (!topKText) setTopKText("1");
                }}
              />
            </label>
            <span className="status-chip" aria-live="polite">
              {analysisStatus === "running"
                ? labels.aiRunning
                : analysisStatus === "failed"
                  ? labels.aiFailed
                  : aiSettings?.enabled
                    ? `${labels.aiReady} · ${aiSettings.provider} · ${aiSettings.model}`
                    : labels.aiNotConfigured}
            </span>
          </div>
          <div className="relation-sort-tabs" aria-label={labels.sortBy}>
            {sortOptions.map((option) => (
              <button
                key={option.key}
                type="button"
                className={option.key === sortKey ? "relation-sort-tab selected" : "relation-sort-tab"}
                aria-pressed={option.key === sortKey}
                onClick={() => setSortKey(option.key)}
              >
                {option.label}
              </button>
            ))}
          </div>
          {analysisError && <p className="form-error compact-error" role="alert">{analysisError}</p>}
          <ul className="relation-library-list">
            {displayedRelationCandidates.map((paper) => {
              const relation = relationForPaper(paper.id);
              const metrics = [
                metricLabel(labels.relationScore, relation?.ai_score),
                metricLabel(labels.relationConfidence, relation?.ai_confidence),
                metricLabel(labels.problemOverlap, relation?.problem_overlap),
                metricLabel(labels.methodSimilarity, relation?.method_similarity),
                metricLabel(labels.lineageStrength, relation?.lineage_strength),
              ];
              return (
                <li key={paper.id}>
                  <button
                    type="button"
                    className={paper.id === selectedComparePaper?.id ? "relation-library-item selected" : "relation-library-item"}
                    aria-pressed={paper.id === selectedComparePaper?.id}
                    onClick={() => {
                      setSelectedComparePaperId(paper.id);
                      setSelectedEdgeId(relation?.id ?? null);
                    }}
                  >
                    <strong>{paperLabel(paper)}</strong>
                    <span>{paper.arxiv_id ?? paper.import_status}</span>
                    <small>{relationCardLabel(paper, relation)}</small>
                    <span className="relation-library-metrics">
                      {metrics.map((metric) => <span key={metric}>{metric}</span>)}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </aside>
        <main className="relation-reader-panel">
          <div className="relation-reader-actions">
            {onOpenPaper && selectedComparePaper && (
              <button
                type="button"
                className="secondary-button compact-button"
                onClick={() => onOpenPaper(selectedComparePaper.id)}
              >
                {labels.openPaper}
              </button>
            )}
            <button
              type="button"
              className="primary-button compact-button"
              disabled={!aiSettings?.enabled || analysisStatus === "running" || !selectedComparePaper}
              onClick={handleAnalyzeSelected}
            >
              {labels.analyzeCurrentPair}
            </button>
          </div>
          <RelationComparisonReport
            paperId={paperId}
            papers={papers}
            relation={focusedRelation()}
            targetPaper={selectedComparePaper}
            emptyMessage={selectedComparePaper ? labels.noPairRelation : labels.noSelectedRelation}
            labels={labels}
          />
          {analysisResults.length > 0 && (
            <section className="ai-relation-suggestion" aria-live="polite">
              <strong>{labels.aiSuggestion}</strong>
              {analysisResults.map((result) => (
                <span key={result.id}>{result.relation_type}: {result.explanation}</span>
              ))}
            </section>
          )}
        </main>
      </div>
      <div className="relation-reader-actions">
        <button
          type="button"
          className="secondary-button compact-button"
          aria-expanded={isManualCorrectionOpen}
          aria-controls={`manual-correction-${paperId}`}
          onClick={() => setIsManualCorrectionOpen((value) => !value)}
        >
          {isManualCorrectionOpen
            ? labels.hideManualCorrection
            : labels.showManualCorrection}
        </button>
      </div>
      {isManualCorrectionOpen && (
        <section
          id={`manual-correction-${paperId}`}
          className="relation-workbench"
          aria-label={labels.manualCorrection}
        >
          <RelationsPanel
            paperId={paperId}
            papers={papers}
            relations={relations}
            createRelation={createRelation}
            updateRelation={updateRelation}
            deleteRelation={deleteRelation}
            onChanged={onChanged}
            labels={labels}
          />
        </section>
      )}
    </section>
  );
}
