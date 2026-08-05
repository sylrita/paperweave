import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Library } from "./Library";

describe("Library", () => {
  it("renders papers and their import status", () => {
    render(
      <Library
        papers={[{ id: "p1", arxiv_id: "2401.00013", title: "Memory VLA", import_status: "captured" }]}
        selectedPaperId={null}
        onSelectPaper={vi.fn()}
      />,
    );

    expect(screen.getByText("Memory VLA")).toBeInTheDocument();
    expect(screen.getByText("2401.00013")).toBeInTheDocument();
    expect(screen.getByText("captured")).toBeInTheDocument();
  });

  it("supports management selection and duplicate display", async () => {
    const toggleManagement = vi.fn();
    const toggleSelection = vi.fn();
    render(
      <Library
        papers={[{ id: "p1", arxiv_id: "2401.00013", title: "Memory VLA", import_status: "captured" }]}
        selectedPaperId={null}
        onSelectPaper={vi.fn()}
        managementMode
        selectedPaperIds={["p1"]}
        onToggleManagement={toggleManagement}
        onTogglePaperSelection={toggleSelection}
        onAddPaperSelection={vi.fn()}
        onSelectAllVisible={vi.fn()}
        onClearSelection={vi.fn()}
        onDeleteSelected={vi.fn()}
        onScanDuplicates={vi.fn()}
        duplicateGroups={[{
          key: "title:memory vla",
          reason: "normalized_title",
          papers: [
            { id: "p1", title: "Memory VLA", arxiv_id: "2401.00013" },
            { id: "p2", title: "Memory VLA", arxiv_id: "2401.00014" },
          ],
        }]}
      />,
    );

    expect(screen.getByRole("checkbox", { name: /Memory VLA/ })).toBeChecked();
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(toggleManagement).toHaveBeenCalled();
    expect(screen.getByText("Duplicate candidates")).toBeInTheDocument();
    expect(screen.getByText("2401.00014")).toBeInTheDocument();
  });
});
