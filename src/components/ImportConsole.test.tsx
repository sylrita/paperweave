import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ImportConsole } from "./ImportConsole";

describe("ImportConsole", () => {
  it("submits a paper input and shows returned status", async () => {
    const onImported = vi.fn();
    const createImport = vi.fn().mockResolvedValue({
      status: "needs_manual_interpretation",
      paper: { id: "p1", arxiv_id: "2401.00012", title: "2401.00012", import_status: "needs_manual_interpretation" },
      task: { id: "t1", status: "needs_manual_interpretation", current_step: "manual interpretation needed" },
    });

    render(<ImportConsole createImport={createImport} onImported={onImported} />);
    await userEvent.type(screen.getByLabelText("Paper input"), "2401.00012");
    await userEvent.click(screen.getByRole("button", { name: "Import" }));

    await waitFor(() => expect(createImport).toHaveBeenCalledWith("2401.00012"));
    expect(await screen.findByText("needs_manual_interpretation")).toBeInTheDocument();
    expect(onImported).toHaveBeenCalledWith("p1");
  });

  it("shows status without notifying when the import has no paper", async () => {
    const onImported = vi.fn();
    const createImport = vi.fn().mockResolvedValue({
      status: "needs_manual_interpretation",
      paper: null,
      task: { id: "t1", status: "needs_manual_interpretation", current_step: "manual interpretation needed" },
    });

    render(<ImportConsole createImport={createImport} onImported={onImported} />);
    await userEvent.type(screen.getByLabelText("Paper input"), "https://papers.cool/arxiv/unknown");
    await userEvent.click(screen.getByRole("button", { name: "Import" }));

    expect(await screen.findByText("needs_manual_interpretation")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Paper input")).toHaveValue(""));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(onImported).not.toHaveBeenCalled();
  });
});
