from dataclasses import dataclass
import re
from urllib.parse import urlparse


ARXIV_ID_PATTERN = r"(\d{4}\.\d{4,5})(?:v\d+)?"
SUPPORTED_INPUT_PATTERNS = (
    re.compile(rf"(?i)(?:arxiv:)?{ARXIV_ID_PATTERN}"),
    re.compile(rf"https://papers\.cool/arxiv/{ARXIV_ID_PATTERN}"),
    re.compile(rf"https://arxiv\.org/(?:abs|pdf)/{ARXIV_ID_PATTERN}"),
)
ERROR_MESSAGE = "Use a papers.cool search URL, papers.cool single paper URL, arXiv URL, or arXiv ID"


@dataclass(frozen=True)
class ParsedInput:
    kind: str
    arxiv_id: str | None
    normalized_url: str | None
    papers_cool_url: str | None
    arxiv_url: str | None
    pdf_url: str | None


def parse_paper_input(input_text: str) -> ParsedInput:
    cleaned = input_text.strip()
    parsed_url = urlparse(cleaned)
    if (
        parsed_url.scheme in {"http", "https"}
        and parsed_url.netloc == "papers.cool"
        and parsed_url.path == "/arxiv/search"
    ):
        return ParsedInput(
            kind="papers_cool_search",
            arxiv_id=None,
            normalized_url=cleaned,
            papers_cool_url=None,
            arxiv_url=None,
            pdf_url=None,
        )

    match = next(
        (pattern.fullmatch(cleaned) for pattern in SUPPORTED_INPUT_PATTERNS if pattern.fullmatch(cleaned)),
        None,
    )
    if not match:
        raise ValueError(ERROR_MESSAGE)

    arxiv_id = match.group(1)
    papers_cool_url = f"https://papers.cool/arxiv/{arxiv_id}"
    return ParsedInput(
        kind="arxiv",
        arxiv_id=arxiv_id,
        normalized_url=papers_cool_url,
        papers_cool_url=papers_cool_url,
        arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
    )
