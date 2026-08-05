from html.parser import HTMLParser
import re
from urllib.parse import quote, urlparse, urlsplit, urlunsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from paperweave.importer import CaptureResult


class KimiFaqParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.current: list[str] = []
        self.capture_question = False
        self.capture_answer = False
        self.answer_div_depth = 0
        self.link_destinations: list[str | None] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attrs_dict = dict(attrs)
        class_names = attrs_dict.get("class", "")
        if tag == "p" and "faq-q" in class_names:
            self.capture_question = True
            self.current = []
        elif tag == "div" and "faq-a" in class_names:
            self.capture_answer = True
            self.answer_div_depth = 1
            self.current = []
        elif self.capture_answer and tag == "div":
            self.answer_div_depth += 1
        elif self.capture_answer and tag in {"p", "br"}:
            self.current.append("\n\n" if tag == "p" else "\n")
        elif self.capture_answer and tag == "li":
            self.current.append("\n- ")
        elif self.capture_answer and tag == "strong":
            self.current.append("**")
        elif self.capture_answer and tag == "em":
            self.current.append("*")
        elif self.capture_answer and tag == "a":
            href = attrs_dict.get("href")
            self.link_destinations.append(href)
            if href:
                self.current.append("[")

    def handle_endtag(self, tag: str) -> None:
        if self.capture_answer and tag == "strong":
            self.current.append("**")
        elif self.capture_answer and tag == "em":
            self.current.append("*")
        elif tag == "p" and self.capture_question:
            question = _normalize_markdown_text("".join(self.current))
            if question:
                self.parts.append(f"## {question}")
            self.capture_question = False
            self.current = []
        elif self.capture_answer and tag == "a":
            href = self.link_destinations.pop() if self.link_destinations else None
            if href:
                self.current.append(f"]({_encode_markdown_url(href)})")
        elif tag == "div" and self.capture_answer:
            self.answer_div_depth -= 1
            if self.answer_div_depth == 0:
                answer = _normalize_markdown_text("".join(self.current))
                if answer:
                    self.parts.append(answer)
                self.capture_answer = False
                self.current = []

    def handle_data(self, data: str) -> None:
        if self.capture_question or self.capture_answer:
            self.current.append(data)


def _normalize_markdown_text(text: str) -> str:
    return text.replace("\xa0", " ").strip()


def _encode_markdown_url(url: str) -> str:
    parsed = urlsplit(url)
    safe_path = "/:@-._~!$&'*+,;=%"
    safe_query = "/?:@-._~!$'*+,;=%&="
    return urlunsplit(
        (
            parsed.scheme,
            parsed.netloc,
            quote(parsed.path, safe=safe_path),
            quote(parsed.query, safe=safe_query),
            quote(parsed.fragment, safe=safe_query),
        )
    )


def kimi_html_to_markdown(html: str) -> str:
    parser = KimiFaqParser()
    parser.feed(html)
    markdown = "\n\n".join(part for part in parser.parts if part.strip())
    return _normalize_markdown_text(markdown)


def _extract_arxiv_id_from_url(url: str) -> str | None:
    match = re.search(r"/arxiv/(\d{4}\.\d{4,5})(?:v\d+)?", url)
    return match.group(1) if match else None


def _canonical_papers_cool_url(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or parsed.netloc != "papers.cool":
        return None
    match = re.fullmatch(r"/arxiv/(\d{4}\.\d{4,5})(?:v\d+)?/?", parsed.path)
    if match is None:
        return None
    return f"https://papers.cool/arxiv/{match.group(1)}"


def _is_search_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.netloc == "papers.cool" and parsed.path == "/arxiv/search"


class PapersCoolCollector:
    def capture(self, url: str) -> CaptureResult:
        browser = None
        paper_url = None
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                page = browser.new_page()
                paper_url = self._resolve_paper_url(page, url)
                arxiv_id = _extract_arxiv_id_from_url(paper_url)
                if arxiv_id is None:
                    return CaptureResult(
                        ok=False,
                        html=None,
                        markdown=None,
                        error_message="Unable to resolve papers.cool arXiv ID",
                        resolved_url=paper_url,
                    )

                kimi_response = page.request.post(f"https://papers.cool/arxiv/kimi?paper={arxiv_id}")
                if not kimi_response.ok:
                    return CaptureResult(
                        ok=False,
                        html=None,
                        markdown=None,
                        error_message=f"papers.cool Kimi endpoint returned HTTP {kimi_response.status}",
                        resolved_url=paper_url,
                    )
                kimi_html = kimi_response.text()
                if not kimi_html.strip():
                    return CaptureResult(
                        ok=False,
                        html=kimi_html,
                        markdown=None,
                        error_message="papers.cool Kimi endpoint returned empty content",
                        resolved_url=paper_url,
                    )
                markdown = kimi_html_to_markdown(kimi_html)
                if not markdown:
                    return CaptureResult(
                        ok=False,
                        html=kimi_html,
                        markdown=None,
                        error_message="No readable Kimi FAQ content found",
                        resolved_url=paper_url,
                    )
        except PlaywrightError as exc:
            return CaptureResult(
                ok=False,
                html=None,
                markdown=None,
                error_message=str(exc),
                resolved_url=paper_url,
            )
        except Exception as exc:
            return CaptureResult(
                ok=False,
                html=None,
                markdown=None,
                error_message=str(exc),
                resolved_url=paper_url,
            )
        finally:
            if browser is not None:
                try:
                    browser.close()
                except Exception:
                    pass

        return CaptureResult(
            ok=True,
            html=kimi_html,
            markdown=markdown,
            error_message=None,
            resolved_url=paper_url,
        )

    def _resolve_paper_url(self, page, url: str) -> str:
        if not _is_search_url(url):
            return url
        response = page.goto(url, wait_until="networkidle", timeout=30000)
        if response is not None and not response.ok:
            raise RuntimeError(f"papers.cool returned HTTP {response.status}")
        links = page.locator("a").evaluate_all(
            """els => els.map(a => ({text: a.innerText || \"\", href: a.href || \"\"}))"""
        )
        for link in links:
            paper_url = _canonical_papers_cool_url(link.get("href", ""))
            if paper_url is not None:
                return paper_url
        raise RuntimeError("No papers.cool paper result found on search page")
