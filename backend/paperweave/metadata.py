from dataclasses import dataclass
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree


ATOM_NAMESPACE = {"atom": "http://www.w3.org/2005/Atom"}
ARXIV_API_URL = "https://export.arxiv.org/api/query"


@dataclass(frozen=True)
class ArxivMetadata:
    title: str | None
    authors: str | None
    abstract: str | None
    published_at: str | None
    categories: str | None


def parse_arxiv_atom(xml_text: str) -> ArxivMetadata | None:
    root = ElementTree.fromstring(xml_text)
    entry = root.find("atom:entry", ATOM_NAMESPACE)
    if entry is None:
        return None

    authors = [
        _normalize_text(author.findtext("atom:name", default="", namespaces=ATOM_NAMESPACE))
        for author in entry.findall("atom:author", ATOM_NAMESPACE)
    ]
    categories = [
        category.attrib["term"].strip()
        for category in entry.findall("atom:category", ATOM_NAMESPACE)
        if category.attrib.get("term", "").strip()
    ]

    return ArxivMetadata(
        title=_normalize_optional(entry.findtext("atom:title", namespaces=ATOM_NAMESPACE)),
        authors=", ".join(author for author in authors if author) or None,
        abstract=_normalize_optional(entry.findtext("atom:summary", namespaces=ATOM_NAMESPACE)),
        published_at=_normalize_optional(entry.findtext("atom:published", namespaces=ATOM_NAMESPACE)),
        categories=", ".join(categories) or None,
    )


class ArxivMetadataClient:
    def __init__(self, timeout: float = 8.0) -> None:
        self.timeout = timeout

    def fetch(self, arxiv_id: str) -> ArxivMetadata | None:
        query = urlencode({"id_list": arxiv_id})
        request = Request(
            f"{ARXIV_API_URL}?{query}",
            headers={"User-Agent": "PaperWeave/0.1 local metadata fetcher"},
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                xml_text = response.read().decode("utf-8", errors="replace")
        except OSError:
            return None

        try:
            return parse_arxiv_atom(xml_text)
        except ElementTree.ParseError:
            return None


class NullMetadataClient:
    def fetch(self, arxiv_id: str) -> ArxivMetadata | None:
        return None


def _normalize_optional(value: str | None) -> str | None:
    normalized = _normalize_text(value or "")
    return normalized or None


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
