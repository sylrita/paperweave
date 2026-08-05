import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RelationComparisonReport } from "./RelationComparisonReport";
import type { PaperRelation, PaperSummary } from "../types";

const papers: PaperSummary[] = [
  { id: "p1", arxiv_id: "2606.29834", title: "STEAM", import_status: "captured" },
  { id: "p2", arxiv_id: "2604.03037", title: "ARM", import_status: "captured" },
];

const relation: PaperRelation = {
  id: "r1",
  source_paper_id: "p1",
  target_paper_id: "p2",
  relation_type: "RELATED_TO",
  explanation: "两篇论文都讨论真实机器人任务中的策略泛化。",
  evidence_text: "Kimi Q1/Q3 都提到机器人策略学习与真实任务评估。",
  created_at: "now",
  updated_at: "now",
  created_by: "ai",
  is_deleted: false,
  ai_score: 0.86,
  ai_confidence: 0.82,
  ai_model: "qwen3:14b",
  ai_generated_at: "now",
  problem_overlap: 0.8,
  method_similarity: 0.75,
  lineage_strength: 0.7,
  generation_status: "ai_generated",
  user_locked: false,
  comparison_sections: {
    problem_comparison: "STEAM 和 ARM 都关注真实机器人长程任务中的泛化与稳定执行。",
    method_comparison: "STEAM 偏向时序集成与自监督信号，ARM 偏向奖励建模与优势估计。",
    lineage_comparison: "二者不是直接继承，但都服务于提升机器人策略学习可靠性。",
    future_overlap: "都可以进一步比较跨任务、跨环境的真实机器人泛化表现。",
    evidence_comparison: "两篇 Kimi 解读的 Q6/Q1/Q3 都出现真实机器人、策略学习和评估指标。",
    overall_judgment: "适合建立强相关关系，但关系类型应是 RELATED_TO 而不是 BUILDS_ON。",
  },
};

const labels = {
  relationDetail: "关系解读",
  relationScore: "相关性",
  relationConfidence: "置信度",
  problemOverlap: "问题重叠",
  methodSimilarity: "方法相似",
  lineageStrength: "继承关系",
  relatedTo: "相关",
  buildsOn: "基于",
  contrastsWith: "对比",
  usesMethod: "使用方法",
  evidence: "证据",
  noSelectedRelation: "点击图谱中的相关论文，查看两篇论文的关系解读。",
  problemComparison: "问题对比",
  methodComparison: "方法路线对比",
  lineageComparison: "研究继承与借用",
  futureOverlap: "未来探索重叠",
  evidenceComparison: "关键证据",
  overallJudgment: "综合判断",
};

describe("RelationComparisonReport", () => {
  it("renders a wide structured comparison report for the selected relation", () => {
    render(
      <RelationComparisonReport
        paperId="p1"
        papers={papers}
        relation={relation}
        labels={labels}
      />,
    );

    const report = screen.getByLabelText("关系解读");
    expect(report).toHaveTextContent("STEAM");
    expect(report).toHaveTextContent("ARM");
    expect(report).toHaveTextContent("相关性 0.86");
    expect(report).toHaveTextContent("问题对比");
    expect(report).toHaveTextContent("STEAM 和 ARM 都关注真实机器人长程任务");
    expect(report).toHaveTextContent("方法路线对比");
    expect(report).toHaveTextContent("ARM 偏向奖励建模");
    expect(report).toHaveTextContent("研究继承与借用");
    expect(report).toHaveTextContent("未来探索重叠");
    expect(report).toHaveTextContent("关键证据");
    expect(report).toHaveTextContent("综合判断");
  });

  it("shows new-tab arxiv PDF links for both compared papers", () => {
    render(
      <RelationComparisonReport
        paperId="p1"
        papers={papers}
        relation={relation}
        labels={labels}
      />,
    );

    const steamLink = screen.getByRole("link", { name: "STEAM PDF" });
    const armLink = screen.getByRole("link", { name: "ARM PDF" });
    expect(steamLink).toHaveAttribute("href", "https://arxiv.org/pdf/2606.29834");
    expect(steamLink).toHaveAttribute("target", "_blank");
    expect(steamLink).toHaveAttribute("rel", "noreferrer");
    expect(armLink).toHaveAttribute("href", "https://arxiv.org/pdf/2604.03037");
    expect(armLink).toHaveAttribute("target", "_blank");
    expect(armLink).toHaveAttribute("rel", "noreferrer");
  });
});
