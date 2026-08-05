import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { RelationWorkbench } from "./RelationWorkbench";
import type { PaperGraph, PaperRelation, PaperSummary } from "../types";

const papers: PaperSummary[] = [
  { id: "p1", arxiv_id: "2401.1", title: "Center Paper", import_status: "captured" },
  { id: "p2", arxiv_id: "2401.2", title: "Target Paper", import_status: "captured" },
];

const relation: PaperRelation = {
  id: "r1",
  source_paper_id: "p1",
  target_paper_id: "p2",
  relation_type: "RELATED_TO",
  explanation: "Shares task.",
  evidence_text: "Task overlap.",
  created_at: "now",
  updated_at: "now",
  created_by: "manual",
  is_deleted: false,
  ai_score: 0.88,
  ai_confidence: 0.77,
  ai_model: "fake-model",
  ai_generated_at: "now",
  problem_overlap: null,
  method_similarity: null,
  lineage_strength: null,
  generation_status: "completed",
  user_locked: true,
};

const graph: PaperGraph = {
  center_paper_id: "p1",
  graph_scope: "local_1hop",
  relation_counts: { RELATED_TO: 1 },
  nodes: [
    { id: "p1", paper_id: "p1", title: "Center Paper", arxiv_id: "2401.1", import_status: "captured", is_center: true, degree: 1 },
    { id: "p2", paper_id: "p2", title: "Target Paper", arxiv_id: "2401.2", import_status: "captured", is_center: false, degree: 1 },
  ],
  edges: [
    { id: "r1", source: "p1", target: "p2", relation_type: "RELATED_TO", explanation: "Shares task.", evidence_text: "Task overlap.", created_by: "manual", updated_at: "now", direction: "outgoing", ai_score: 0.88, ai_confidence: 0.77, ai_model: "fake-model", ai_generated_at: "now", problem_overlap: null, method_similarity: null, lineage_strength: null, generation_status: "completed", user_locked: false },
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
  relationSummary: "Relation summary",
  selectedRelation: "Selected relation",
  openPaper: "Open paper",
  makeCenter: "Make center",
  aiAnalyzeCurrent: "Analyze current paper",
  aiAnalyzeSelected: "Re-analyze selected relation",
  aiAnalyzeSelection: "Rebuild selected set",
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
};

const aiProps = {
  aiSettings: { enabled: true, provider: "fake", model: "fake-model", top_k: 5, auto_analyze_on_import: false, api_key_configured: true },
  topK: 5,
  analysisStatus: "idle" as const,
  analysisError: null,
  onTopKChange: vi.fn(),
  onAutoAnalyzeChange: vi.fn(),
  onAnalyzeCurrent: vi.fn(),
  onAnalyzeSelected: vi.fn(),
  onAnalyzeSelection: vi.fn(),
  analysisResults: [],
};

describe("RelationWorkbench", () => {
  it("shows relation counts and opens the selected node paper", async () => {
    const onOpenPaper = vi.fn();
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId="p2"
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={onOpenPaper}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.getByText("RELATED_TO: 1")).toBeInTheDocument();
    expect(screen.queryByLabelText("Target paper")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    expect(screen.getByLabelText("Target paper")).toHaveValue("p2");
    await userEvent.click(screen.getByRole("button", { name: "Open paper" }));
    expect(onOpenPaper).toHaveBeenCalledWith("p2");
  });

  it("keeps the selected neighbor readable controls out of the wide comparison report", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[{
          ...relation,
          problem_overlap: 0.71,
          method_similarity: 0.82,
          lineage_strength: 0.33,
        }]}
        graph={graph}
        selectedNodeId="p2"
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.getAllByText("Target Paper").length).toBeGreaterThan(0);
    expect(screen.queryByLabelText("Relation detail")).not.toBeInTheDocument();
  });

  it("keeps manual relation creation collapsed until requested", async () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[]}
        graph={null}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.queryByLabelText("Target paper")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    expect(screen.getByLabelText("Target paper")).toBeInTheDocument();
  });

  it("analyzes the selected paper set without requiring manual relation fields", async () => {
    const onAnalyzeSelection = vi.fn();
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedPaperIds={["p1", "p2"]}
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        onAnalyzeSelection={onAnalyzeSelection}
        labels={labels}
      />,
    );

    expect(screen.getByText("2 selected for analysis")).toBeInTheDocument();
    expect(screen.queryByLabelText("Target paper")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Rebuild selected set" }));

    expect(onAnalyzeSelection).toHaveBeenCalledTimes(1);
  });

  it("keeps selected relation editing behind manual correction", async () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedPaperIds={["p1", "p2"]}
        selectedEdgeId="r1"
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.queryByLabelText("Edit explanation")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));

    expect(screen.getByLabelText("Edit explanation")).toHaveValue("Shares task.");
  });

  it("shows analysis result summary counts", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[]}
        graph={null}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        analysisResults={[
          { id: "a", task_id: "t", source_paper_id: "p1", target_paper_id: "p2", should_create_relation: true, relation_type: "RELATED_TO", score: 0.8, confidence: 0.9, explanation: "x", evidence_text: null, result_status: "created_relation", created_at: "now", problem_overlap: 0.8, method_similarity: 0.7, lineage_strength: 0.6 },
          { id: "b", task_id: "t", source_paper_id: "p1", target_paper_id: "p3", should_create_relation: false, relation_type: "RELATED_TO", score: 0.1, confidence: 0.9, explanation: "y", evidence_text: null, result_status: "skipped_low_score", created_at: "now", problem_overlap: 0.1, method_similarity: 0.1, lineage_strength: 0.1 },
        ]}
        labels={labels}
      />,
    );

    expect(screen.getByText("Analysis summary")).toBeInTheDocument();
    expect(screen.getByText("created_relation: 1")).toBeInTheDocument();
    expect(screen.getByText("skipped_low_score: 1")).toBeInTheDocument();
  });

  it("creates a relation from the workbench form", async () => {
    const createRelation = vi.fn().mockResolvedValue({ id: "r2" });
    const onChanged = vi.fn();
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[]}
        graph={null}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={createRelation}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={onChanged}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    await userEvent.selectOptions(screen.getByLabelText("Target paper"), "p2");
    await userEvent.type(screen.getByLabelText("Explanation"), "New connection");
    await userEvent.click(screen.getByRole("button", { name: "Add relation" }));

    await waitFor(() => expect(createRelation).toHaveBeenCalledWith({
      source_paper_id: "p1",
      target_paper_id: "p2",
      relation_type: "RELATED_TO",
      explanation: "New connection",
      evidence_text: null,
    }));
    expect(onChanged).toHaveBeenCalled();
  });

  it("shows a validation message when adding a relation without a target paper", async () => {
    const createRelation = vi.fn();
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[]}
        graph={null}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={createRelation}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    await userEvent.click(screen.getByRole("button", { name: "Add relation" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Select a target paper first.");
    expect(createRelation).not.toHaveBeenCalled();
  });

  it("shows a validation message when adding a relation without an explanation", async () => {
    const createRelation = vi.fn();
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[]}
        graph={null}
        selectedNodeId="p2"
        selectedEdgeId={null}
        createRelation={createRelation}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    await userEvent.click(screen.getByRole("button", { name: "Add relation" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Add a short explanation before creating the relation.");
    expect(createRelation).not.toHaveBeenCalled();
  });

  it("edits the selected graph edge", async () => {
    const updateRelation = vi.fn().mockResolvedValue({ id: "r1" });
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedEdgeId="r1"
        createRelation={vi.fn()}
        updateRelation={updateRelation}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Manual correction" }));
    await userEvent.clear(screen.getByLabelText("Edit explanation"));
    await userEvent.type(screen.getByLabelText("Edit explanation"), "Updated relation");
    await userEvent.click(screen.getByRole("button", { name: "Save relation" }));

    await waitFor(() => expect(updateRelation).toHaveBeenCalledWith("r1", {
      relation_type: "RELATED_TO",
      explanation: "Updated relation",
      evidence_text: "Task overlap.",
    }));
  });

  it("shows generation status, confidence, model, and locked relation metadata", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.getByText("0.88")).toBeInTheDocument();
    expect(screen.getByText("0.77")).toBeInTheDocument();
    expect(screen.getAllByText(/fake-model/).length).toBeGreaterThan(0);
    expect(screen.getByText("completed")).toBeInTheDocument();
    expect(screen.getByText("Locked")).toBeInTheDocument();
  });

  it("shows AI relevance sub-scores on relation cards", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[{
          ...relation,
          created_by: "ai",
          problem_overlap: 0.7,
          method_similarity: 0.8,
          lineage_strength: 0.6,
        }]}
        graph={graph}
        selectedNodeId={null}
        selectedEdgeId={null}
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        labels={labels}
      />,
    );

    expect(screen.getByText("Problem overlap 0.70")).toBeInTheDocument();
    expect(screen.getByText("Method similarity 0.80")).toBeInTheDocument();
    expect(screen.getByText("Lineage strength 0.60")).toBeInTheDocument();
  });

  it("shows the latest AI suggestion for a protected relation", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedEdgeId="r1"
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        analysisResults={[{
          id: "result-1",
          task_id: "task-1",
          source_paper_id: "p1",
          target_paper_id: "p2",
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
        }]}
        labels={labels}
      />,
    );

    expect(screen.getByText("AI suggestion")).toBeInTheDocument();
    expect(screen.getByText(/The model suggests a build-on relationship/)).toBeInTheDocument();
  });

  it("shows a negative AI suggestion for a protected relation", () => {
    render(
      <RelationWorkbench
        paperId="p1"
        papers={papers}
        relations={[relation]}
        graph={graph}
        selectedNodeId={null}
        selectedEdgeId="r1"
        createRelation={vi.fn()}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
        onSelectEdge={vi.fn()}
        onOpenPaper={vi.fn()}
        {...aiProps}
        analysisResults={[{
          id: "result-negative",
          task_id: "task-negative",
          source_paper_id: "p1",
          target_paper_id: "p2",
          should_create_relation: false,
          relation_type: "RELATED_TO",
          score: 0.08,
          confidence: 0.93,
          explanation: "The papers no longer appear related.",
          evidence_text: null,
          problem_overlap: null,
          method_similarity: null,
          lineage_strength: null,
          result_status: "suggested_for_locked_relation",
          created_at: "now",
        }]}
        labels={labels}
      />,
    );

    expect(screen.getByText("AI suggestion")).toBeInTheDocument();
    expect(screen.getByText(/The papers no longer appear related/)).toBeInTheDocument();
  });
});
