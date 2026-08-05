import pytest

from paperweave.collector import PapersCoolCollector, kimi_html_to_markdown


class FakeResponse:
    def __init__(self, ok: bool, status: int) -> None:
        self.ok = ok
        self.status = status


class FakeLocator:
    def __init__(self, text: str, links: list[dict[str, str]] | None = None) -> None:
        self.text = text
        self.links = links or []

    def inner_text(self, timeout: int) -> str:
        return self.text

    def evaluate_all(self, script: str) -> list[dict[str, str]]:
        return self.links


class FakeApiResponse:
    def __init__(self, ok: bool, status: int, body: str) -> None:
        self.ok = ok
        self.status = status
        self._body = body

    def text(self) -> str:
        return self._body


class FakeRequest:
    def __init__(self, page: "FakePage") -> None:
        self.page = page

    def post(self, url: str) -> FakeApiResponse:
        return FakeApiResponse(
            ok=self.page.kimi_response_ok,
            status=self.page.kimi_response_status,
            body=self.page.kimi_html,
        )


class FakePage:
    def __init__(
        self,
        response: FakeResponse | None,
        text: str,
        links: list[dict[str, str]] | None = None,
        kimi_html: str = "",
        kimi_response_ok: bool = True,
        kimi_response_status: int = 200,
    ) -> None:
        self.response = response
        self.text = text
        self.links = links or []
        self.kimi_html = kimi_html
        self.kimi_response_ok = kimi_response_ok
        self.kimi_response_status = kimi_response_status
        self.request = FakeRequest(self)

    def goto(self, url: str, wait_until: str, timeout: int):
        return self.response

    def content(self) -> str:
        return f"<html><body>{self.text}</body></html>"

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(self.text, self.links)


class FakeBrowser:
    def __init__(self, page: FakePage) -> None:
        self.page = page

    def new_page(self) -> FakePage:
        return self.page

    def close(self) -> None:
        pass


class FakeChromium:
    def __init__(self, page: FakePage) -> None:
        self.page = page

    def launch(self, headless: bool) -> FakeBrowser:
        return FakeBrowser(self.page)


class FakePlaywright:
    def __init__(self, page: FakePage) -> None:
        self.chromium = FakeChromium(page)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        pass


def test_collector_resolves_first_search_result(monkeypatch):
    page = FakePage(
        FakeResponse(ok=True, status=200),
        "#1 Pelican-VLA 0.5 [Kimi1]",
        links=[{"text": "Pelican-VLA 0.5", "href": "https://papers.cool/arxiv/2607.06655"}],
        kimi_html='<p class="faq-q"><strong>Q1</strong>: 这篇论文试图解决什么问题？</p><div class="faq-a">答案正文</div>',
    )
    monkeypatch.setattr("paperweave.collector.sync_playwright", lambda: FakePlaywright(page))

    result = PapersCoolCollector().capture("https://papers.cool/arxiv/search?query=Pelican+VLA")

    assert result.ok is True
    assert result.markdown == "## Q1: 这篇论文试图解决什么问题？\n\n答案正文"


def test_collector_canonicalizes_resolved_search_result_url(monkeypatch):
    page = FakePage(
        FakeResponse(ok=True, status=200),
        "#1 Pelican-VLA 0.5 [Kimi1]",
        links=[
            {
                "text": "Pelican-VLA 0.5",
                "href": "https://papers.cool/arxiv/2607.06655?from=search#result",
            }
        ],
        kimi_html='<p class="faq-q"><strong>Q1</strong>: 问题？</p><div class="faq-a">答案</div>',
    )
    monkeypatch.setattr("paperweave.collector.sync_playwright", lambda: FakePlaywright(page))

    result = PapersCoolCollector().capture("https://papers.cool/arxiv/search?query=Pelican+VLA")

    assert result.resolved_url == "https://papers.cool/arxiv/2607.06655"


def test_kimi_html_to_markdown_preserves_markdown_like_body():
    markdown = kimi_html_to_markdown(
        '<p class="faq-q"><strong>Q2</strong>: 有哪些相关研究？</p>'
        '<div class="faq-a"><p>相关研究包括**VLA**。</p><p>$$E=mc^2$$</p></div>'
    )

    assert markdown == "## Q2: 有哪些相关研究？\n\n相关研究包括**VLA**。\n\n$$E=mc^2$$"


def test_kimi_html_to_markdown_keeps_nested_answer_content_and_links():
    markdown = kimi_html_to_markdown(
        '<p class="faq-q"><strong>Q3</strong>: 问题？</p>'
        '<div class="faq-a"><p>首段。</p><div><p>嵌套<a href="https://example.com/source">source</a>。</p></div>'
        '<p>内层容器后的正文。</p></div>'
    )

    assert markdown == (
        "## Q3: 问题？\n\n首段。\n\n嵌套[source](https://example.com/source)。"
        "\n\n内层容器后的正文。"
    )


def test_kimi_html_to_markdown_encodes_unsafe_link_destination_characters():
    markdown = kimi_html_to_markdown(
        '<p class="faq-q">问题？</p>'
        '<div class="faq-a"><a href="https://example.com/with spaces/中文?q=hello world&lang=中文#片段">source</a></div>'
    )

    assert markdown == (
        "## 问题？\n\n"
        "[source](https://example.com/with%20spaces/%E4%B8%AD%E6%96%87?"
        "q=hello%20world&lang=%E4%B8%AD%E6%96%87#%E7%89%87%E6%AE%B5)"
    )


def test_kimi_html_to_markdown_encodes_markdown_link_parentheses():
    markdown = kimi_html_to_markdown(
        '<p class="faq-q">问题？</p>'
        '<div class="faq-a"><a href="https://example.com/closing)">source</a></div>'
    )

    assert markdown == "## 问题？\n\n[source](https://example.com/closing%29)"


@pytest.mark.parametrize(
    ("kimi_html", "kimi_response_ok", "kimi_response_status"),
    [
        ("<p>failure</p>", False, 502),
        ("", True, 200),
        ("<p>no FAQ content</p>", True, 200),
    ],
)
def test_collector_preserves_resolved_url_for_kimi_failures(
    monkeypatch,
    kimi_html,
    kimi_response_ok,
    kimi_response_status,
):
    page = FakePage(
        FakeResponse(ok=True, status=200),
        "Pelican-VLA [Kimi1]",
        links=[{"text": "Pelican-VLA 0.5", "href": "https://papers.cool/arxiv/2607.06655"}],
        kimi_html=kimi_html,
        kimi_response_ok=kimi_response_ok,
        kimi_response_status=kimi_response_status,
    )
    monkeypatch.setattr("paperweave.collector.sync_playwright", lambda: FakePlaywright(page))

    result = PapersCoolCollector().capture(
        "https://papers.cool/arxiv/search?query=Pelican+VLA"
    )

    assert result.ok is False
    assert result.resolved_url == "https://papers.cool/arxiv/2607.06655"
