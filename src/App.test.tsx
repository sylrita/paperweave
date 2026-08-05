import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiClient } from "./api";
import App from "./App";

vi.mock("./api", () => ({
  ApiClient: {
    createImport: vi.fn(),
    listPapers: vi.fn(),
    listRecentNotes: vi.fn(),
    getPaper: vi.fn(),
    addNote: vi.fn(),
    saveManualInterpretation: vi.fn(),
    createRelation: vi.fn(),
    updateRelation: vi.fn(),
    deleteRelation: vi.fn(),
    recapturePaper: vi.fn(),
    deletePapers: vi.fn(),
    listDuplicates: vi.fn(),
    createBackup: vi.fn(),
    importBackup: vi.fn(),
    getAiRelationSettings: vi.fn(),
  },
}));

const initialPaper = { id: "p1", arxiv_id: "2401.00015", title: "Memory VLA", import_status: "captured" };
const noteMatchPaper = { id: "p2", arxiv_id: "2401.00016", title: "Recovery Policy", import_status: "captured" };
const needsInterpretationPaper = {
  id: "p3",
  arxiv_id: "2401.00017",
  title: "Needs Manual",
  import_status: "needs_manual_interpretation",
};

describe("App", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    vi.mocked(ApiClient.listPapers).mockImplementation((params = {}) => {
      if (params.q === "failure") {
        return Promise.resolve({ items: [noteMatchPaper] });
      }
      if (params.status === "needs_manual_interpretation") {
        return Promise.resolve({ items: [needsInterpretationPaper] });
      }
      return Promise.resolve({ items: [initialPaper] });
    });
    vi.mocked(ApiClient.listRecentNotes).mockResolvedValue({
      items: [{
        id: "n1",
        paper_id: "p1",
        raw_text: "Recent failure idea",
        note_type: "idea",
        source_context: "detail page",
        created_at: "2026-07-14T00:00:00Z",
      }],
    });
    vi.mocked(ApiClient.getPaper).mockResolvedValue({
      ...initialPaper,
      authors: null,
      abstract: null,
      published_at: null,
      version: null,
      categories: null,
      papers_cool_url: null,
      arxiv_url: null,
      pdf_url: null,
      created_at: "2026-07-14T00:00:00Z",
      updated_at: "2026-07-14T00:00:00Z",
      last_read_at: null,
      snapshots: [],
      notes: [],
      relations: [],
    });
    vi.mocked(ApiClient.recapturePaper).mockResolvedValue({
      paper: initialPaper,
      snapshot: {
        id: "s1",
        paper_id: "p1",
        source: "papers.cool/Kimi",
        raw_html_path: null,
        markdown_path: "papers/p1/interpretation.md",
        content_hash: "abc",
        captured_at: "2026-07-14T00:00:00Z",
        page_url: "https://papers.cool/arxiv/2401.00015",
        capture_status: "captured",
        capture_error: null,
        created_by: "collector",
        markdown: "## fresh",
      },
    });
    vi.mocked(ApiClient.deletePapers).mockResolvedValue({ deleted_ids: ["p1"], deleted_count: 1 });
    vi.mocked(ApiClient.listDuplicates).mockResolvedValue({
      groups: [{
        key: "title:memory vla",
        reason: "normalized_title",
        papers: [
          { id: "p1", title: "Memory VLA", arxiv_id: "2401.00015" },
          { id: "p4", title: "Memory VLA", arxiv_id: "2401.00020" },
        ],
      }],
    });
    vi.mocked(ApiClient.createBackup).mockResolvedValue({ path: "/tmp/paperweave.zip" });
    vi.mocked(ApiClient.importBackup).mockResolvedValue({
      imported: true,
      restore_point: "/tmp/restore-point.zip",
    });
    vi.mocked(ApiClient.getAiRelationSettings).mockResolvedValue({
      enabled: true,
      provider: "fake",
      model: "fake-model",
      top_k: 5,
      auto_analyze_on_import: false,
      api_key_configured: true,
    });
  });

  it("searches the backend when filtering the library", async () => {
    render(<App />);

    const library = screen.getByRole("region", { name: "论文库" });
    await waitFor(() => {
      expect(within(library).getByText("Memory VLA")).toBeInTheDocument();
    });

    await userEvent.type(screen.getByLabelText("搜索论文库"), "failure");

    await waitFor(() => {
      expect(ApiClient.listPapers).toHaveBeenLastCalledWith({ q: "failure" });
    });
    await waitFor(() => {
      expect(within(library).getByText("Recovery Policy")).toBeInTheDocument();
    });
  });

  it("loads recent notes for the overview", async () => {
    render(<App />);

    expect(await screen.findByText("最近笔记")).toBeInTheDocument();
    expect(ApiClient.listRecentNotes).toHaveBeenCalled();
  });

  it("defaults to Chinese and persists English when toggled", async () => {
    render(<App />);

    expect(await screen.findByRole("button", { name: "导入" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "English" }));

    expect(await screen.findByRole("button", { name: "Import" })).toBeInTheDocument();
    expect(localStorage.getItem("paperweave.language")).toBe("en");
  });

  it("defaults to the mist mint day theme", async () => {
    render(<App />);

    expect(await screen.findByRole("main")).toHaveAttribute("data-theme", "mist-mint");
    expect(screen.getByRole("button", { name: "白天" })).toHaveAttribute("aria-pressed", "true");
  });

  it("persists the night teal theme when toggled", async () => {
    render(<App />);

    await userEvent.click(await screen.findByRole("button", { name: "夜间" }));

    expect(localStorage.getItem("paperweave.theme")).toBe("night-teal");
    expect(screen.getByRole("main")).toHaveAttribute("data-theme", "night-teal");
  });

  it("persists the mist mint day theme when toggled", async () => {
    localStorage.setItem("paperweave.theme", "night-teal");

    render(<App />);

    await userEvent.click(await screen.findByRole("button", { name: "白天" }));

    expect(localStorage.getItem("paperweave.theme")).toBe("mist-mint");
    expect(screen.getByRole("main")).toHaveAttribute("data-theme", "mist-mint");
  });

  it.each(["light", "plum-dark"])("maps the old %s preference to mist mint", async (legacyTheme) => {
    localStorage.setItem("paperweave.theme", legacyTheme);

    render(<App />);

    expect(await screen.findByRole("main")).toHaveAttribute("data-theme", "mist-mint");
  });

  it("deletes selected papers from management mode after confirmation", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<App />);

    const library = await screen.findByRole("region", { name: "论文库" });
    await userEvent.click(within(library).getByRole("button", { name: "管理" }));
    await userEvent.click(within(library).getByRole("checkbox", { name: /Memory VLA/ }));
    await userEvent.click(within(library).getByRole("button", { name: "删除选中" }));

    expect(ApiClient.deletePapers).toHaveBeenCalledWith(["p1"]);
  });

  it("scans duplicate candidates from management mode", async () => {
    render(<App />);

    const library = await screen.findByRole("region", { name: "论文库" });
    await userEvent.click(within(library).getByRole("button", { name: "管理" }));
    await userEvent.click(within(library).getByRole("button", { name: "扫描重复" }));

    expect(ApiClient.listDuplicates).toHaveBeenCalled();
    expect(await within(library).findByText("重复候选")).toBeInTheDocument();
    expect(await within(library).findByText("2401.00020")).toBeInTheDocument();
  });

  it("imports a library backup from management mode and reloads library state", async () => {
    render(<App />);

    const library = await screen.findByRole("region", { name: "论文库" });
    await userEvent.click(within(library).getByRole("button", { name: "管理" }));
    await userEvent.click(within(library).getByRole("checkbox", { name: /Memory VLA/ }));
    await userEvent.click(within(library).getByRole("button", { name: "扫描重复" }));
    expect(await within(library).findByText("重复候选")).toBeInTheDocument();

    const file = new File(["backup"], "paperweave.zip", { type: "application/zip" });
    const listPapersCallCount = vi.mocked(ApiClient.listPapers).mock.calls.length;
    await userEvent.upload(within(library).getByLabelText("导入备份"), file);

    await waitFor(() => expect(ApiClient.importBackup).toHaveBeenCalledWith(file));
    await waitFor(() => expect(ApiClient.listPapers).toHaveBeenCalledTimes(listPapersCallCount + 2));
    expect(within(library).queryByText("重复候选")).not.toBeInTheDocument();
    expect(await within(library).findByText(/已导入/)).toBeInTheDocument();
    expect(within(library).getByText("/tmp/restore-point.zip")).toBeInTheDocument();
  });

  it("filters the library by import status through the backend", async () => {
    render(<App />);

    await userEvent.selectOptions(screen.getByLabelText("状态筛选"), "needs_manual_interpretation");

    await waitFor(() => {
      expect(ApiClient.listPapers).toHaveBeenLastCalledWith({ status: "needs_manual_interpretation" });
    });
    const library = screen.getByRole("region", { name: "论文库" });
    expect(await within(library).findByText("Needs Manual")).toBeInTheDocument();
  });

  it("renders paper detail as Chinese workflow tabs", async () => {
    render(<App />);

    await userEvent.click(await screen.findByRole("button", { name: /Memory VLA/ }));

    expect(await screen.findByRole("heading", { name: "Memory VLA" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "解读" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "笔记" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "图谱" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "元数据" })).toBeInTheDocument();
  });

  it("collapses and restores the workbench sidebar", async () => {
    render(<App />);

    expect(await screen.findByRole("complementary", { name: "工作台" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "隐藏工作台" }));
    expect(screen.queryByRole("complementary", { name: "工作台" })).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "论文详情" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "显示工作台" }));
    expect(await screen.findByRole("complementary", { name: "工作台" })).toBeInTheDocument();
  });

  it("ignores stale detail responses after rapid paper selection", async () => {
    let resolveFirst: (value: Awaited<ReturnType<typeof ApiClient.getPaper>>) => void = () => {};
    vi.mocked(ApiClient.listPapers).mockResolvedValue({
      items: [
        { id: "slow", arxiv_id: "2401.00018", title: "Slow Paper", import_status: "captured" },
        { id: "fast", arxiv_id: "2401.00019", title: "Fast Paper", import_status: "captured" },
      ],
    });
    vi.mocked(ApiClient.getPaper).mockImplementation((id) => {
      const detail = {
        id,
        arxiv_id: id === "slow" ? "2401.00018" : "2401.00019",
        title: id === "slow" ? "Slow Paper" : "Fast Paper",
        import_status: "captured",
        authors: null,
        abstract: null,
        published_at: null,
        version: null,
        categories: null,
        papers_cool_url: null,
        arxiv_url: null,
        pdf_url: null,
        created_at: "2026-07-14T00:00:00Z",
        updated_at: "2026-07-14T00:00:00Z",
        last_read_at: null,
        snapshots: [],
        notes: [],
        relations: [],
      };
      if (id === "slow") {
        return new Promise((resolve) => { resolveFirst = resolve; });
      }
      return Promise.resolve(detail);
    });

    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /Slow Paper/ }));
    await userEvent.click(await screen.findByRole("button", { name: /Fast Paper/ }));
    expect(await screen.findByRole("heading", { name: "Fast Paper" })).toBeInTheDocument();

    resolveFirst({
      id: "slow",
      arxiv_id: "2401.00018",
      title: "Slow Paper",
      import_status: "captured",
      authors: null,
      abstract: null,
      published_at: null,
      version: null,
      categories: null,
      papers_cool_url: null,
      arxiv_url: null,
      pdf_url: null,
      created_at: "2026-07-14T00:00:00Z",
      updated_at: "2026-07-14T00:00:00Z",
      last_read_at: null,
      snapshots: [],
      notes: [],
      relations: [],
    });

    await waitFor(() => {
      expect(screen.queryByRole("heading", { name: "Slow Paper" })).not.toBeInTheDocument();
    });
  });

  it("keeps relation paper titles available when the library is filtered", async () => {
    vi.mocked(ApiClient.listPapers).mockImplementation((params = {}) => {
      if (params.status === "captured") {
        return Promise.resolve({ items: [initialPaper] });
      }
      return Promise.resolve({ items: [initialPaper, noteMatchPaper] });
    });
    vi.mocked(ApiClient.getPaper).mockResolvedValue({
      ...initialPaper,
      authors: null,
      abstract: null,
      published_at: null,
      version: null,
      categories: null,
      papers_cool_url: null,
      arxiv_url: null,
      pdf_url: null,
      created_at: "2026-07-14T00:00:00Z",
      updated_at: "2026-07-14T00:00:00Z",
      last_read_at: null,
      snapshots: [],
      notes: [],
      relations: [{
        id: "r1",
        source_paper_id: "p1",
        target_paper_id: "p2",
        relation_type: "RELATED_TO",
        explanation: "Linked while filtered",
        evidence_text: null,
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
      }],
    });

    render(<App />);
    await userEvent.selectOptions(screen.getByLabelText("状态筛选"), "captured");
    await userEvent.click(await screen.findByRole("button", { name: /Memory VLA/ }));
    await userEvent.click(await screen.findByRole("tab", { name: "图谱" }));

    expect(await screen.findByText("Recovery Policy", { selector: "strong" })).toBeInTheDocument();
  });
});
