import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PaperDetail } from "./PaperDetail";

describe("PaperDetail", () => {
  it("renders paper metadata and detail workflows behind tabs", async () => {
    const recapturePaper = async () => ({
      paper: {
        id: "p1", arxiv_id: "2401.00013", title: "Memory VLA", import_status: "captured",
      },
      snapshot: {
        id: "s1",
        paper_id: "p1",
        source: "papers.cool/Kimi",
        raw_html_path: null,
        markdown_path: "papers/p1/interpretation.md",
        content_hash: "abc",
        captured_at: "2026-01-01",
        page_url: "https://papers.cool/arxiv/2401.00013",
        capture_status: "captured",
        capture_error: null,
        created_by: "collector",
        markdown: "## fresh",
      },
    });
    const onChanged = vi.fn();
    render(
      <PaperDetail
        paper={{
          id: "p1", arxiv_id: "2401.00013", title: "Memory VLA", import_status: "captured", authors: "Ada Lovelace",
          abstract: "A memory paper.", published_at: "2026-01-01", version: null, categories: "cs.AI", papers_cool_url: "https://papers.cool/arxiv/2401.00013",
          arxiv_url: "https://arxiv.org/abs/2401.00013", pdf_url: "https://arxiv.org/pdf/2401.00013", created_at: "2026-01-01", updated_at: "2026-01-01", last_read_at: null,
          snapshots: [], notes: [], relations: [],
        }}
        papers={[]}
        onChanged={onChanged}
        recapturePaper={recapturePaper}
      />,
    );

    expect(screen.getByText("Memory VLA")).toBeInTheDocument();
    expect(screen.getByText("Ada Lovelace")).toBeInTheDocument();
    const pdfLink = screen.getByRole("link", { name: "PDF" });
    expect(pdfLink).toHaveAttribute("href", "https://arxiv.org/pdf/2401.00013");
    expect(pdfLink).toHaveAttribute("target", "_blank");
    expect(pdfLink).toHaveAttribute("rel", "noreferrer");
    expect(screen.getByRole("link", { name: "arXiv" })).toHaveAttribute("target", "_blank");
    expect(screen.getByRole("link", { name: "papers.cool" })).toHaveAttribute("target", "_blank");
    await userEvent.click(screen.getByRole("button", { name: "Recapture" }));
    expect(onChanged).toHaveBeenCalled();
    expect(screen.getByRole("tab", { name: "Notes" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Graph" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Relations" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Notes" }));
    expect(screen.getByRole("heading", { name: "Notes" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Metadata" }));
    expect(screen.queryByRole("button", { name: "Export backup" })).not.toBeInTheDocument();
  });

  it("builds a new-tab PDF link from arxiv id when the stored pdf url is missing", () => {
    render(
      <PaperDetail
        paper={{
          id: "p1", arxiv_id: "2606.29834", title: "STEAM", import_status: "captured", authors: "Ada Lovelace",
          abstract: "A memory paper.", published_at: "2026-01-01", version: null, categories: "cs.AI", papers_cool_url: null,
          arxiv_url: null, pdf_url: null, created_at: "2026-01-01", updated_at: "2026-01-01", last_read_at: null,
          snapshots: [], notes: [], relations: [],
        }}
        papers={[]}
        onChanged={vi.fn()}
      />,
    );

    const pdfLink = screen.getByRole("link", { name: "PDF" });
    expect(pdfLink).toHaveAttribute("href", "https://arxiv.org/pdf/2606.29834");
    expect(pdfLink).toHaveAttribute("target", "_blank");
    expect(pdfLink).toHaveAttribute("rel", "noreferrer");
  });
});
