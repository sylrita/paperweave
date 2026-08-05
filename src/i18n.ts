export type Language = "zh" | "en";
export type Theme = "mist-mint" | "night-teal";

export interface AppText {
  appSubtitle: string;
  languageLabel: string;
  languageChinese: string;
  languageEnglish: string;
  themeLabel: string;
  themeDay: string;
  themeNight: string;
  importSection: string;
  paperInput: string;
  paperInputPlaceholder: string;
  importAction: string;
  importingAction: string;
  sidebarTitle: string;
  collapseSidebar: string;
  expandSidebar: string;
  searchLibrary: string;
  searchPlaceholder: string;
  statusFilter: string;
  allStatuses: string;
  statusCaptured: string;
  statusNeedsManualInterpretation: string;
  statusPending: string;
  paperLibrary: string;
  libraryCount: (count: number) => string;
  emptyLibrary: string;
  manageLibrary: string;
  finishManaging: string;
  selectedCount: (count: number) => string;
  selectPaperForManagement: string;
  selectAllVisible: string;
  clearSelection: string;
  deleteSelected: string;
  deleting: string;
  confirmDelete: (count: number) => string;
  scanDuplicates: string;
  scanningDuplicates: string;
  duplicateCandidates: string;
  noDuplicateCandidates: string;
  duplicateReasonTitle: string;
  duplicateReasonPdf: string;
  duplicateReasonArxiv: string;
  dashboardLabel: string;
  totalPapers: string;
  needInterpretation: string;
  recentNotes: string;
  noSelectionTitle: string;
  noSelectionBody: string;
  detailRegion: string;
  authorsUnavailable: string;
  unavailable: string;
  externalArxiv: string;
  externalPdf: string;
  externalPapersCool: string;
  recapture: string;
  recapturing: string;
  recaptureFailed: string;
  tabInterpretation: string;
  tabNotes: string;
  tabRelations: string;
  tabMetadata: string;
  latestMarkdown: string;
  pageUrl: string;
  markdown: string;
  saveInterpretation: string;
  saving: string;
  modeEdit: string;
  modePreview: string;
  modeRead: string;
  readerSections: string;
  snapshotSource: string;
  snapshotSavedAt: string;
  manualPasteHelp: string;
  emptyInterpretationTitle: string;
  emptyInterpretationBody: string;
  renderedPreview: string;
  hideInterpretationControls: string;
  showInterpretationControls: string;
  hideReaderSections: string;
  showReaderSections: string;
  notesTitle: string;
  noteType: string;
  noteText: string;
  addNote: string;
  adding: string;
  noteIdea: string;
  noteQuestion: string;
  noteSummary: string;
  noteQuote: string;
  relationsTitle: string;
  targetPaper: string;
  selectPaper: string;
  relationType: string;
  relationRelatedTo: string;
  relationBuildsOn: string;
  relationContrastsWith: string;
  relationUsesMethod: string;
  explanation: string;
  evidence: string;
  addRelation: string;
  editRelation: string;
  deleteRelation: string;
  editRelationType: string;
  editExplanation: string;
  editEvidence: string;
  saveRelation: string;
  graphTitle: string;
  fitGraph: string;
  zoomIn: string;
  zoomOut: string;
  resetGraph: string;
  centerGraph: string;
  openPaper: string;
  makeCenter: string;
  noGraphRelations: string;
  graphLoadError: string;
  selectedRelation: string;
  relationSummary: string;
  metadataTitle: string;
  arxivId: string;
  published: string;
  categories: string;
  abstract: string;
  backupTitle: string;
  exportBackup: string;
  exporting: string;
  libraryBackupTitle: string;
  importBackup: string;
  importingBackup: string;
  exportedBackup: string;
  importedBackup: string;
  loadPapersError: string;
  loadRecentNotesError: string;
  loadPaperDetailError: string;
  aiAnalyzeCurrent: string;
  aiAnalyzeSelected: string;
  aiAnalyzeSelection: string;
  relationLibrary: string;
  analyzeAllRelations: string;
  analyzeCurrentPair: string;
  noPairRelation: string;
  sortBy: string;
  sortRelevance: string;
  sortConfidence: string;
  sortProblem: string;
  sortMethod: string;
  sortLineage: string;
  aiNotConfigured: string;
  aiReady: string;
  aiRunning: string;
  aiFailed: string;
  topK: string;
  autoAnalyzeOnImport: string;
  lockedRelation: string;
  aiRelationControls: string;
  aiSuggestion: string;
  manualCorrection: string;
  showManualCorrection: string;
  hideManualCorrection: string;
  selectedSet: string;
  selectedSetCount: (count: number) => string;
  analysisSummary: string;
  relationTargetRequired: string;
  relationExplanationRequired: string;
  relationDetail: string;
  relationScore: string;
  relationConfidence: string;
  problemOverlap: string;
  methodSimilarity: string;
  lineageStrength: string;
  noSelectedRelation: string;
  problemComparison: string;
  methodComparison: string;
  lineageComparison: string;
  futureOverlap: string;
  evidenceComparison: string;
  overallJudgment: string;
}

export const translations: Record<Language, AppText> = {
  zh: {
    appSubtitle: "本地论文库",
    languageLabel: "语言",
    languageChinese: "中文",
    languageEnglish: "English",
    themeLabel: "主题",
    themeDay: "白天",
    themeNight: "夜间",
    importSection: "导入论文",
    paperInput: "论文输入",
    paperInputPlaceholder: "arXiv ID 或 papers.cool 链接",
    importAction: "导入",
    importingAction: "导入中",
    sidebarTitle: "工作台",
    collapseSidebar: "隐藏工作台",
    expandSidebar: "显示工作台",
    searchLibrary: "搜索论文库",
    searchPlaceholder: "标题或 arXiv ID",
    statusFilter: "状态筛选",
    allStatuses: "全部状态",
    statusCaptured: "已采集",
    statusNeedsManualInterpretation: "待手动解读",
    statusPending: "等待中",
    paperLibrary: "论文库",
    libraryCount: (count) => `${count} 篇论文`,
    emptyLibrary: "当前视图没有匹配的论文。",
    manageLibrary: "管理",
    finishManaging: "完成",
    selectedCount: (count) => `已选 ${count}`,
    selectPaperForManagement: "选择论文",
    selectAllVisible: "全选当前",
    clearSelection: "清空选择",
    deleteSelected: "删除选中",
    deleting: "删除中",
    confirmDelete: (count) => `确定删除选中的 ${count} 篇论文吗？此操作会同时删除本地解读快照。`,
    scanDuplicates: "扫描重复",
    scanningDuplicates: "扫描中",
    duplicateCandidates: "重复候选",
    noDuplicateCandidates: "没有发现重复候选。",
    duplicateReasonTitle: "标题重复",
    duplicateReasonPdf: "PDF 链接重复",
    duplicateReasonArxiv: "arXiv ID 重复",
    dashboardLabel: "概览",
    totalPapers: "论文总数",
    needInterpretation: "待解读",
    recentNotes: "最近笔记",
    noSelectionTitle: "选择一篇论文开始",
    noSelectionBody: "从左侧论文库选择论文后，可查看解读、笔记、关系和元数据。",
    detailRegion: "论文详情",
    authorsUnavailable: "作者信息不可用",
    unavailable: "不可用",
    externalArxiv: "arXiv",
    externalPdf: "PDF",
    externalPapersCool: "papers.cool",
    recapture: "重新采集",
    recapturing: "采集中",
    recaptureFailed: "重新采集失败。",
    tabInterpretation: "解读",
    tabNotes: "笔记",
    tabRelations: "图谱",
    tabMetadata: "元数据",
    latestMarkdown: "最新 Markdown",
    pageUrl: "页面链接",
    markdown: "Markdown",
    saveInterpretation: "保存解读",
    saving: "保存中",
    modeEdit: "编辑",
    modePreview: "预览",
    modeRead: "阅读",
    readerSections: "章节",
    snapshotSource: "来源",
    snapshotSavedAt: "保存时间",
    manualPasteHelp: "在这里粘贴 papers.cool/Kimi 解读，然后预览或保存。",
    emptyInterpretationTitle: "还没有解读",
    emptyInterpretationBody: "从 papers.cool 复制 Kimi 解读并粘贴到编辑区，保存后会生成可阅读的本地版本。",
    renderedPreview: "渲染预览",
    hideInterpretationControls: "隐藏操作",
    showInterpretationControls: "显示操作",
    hideReaderSections: "隐藏目录",
    showReaderSections: "显示目录",
    notesTitle: "笔记",
    noteType: "笔记类型",
    noteText: "笔记内容",
    addNote: "添加笔记",
    adding: "添加中",
    noteIdea: "想法",
    noteQuestion: "问题",
    noteSummary: "摘要",
    noteQuote: "引用",
    relationsTitle: "关系",
    targetPaper: "目标论文",
    selectPaper: "选择论文",
    relationType: "关系类型",
    relationRelatedTo: "相关",
    relationBuildsOn: "基于",
    relationContrastsWith: "对比",
    relationUsesMethod: "使用方法",
    explanation: "说明",
    evidence: "证据",
    addRelation: "添加关系",
    editRelation: "编辑关系",
    deleteRelation: "删除关系",
    editRelationType: "编辑关系类型",
    editExplanation: "编辑说明",
    editEvidence: "编辑证据",
    saveRelation: "保存关系",
    graphTitle: "图谱",
    fitGraph: "适配视图",
    zoomIn: "放大",
    zoomOut: "缩小",
    resetGraph: "重置布局",
    centerGraph: "回到中心",
    openPaper: "打开论文",
    makeCenter: "设为中心",
    noGraphRelations: "还没有关系，可以从右侧选择一篇论文建立连接。",
    graphLoadError: "无法加载图谱。",
    selectedRelation: "选中关系",
    relationSummary: "关系摘要",
    metadataTitle: "元数据",
    arxivId: "arXiv ID",
    published: "发布日期",
    categories: "分类",
    abstract: "摘要",
    backupTitle: "备份",
    exportBackup: "导出备份",
    exporting: "导出中",
    libraryBackupTitle: "资料库备份",
    importBackup: "导入备份",
    importingBackup: "导入中",
    exportedBackup: "已导出",
    importedBackup: "已导入，当前库已替换。恢复点",
    loadPapersError: "无法加载论文。",
    loadRecentNotesError: "无法加载最近笔记。",
    loadPaperDetailError: "无法加载论文详情。",
    aiAnalyzeCurrent: "AI 分析当前论文",
    aiAnalyzeSelected: "重新分析选中关系",
    aiAnalyzeSelection: "重新梳理选中论文关系",
    relationLibrary: "关系论文库",
    analyzeAllRelations: "分析全部关系",
    analyzeCurrentPair: "重新分析当前关系",
    noPairRelation: "这组论文还没有两两关系解读，点击上方按钮生成分析。",
    sortBy: "排序方式",
    sortRelevance: "相关性",
    sortConfidence: "置信度",
    sortProblem: "问题重叠",
    sortMethod: "方法相似",
    sortLineage: "继承关系",
    aiNotConfigured: "AI 未配置",
    aiReady: "AI 可用",
    aiRunning: "分析中",
    aiFailed: "分析失败",
    topK: "Top-K",
    autoAnalyzeOnImport: "导入后自动分析",
    lockedRelation: "已锁定",
    aiRelationControls: "AI 关系控制",
    aiSuggestion: "AI 建议",
    manualCorrection: "手动校正关系",
    showManualCorrection: "手动校正关系",
    hideManualCorrection: "隐藏手动校正",
    selectedSet: "选中集合",
    selectedSetCount: (count) => `已选 ${count} 篇用于分析`,
    analysisSummary: "分析摘要",
    relationTargetRequired: "请先选择目标论文。",
    relationExplanationRequired: "请填写关系说明后再添加。",
    relationDetail: "关系解读",
    relationScore: "相关性",
    relationConfidence: "置信度",
    problemOverlap: "问题重叠",
    methodSimilarity: "方法相似",
    lineageStrength: "继承关系",
    noSelectedRelation: "点击图谱中的相关论文，查看两篇论文的关系解读。",
    problemComparison: "问题对比",
    methodComparison: "方法路线对比",
    lineageComparison: "研究继承与借用",
    futureOverlap: "未来探索重叠",
    evidenceComparison: "关键证据",
    overallJudgment: "综合判断",
  },
  en: {
    appSubtitle: "Local paper library",
    languageLabel: "Language",
    languageChinese: "中文",
    languageEnglish: "English",
    themeLabel: "Theme",
    themeDay: "Day",
    themeNight: "Night",
    importSection: "Import paper",
    paperInput: "Paper input",
    paperInputPlaceholder: "arXiv ID or papers.cool URL",
    importAction: "Import",
    importingAction: "Importing",
    sidebarTitle: "Workbench",
    collapseSidebar: "Hide workbench",
    expandSidebar: "Show workbench",
    searchLibrary: "Filter library",
    searchPlaceholder: "Title or arXiv ID",
    statusFilter: "Status filter",
    allStatuses: "All statuses",
    statusCaptured: "Captured",
    statusNeedsManualInterpretation: "Needs interpretation",
    statusPending: "Pending",
    paperLibrary: "Paper library",
    libraryCount: (count) => `${count} ${count === 1 ? "paper" : "papers"}`,
    emptyLibrary: "No papers match this view.",
    manageLibrary: "Manage",
    finishManaging: "Done",
    selectedCount: (count) => `${count} selected`,
    selectPaperForManagement: "Select paper",
    selectAllVisible: "Select visible",
    clearSelection: "Clear",
    deleteSelected: "Delete selected",
    deleting: "Deleting",
    confirmDelete: (count) => `Delete ${count} selected paper${count === 1 ? "" : "s"} and local snapshots?`,
    scanDuplicates: "Scan duplicates",
    scanningDuplicates: "Scanning",
    duplicateCandidates: "Duplicate candidates",
    noDuplicateCandidates: "No duplicate candidates found.",
    duplicateReasonTitle: "Duplicate title",
    duplicateReasonPdf: "Duplicate PDF URL",
    duplicateReasonArxiv: "Duplicate arXiv ID",
    dashboardLabel: "Overview",
    totalPapers: "Total papers",
    needInterpretation: "Needs interpretation",
    recentNotes: "Recent notes",
    noSelectionTitle: "Select a paper to begin",
    noSelectionBody: "Choose a paper from the library to view interpretations, notes, relations, and metadata.",
    detailRegion: "Paper detail",
    authorsUnavailable: "Authors unavailable",
    unavailable: "Unavailable",
    externalArxiv: "arXiv",
    externalPdf: "PDF",
    externalPapersCool: "papers.cool",
    recapture: "Recapture",
    recapturing: "Recapturing",
    recaptureFailed: "Recapture failed.",
    tabInterpretation: "Interpretation",
    tabNotes: "Notes",
    tabRelations: "Graph",
    tabMetadata: "Metadata",
    latestMarkdown: "Latest markdown",
    pageUrl: "Page URL",
    markdown: "Markdown",
    saveInterpretation: "Save interpretation",
    saving: "Saving",
    modeEdit: "Edit",
    modePreview: "Preview",
    modeRead: "Read",
    readerSections: "Sections",
    snapshotSource: "Source",
    snapshotSavedAt: "Saved",
    manualPasteHelp: "Paste a papers.cool/Kimi interpretation here, then preview or save it.",
    emptyInterpretationTitle: "No interpretation yet",
    emptyInterpretationBody: "Paste the Kimi interpretation from papers.cool to create a readable local copy.",
    renderedPreview: "Rendered preview",
    hideInterpretationControls: "Hide controls",
    showInterpretationControls: "Show controls",
    hideReaderSections: "Hide sections",
    showReaderSections: "Show sections",
    notesTitle: "Notes",
    noteType: "Note type",
    noteText: "Note text",
    addNote: "Add note",
    adding: "Adding",
    noteIdea: "Idea",
    noteQuestion: "Question",
    noteSummary: "Summary",
    noteQuote: "Quote",
    relationsTitle: "Relations",
    targetPaper: "Target paper",
    selectPaper: "Select paper",
    relationType: "Relation type",
    relationRelatedTo: "Related to",
    relationBuildsOn: "Builds on",
    relationContrastsWith: "Contrasts with",
    relationUsesMethod: "Uses method",
    explanation: "Explanation",
    evidence: "Evidence",
    addRelation: "Add relation",
    editRelation: "Edit relation",
    deleteRelation: "Delete relation",
    editRelationType: "Edit relation type",
    editExplanation: "Edit explanation",
    editEvidence: "Edit evidence",
    saveRelation: "Save relation",
    graphTitle: "Graph",
    fitGraph: "Fit view",
    zoomIn: "Zoom in",
    zoomOut: "Zoom out",
    resetGraph: "Reset layout",
    centerGraph: "Center",
    openPaper: "Open paper",
    makeCenter: "Make center",
    noGraphRelations: "No relations yet. Choose a paper on the right to create a connection.",
    graphLoadError: "Unable to load graph.",
    selectedRelation: "Selected relation",
    relationSummary: "Relation summary",
    metadataTitle: "Metadata",
    arxivId: "arXiv ID",
    published: "Published",
    categories: "Categories",
    abstract: "Abstract",
    backupTitle: "Backup",
    exportBackup: "Export backup",
    exporting: "Exporting",
    libraryBackupTitle: "Library backup",
    importBackup: "Import backup",
    importingBackup: "Importing",
    exportedBackup: "Exported",
    importedBackup: "Imported. Current library was replaced. Restore point",
    loadPapersError: "Unable to load papers.",
    loadRecentNotesError: "Unable to load recent notes.",
    loadPaperDetailError: "Unable to load paper detail.",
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
    selectedSetCount: (count) => `${count} selected for analysis`,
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
};

export function getInitialLanguage(): Language {
  if (typeof localStorage === "undefined") return "zh";
  return localStorage.getItem("paperweave.language") === "en" ? "en" : "zh";
}

export function getInitialTheme(): Theme {
  if (typeof localStorage === "undefined") return "mist-mint";
  const storedTheme = localStorage.getItem("paperweave.theme");
  return storedTheme === "night-teal" ? "night-teal" : "mist-mint";
}
