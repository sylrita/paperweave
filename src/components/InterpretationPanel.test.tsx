import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PaperDetail } from "../types";
import { InterpretationPanel } from "./InterpretationPanel";

function paperWithInterpretation(overrides: Partial<PaperDetail> = {}): PaperDetail {
  return {
    id: "p1",
    arxiv_id: "2401.00013",
    title: "Memory VLA",
    import_status: "captured",
    authors: null,
    abstract: null,
    published_at: null,
    version: null,
    categories: null,
    papers_cool_url: "https://papers.cool/arxiv/2401.00013",
    arxiv_url: null,
    pdf_url: null,
    created_at: "2026-01-01",
    updated_at: "2026-01-01",
    last_read_at: null,
    snapshots: [{
      id: "s1",
      paper_id: "p1",
      source: "papers.cool/Kimi",
      raw_html_path: null,
      markdown_path: "papers/p1/interpretation.md",
      content_hash: "hash",
      captured_at: "2026-01-01",
      page_url: "https://papers.cool/arxiv/2401.00013",
      capture_status: "captured",
      capture_error: null,
      created_by: "manual",
      markdown: "# Captured interpretation\n\nUseful details.\n\n| A | B |\n| - | - |\n| x | y |",
    }],
    notes: [],
    relations: [],
    ...overrides,
  };
}

describe("InterpretationPanel", () => {
  it("defaults saved interpretations to reader mode", () => {
    render(
      <InterpretationPanel
        paper={paperWithInterpretation()}
        saveManualInterpretation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Read" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "Captured interpretation" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Markdown")).not.toBeInTheDocument();
  });

  it("defaults papers needing manual interpretation to preview mode", () => {
    render(
      <InterpretationPanel
        paper={paperWithInterpretation({ import_status: "needs_manual_interpretation", snapshots: [] })}
        saveManualInterpretation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Preview" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Markdown")).toBeInTheDocument();
    expect(screen.getByText("Paste a papers.cool/Kimi interpretation here, then preview or save it.")).toBeInTheDocument();
  });

  it("switches between edit preview and read modes", async () => {
    render(
      <InterpretationPanel
        paper={paperWithInterpretation()}
        saveManualInterpretation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Edit" }));
    expect(screen.getByLabelText("Markdown")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Preview" }));
    const preview = screen.getByRole("region", { name: "Rendered preview" });
    expect(within(preview).getByRole("heading", { name: "Captured interpretation" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Read" }));
    expect(screen.getByRole("button", { name: "Read" })).toHaveAttribute("aria-pressed", "true");
  });

  it("collapses interpretation controls and reader sections independently", async () => {
    render(
      <InterpretationPanel
        paper={paperWithInterpretation()}
        saveManualInterpretation={vi.fn()}
        onChanged={vi.fn()}
      />,
    );

    expect(screen.getByRole("navigation", { name: "Sections" })).toBeInTheDocument();
    expect(screen.getByLabelText("Page URL")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Hide controls" }));
    expect(screen.queryByLabelText("Page URL")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show controls" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Hide sections" }));
    expect(screen.queryByRole("navigation", { name: "Sections" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Captured interpretation" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Show sections" }));
    expect(screen.getByRole("navigation", { name: "Sections" })).toBeInTheDocument();
  });

  it("saves edited manual interpretation and notifies parent", async () => {
    const saveManualInterpretation = vi.fn().mockResolvedValue({ id: "s2" });
    const onChanged = vi.fn();
    render(
      <InterpretationPanel
        paper={paperWithInterpretation({ import_status: "needs_manual_interpretation", snapshots: [] })}
        saveManualInterpretation={saveManualInterpretation}
        onChanged={onChanged}
      />,
    );

    await userEvent.clear(screen.getByLabelText("Markdown"));
    await userEvent.type(screen.getByLabelText("Markdown"), "# Manual interpretation");
    await userEvent.click(screen.getByRole("button", { name: "Save interpretation" }));

    await waitFor(() => expect(saveManualInterpretation).toHaveBeenCalledWith("p1", {
      page_url: "https://papers.cool/arxiv/2401.00013",
      markdown: "# Manual interpretation",
    }));
    expect(onChanged).toHaveBeenCalled();
  });
});
