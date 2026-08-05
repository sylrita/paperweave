import { FormEvent, useMemo, useState } from "react";
import type { InterpretationSnapshot, PaperDetail } from "../types";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface InterpretationPanelProps {
  paper: PaperDetail;
  saveManualInterpretation: (paperId: string, input: { page_url: string; markdown: string }) => Promise<InterpretationSnapshot>;
  onChanged: () => void;
  labels?: {
    heading: string;
    latestMarkdown: string;
    pageUrl: string;
    markdown: string;
    save: string;
    saving: string;
    modeEdit?: string;
    modePreview?: string;
    modeRead?: string;
    readerSections?: string;
    snapshotSource?: string;
    snapshotSavedAt?: string;
    manualPasteHelp?: string;
    emptyTitle?: string;
    emptyBody?: string;
    renderedPreview?: string;
    hideControls?: string;
    showControls?: string;
    hideSections?: string;
    showSections?: string;
  };
}

type InterpretationLabels = NonNullable<InterpretationPanelProps["labels"]>;

const defaultLabels: Required<InterpretationLabels> = {
  heading: "Interpretation",
  latestMarkdown: "Latest markdown",
  pageUrl: "Page URL",
  markdown: "Markdown",
  save: "Save interpretation",
  saving: "Saving",
  modeEdit: "Edit",
  modePreview: "Preview",
  modeRead: "Read",
  readerSections: "Sections",
  snapshotSource: "Source",
  snapshotSavedAt: "Saved",
  manualPasteHelp: "Paste a papers.cool/Kimi interpretation here, then preview or save it.",
  emptyTitle: "No interpretation yet",
  emptyBody: "Paste the Kimi interpretation from papers.cool to create a readable local copy.",
  renderedPreview: "Rendered preview",
  hideControls: "Hide controls",
  showControls: "Show controls",
  hideSections: "Hide sections",
  showSections: "Show sections",
};

type InterpretationMode = "edit" | "preview" | "read";

export function InterpretationPanel({ paper, saveManualInterpretation, onChanged, labels = defaultLabels }: InterpretationPanelProps) {
  const text = { ...defaultLabels, ...labels };
  const latestSnapshot = useMemo(() => paper.snapshots.at(-1), [paper.snapshots]);
  const needsManualInterpretation = !latestSnapshot
    || latestSnapshot.capture_status !== "captured"
    || paper.import_status === "needs_manual_interpretation";
  const initialMarkdown = latestSnapshot?.markdown ?? "";
  const [mode, setMode] = useState<InterpretationMode>(latestSnapshot && !needsManualInterpretation ? "read" : "preview");
  const [areControlsCollapsed, setAreControlsCollapsed] = useState(false);
  const [isNavigationCollapsed, setIsNavigationCollapsed] = useState(false);
  const [pageUrl, setPageUrl] = useState(paper.papers_cool_url || "");
  const [markdown, setMarkdown] = useState(initialMarkdown);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const displayMarkdown = markdown.trim() ? markdown : initialMarkdown;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!pageUrl.trim() || !markdown.trim()) return;

    setIsSubmitting(true);
    setError(null);
    try {
      await saveManualInterpretation(paper.id, { page_url: pageUrl.trim(), markdown });
      setMode("read");
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to save interpretation.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="interpretation-heading">
      <div className="interpretation-heading-row">
        <h3 id="interpretation-heading">{text.heading}</h3>
        <div className="reader-toggle-group">
          <button
            type="button"
            className="secondary-button"
            aria-pressed={areControlsCollapsed}
            onClick={() => setAreControlsCollapsed((current) => !current)}
          >
            {areControlsCollapsed ? text.showControls : text.hideControls}
          </button>
          {mode === "read" && displayMarkdown.trim() && (
            <button
              type="button"
              className="secondary-button"
              aria-pressed={isNavigationCollapsed}
              onClick={() => setIsNavigationCollapsed((current) => !current)}
            >
              {isNavigationCollapsed ? text.showSections : text.hideSections}
            </button>
          )}
        </div>
      </div>
      <form className="interpretation-workspace" onSubmit={handleSubmit}>
        {!areControlsCollapsed && (
          <div className="interpretation-toolbar">
            <div className="interpretation-mode-buttons" aria-label="Interpretation mode">
              {([
                ["edit", text.modeEdit],
                ["preview", text.modePreview],
                ["read", text.modeRead],
              ] as const).map(([nextMode, label]) => (
                <button
                  key={nextMode}
                  type="button"
                  className={mode === nextMode ? "secondary-button active" : "secondary-button"}
                  aria-pressed={mode === nextMode}
                  onClick={() => setMode(nextMode)}
                >
                  {label}
                </button>
              ))}
            </div>
            <label className="field compact-field">{text.pageUrl}
              <input value={pageUrl} onChange={(event) => setPageUrl(event.target.value)} />
            </label>
            <button className="primary-button" type="submit" disabled={isSubmitting || !markdown.trim()}>{isSubmitting ? text.saving : text.save}</button>
          </div>
        )}

        {!areControlsCollapsed && latestSnapshot && (
          <dl className="snapshot-meta">
            <dt>{text.snapshotSource}</dt><dd>{latestSnapshot.source}</dd>
            <dt>{text.snapshotSavedAt}</dt><dd>{latestSnapshot.captured_at}</dd>
          </dl>
        )}

        {!displayMarkdown.trim() && (
          <div className="empty-reader">
            <h4>{text.emptyTitle}</h4>
            <p>{text.emptyBody}</p>
          </div>
        )}

        {(mode === "edit" || mode === "preview") && (
          <div className={mode === "preview" ? "interpretation-preview-grid" : "interpretation-editor-only"}>
            <div className="interpretation-editor-column">
              <label className="field markdown-editor-field">{text.markdown}
                <textarea value={markdown} onChange={(event) => setMarkdown(event.target.value)} aria-label={text.markdown} />
              </label>
              {!markdown.trim() && <p className="empty-state">{text.manualPasteHelp}</p>}
            </div>
            {mode === "preview" && (
              <section className="rendered-preview" aria-label={text.renderedPreview}>
                <MarkdownRenderer markdown={displayMarkdown} />
              </section>
            )}
          </div>
        )}

        {mode === "read" && displayMarkdown.trim() && (
          <MarkdownRenderer markdown={displayMarkdown} showNavigation={!isNavigationCollapsed} navigationLabel={text.readerSections} />
        )}
      </form>
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}
