import { useState } from "react";
import type { DuplicatePaperGroup, PaperSummary } from "../types";
import { LibraryBackupPanel } from "./LibraryBackupPanel";

interface LibraryProps {
  papers: PaperSummary[];
  selectedPaperId: string | null;
  onSelectPaper: (paperId: string) => void;
  managementMode?: boolean;
  selectedPaperIds?: string[];
  duplicateGroups?: DuplicatePaperGroup[];
  isDeleting?: boolean;
  isScanningDuplicates?: boolean;
  onToggleManagement?: () => void;
  onTogglePaperSelection?: (paperId: string, range: boolean) => void;
  onAddPaperSelection?: (paperId: string) => void;
  onSelectAllVisible?: () => void;
  onClearSelection?: () => void;
  onDeleteSelected?: () => void;
  onScanDuplicates?: () => void;
  createBackup?: () => Promise<{ path: string }>;
  importBackup?: (file: File) => Promise<{ imported: boolean; restore_point: string }>;
  onBackupImported?: () => void;
  labels?: {
    region: string;
    title: string;
    count: (count: number) => string;
    empty: string;
    statuses?: Record<string, string>;
    manage: string;
    done: string;
    selectedCount: (count: number) => string;
    selectPaper: string;
    selectAllVisible: string;
    clearSelection: string;
    deleteSelected: string;
    deleting: string;
    scanDuplicates: string;
    scanningDuplicates: string;
    duplicateCandidates: string;
    noDuplicateCandidates: string;
    duplicateReasons: Record<string, string>;
    backup?: {
      heading: string;
      export: string;
      exporting: string;
      import: string;
      importing: string;
      exported: string;
      imported: string;
    };
  };
}

const defaultLabels = {
  region: "Paper library",
  title: "Library",
  count: (count: number) => `${count} papers`,
  empty: "No papers match this view.",
  statuses: {},
  manage: "Manage",
  done: "Done",
  selectedCount: (count: number) => `${count} selected`,
  selectPaper: "Select paper",
  selectAllVisible: "Select visible",
  clearSelection: "Clear",
  deleteSelected: "Delete selected",
  deleting: "Deleting",
  scanDuplicates: "Scan duplicates",
  scanningDuplicates: "Scanning",
  duplicateCandidates: "Duplicate candidates",
  noDuplicateCandidates: "No duplicate candidates found.",
  duplicateReasons: {
    normalized_title: "Duplicate title",
    pdf_url: "Duplicate PDF URL",
    arxiv_id: "Duplicate arXiv ID",
  },
  backup: {
    heading: "Library backup",
    export: "Export backup",
    exporting: "Exporting",
    import: "Import backup",
    importing: "Importing",
    exported: "Exported",
    imported: "Imported. Current library was replaced. Restore point",
  },
};

export function Library({
  papers,
  selectedPaperId,
  onSelectPaper,
  managementMode = false,
  selectedPaperIds = [],
  duplicateGroups = [],
  isDeleting = false,
  isScanningDuplicates = false,
  onToggleManagement,
  onTogglePaperSelection,
  onAddPaperSelection,
  onSelectAllVisible,
  onClearSelection,
  onDeleteSelected,
  onScanDuplicates,
  createBackup,
  importBackup,
  onBackupImported,
  labels = defaultLabels,
}: LibraryProps) {
  const [isPointerSelecting, setIsPointerSelecting] = useState(false);
  const selectedSet = new Set(selectedPaperIds);

  function titleFor(paper: PaperSummary) {
    return paper.title || paper.arxiv_id || "Untitled paper";
  }

  function duplicateReason(reason: string) {
    return labels.duplicateReasons?.[reason] ?? reason;
  }

  return (
    <section
      className="library"
      aria-label={labels.region}
      onPointerUp={() => setIsPointerSelecting(false)}
      onPointerLeave={() => setIsPointerSelecting(false)}
    >
      <div className="section-heading">
        <h2>{labels.title}</h2>
        <div className="section-heading-actions">
          <span>{labels.count(papers.length)}</span>
          {onToggleManagement && (
            <button type="button" className="secondary-button compact-button" onClick={onToggleManagement}>
              {managementMode ? labels.done : labels.manage}
            </button>
          )}
        </div>
      </div>
      {managementMode && (
        <>
          <div className="library-management-bar">
            <span>{labels.selectedCount(selectedPaperIds.length)}</span>
            <button type="button" className="secondary-button compact-button" onClick={onSelectAllVisible}>{labels.selectAllVisible}</button>
            <button type="button" className="secondary-button compact-button" onClick={onClearSelection} disabled={selectedPaperIds.length === 0}>{labels.clearSelection}</button>
            <button type="button" className="secondary-button compact-button danger-button" onClick={onDeleteSelected} disabled={selectedPaperIds.length === 0 || isDeleting}>{isDeleting ? labels.deleting : labels.deleteSelected}</button>
            <button type="button" className="secondary-button compact-button" onClick={onScanDuplicates} disabled={isScanningDuplicates}>{isScanningDuplicates ? labels.scanningDuplicates : labels.scanDuplicates}</button>
          </div>
          {createBackup && importBackup && onBackupImported && (
            <LibraryBackupPanel
              createBackup={createBackup}
              importBackup={importBackup}
              onImported={onBackupImported}
              labels={labels.backup ?? defaultLabels.backup}
            />
          )}
        </>
      )}
      <ul className="paper-list">
        {papers.map((paper) => (
          <li key={paper.id}>
            <button
              type="button"
              className={paper.id === selectedPaperId ? "paper-row selected" : "paper-row"}
              onClick={(event) => {
                if (managementMode) {
                  onTogglePaperSelection?.(paper.id, event.shiftKey);
                  return;
                }
                onSelectPaper(paper.id);
              }}
              onPointerEnter={() => {
                if (managementMode && isPointerSelecting) onAddPaperSelection?.(paper.id);
              }}
              aria-pressed={paper.id === selectedPaperId}
            >
              {managementMode && (
                <input
                  type="checkbox"
                  aria-label={`${labels.selectPaper} ${titleFor(paper)}`}
                  checked={selectedSet.has(paper.id)}
                  onClick={(event) => event.stopPropagation()}
                  onChange={(event) => onTogglePaperSelection?.(paper.id, event.nativeEvent instanceof MouseEvent ? event.nativeEvent.shiftKey : false)}
                  onPointerDown={() => setIsPointerSelecting(true)}
                />
              )}
              <span className="paper-identity">
                <span className="paper-title">{titleFor(paper)}</span>
                {paper.title && paper.arxiv_id && <span className="paper-subtitle">{paper.arxiv_id}</span>}
              </span>
              <span className="status-chip">{labels.statuses?.[paper.import_status] ?? paper.import_status}</span>
            </button>
          </li>
        ))}
      </ul>
      {papers.length === 0 && <p className="empty-state">{labels.empty}</p>}
      {managementMode && duplicateGroups.length > 0 && (
        <section className="duplicate-panel" aria-labelledby="duplicate-heading">
          <h3 id="duplicate-heading">{labels.duplicateCandidates}</h3>
          <ul>
            {duplicateGroups.map((group) => (
              <li key={group.key}>
                <strong>{duplicateReason(group.reason)}</strong>
                <div className="duplicate-paper-list">
                  {group.papers.map((paper) => (
                    <span key={paper.id} className="duplicate-paper-item">
                      <span>{paper.title || paper.arxiv_id || paper.id}</span>
                      {paper.arxiv_id && <span>{paper.arxiv_id}</span>}
                    </span>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {managementMode && duplicateGroups.length === 0 && (
        <p className="empty-state">{labels.noDuplicateCandidates}</p>
      )}
    </section>
  );
}
