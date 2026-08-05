import pytest

from paperweave.parsing import parse_paper_input


@pytest.mark.parametrize(
    ("input_text", "arxiv_id"),
    [
        ("https://papers.cool/arxiv/2401.00001", "2401.00001"),
        ("https://arxiv.org/abs/2401.00001", "2401.00001"),
        ("https://arxiv.org/pdf/2401.00001", "2401.00001"),
        ("2401.00001", "2401.00001"),
        ("arXiv:2401.00001v2", "2401.00001"),
    ],
)
def test_parse_supported_arxiv_inputs(input_text, arxiv_id):
    parsed = parse_paper_input(input_text)

    assert parsed.arxiv_id == arxiv_id
    assert parsed.papers_cool_url == f"https://papers.cool/arxiv/{arxiv_id}"
    assert parsed.arxiv_url == f"https://arxiv.org/abs/{arxiv_id}"
    assert parsed.pdf_url == f"https://arxiv.org/pdf/{arxiv_id}"


def test_parse_papers_cool_search_url():
    url = "https://papers.cool/arxiv/search?highlight=1&query=Pelican+VLA&show=50"

    parsed = parse_paper_input(url)

    assert parsed.kind == "papers_cool_search"
    assert parsed.arxiv_id is None
    assert parsed.normalized_url == url
    assert parsed.papers_cool_url is None
    assert parsed.arxiv_url is None
    assert parsed.pdf_url is None


def test_parse_papers_cool_search_url_rejects_other_hosts():
    try:
        parse_paper_input("https://example.com/arxiv/search?query=Pelican")
    except ValueError as error:
        assert str(error) == "Use a papers.cool search URL, papers.cool single paper URL, arXiv URL, or arXiv ID"
    else:
        raise AssertionError("Expected invalid host to be rejected")


def test_parse_rejects_unrecognized_input():
    with pytest.raises(ValueError, match="Use a papers.cool search URL, papers.cool single paper URL, arXiv URL, or arXiv ID"):
        parse_paper_input("not a paper")


@pytest.mark.parametrize(
    "input_text",
    [
        "https://example.test/2401.00001",
        "not 2401.00001",
    ],
)
def test_parse_rejects_arxiv_ids_embedded_in_unsupported_input(input_text):
    with pytest.raises(ValueError, match="Use a papers.cool search URL, papers.cool single paper URL, arXiv URL, or arXiv ID"):
        parse_paper_input(input_text)
