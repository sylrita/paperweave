import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient } from "../api";
import { GraphPanel } from "./GraphPanel";
import type { PaperGraph, PaperRelation, PaperSummary } from "../types";

const papers: PaperSummary[] = [
  { id: "p1", arxiv_id: "2401.1", title: "Center Paper", import_status: "captured" },
  { id: "p2", arxiv_id: "2401.2", title: "Target Paper", import_status: "captured" },
  { id: "p3", arxiv_id: "2401.3", title: "Neighbor Paper", import_status: "captured" },
  { id: "p4", arxiv_id: "2401.4", title: "Method Paper", import_status: "captured" },
];

const relations: PaperRelation[] = [
  {
    id: "r1",
    source_paper_id: "p1",
    target_paper_id: "p2",
    relation_type: "RELATED_TO",
    explanation: "Shares task.",
    evidence_text: null,
    created_at: "now",
    updated_at: "now",
    created_by: "manual",
    is_deleted: false,
    ai_score: 0.88,
    ai_confidence: 0.77,
    ai_model: "fake-model",
    ai_generated_at: "now",
    problem_overlap: 0.71,
    method_similarity: 0.82,
    lineage_strength: 0.33,
    generation_status: "completed",
    user_locked: false,
    comparison_sections: {
      problem_comparison: "Both papers target robot generalization.",
      method_comparison: "Both compare policy learning methods.",
      overall_judgment: "They should be connected.",
    },
  },
  {
    id: "r2",
    source_paper_id: "p1",
    target_paper_id: "p4",
    relation_type: "USES_METHOD",
    explanation: "Shares method.",
    evidence_text: null,
    created_at: "now",
    updated_at: "now",
    created_by: "ai",
    is_deleted: false,
    ai_score: 0.62,
    ai_confidence: 0.91,
    ai_model: "fake-model",
    ai_generated_at: "now",
    problem_overlap: 0.46,
    method_similarity: 0.96,
    lineage_strength: 0.22,
    generation_status: "completed",
    user_locked: false,
    comparison_sections: {
      problem_comparison: "The problem setting is adjacent.",
      method_comparison: "The method pipeline is highly similar.",
      overall_judgment: "Useful method neighbor.",
    },
  },
];

const graph: PaperGraph = {
  center_paper_id: "p1",
  graph_scope: "local_1hop",
  relation_counts: { RELATED_TO: 1 },
  nodes: [
    { id: "p1", paper_id: "p1", title: "Center Paper", arxiv_id: "2401.1", import_status: "captured", is_center: true, degree: 1 },
    { id: "p2", paper_id: "p2", title: "Target Paper", arxiv_id: "2401.2", import_status: "captured", is_center: false, degree: 1 },
    { id: "p3", paper_id: "p3", title: "Neighbor Paper", arxiv_id: "2401.3", import_status: "captured", is_center: false, degree: 0 },
    { id: "p4", paper_id: "p4", title: "Method Paper", arxiv_id: "2401.4", import_status: "captured", is_center: false, degree: 1 },
  ],
  edges: [
    { id: "r1", source: "p1", target: "p2", relation_type: "RELATED_TO", explanation: "Shares task.", evidence_text: null, created_by: "manual", updated_at: "now", direction: "outgoing", ai_score: 0.88, ai_confidence: 0.77, ai_model: "fake-model", ai_generated_at: "now", problem_overlap: 0.71, method_similarity: 0.82, lineage_strength: 0.33, generation_status: "completed", user_locked: false, comparison_sections: relations[0].comparison_sections },
    { id: "r2", source: "p1", target: "p4", relation_type: "USES_METHOD", explanation: "Shares method.", evidence_text: null, created_by: "ai", updated_at: "now", direction: "outgoing", ai_score: 0.62, ai_confidence: 0.91, ai_model: "fake-model", ai_generated_at: "now", problem_overlap: 0.46, method_similarity: 0.96, lineage_strength: 0.22, generation_status: "completed", user_locked: false, comparison_sections: relations[1].comparison_sections },
  ],
};

const labels = {
  heading: "Graph",
  targetPaper: "Target paper",
  selectPaper: "Select paper",
  relationType: "Relation type",
  relatedTo: "Related to",
  buildsOn: "Builds on",
  contrastsWith: "Contrasts with",
  usesMethod: "Uses method",
  explanation: "Explanation",
  evidence: "Evidence",
  add: "Add relation",
  adding: "Adding",
  edit: "Edit relation",
  delete: "Delete relation",
  editRelationType: "Edit relation type",
  editExplanation: "Edit explanation",
  editEvidence: "Edit evidence",
  save: "Save relation",
  graphTitle: "Graph",
  fitGraph: "Fit view",
  zoomIn: "Zoom in",
  zoomOut: "Zoom out",
  resetGraph: "Reset layout",
  centerGraph: "Center",
  noGraphRelations: "No relations yet.",
  graphLoadError: "Unable to load graph.",
  relationSummary: "Relation summary",
  selectedRelation: "Selected relation",
  openPaper: "Open paper",
  makeCenter: "Make center",
  aiAnalyzeCurrent: "Analyze current paper",
  aiAnalyzeSelected: "Re-analyze selected relation",
  aiAnalyzeSelection: "Rebuild selected set",
  relationLibrary: "Relation library",
  analyzeAllRelations: "Analyze all relations",
  analyzeCurrentPair: "Re-analyze current pair",
  noPairRelation: "No pair analysis yet. Run analysis to generate it.",
  sortBy: "Sort by",
  sortRelevance: "Relevance",
  sortConfidence: "Confidence",
  sortProblem: "Problem",
  sortMethod: "Method",
  sortLineage: "Lineage",
  aiNotConfigured: "AI not configured",
  aiReady: "AI ready",
  aiRunning: "Analyzing",
  aiFailed: "Analysis failed",
  topK: "Top-K",
  autoAnalyzeOnImport: "Auto analyze on import",
  lockedRelation: "Locked",
  aiRelationControls: "AI relation controls",
  aiSuggestion: "AI suggestion",
  manualCorrection: "Manual correction",
  showManualCorrection: "Manual correction",
  hideManualCorrection: "Hide manual correction",
  selectedSet: "Selected set",
  selectedSetCount: (count: number) => `${count} selected for analysis`,
  analysisSummary: "Analysis summary",
  relationTargetRequired: "Select a target paper first.",
  relationExplanationRequired: "Add a short explanation before creating the relation.",
  relationDetail: "Relation detail",
  relationScore: "Relation score",
  relationConfidence: "Confidence",
  problemOverlap: "Problem overlap",
  methodSimilarity: "Method similarity",
  lineageStrength: "Lineage strength",
  noSelectedRelation: "Select a related paper in the graph to read the pairwise comparison.",
  problemComparison: "Problem comparison",
  methodComparison: "Method comparison",
  lineageComparison: "Research lineage",
  futureOverlap: "Future-work overlap",
  evidenceComparison: "Key evidence",
  overallJudgment: "Overall judgment",
};

describe("GraphPanel", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("analyzes all relation candidates for the current paper", async () => {
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    const analyzePaperRelations = vi.spyOn(ApiClient, "analyzePaperRelations").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "completed", current_step: "done", error_message: null, created_at: "now", updated_at: "now" });
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        language="zh"
        labels={labels}
      />,
    );

    expect(await screen.findByRole("button", { name: "Analyze all relations" })).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: "Analyze all relations" }));
    expect(analyzePaperRelations).toHaveBeenCalledWith("p1", { top_k: 3, force: true, output_language: "zh" });
    vi.restoreAllMocks();
  });

  it("keeps analysis running until a queued task completes", async () => {
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    vi.spyOn(ApiClient, "analyzePaperRelations").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "running", current_step: "starting", error_message: null, created_at: "now", updated_at: "now" });
    const getRelationAnalysisTask = vi.spyOn(ApiClient, "getRelationAnalysisTask").mockResolvedValueOnce({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "queued", current_step: "queued", error_message: null, created_at: "now", updated_at: "now" }).mockResolvedValueOnce({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "completed", current_step: "done", error_message: null, created_at: "now", updated_at: "now" });
    const getPaperGraph = vi.fn().mockResolvedValue(graph);
    const onChanged = vi.fn();
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={getPaperGraph}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={onChanged}
        labels={labels}
      />,
    );

    const analyzeButton = await screen.findByRole("button", { name: "Analyze all relations" });
    vi.useFakeTimers();
    await act(async () => { fireEvent.click(analyzeButton); });
    expect(screen.getByText("Analyzing")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Analyze all relations" })).toBeDisabled();
    expect(getPaperGraph).toHaveBeenCalledTimes(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(1_000); });
    expect(getRelationAnalysisTask).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Analyzing")).toBeInTheDocument();
    expect(onChanged).not.toHaveBeenCalled();

    await act(async () => { await vi.advanceTimersByTimeAsync(1_000); });
    expect(getRelationAnalysisTask).toHaveBeenCalledTimes(2);
    expect(onChanged).toHaveBeenCalledTimes(1);
    expect(getPaperGraph).toHaveBeenCalledTimes(2);
    expect(screen.getByText(/AI ready/)).toBeInTheDocument();
  });

  it("shows failure when a polled analysis task fails", async () => {
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    vi.spyOn(ApiClient, "analyzePaperRelations").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "queued", current_step: "queued", error_message: null, created_at: "now", updated_at: "now" });
    vi.spyOn(ApiClient, "getRelationAnalysisTask").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "failed", current_step: "failed", error_message: "No provider", created_at: "now", updated_at: "now" });
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    const analyzeButton = await screen.findByRole("button", { name: "Analyze all relations" });
    vi.useFakeTimers();
    await act(async () => { fireEvent.click(analyzeButton); });
    await act(async () => { await vi.advanceTimersByTimeAsync(1_000); });
    expect(screen.getByText("Analysis failed")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("No provider");
  });

  it("shows the immediate analysis failure detail", async () => {
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    vi.spyOn(ApiClient, "analyzePaperRelations").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 5, status: "failed", current_step: "analyze paper topk", error_message: "Model access denied", created_at: "now", updated_at: "now" });
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    await userEvent.click(await screen.findByRole("button", { name: "Analyze all relations" }));

    expect(screen.getByText("Analysis failed")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Model access denied");
  });

  it("keeps the relation reader layout and exposes manual correction on request", async () => {
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onOpenPaper={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    expect(within(relationLibrary).getByRole("button", { name: /Target Paper/ })).toBeInTheDocument();
    expect(within(relationLibrary).getByRole("button", { name: /Neighbor Paper/ })).toBeInTheDocument();
    expect(screen.queryByLabelText("Paper graph canvas")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Manual correction" })).toHaveAttribute("aria-expanded", "false");

    await userEvent.click(within(relationLibrary).getByRole("button", { name: /Target Paper/ }));

    expect(screen.queryByLabelText("Edit explanation")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Relation detail")).toHaveTextContent("Both papers target robot generalization.");
    expect(screen.getByLabelText("Relation detail").closest(".relation-reader-panel")).not.toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));

    expect(screen.getByRole("region", { name: "Manual correction" })).toBeInTheDocument();
    expect(screen.getByLabelText("Edit explanation")).toBeInTheDocument();
  });

  it("forwards manual create update delete and open actions from the reader", async () => {
    const createRelation = vi.fn().mockResolvedValue({
      ...relations[0],
      id: "r3",
      target_paper_id: "p3",
      explanation: "Manual neighbor relation.",
    });
    const updateRelation = vi.fn().mockResolvedValue({
      ...relations[0],
      explanation: "Updated manual explanation.",
    });
    const deleteRelation = vi.fn().mockResolvedValue(undefined);
    const onChanged = vi.fn();
    const onOpenPaper = vi.fn();
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={createRelation}
        updateRelation={updateRelation}
        deleteRelation={deleteRelation}
        onChanged={onChanged}
        onOpenPaper={onOpenPaper}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    await userEvent.click(within(relationLibrary).getByRole("button", { name: /Target Paper/ }));
    await userEvent.click(screen.getByRole("button", { name: "Open paper" }));
    expect(onOpenPaper).toHaveBeenCalledWith("p2");

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    const manualCorrection = screen.getByRole("region", { name: "Manual correction" });

    await userEvent.clear(within(manualCorrection).getByLabelText("Edit explanation"));
    await userEvent.type(
      within(manualCorrection).getByLabelText("Edit explanation"),
      "Updated manual explanation.",
    );
    await userEvent.click(within(manualCorrection).getByRole("button", { name: "Save relation" }));
    await waitFor(() => expect(updateRelation).toHaveBeenCalledWith("r1", {
      relation_type: "RELATED_TO",
      explanation: "Updated manual explanation.",
      evidence_text: null,
    }));

    await userEvent.click(within(manualCorrection).getAllByRole("button", { name: "Delete relation" })[0]);
    await waitFor(() => expect(deleteRelation).toHaveBeenCalledWith("r1"));

    await userEvent.selectOptions(within(manualCorrection).getByLabelText("Target paper"), "p3");
    await userEvent.type(
      within(manualCorrection).getByLabelText("Explanation"),
      "Manual neighbor relation.",
    );
    await userEvent.click(within(manualCorrection).getByRole("button", { name: "Add relation" }));
    await waitFor(() => expect(createRelation).toHaveBeenCalledWith({
      source_paper_id: "p1",
      target_paper_id: "p3",
      relation_type: "RELATED_TO",
      explanation: "Manual neighbor relation.",
      evidence_text: null,
    }));
    expect(onChanged).toHaveBeenCalledTimes(3);
  });

  it("shows metric chips and removes the graph overview from the main workflow", async () => {
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onOpenPaper={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    const targetCard = within(relationLibrary).getByRole("button", { name: /Target Paper/ });
    expect(within(targetCard).getByText("Relation score 0.88")).toBeInTheDocument();
    expect(within(targetCard).getByText("Confidence 0.77")).toBeInTheDocument();
    expect(within(targetCard).getByText("Problem overlap 0.71")).toBeInTheDocument();
    expect(within(targetCard).getByText("Method similarity 0.82")).toBeInTheDocument();
    expect(within(targetCard).getByText("Lineage strength 0.33")).toBeInTheDocument();
    expect(screen.queryByLabelText("Paper graph canvas")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show graph overview" })).not.toBeInTheDocument();
  });

  it("sorts relation candidates by selected metric and applies top-k", async () => {
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(graph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    const firstCard = () => relationLibrary.querySelector(".relation-library-item");

    expect(firstCard()).toHaveTextContent("Target Paper");

    await userEvent.click(screen.getByRole("button", { name: "Method" }));
    expect(firstCard()).toHaveTextContent("Method Paper");

    await userEvent.clear(screen.getByLabelText("Top-K"));
    await userEvent.type(screen.getByLabelText("Top-K"), "1");

    expect(within(relationLibrary).getByRole("button", { name: /Method Paper/ })).toBeInTheDocument();
    expect(within(relationLibrary).queryByRole("button", { name: /Target Paper/ })).not.toBeInTheDocument();
  });

  it("analyzes every captured paper against the current paper from the reader toolbar", async () => {
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({
      enabled: true,
      provider: "fake",
      model: "fake-model",
      top_k: 5,
      auto_analyze_on_import: false,
      api_key_configured: true,
    });
    const analyzePaperRelations = vi.spyOn(ApiClient, "analyzePaperRelations").mockResolvedValue({ id: "task-1", source_paper_id: "p1", target_paper_id: null, mode: "paper", top_k: 3, status: "completed", current_step: "done", error_message: null, created_at: "now", updated_at: "now", results: [] });
    const getPaperGraph = vi.fn().mockResolvedValue(graph);
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={getPaperGraph}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    await userEvent.click(await screen.findByRole("button", { name: "Analyze all relations" }));

    expect(analyzePaperRelations).toHaveBeenCalledWith("p1", {
      top_k: 3,
      force: true,
      output_language: "zh",
    });
    expect(getPaperGraph).toHaveBeenCalledTimes(2);
  });

  it("reanalyzes the selected paper pair even before a relation exists", async () => {
    const topKGraph: PaperGraph = { ...graph, edges: [] };
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 3, auto_analyze_on_import: false, api_key_configured: true });
    const analyzeRelationPair = vi.spyOn(ApiClient, "analyzeRelationPair").mockResolvedValue({
      id: "task-2",
      source_paper_id: "p1",
      target_paper_id: "p3",
      mode: "pair",
      top_k: 1,
      status: "completed",
      current_step: "done",
      error_message: null,
      created_at: "now",
      updated_at: "now",
      results: [{
        id: "result-1",
        task_id: "task-2",
        source_paper_id: "p1",
        target_paper_id: "p3",
        should_create_relation: true,
        relation_type: "BUILDS_ON",
        score: 0.91,
        confidence: 0.82,
        explanation: "The model suggests a build-on relationship.",
        evidence_text: "Shared method.",
        problem_overlap: null,
        method_similarity: null,
        lineage_strength: null,
        result_status: "suggested_for_locked_relation",
        created_at: "now",
      }],
    });
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={vi.fn().mockResolvedValue(topKGraph)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    await userEvent.click(within(relationLibrary).getByRole("button", { name: /Neighbor Paper/ }));
    expect(screen.getByLabelText("Relation detail")).toHaveTextContent("No pair analysis yet.");
    await userEvent.click(screen.getByRole("button", { name: "Re-analyze current pair" }));

    expect(analyzeRelationPair).toHaveBeenCalledWith({
      source_paper_id: "p1",
      target_paper_id: "p3",
      force: true,
      output_language: "zh",
    });
    expect(await screen.findByText("AI suggestion")).toBeInTheDocument();
    expect(screen.getByText(/The model suggests a build-on relationship/)).toBeInTheDocument();
  });

  it("clears a selected edge after force analysis replaces it", async () => {
    const replacementGraph: PaperGraph = {
      ...graph,
      edges: [{ ...graph.edges[0], id: "r2", relation_type: "BUILDS_ON" }],
    };
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    vi.spyOn(ApiClient, "analyzeRelationPair").mockResolvedValue({ id: "task-replace", source_paper_id: "p1", target_paper_id: "p2", mode: "pair", top_k: 1, status: "completed", current_step: "done", error_message: null, created_at: "now", updated_at: "now", results: [] });
    const getPaperGraph = vi.fn()
      .mockResolvedValueOnce(graph)
      .mockResolvedValueOnce(replacementGraph);
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={getPaperGraph}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    await userEvent.click(within(relationLibrary).getByRole("button", { name: /Target Paper/ }));
    const analyzeButton = screen.getByRole("button", { name: "Re-analyze current pair" });
    expect(analyzeButton).toBeEnabled();
    await userEvent.click(analyzeButton);

    await waitFor(() => expect(getPaperGraph).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("form", { name: "Selected relation" })).not.toBeInTheDocument();
  });

  it("clears a selected unlocked AI edge when a manual relation survives the same pair analysis", async () => {
    const unlockedAiRelation: PaperRelation = {
      ...relations[0],
      id: "r-ai",
      relation_type: "BUILDS_ON",
      created_by: "ai",
      user_locked: false,
    };
    const relationsWithProtectedMatch = [unlockedAiRelation, relations[0]];
    const graphWithProtectedMatch: PaperGraph = {
      ...graph,
      edges: [
        { ...graph.edges[0], id: "r-ai", relation_type: "BUILDS_ON", created_by: "ai", user_locked: false },
        graph.edges[0],
      ],
    };
    vi.spyOn(ApiClient, "getAiRelationSettings").mockResolvedValue({ enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true });
    vi.spyOn(ApiClient, "analyzeRelationPair").mockResolvedValue({
      id: "task-protected-match",
      source_paper_id: "p1",
      target_paper_id: "p2",
      mode: "pair",
      top_k: 1,
      status: "completed",
      current_step: "done",
      error_message: null,
      created_at: "now",
      updated_at: "now",
      results: [{
        id: "result-protected-match",
        task_id: "task-protected-match",
        source_paper_id: "p1",
        target_paper_id: "p2",
        should_create_relation: false,
        relation_type: "RELATED_TO",
        score: 0.08,
        confidence: 0.93,
        explanation: "The manual relation remains protected.",
        evidence_text: null,
        problem_overlap: null,
        method_similarity: null,
        lineage_strength: null,
        result_status: "suggested_for_locked_relation",
        created_at: "now",
      }],
    });
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relationsWithProtectedMatch}
        getPaperGraph={vi.fn().mockResolvedValue(graphWithProtectedMatch)}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        labels={labels}
      />,
    );

    const relationLibrary = await screen.findByLabelText("Relation library");
    await userEvent.click(within(relationLibrary).getByRole("button", { name: /Target Paper/ }));
    const analyzeButton = screen.getByRole("button", { name: "Re-analyze current pair" });
    expect(analyzeButton).toBeEnabled();
    await userEvent.click(analyzeButton);

    await waitFor(() => expect(screen.getByText("AI suggestion")).toBeInTheDocument());
    expect(screen.queryByRole("form", { name: "Selected relation" })).not.toBeInTheDocument();
  });

  it("shows graph load errors and retries", async () => {
    const getPaperGraph = vi.fn()
      .mockRejectedValueOnce(new Error("boom"))
      .mockResolvedValueOnce(graph);
    render(
      <GraphPanel
        paperId="p1"
        papers={papers}
        relations={relations}
        getPaperGraph={getPaperGraph}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onOpenPaper={vi.fn()}
        labels={labels}
      />,
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("Unable to load graph.");
    await userEvent.click(screen.getByRole("button", { name: "Unable to load graph." }));
    expect(await screen.findByLabelText("Relation library")).toBeInTheDocument();
  });
});
