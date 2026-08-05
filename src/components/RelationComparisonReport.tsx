import type { PaperRelation, PaperSummary } from "../types";
import { arxivPdfUrl } from "../paperLinks";

export interface RelationComparisonReportLabels {
  relationDetail: string;
  relationScore: string;
  relationConfidence: string;
  problemOverlap: string;
  methodSimilarity: string;
  lineageStrength: string;
  relatedTo: string;
  buildsOn: string;
  contrastsWith: string;
  usesMethod: string;
  evidence: string;
  noSelectedRelation: string;
  problemComparison: string;
  methodComparison: string;
  lineageComparison: string;
  futureOverlap: string;
  evidenceComparison: string;
  overallJudgment: string;
}

interface RelationComparisonReportProps {
  paperId: string;
  papers: PaperSummary[];
  relation: PaperRelation | null;
  targetPaper?: PaperSummary | null;
  emptyMessage?: string;
  labels: RelationComparisonReportLabels;
}

const sectionOrder = [
  ["problem_comparison", "problemComparison"],
  ["method_comparison", "methodComparison"],
  ["lineage_comparison", "lineageComparison"],
  ["future_overlap", "futureOverlap"],
  ["evidence_comparison", "evidenceComparison"],
  ["overall_judgment", "overallJudgment"],
] as const;

function paperLabel(paper: PaperSummary | undefined) {
  return paper?.title || paper?.arxiv_id || "Untitled paper";
}

function relationTypeLabel(relationType: string, labels: RelationComparisonReportLabels) {
  return {
    RELATED_TO: labels.relatedTo,
    BUILDS_ON: labels.buildsOn,
    CONTRASTS_WITH: labels.contrastsWith,
    USES_METHOD: labels.usesMethod,
  }[relationType] ?? relationType;
}

function relatedPaperId(paperId: string, relation: PaperRelation) {
  return relation.source_paper_id === paperId ? relation.target_paper_id : relation.source_paper_id;
}

function metric(label: string, value: number | null | undefined) {
  return value === null || value === undefined ? null : `${label} ${value.toFixed(2)}`;
}

function PaperPdfLink({ paper }: { paper: PaperSummary | undefined }) {
  const href = arxivPdfUrl(paper);
  if (!paper || !href) return null;
  return (
    <a className="relation-paper-link" href={href} target="_blank" rel="noreferrer" aria-label={`${paperLabel(paper)} PDF`}>
      PDF
    </a>
  );
}

export function RelationComparisonReport({
  paperId,
  papers,
  relation,
  targetPaper,
  emptyMessage,
  labels,
}: RelationComparisonReportProps) {
  if (!relation) {
    return (
      <section className="relation-comparison-report empty" aria-label={labels.relationDetail}>
        {targetPaper && (
          <header className="relation-comparison-header">
            <div>
              <span className="relation-type-pill muted">{labels.relationDetail}</span>
              <h4>
                {paperLabel(papers.find((paper) => paper.id === paperId))}
                <span>{"<->"}</span>
                {paperLabel(targetPaper)}
              </h4>
              <div className="relation-paper-links">
                <PaperPdfLink paper={papers.find((paper) => paper.id === paperId)} />
                <PaperPdfLink paper={targetPaper} />
              </div>
            </div>
          </header>
        )}
        <p>{emptyMessage ?? labels.noSelectedRelation}</p>
      </section>
    );
  }

  const source = papers.find((paper) => paper.id === paperId);
  const target = papers.find((paper) => paper.id === relatedPaperId(paperId, relation));
  const sections = relation.comparison_sections ?? {};
  const metrics = [
    metric(labels.relationScore, relation.ai_score),
    metric(labels.relationConfidence, relation.ai_confidence),
    metric(labels.problemOverlap, relation.problem_overlap),
    metric(labels.methodSimilarity, relation.method_similarity),
    metric(labels.lineageStrength, relation.lineage_strength),
  ].filter((item): item is string => item !== null);

  return (
    <section className="relation-comparison-report" aria-label={labels.relationDetail}>
      <header className="relation-comparison-header">
        <div>
          <span className="relation-type-pill">{relationTypeLabel(relation.relation_type, labels)}</span>
          <h4>
            {paperLabel(source)}
            <span>{"<->"}</span>
            {paperLabel(target)}
          </h4>
          <div className="relation-paper-links">
            <PaperPdfLink paper={source} />
            <PaperPdfLink paper={target} />
          </div>
        </div>
        {metrics.length > 0 && (
          <div className="relation-report-metrics">
            {metrics.map((item) => <span key={item}>{item}</span>)}
          </div>
        )}
      </header>

      <div className="relation-report-summary">
        <p>{relation.explanation}</p>
        {relation.evidence_text && (
          <blockquote>
            <strong>{labels.evidence}</strong>
            <span>{relation.evidence_text}</span>
          </blockquote>
        )}
      </div>

      <div className="relation-report-section-grid">
        {sectionOrder.map(([key, labelKey]) => {
          const text = sections[key];
          if (!text) return null;
          return (
            <article key={key} className="relation-report-section">
              <h5>{labels[labelKey]}</h5>
              <p>{text}</p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
