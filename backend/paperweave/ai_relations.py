from dataclasses import asdict, dataclass
import json
import math
from typing import Any, Protocol

import httpx


RELATION_TYPES = {"RELATED_TO", "BUILDS_ON", "CONTRASTS_WITH", "USES_METHOD"}

RELATION_DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "should_create_relation": {"type": "boolean"},
        "relation_type": {"type": "string", "enum": sorted(RELATION_TYPES)},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "explanation": {"type": "string"},
        "evidence_text": {"type": "string"},
        "comparison_sections": {
            "type": "object",
            "properties": {
                "problem_comparison": {"type": "string"},
                "method_comparison": {"type": "string"},
                "lineage_comparison": {"type": "string"},
                "future_overlap": {"type": "string"},
                "evidence_comparison": {"type": "string"},
                "overall_judgment": {"type": "string"},
            },
            "required": [
                "problem_comparison",
                "method_comparison",
                "lineage_comparison",
                "future_overlap",
                "evidence_comparison",
                "overall_judgment",
            ],
            "additionalProperties": False,
        },
        "problem_overlap": {"type": "number", "minimum": 0, "maximum": 1},
        "method_similarity": {"type": "number", "minimum": 0, "maximum": 1},
        "lineage_strength": {"type": "number", "minimum": 0, "maximum": 1},
        "final_score": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": [
        "should_create_relation",
        "relation_type",
        "confidence",
        "explanation",
        "evidence_text",
        "comparison_sections",
        "problem_overlap",
        "method_similarity",
        "lineage_strength",
        "final_score",
    ],
    "additionalProperties": False,
}

FALLBACK_RELATION_EXPLANATION = "模型未返回关系说明，请人工复核该关系。"

OLLAMA_SYSTEM_PROMPT = """
你是 PaperWeave 的本地论文知识图谱关系判定器。

你的任务不是复述论文，也不是做开放式学术评论，而是根据用户提供的两篇论文信息与 Kimi 解读摘要，判断它们是否应该在个人知识图谱中建立关系。

你需要重点比较：
1. 两篇论文试图解决的问题是否重叠；
2. 技术路线、模型结构、训练方法、实验任务是否相似；
3. 是否存在明显的研究继承、方法借用、改进、对照或可互相补充关系；
4. 未来探索方向是否存在交集。

只输出一个合法 JSON object，不要输出 Markdown，不要输出代码块，不要输出思考过程。
必须包含以下字段：
should_create_relation, relation_type, confidence, explanation, evidence_text,
problem_overlap, method_similarity, lineage_strength, final_score。

relation_type 只能是 RELATED_TO、BUILDS_ON、CONTRASTS_WITH、USES_METHOD。
problem_overlap、method_similarity、lineage_strength、confidence、final_score 必须是 0 到 1 之间的数字。
comparison_sections 必须是对象，包含 problem_comparison、method_comparison、lineage_comparison、future_overlap、evidence_comparison、overall_judgment 六个字段。
每个 comparison_sections 字段应基于两篇论文的 Kimi 解读做 2 到 4 句对比，不要只写一句笼统结论。
不要虚构论文内容、实验结果、作者观点或引用关系。证据不足时，应降低分数，并将 should_create_relation 设为 false。
""".strip()


@dataclass(frozen=True)
class PaperRelationContext:
    paper_id: str
    title: str | None
    arxiv_id: str | None
    abstract: str | None
    categories: str | None
    relation_digest: dict[str, str | None]
    notes_excerpt: str | None
    interpretation_excerpt: str | None = None


@dataclass(frozen=True)
class RelationDecision:
    should_create_relation: bool
    relation_type: str
    score: float
    confidence: float
    explanation: str
    evidence_text: str | None
    problem_overlap: float = 0.0
    method_similarity: float = 0.0
    lineage_strength: float = 0.0
    comparison_sections: dict[str, str] | None = None


def weighted_final_score(
    problem_overlap: float, method_similarity: float, lineage_strength: float
) -> float:
    return round(
        _clamp(problem_overlap) * 0.35
        + _clamp(method_similarity) * 0.40
        + _clamp(lineage_strength) * 0.25,
        4,
    )


def _clamp(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        numeric = 0.0
    return min(1.0, max(0.0, numeric))


def _require_exact_fields(
    payload: dict[str, Any], required_fields: set[str], label: str
) -> None:
    missing_fields = sorted(required_fields - payload.keys())
    if missing_fields:
        raise ValueError(f"Missing {label} fields: {', '.join(missing_fields)}")
    unexpected_fields = sorted(payload.keys() - required_fields)
    if unexpected_fields:
        raise ValueError(
            f"Unexpected {label} fields: {', '.join(unexpected_fields)}"
        )


def _unit_interval_number(payload: dict[str, Any], field: str) -> float:
    value = payload[field]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number between 0 and 1")
    numeric = float(value)
    if not math.isfinite(numeric) or not 0 <= numeric <= 1:
        raise ValueError(f"{field} must be a number between 0 and 1")
    return numeric


def parse_relation_decision(payload: dict[str, Any]) -> RelationDecision:
    if not isinstance(payload, dict):
        raise ValueError("Relation decision must be a JSON object")
    _require_exact_fields(
        payload,
        set(RELATION_DECISION_SCHEMA["required"]),
        "relation decision",
    )
    should_create_relation = payload["should_create_relation"]
    if not isinstance(should_create_relation, bool):
        raise ValueError("should_create_relation must be a boolean")
    relation_type = payload["relation_type"]
    if not isinstance(relation_type, str):
        raise ValueError("relation_type must be a string")
    if relation_type not in RELATION_TYPES:
        raise ValueError(f"Unsupported relation_type: {relation_type}")
    explanation_value = payload["explanation"]
    if not isinstance(explanation_value, str):
        raise ValueError("explanation must be a string")
    evidence_value = payload["evidence_text"]
    if not isinstance(evidence_value, str):
        raise ValueError("evidence_text must be a string")
    explanation = explanation_value.strip() or FALLBACK_RELATION_EXPLANATION
    evidence_text = evidence_value.strip() or None
    problem_overlap = _unit_interval_number(payload, "problem_overlap")
    method_similarity = _unit_interval_number(payload, "method_similarity")
    lineage_strength = _unit_interval_number(payload, "lineage_strength")
    confidence = _unit_interval_number(payload, "confidence")
    _unit_interval_number(payload, "final_score")
    comparison_sections = _comparison_sections(payload["comparison_sections"])
    return RelationDecision(
        should_create_relation=should_create_relation,
        relation_type=relation_type,
        score=weighted_final_score(
            problem_overlap, method_similarity, lineage_strength
        ),
        confidence=confidence,
        explanation=explanation,
        evidence_text=evidence_text,
        problem_overlap=problem_overlap,
        method_similarity=method_similarity,
        lineage_strength=lineage_strength,
        comparison_sections=comparison_sections,
    )


class RelationJudge(Protocol):
    model: str

    def judge(self, source: PaperRelationContext, target: PaperRelationContext) -> RelationDecision: ...


def _output_language_instruction(output_language: str | None) -> str:
    if output_language == "en":
        return "Write all natural-language fields in English."
    return (
        "Write all natural-language fields in Simplified Chinese. "
        "Keep relation_type and JSON field names unchanged in English."
    )


def _prompt(
    source: PaperRelationContext,
    target: PaperRelationContext,
    output_language: str | None = "zh",
) -> str:
    return (
        "Judge the relationship between these research papers. "
        "Prioritize problem overlap, method similarity, and research lineage. "
        "Use final_score as your estimated weighted relevance, but the backend will recompute it. "
        "Return explanation as the concise overall summary and evidence_text as the short evidence excerpt. "
        "Return evidence from the supplied Q sections when possible. "
        "Return comparison_sections as six rich pairwise comparison paragraphs: "
        "problem_comparison, method_comparison, lineage_comparison, future_overlap, "
        "evidence_comparison, overall_judgment. "
        f"{_output_language_instruction(output_language)}\n\nSource paper:\n"
        + json.dumps(asdict(source), ensure_ascii=True)
        + "\n\nTarget paper:\n"
        + json.dumps(asdict(target), ensure_ascii=True)
    )


def _comparison_sections(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        raise ValueError("comparison_sections must be a JSON object")
    required_fields = list(
        RELATION_DECISION_SCHEMA["properties"]["comparison_sections"]["required"]
    )
    _require_exact_fields(value, set(required_fields), "comparison_sections")
    sections: dict[str, str] = {}
    for key in required_fields:
        section_value = value[key]
        if not isinstance(section_value, str):
            raise ValueError(f"comparison_sections.{key} must be a string")
        text = section_value.strip()
        if text:
            sections[key] = text
    return sections or None


class OllamaRelationJudge:
    def __init__(
        self,
        base_url: str,
        model: str,
        output_language: str | None = "zh",
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.output_language = output_language
        self.client = client or httpx.Client(timeout=180, trust_env=False)

    def judge(
        self, source: PaperRelationContext, target: PaperRelationContext
    ) -> RelationDecision:
        try:
            response = self.client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "think": False,
                    "keep_alive": "30m",
                    "format": RELATION_DECISION_SCHEMA,
                    "messages": [
                        {
                            "role": "system",
                            "content": OLLAMA_SYSTEM_PROMPT,
                        },
                        {
                            "role": "user",
                            "content": _prompt(source, target, self.output_language),
                        },
                    ],
                },
            )
            response.raise_for_status()
        except httpx.ConnectError as error:
            raise RuntimeError(
                f"Could not connect to Ollama at {self.base_url}. "
                "Start Ollama with `ollama serve` and make sure the model is available."
            ) from error
        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Ollama returned HTTP {error.response.status_code}: {error.response.text}"
            ) from error
        except httpx.RequestError as error:
            raise RuntimeError(f"Ollama request failed: {error}") from error
        payload = response.json()
        content = payload.get("message", {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Ollama response did not contain message.content")
        return parse_relation_decision(_extract_json_object(content))


def _extract_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("Ollama response did not contain a JSON object")
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError as error:
            raise ValueError("Ollama response JSON could not be parsed") from error
