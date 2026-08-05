import { ApiClient } from "../api";
import { useState } from "react";
import type { PaperDetail as PaperDetailType, PaperSummary } from "../types";
import { GraphPanel } from "./GraphPanel";
import type { Language } from "../i18n";
import { InterpretationPanel } from "./InterpretationPanel";
import { NotesPanel } from "./NotesPanel";
import { arxivPdfUrl } from "../paperLinks";

interface PaperDetailProps {
  paper: PaperDetailType;
  papers: PaperSummary[];
  onChanged: () => void;
  onSelectPaper?: (paperId: string) => void;
  recapturePaper?: (paperId: string) => Promise<unknown>;
  language?: Language;
  labels?: {
    region: string;
    authorsUnavailable: string;
    unavailable: string;
    links: {
      arxiv: string;
      pdf: string;
      papersCool: string;
    };
    recapture: string;
    recapturing: string;
    recaptureFailed: string;
    tabs: {
      interpretation: string;
      notes: string;
      relations: string;
      metadata: string;
    };
    interpretation: Parameters<typeof InterpretationPanel>[0]["labels"];
    notes: Parameters<typeof NotesPanel>[0]["labels"];
    relations: Parameters<typeof GraphPanel>[0]["labels"];
    metadata: {
      heading: string;
      arxivId: string;
      published: string;
      categories: string;
      abstract: string;
    };
  };
}

type DetailTab = "interpretation" | "notes" | "graph" | "metadata";

const defaultLabels = {
  region: "Paper detail",
  authorsUnavailable: "Authors unavailable",
  unavailable: "Unavailable",
  links: {
    arxiv: "arXiv",
    pdf: "PDF",
    papersCool: "papers.cool",
  },
  recapture: "Recapture",
  recapturing: "Recapturing",
  recaptureFailed: "Recapture failed.",
  tabs: {
    interpretation: "Interpretation",
    notes: "Notes",
    relations: "Graph",
    metadata: "Metadata",
  },
  interpretation: undefined,
  notes: undefined,
  relations: {
    heading: "Graph",
    targetPaper: "Target paper",
    selectPaper: "Select paper",
    relationType: "Relation type",
    relatedTo: "Related to",
    buildsOn: "Builds on",
    contrastsWith: "Contrasts with",
    usesMethod: "Uses method",
    explanation: "Explanation",
    evidence: "Evidence",
    add: "Add relation",
    adding: "Adding",
    edit: "Edit relation",
    delete: "Delete relation",
    editRelationType: "Edit relation type",
    editExplanation: "Edit explanation",
    editEvidence: "Edit evidence",
    save: "Save relation",
    graphTitle: "Graph",
    fitGraph: "Fit view",
    zoomIn: "Zoom in",
    zoomOut: "Zoom out",
    resetGraph: "Reset layout",
    centerGraph: "Center",
    noGraphRelations: "No relations yet.",
    graphLoadError: "Unable to load graph.",
    relationSummary: "Relation summary",
    selectedRelation: "Selected relation",
    openPaper: "Open paper",
    makeCenter: "Make center",
    aiAnalyzeCurrent: "Analyze current paper",
    aiAnalyzeSelected: "Re-analyze selected relation",
    aiAnalyzeSelection: "Rebuild selected set",
    relationLibrary: "Relation library",
    analyzeAllRelations: "Analyze all relations",
    analyzeCurrentPair: "Re-analyze current pair",
    noPairRelation: "No pair analysis yet. Run analysis to generate it.",
    sortBy: "Sort by",
    sortRelevance: "Relevance",
    sortConfidence: "Confidence",
    sortProblem: "Problem",
    sortMethod: "Method",
    sortLineage: "Lineage",
    aiNotConfigured: "AI not configured",
    aiReady: "AI ready",
    aiRunning: "Analyzing",
    aiFailed: "Analysis failed",
    topK: "Top-K",
    autoAnalyzeOnImport: "Auto analyze on import",
    lockedRelation: "Locked",
    aiRelationControls: "AI relation controls",
    aiSuggestion: "AI suggestion",
    manualCorrection: "Manual correction",
    showManualCorrection: "Manual correction",
    hideManualCorrection: "Hide manual correction",
    selectedSet: "Selected set",
    selectedSetCount: (count: number) => `${count} selected for analysis`,
    analysisSummary: "Analysis summary",
    relationTargetRequired: "Select a target paper first.",
    relationExplanationRequired: "Add a short explanation before creating the relation.",
    relationDetail: "Relation detail",
    relationScore: "Relation score",
    relationConfidence: "Confidence",
    problemOverlap: "Problem overlap",
    methodSimilarity: "Method similarity",
    lineageStrength: "Lineage strength",
    noSelectedRelation: "Select a related paper in the graph to read the pairwise comparison.",
    problemComparison: "Problem comparison",
    methodComparison: "Method comparison",
    lineageComparison: "Research lineage",
    futureOverlap: "Future-work overlap",
    evidenceComparison: "Key evidence",
    overallJudgment: "Overall judgment",
  },
  metadata: {
    heading: "Metadata",
    arxivId: "arXiv ID",
    published: "Published",
    categories: "Categories",
    abstract: "Abstract",
  },
};

export function PaperDetail({ paper, papers, onChanged, onSelectPaper, recapturePaper, language = "zh", labels = defaultLabels }: PaperDetailProps) {
  const [activeTab, setActiveTab] = useState<DetailTab>("interpretation");
  const [isRecapturing, setIsRecapturing] = useState(false);
  const [recaptureError, setRecaptureError] = useState<string | null>(null);
  const pdfUrl = arxivPdfUrl(paper);
  const externalLinks = [
    paper.arxiv_url ? { label: labels.links.arxiv, href: paper.arxiv_url } : null,
    pdfUrl ? { label: labels.links.pdf, href: pdfUrl } : null,
    paper.papers_cool_url ? { label: labels.links.papersCool, href: paper.papers_cool_url } : null,
  ].filter((link): link is { label: string; href: string } => link !== null);
  const tabs: Array<{ id: DetailTab; label: string }> = [
    { id: "interpretation", label: labels.tabs.interpretation },
    { id: "notes", label: labels.tabs.notes },
    { id: "graph", label: labels.tabs.relations },
    { id: "metadata", label: labels.tabs.metadata },
  ];
  const canRecapture = Boolean(recapturePaper && (paper.papers_cool_url || paper.arxiv_id || paper.arxiv_url));

  async function handleRecapture() {
    if (!recapturePaper || isRecapturing) return;
    setIsRecapturing(true);
    setRecaptureError(null);
    try {
      await recapturePaper(paper.id);
      await onChanged();
    } catch (caughtError) {
      setRecaptureError(caughtError instanceof Error ? caughtError.message : labels.recaptureFailed);
    } finally {
      setIsRecapturing(false);
    }
  }

  return (
    <section className="detail-panel" aria-label={labels.region}>
      <header className="detail-header">
        <div className="detail-title-block">
          <h2>{paper.title || paper.arxiv_id || "Untitled paper"}</h2>
          <p>{paper.authors || labels.authorsUnavailable}</p>
          <div className="detail-meta-strip">
            {paper.arxiv_id && <span>{labels.metadata.arxivId}: {paper.arxiv_id}</span>}
            {paper.published_at && <span>{labels.metadata.published}: {paper.published_at}</span>}
          </div>
        </div>
        <div className="detail-action-stack">
          {externalLinks.length > 0 && (
            <nav className="external-link-row" aria-label="External paper links">
              {externalLinks.map((link) => (
                <a key={link.href} href={link.href} target="_blank" rel="noreferrer">
                  {link.label}
                </a>
              ))}
            </nav>
          )}
          {canRecapture && (
            <button
              type="button"
              className="secondary-button"
              onClick={handleRecapture}
              disabled={isRecapturing}
            >
              {isRecapturing ? labels.recapturing : labels.recapture}
            </button>
          )}
        </div>
      </header>
      {recaptureError && <p className="form-error" role="alert">{recaptureError}</p>}
      <div className="tab-list" role="tablist">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            className={tab.id === activeTab ? "tab-button active" : "tab-button"}
            type="button"
            role="tab"
            aria-selected={tab.id === activeTab}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="tab-panel">
        {activeTab === "interpretation" && (
          <InterpretationPanel paper={paper} saveManualInterpretation={ApiClient.saveManualInterpretation} onChanged={onChanged} labels={labels.interpretation} />
        )}
        {activeTab === "notes" && (
          <NotesPanel paperId={paper.id} notes={paper.notes} addNote={ApiClient.addNote} onChanged={onChanged} labels={labels.notes} />
        )}
        {activeTab === "graph" && (
          <GraphPanel
            paperId={paper.id}
            language={language}
            papers={papers}
            relations={paper.relations}
            getPaperGraph={ApiClient.getPaperGraph}
            createRelation={ApiClient.createRelation}
            updateRelation={ApiClient.updateRelation}
            deleteRelation={ApiClient.deleteRelation}
            onChanged={onChanged}
            onOpenPaper={onSelectPaper}
            labels={labels.relations}
          />
        )}
        {activeTab === "metadata" && (
          <section aria-labelledby="metadata-heading">
            <h3 id="metadata-heading">{labels.metadata.heading}</h3>
            <dl className="metadata-grid">
              <dt>{labels.metadata.arxivId}</dt><dd>{paper.arxiv_id || labels.unavailable}</dd>
              <dt>{labels.metadata.published}</dt><dd>{paper.published_at || labels.unavailable}</dd>
              <dt>{labels.metadata.categories}</dt><dd>{paper.categories || labels.unavailable}</dd>
              <dt>{labels.metadata.abstract}</dt><dd>{paper.abstract || labels.unavailable}</dd>
            </dl>
          </section>
        )}
      </div>
    </section>
  );
}
