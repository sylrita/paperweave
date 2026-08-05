import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { GraphCanvas } from "./GraphCanvas";
import type { PaperGraph } from "../types";

const graph: PaperGraph = {
  center_paper_id: "p1",
  graph_scope: "local_1hop",
  relation_counts: { RELATED_TO: 1 },
  nodes: [
    { id: "p1", paper_id: "p1", title: "Center Paper", arxiv_id: "2401.1", import_status: "captured", is_center: true, degree: 1 },
    { id: "p2", paper_id: "p2", title: "Target Paper", arxiv_id: "2401.2", import_status: "captured", is_center: false, degree: 1 },
  ],
  edges: [
    { id: "r1", source: "p1", target: "p2", relation_type: "RELATED_TO", explanation: "Shares task.", evidence_text: null, created_by: "manual", updated_at: "now", direction: "outgoing", ai_score: null, ai_confidence: null, ai_model: null, ai_generated_at: null, problem_overlap: null, method_similarity: null, lineage_strength: null, generation_status: "manual", user_locked: false },
  ],
};

const labels = {
  fitGraph: "Fit view",
  zoomIn: "Zoom in",
  zoomOut: "Zoom out",
  resetGraph: "Reset layout",
  centerGraph: "Center",
  noGraphRelations: "No relations yet.",
  lockedRelation: "Locked",
};

describe("GraphCanvas", () => {
  it("renders graph nodes, edge labels, and toolbar controls", () => {
    render(<GraphCanvas graph={graph} selectedNodeId={null} selectedEdgeId={null} onSelectNode={vi.fn()} onSelectEdge={vi.fn()} labels={labels} />);

    expect(screen.getByText("Center Paper")).toBeInTheDocument();
    expect(screen.getByText("Target Paper")).toBeInTheDocument();
    expect(screen.getByText("RELATED_TO")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fit view" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Zoom in" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Zoom out" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reset layout" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Center" })).toBeInTheDocument();
  });

  it("selects nodes and edges", async () => {
    const onSelectNode = vi.fn();
    const onSelectEdge = vi.fn();
    render(<GraphCanvas graph={graph} selectedNodeId={null} selectedEdgeId={null} onSelectNode={onSelectNode} onSelectEdge={onSelectEdge} labels={labels} />);

    await userEvent.click(screen.getByText("Target Paper"));
    await userEvent.click(screen.getByText("RELATED_TO"));

    expect(onSelectNode).toHaveBeenCalledWith("p2");
    expect(onSelectEdge).toHaveBeenCalledWith("r1");
  });

  it("uses ctrl-click to toggle graph nodes into the selected set", () => {
    const onSelectNode = vi.fn();
    const onToggleNodeSelection = vi.fn();
    render(
      <GraphCanvas
        graph={graph}
        selectedNodeId={null}
        selectedNodeIds={["p1"]}
        selectedEdgeId={null}
        onSelectNode={onSelectNode}
        onToggleNodeSelection={onToggleNodeSelection}
        onSelectEdge={vi.fn()}
        labels={labels}
      />,
    );

    screen.getByText("Target Paper").click();
    expect(onSelectNode).toHaveBeenCalledWith("p2");

    onSelectNode.mockClear();
    screen.getByText("Target Paper").closest("button")?.dispatchEvent(new MouseEvent("click", { bubbles: true, ctrlKey: true }));

    expect(onToggleNodeSelection).toHaveBeenCalledWith("p2");
    expect(onSelectNode).not.toHaveBeenCalled();
  });

  it("marks every node in the selected set", () => {
    render(
      <GraphCanvas
        graph={graph}
        selectedNodeId={null}
        selectedNodeIds={["p1", "p2"]}
        selectedEdgeId={null}
        onSelectNode={vi.fn()}
        onToggleNodeSelection={vi.fn()}
        onSelectEdge={vi.fn()}
        labels={labels}
      />,
    );

    expect(screen.getByText("Center Paper").closest(".graph-node")).toHaveAttribute("data-selected", "true");
    expect(screen.getByText("Target Paper").closest(".graph-node")).toHaveAttribute("data-selected", "true");
  });

  it("shows an actionable empty state", () => {
    render(<GraphCanvas graph={{ ...graph, nodes: [graph.nodes[0]], edges: [], relation_counts: {} }} selectedNodeId={null} selectedEdgeId={null} onSelectNode={vi.fn()} onSelectEdge={vi.fn()} labels={labels} />);

    expect(screen.getByText("No relations yet.")).toBeInTheDocument();
    expect(screen.getByText("Center Paper")).toBeInTheDocument();
  });
});
