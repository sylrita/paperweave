import { useCallback, useEffect, useRef, useState } from "react";
import { ApiClient } from "./api";
import { Dashboard } from "./components/Dashboard";
import { ImportConsole } from "./components/ImportConsole";
import { Library } from "./components/Library";
import { PaperDetail } from "./components/PaperDetail";
import { getInitialLanguage, getInitialTheme, translations, type Language, type Theme } from "./i18n";
import type { DuplicatePaperGroup, PaperDetail as PaperDetailType, PaperSummary, PersonalNote } from "./types";

export default function App() {
  const [language, setLanguageState] = useState<Language>(getInitialLanguage);
  const [theme, setThemeState] = useState<Theme>(getInitialTheme);
  const [papers, setPapers] = useState<PaperSummary[]>([]);
  const [allPapers, setAllPapers] = useState<PaperSummary[]>([]);
  const [selectedPaperId, setSelectedPaperId] = useState<string | null>(null);
  const [selectedPaper, setSelectedPaper] = useState<PaperDetailType | null>(null);
  const [isLibraryManaging, setIsLibraryManaging] = useState(false);
  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [lastSelectedPaperId, setLastSelectedPaperId] = useState<string | null>(null);
  const [duplicateGroups, setDuplicateGroups] = useState<DuplicatePaperGroup[]>([]);
  const [isDeletingPapers, setIsDeletingPapers] = useState(false);
  const [isScanningDuplicates, setIsScanningDuplicates] = useState(false);
  const [libraryFilter, setLibraryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [recentNotes, setRecentNotes] = useState<PersonalNote[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const detailRequestId = useRef(0);
  const t = translations[language];

  function setLanguage(nextLanguage: Language) {
    setLanguageState(nextLanguage);
    localStorage.setItem("paperweave.language", nextLanguage);
  }

  function setTheme(nextTheme: Theme) {
    setThemeState(nextTheme);
    localStorage.setItem("paperweave.theme", nextTheme);
  }

  const loadPapers = useCallback(async (queryText = libraryFilter, importStatus = statusFilter) => {
    try {
      const query = queryText.trim();
      const params = {
        ...(query ? { q: query } : {}),
        ...(importStatus ? { status: importStatus } : {}),
      };
      const result = await ApiClient.listPapers(params);
      setPapers(result.items);
      setLoadError(null);
    } catch (caughtError) {
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadPapersError);
    }
  }, [libraryFilter, statusFilter, t.loadPapersError]);

  useEffect(() => { void loadPapers(); }, [loadPapers]);

  const loadAllPapers = useCallback(async () => {
    try {
      const result = await ApiClient.listPapers({});
      setAllPapers(result.items);
      setLoadError(null);
    } catch (caughtError) {
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadPapersError);
    }
  }, [t.loadPapersError]);

  useEffect(() => { void loadAllPapers(); }, [loadAllPapers]);

  const loadRecentNotes = useCallback(async () => {
    try {
      const result = await ApiClient.listRecentNotes();
      setRecentNotes(result.items);
      setLoadError(null);
    } catch (caughtError) {
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadRecentNotesError);
    }
  }, [t.loadRecentNotesError]);

  useEffect(() => { void loadRecentNotes(); }, [loadRecentNotes]);

  const loadSelectedPaper = useCallback(async () => {
    if (!selectedPaperId) {
      detailRequestId.current += 1;
      setSelectedPaper(null);
      return;
    }

    const requestId = detailRequestId.current + 1;
    detailRequestId.current = requestId;
    try {
      const paper = await ApiClient.getPaper(selectedPaperId);
      if (requestId !== detailRequestId.current) return;
      setSelectedPaper(paper);
      setLoadError(null);
    } catch (caughtError) {
      if (requestId !== detailRequestId.current) return;
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadPaperDetailError);
    }
  }, [selectedPaperId, t.loadPaperDetailError]);

  useEffect(() => { void loadSelectedPaper(); }, [loadSelectedPaper]);

  const papersNeedingInterpretation = papers.filter((paper) => paper.import_status === "needs_manual_interpretation");
  const statusLabels = {
    captured: t.statusCaptured,
    needs_manual_interpretation: t.statusNeedsManualInterpretation,
    pending: t.statusPending,
  };

  function selectPaper(paperId: string) {
    setSelectedPaper(null);
    setSelectedPaperId(paperId);
  }

  function toggleLibraryManagement() {
    setIsLibraryManaging((current) => !current);
    setSelectedPaperIds([]);
    setDuplicateGroups([]);
    setLastSelectedPaperId(null);
  }

  function addPaperSelection(paperId: string) {
    setSelectedPaperIds((current) => current.includes(paperId) ? current : [...current, paperId]);
    setLastSelectedPaperId(paperId);
  }

  function togglePaperSelection(paperId: string, range: boolean) {
    if (range && lastSelectedPaperId) {
      const start = papers.findIndex((paper) => paper.id === lastSelectedPaperId);
      const end = papers.findIndex((paper) => paper.id === paperId);
      if (start !== -1 && end !== -1) {
        const [from, to] = start < end ? [start, end] : [end, start];
        const rangeIds = papers.slice(from, to + 1).map((paper) => paper.id);
        setSelectedPaperIds((current) => Array.from(new Set([...current, ...rangeIds])));
        setLastSelectedPaperId(paperId);
        return;
      }
    }
    setSelectedPaperIds((current) => current.includes(paperId)
      ? current.filter((id) => id !== paperId)
      : [...current, paperId]);
    setLastSelectedPaperId(paperId);
  }

  function selectAllVisible() {
    setSelectedPaperIds(papers.map((paper) => paper.id));
  }

  async function deleteSelectedPapers() {
    if (selectedPaperIds.length === 0) return;
    if (!window.confirm(t.confirmDelete(selectedPaperIds.length))) return;
    setIsDeletingPapers(true);
    try {
      const deleted = [...selectedPaperIds];
      await ApiClient.deletePapers(deleted);
      if (selectedPaperId && deleted.includes(selectedPaperId)) {
        setSelectedPaperId(null);
        setSelectedPaper(null);
      }
      setSelectedPaperIds([]);
      await loadPapers();
      await loadAllPapers();
      await loadRecentNotes();
    } catch (caughtError) {
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadPapersError);
    } finally {
      setIsDeletingPapers(false);
    }
  }

  async function scanDuplicates() {
    setIsScanningDuplicates(true);
    try {
      const result = await ApiClient.listDuplicates();
      setDuplicateGroups(result.groups);
      setLoadError(null);
    } catch (caughtError) {
      setLoadError(caughtError instanceof Error ? caughtError.message : t.loadPapersError);
    } finally {
      setIsScanningDuplicates(false);
    }
  }

  return (
    <main className="app-shell" data-theme={theme}>
      <header className="app-header">
        <div>
          <h1>PaperWeave</h1>
          <p>{t.appSubtitle}</p>
        </div>
        <div className="app-header-controls">
          <div className="segmented-control" aria-label={t.languageLabel}>
            <button type="button" onClick={() => setLanguage("zh")} aria-pressed={language === "zh"}>{t.languageChinese}</button>
            <button type="button" onClick={() => setLanguage("en")} aria-pressed={language === "en"}>{t.languageEnglish}</button>
          </div>
          <div className="segmented-control" aria-label={t.themeLabel}>
            <button type="button" onClick={() => setTheme("mist-mint")} aria-pressed={theme === "mist-mint"}>{t.themeDay}</button>
            <button type="button" onClick={() => setTheme("night-teal")} aria-pressed={theme === "night-teal"}>{t.themeNight}</button>
          </div>
        </div>
      </header>
      <section className="import-band">
        <ImportConsole
          createImport={ApiClient.createImport}
          labels={{
            section: t.importSection,
            paperInput: t.paperInput,
            placeholder: t.paperInputPlaceholder,
            importAction: t.importAction,
            importingAction: t.importingAction,
          }}
          onImported={(paperId) => { selectPaper(paperId); void loadPapers(); void loadAllPapers(); void loadRecentNotes(); }}
        />
      </section>
      <section className={isSidebarCollapsed ? "workbench sidebar-collapsed" : "workbench"}>
        <div className="sidebar-toggle-rail">
          <button
            type="button"
            className="secondary-button sidebar-toggle"
            aria-label={isSidebarCollapsed ? t.expandSidebar : t.collapseSidebar}
            title={isSidebarCollapsed ? t.expandSidebar : t.collapseSidebar}
            onClick={() => setIsSidebarCollapsed((current) => !current)}
          >
            {isSidebarCollapsed ? ">" : "<"}
          </button>
        </div>
        {!isSidebarCollapsed && (
          <aside className="sidebar" aria-label={t.sidebarTitle}>
            <div className="panel">
              <h2>{t.sidebarTitle}</h2>
              <div className="filter-stack">
                <label className="field">{t.searchLibrary}
                  <input value={libraryFilter} onChange={(event) => setLibraryFilter(event.target.value)} placeholder={t.searchPlaceholder} />
                </label>
                <label className="field">{t.statusFilter}
                  <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                    <option value="">{t.allStatuses}</option>
                    <option value="captured">{t.statusCaptured}</option>
                    <option value="needs_manual_interpretation">{t.statusNeedsManualInterpretation}</option>
                    <option value="pending">{t.statusPending}</option>
                  </select>
                </label>
              </div>
              {loadError && <p className="form-error" role="alert">{loadError}</p>}
            </div>
            <Dashboard
              recentPapers={allPapers}
              recentNotes={recentNotes}
              papersNeedingInterpretation={allPapers.filter((paper) => paper.import_status === "needs_manual_interpretation")}
              labels={{
                region: t.dashboardLabel,
                totalPapers: t.totalPapers,
                needInterpretation: t.needInterpretation,
                recentNotes: t.recentNotes,
              }}
            />
            <div className="panel library-panel">
              <Library
                papers={papers}
                selectedPaperId={selectedPaperId}
                onSelectPaper={selectPaper}
                managementMode={isLibraryManaging}
                selectedPaperIds={selectedPaperIds}
                duplicateGroups={duplicateGroups}
                isDeleting={isDeletingPapers}
                isScanningDuplicates={isScanningDuplicates}
                onToggleManagement={toggleLibraryManagement}
                onTogglePaperSelection={togglePaperSelection}
                onAddPaperSelection={addPaperSelection}
                onSelectAllVisible={selectAllVisible}
                onClearSelection={() => setSelectedPaperIds([])}
                onDeleteSelected={deleteSelectedPapers}
                onScanDuplicates={scanDuplicates}
                createBackup={ApiClient.createBackup}
                importBackup={ApiClient.importBackup}
                onBackupImported={() => {
                  setSelectedPaperId(null);
                  setSelectedPaper(null);
                  setSelectedPaperIds([]);
                  setDuplicateGroups([]);
                  setLastSelectedPaperId(null);
                  void loadPapers();
                  void loadAllPapers();
                  void loadRecentNotes();
                }}
                labels={{
                  region: t.paperLibrary,
                  title: t.paperLibrary,
                  count: t.libraryCount,
                  empty: t.emptyLibrary,
                  statuses: statusLabels,
                  manage: t.manageLibrary,
                  done: t.finishManaging,
                  selectedCount: t.selectedCount,
                  selectPaper: t.selectPaperForManagement,
                  selectAllVisible: t.selectAllVisible,
                  clearSelection: t.clearSelection,
                  deleteSelected: t.deleteSelected,
                  deleting: t.deleting,
                  scanDuplicates: t.scanDuplicates,
                  scanningDuplicates: t.scanningDuplicates,
                  duplicateCandidates: t.duplicateCandidates,
                  noDuplicateCandidates: t.noDuplicateCandidates,
                  duplicateReasons: {
                    normalized_title: t.duplicateReasonTitle,
                    pdf_url: t.duplicateReasonPdf,
                    arxiv_id: t.duplicateReasonArxiv,
                  },
                  backup: {
                    heading: t.libraryBackupTitle,
                    export: t.exportBackup,
                    exporting: t.exporting,
                    import: t.importBackup,
                    importing: t.importingBackup,
                    exported: t.exportedBackup,
                    imported: t.importedBackup,
                  },
                }}
              />
            </div>
          </aside>
        )}
        <section className="workspace" aria-label={t.detailRegion}>
          {selectedPaper ? (
            <PaperDetail
              paper={selectedPaper}
              papers={allPapers}
              language={language}
              labels={{
                region: t.detailRegion,
                authorsUnavailable: t.authorsUnavailable,
                unavailable: t.unavailable,
                links: {
                  arxiv: t.externalArxiv,
                  pdf: t.externalPdf,
                  papersCool: t.externalPapersCool,
                },
                recapture: t.recapture,
                recapturing: t.recapturing,
                recaptureFailed: t.recaptureFailed,
                tabs: {
                  interpretation: t.tabInterpretation,
                  notes: t.tabNotes,
                  relations: t.tabRelations,
                  metadata: t.tabMetadata,
                },
                interpretation: {
                  heading: t.tabInterpretation,
                  latestMarkdown: t.latestMarkdown,
                  pageUrl: t.pageUrl,
                  markdown: t.markdown,
                  save: t.saveInterpretation,
                  saving: t.saving,
                  modeEdit: t.modeEdit,
                  modePreview: t.modePreview,
                  modeRead: t.modeRead,
                  readerSections: t.readerSections,
                  snapshotSource: t.snapshotSource,
                  snapshotSavedAt: t.snapshotSavedAt,
                  manualPasteHelp: t.manualPasteHelp,
                  emptyTitle: t.emptyInterpretationTitle,
                  emptyBody: t.emptyInterpretationBody,
                  renderedPreview: t.renderedPreview,
                  hideControls: t.hideInterpretationControls,
                  showControls: t.showInterpretationControls,
                  hideSections: t.hideReaderSections,
                  showSections: t.showReaderSections,
                },
                notes: {
                  heading: t.notesTitle,
                  noteType: t.noteType,
                  noteText: t.noteText,
                  add: t.addNote,
                  adding: t.adding,
                  idea: t.noteIdea,
                  question: t.noteQuestion,
                  summary: t.noteSummary,
                  quote: t.noteQuote,
                },
                relations: {
                  heading: t.relationsTitle,
                  targetPaper: t.targetPaper,
                  selectPaper: t.selectPaper,
                  relationType: t.relationType,
                  relatedTo: t.relationRelatedTo,
                  buildsOn: t.relationBuildsOn,
                  contrastsWith: t.relationContrastsWith,
                  usesMethod: t.relationUsesMethod,
                  explanation: t.explanation,
                  evidence: t.evidence,
                  add: t.addRelation,
                  adding: t.adding,
                  edit: t.editRelation,
                  delete: t.deleteRelation,
                  editRelationType: t.editRelationType,
                  editExplanation: t.editExplanation,
                  editEvidence: t.editEvidence,
                  save: t.saveRelation,
                  graphTitle: t.graphTitle,
                  fitGraph: t.fitGraph,
                  zoomIn: t.zoomIn,
                  zoomOut: t.zoomOut,
                  resetGraph: t.resetGraph,
                  centerGraph: t.centerGraph,
                  noGraphRelations: t.noGraphRelations,
                  graphLoadError: t.graphLoadError,
                  relationSummary: t.relationSummary,
                  selectedRelation: t.selectedRelation,
                  openPaper: t.openPaper,
                  makeCenter: t.makeCenter,
                  aiAnalyzeCurrent: t.aiAnalyzeCurrent,
                  aiAnalyzeSelected: t.aiAnalyzeSelected,
                  aiAnalyzeSelection: t.aiAnalyzeSelection,
                  relationLibrary: t.relationLibrary,
                  analyzeAllRelations: t.analyzeAllRelations,
                  analyzeCurrentPair: t.analyzeCurrentPair,
                  noPairRelation: t.noPairRelation,
                  sortBy: t.sortBy,
                  sortRelevance: t.sortRelevance,
                  sortConfidence: t.sortConfidence,
                  sortProblem: t.sortProblem,
                  sortMethod: t.sortMethod,
                  sortLineage: t.sortLineage,
                  aiNotConfigured: t.aiNotConfigured,
                  aiReady: t.aiReady,
                  aiRunning: t.aiRunning,
                  aiFailed: t.aiFailed,
                  topK: t.topK,
                  autoAnalyzeOnImport: t.autoAnalyzeOnImport,
                  lockedRelation: t.lockedRelation,
                  aiRelationControls: t.aiRelationControls,
                  aiSuggestion: t.aiSuggestion,
                  manualCorrection: t.manualCorrection,
                  showManualCorrection: t.showManualCorrection,
                  hideManualCorrection: t.hideManualCorrection,
                  selectedSet: t.selectedSet,
                  selectedSetCount: t.selectedSetCount,
                  analysisSummary: t.analysisSummary,
                  relationTargetRequired: t.relationTargetRequired,
                  relationExplanationRequired: t.relationExplanationRequired,
                  relationDetail: t.relationDetail,
                  relationScore: t.relationScore,
                  relationConfidence: t.relationConfidence,
                  problemOverlap: t.problemOverlap,
                  methodSimilarity: t.methodSimilarity,
                  lineageStrength: t.lineageStrength,
                  noSelectedRelation: t.noSelectedRelation,
                  problemComparison: t.problemComparison,
                  methodComparison: t.methodComparison,
                  lineageComparison: t.lineageComparison,
                  futureOverlap: t.futureOverlap,
                  evidenceComparison: t.evidenceComparison,
                  overallJudgment: t.overallJudgment,
                },
                metadata: {
                  heading: t.metadataTitle,
                  arxivId: t.arxivId,
                  published: t.published,
                  categories: t.categories,
                  abstract: t.abstract,
                },
              }}
              recapturePaper={ApiClient.recapturePaper}
              onSelectPaper={selectPaper}
              onChanged={() => { void loadSelectedPaper(); void loadPapers(); void loadAllPapers(); void loadRecentNotes(); }}
            />
          ) : (
            <div className="empty-workspace">
              <h2>{t.noSelectionTitle}</h2>
              <p>{t.noSelectionBody}</p>
            </div>
          )}
        </section>
      </section>
    </main>
  );
}
