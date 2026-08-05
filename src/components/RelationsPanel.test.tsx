import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { RelationsPanel } from "./RelationsPanel";

describe("RelationsPanel", () => {
  it("creates a manual relation", async () => {
    const createRelation = vi.fn().mockResolvedValue({ id: "r1", relation_type: "RELATED_TO" });

    render(
      <RelationsPanel
        paperId="p1"
        papers={[{ id: "p2", arxiv_id: "2401.00014", title: "Other Paper", import_status: "captured" }]}
        relations={[]}
        createRelation={createRelation}
        updateRelation={vi.fn()}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    await userEvent.selectOptions(screen.getByLabelText("Target paper"), "p2");
    await userEvent.type(screen.getByLabelText("Explanation"), "Both discuss memory.");
    await userEvent.click(screen.getByRole("button", { name: "Add relation" }));

    await waitFor(() => expect(createRelation).toHaveBeenCalled());
  });

  it("shows the target paper and edits an existing relation", async () => {
    const updateRelation = vi.fn().mockResolvedValue({ id: "r1", relation_type: "COMPLEMENTS" });

    render(
      <RelationsPanel
        paperId="p1"
        papers={[{ id: "p2", arxiv_id: "2401.00014", title: "Other Paper", import_status: "captured" }]}
        relations={[{
          id: "r1",
          source_paper_id: "p1",
          target_paper_id: "p2",
          relation_type: "RELATED_TO",
          explanation: "Both discuss memory.",
          evidence_text: "Shared memory setup.",
          created_at: "2026-07-14T00:00:00Z",
          updated_at: "2026-07-14T00:00:00Z",
          created_by: "manual",
          is_deleted: false,
          ai_score: null,
          ai_confidence: null,
          ai_model: null,
          ai_generated_at: null,
          problem_overlap: null,
          method_similarity: null,
          lineage_strength: null,
          generation_status: "manual",
          user_locked: false,
        }]}
        createRelation={vi.fn()}
        updateRelation={updateRelation}
        deleteRelation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    expect(screen.getByText("Other Paper", { selector: "strong" })).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Edit explanation"));
    await userEvent.type(screen.getByLabelText("Edit explanation"), "Updated relation");
    await userEvent.click(screen.getByRole("button", { name: "Save relation" }));

    await waitFor(() => expect(updateRelation).toHaveBeenCalledWith("r1", {
      relation_type: "RELATED_TO",
      explanation: "Updated relation",
      evidence_text: "Shared memory setup.",
    }));
  });
});
