import { describe, expect, it, vi } from "vitest";
import { ApiClient } from "./api";

describe("ApiClient graph", () => {
  it("loads the one-hop paper graph", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          center_paper_id: "p1",
          nodes: [],
          edges: [],
          relation_counts: {},
          graph_scope: "local_1hop",
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );

    const result = await ApiClient.getPaperGraph("p1");

    expect(fetchMock).toHaveBeenCalledWith("/api/papers/p1/graph", expect.any(Object));
    expect(result.graph_scope).toBe("local_1hop");
    fetchMock.mockRestore();
  });

  it("analyzes paper relations with top-k", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ id: "task-1", status: "completed" }),
    } as Response);

    await ApiClient.analyzePaperRelations("p1", { top_k: 5, force: true });

    expect(fetchMock).toHaveBeenCalledWith("/api/papers/p1/relations/analyze", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ top_k: 5, force: true }),
    }));
    fetchMock.mockRestore();
  });

  it("loads a relation analysis task status", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ id: "task-1", status: "running" }),
    } as Response);

    await ApiClient.getRelationAnalysisTask("task-1");

    expect(fetchMock).toHaveBeenCalledWith("/api/relation-analysis-tasks/task-1", expect.any(Object));
    fetchMock.mockRestore();
  });

  it("uses API detail text for failed requests", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: false,
      status: 400,
      text: async () => JSON.stringify({ detail: "Could not connect to Ollama." }),
    } as Response);

    await expect(ApiClient.analyzePaperRelations("p1", { top_k: 5 })).rejects.toThrow(
      "Could not connect to Ollama.",
    );

    fetchMock.mockRestore();
  });
});
