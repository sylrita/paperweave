interface PaperLinkSource {
  arxiv_id?: string | null;
  pdf_url?: string | null;
}

export function arxivPdfUrl(paper: PaperLinkSource | null | undefined) {
  if (!paper) return null;
  if (paper.pdf_url?.trim()) return paper.pdf_url;
  const arxivId = paper.arxiv_id?.trim();
  return arxivId ? `https://arxiv.org/pdf/${arxivId}` : null;
}
