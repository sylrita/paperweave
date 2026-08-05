from __future__ import annotations

from dataclasses import dataclass
import re


SECTION_ORDER = [
    ("q6_summary", ("q6", "总结", "主要内容")),
    ("q5_future_work", ("q5", "进一步探索", "探索的点", "future")),
    ("q1_problem", ("q1", "试图解决", "解决什么问题", "problem")),
    ("q2_related_work", ("q2", "相关研究", "related")),
    ("q3_solution", ("q3", "如何解决", "解决这个问题", "solution")),
]

HEADING_PATTERN = re.compile(r"^(#{1,6})\s*(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class RelationDigest:
    q6_summary: str | None = None
    q5_future_work: str | None = None
    q1_problem: str | None = None
    q2_related_work: str | None = None
    q3_solution: str | None = None
    fallback: str | None = None

    def as_prompt_dict(self) -> dict[str, str | None]:
        return {
            "q6_summary": self.q6_summary,
            "q5_future_work": self.q5_future_work,
            "q1_problem": self.q1_problem,
            "q2_related_work": self.q2_related_work,
            "q3_solution": self.q3_solution,
            "fallback": self.fallback,
        }

    def combined_text(self) -> str:
        labels = {
            "q6_summary": "Q6 Summary",
            "q5_future_work": "Q5 Future Work",
            "q1_problem": "Q1 Problem",
            "q2_related_work": "Q2 Related Work",
            "q3_solution": "Q3 Solution",
            "fallback": "Fallback",
        }
        parts = []
        for key, value in self.as_prompt_dict().items():
            if value:
                parts.append(f"{labels[key]}: {value}")
        return "\n\n".join(parts)


def build_relation_digest(
    markdown: str | None,
    fallback_text: str | None = None,
    section_limit: int = 1600,
) -> RelationDigest:
    sections = _extract_markdown_sections(markdown or "")
    values: dict[str, str | None] = {}
    for field, keywords in SECTION_ORDER:
        values[field] = _find_section(sections, keywords, section_limit)
    has_priority = any(values.values())
    fallback = None if has_priority else _clean(fallback_text or markdown or "", section_limit)
    return RelationDigest(
        q6_summary=values["q6_summary"],
        q5_future_work=values["q5_future_work"],
        q1_problem=values["q1_problem"],
        q2_related_work=values["q2_related_work"],
        q3_solution=values["q3_solution"],
        fallback=fallback,
    )


def _extract_markdown_sections(markdown: str) -> list[tuple[str, str]]:
    matches = list(HEADING_PATTERN.finditer(markdown))
    sections: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        body = markdown[start:end]
        sections.append((title, body))
    return sections


def _find_section(
    sections: list[tuple[str, str]], keywords: tuple[str, ...], section_limit: int
) -> str | None:
    normalized_keywords = tuple(keyword.lower() for keyword in keywords)
    for title, body in sections:
        normalized_title = title.lower().replace("：", ":")
        if any(keyword in normalized_title for keyword in normalized_keywords):
            return _clean(body, section_limit)
    return None


def _clean(text: str, limit: int) -> str | None:
    cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
    if not cleaned:
        return None
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit]
