import json

import httpx
import pytest

from paperweave.ai_relations import (
    OllamaRelationJudge,
    PaperRelationContext,
    RelationDecision,
    parse_relation_decision,
    weighted_final_score,
)


VALID_COMPARISON_SECTIONS = {
    "problem_comparison": "Both papers address robot policy generalization.",
    "method_comparison": "Both papers compare policy learning methods.",
    "lineage_comparison": "The target continues the same research direction.",
    "future_overlap": "Both identify real-robot evaluation as future work.",
    "evidence_comparison": "Their Q1 and Q3 sections describe overlapping evidence.",
    "overall_judgment": "The papers belong in the same relation neighborhood.",
}


def valid_relation_payload(**overrides):
    payload = {
        "should_create_relation": True,
        "relation_type": "RELATED_TO",
        "problem_overlap": 0.7,
        "method_similarity": 0.6,
        "lineage_strength": 0.2,
        "final_score": 0.535,
        "confidence": 0.8,
        "explanation": "Both papers study robot policy generalization.",
        "evidence_text": "Q1 and Q3 overlap.",
        "comparison_sections": VALID_COMPARISON_SECTIONS.copy(),
    }
    payload.update(overrides)
    return payload


def test_ollama_relation_judge_posts_chat_request_and_parses_json():
    captured_requests: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(json.loads(request.content))
        assert str(request.url) == "http://127.0.0.1:11434/api/chat"
        return httpx.Response(
            200,
            json={
                "model": "qwen3:14b",
                "message": {
                    "role": "assistant",
                    "content": (
                        '{"should_create_relation": true, "relation_type": "USES_METHOD", '
                        '"problem_overlap": 0.6, "method_similarity": 0.8, '
                        '"lineage_strength": 0.3, "final_score": 0.99, '
                        '"confidence": 0.7, "explanation": "Both papers use VLA policy ideas.", '
                        '"evidence_text": "Q3 sections share the policy design.", '
                        '"comparison_sections": {'
                        '"problem_comparison": "Both target VLA policy generalization.", '
                        '"method_comparison": "Both use policy learning pipelines.", '
                        '"lineage_comparison": "The target extends the same method family.", '
                        '"future_overlap": "Both suggest real robot evaluation.", '
                        '"evidence_comparison": "Q1 and Q3 sections overlap.", '
                        '"overall_judgment": "They are strongly related."}}'
                    ),
                },
            },
        )

    judge = OllamaRelationJudge(
        base_url="http://127.0.0.1:11434",
        model="qwen3:14b",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    context = PaperRelationContext(
        "paper-id",
        "Paper",
        None,
        None,
        None,
        {"q6_summary": "Main paper summary"},
        None,
    )

    decision = judge.judge(context, context)

    assert decision == RelationDecision(
        should_create_relation=True,
        relation_type="USES_METHOD",
        score=0.605,
        confidence=0.7,
        explanation="Both papers use VLA policy ideas.",
        evidence_text="Q3 sections share the policy design.",
        problem_overlap=0.6,
        method_similarity=0.8,
        lineage_strength=0.3,
        comparison_sections={
            "problem_comparison": "Both target VLA policy generalization.",
            "method_comparison": "Both use policy learning pipelines.",
            "lineage_comparison": "The target extends the same method family.",
            "future_overlap": "Both suggest real robot evaluation.",
            "evidence_comparison": "Q1 and Q3 sections overlap.",
            "overall_judgment": "They are strongly related.",
        },
    )
    assert captured_requests[0]["model"] == "qwen3:14b"
    assert captured_requests[0]["stream"] is False
    assert captured_requests[0]["think"] is False
    assert captured_requests[0]["keep_alive"] == "30m"
    output_schema = captured_requests[0]["format"]
    assert output_schema["type"] == "object"
    assert output_schema["additionalProperties"] is False
    assert output_schema["properties"]["should_create_relation"] == {
        "type": "boolean"
    }
    for field in (
        "problem_overlap",
        "method_similarity",
        "lineage_strength",
        "final_score",
        "confidence",
    ):
        assert output_schema["properties"][field] == {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
        }
    assert "PaperWeave" in captured_requests[0]["messages"][0]["content"]
    assert "problem_overlap" in captured_requests[0]["messages"][0]["content"]
    assert "comparison_sections" in captured_requests[0]["messages"][0]["content"]
    assert "q6_summary" in captured_requests[0]["messages"][1]["content"]


def test_ollama_relation_judge_can_request_chinese_relation_output():
    captured_requests: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        valid_relation_payload(
                            explanation="两篇论文都关注机器人泛化。",
                            evidence_text="Q1 与 Q3 均提到机器人策略。",
                        ),
                        ensure_ascii=False,
                    )
                }
            },
        )

    judge = OllamaRelationJudge(
        base_url="http://127.0.0.1:11434",
        model="qwen3:14b",
        output_language="zh",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    context = PaperRelationContext("paper-id", "Paper", None, None, None, {}, None)

    decision = judge.judge(context, context)

    assert decision.explanation == "两篇论文都关注机器人泛化。"
    user_prompt = captured_requests[0]["messages"][1]["content"]
    assert "Simplified Chinese" in user_prompt
    assert "all natural-language fields" in user_prompt
    assert "comparison_sections" in user_prompt
    assert "explanation" in user_prompt
    assert "evidence_text" in user_prompt


def test_parse_relation_decision_keeps_structured_comparison_sections():
    decision = parse_relation_decision({
        "should_create_relation": True,
        "relation_type": "RELATED_TO",
        "problem_overlap": 0.9,
        "method_similarity": 0.8,
        "lineage_strength": 0.7,
        "final_score": 0.8,
        "confidence": 0.9,
        "explanation": "两篇论文都关注机器人策略泛化。",
        "evidence_text": "Q1 和 Q3 都讨论了策略学习。",
        "comparison_sections": {
            "problem_comparison": "两者都围绕真实机器人任务中的泛化与长程执行稳定性。",
            "method_comparison": "两者都依赖策略学习，但一个偏时间集成，一个偏奖励建模。",
            "lineage_comparison": "没有直接引用关系，但方法问题空间存在延续。",
            "future_overlap": "都可以继续探索跨任务、跨环境的真实机器人验证。",
            "evidence_comparison": "Q6/Q1/Q3 均出现机器人泛化、策略学习和真实任务。",
            "overall_judgment": "关系较强，适合在图谱中连接。",
        },
    })

    assert decision.comparison_sections == {
        "problem_comparison": "两者都围绕真实机器人任务中的泛化与长程执行稳定性。",
        "method_comparison": "两者都依赖策略学习，但一个偏时间集成，一个偏奖励建模。",
        "lineage_comparison": "没有直接引用关系，但方法问题空间存在延续。",
        "future_overlap": "都可以继续探索跨任务、跨环境的真实机器人验证。",
        "evidence_comparison": "Q6/Q1/Q3 均出现机器人泛化、策略学习和真实任务。",
        "overall_judgment": "关系较强，适合在图谱中连接。",
    }


def test_ollama_relation_judge_extracts_json_from_thinking_output():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": (
                        "<think>compare papers</think>\n"
                        "```json\n"
                        + json.dumps(
                            valid_relation_payload(
                                should_create_relation=False,
                                problem_overlap=0.1,
                                method_similarity=0.2,
                                lineage_strength=0.0,
                                final_score=0.115,
                                explanation="Different problems.",
                                evidence_text="",
                            )
                        )
                        + "\n```"
                    )
                }
            },
        )

    judge = OllamaRelationJudge(
        base_url="http://127.0.0.1:11434",
        model="qwen3:14b",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    decision = judge.judge(
        PaperRelationContext(
            paper_id="source-id",
            title="Source paper",
            arxiv_id="2401.00001",
            abstract="Source abstract",
            categories="cs.AI",
            relation_digest={
                "q6_summary": "Source summary",
                "q3_solution": "Source method",
            },
            notes_excerpt="Source notes",
            interpretation_excerpt="Source interpretation",
        ),
        PaperRelationContext(
            paper_id="target-id",
            title="Target paper",
            arxiv_id="2401.00002",
            abstract="Target abstract",
            categories="cs.RO",
            relation_digest={
                "q6_summary": "Target summary",
                "q3_solution": "Target method",
            },
            notes_excerpt="Target notes",
            interpretation_excerpt="Target interpretation",
        ),
    )

    assert decision.should_create_relation is False
    assert decision.explanation == "Different problems."


def test_ollama_relation_judge_reports_connection_errors_readably():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    judge = OllamaRelationJudge(
        base_url="http://127.0.0.1:11434",
        model="qwen3:14b",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    context = PaperRelationContext("paper-id", "Paper", None, None, None, {}, None)

    try:
        judge.judge(context, context)
    except RuntimeError as error:
        assert "Could not connect to Ollama at http://127.0.0.1:11434" in str(error)
    else:
        raise AssertionError("Expected RuntimeError")


def test_ollama_relation_judge_rejects_string_boolean_response():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        valid_relation_payload(should_create_relation="false")
                    )
                }
            },
        )

    judge = OllamaRelationJudge(
        base_url="http://127.0.0.1:11434",
        model="qwen3:14b",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    context = PaperRelationContext("paper-id", "Paper", None, None, None, {}, None)

    with pytest.raises(ValueError, match="should_create_relation"):
        judge.judge(context, context)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("confidence", "0.8"),
        ("problem_overlap", -0.01),
        ("method_similarity", 1.01),
        ("lineage_strength", None),
        ("final_score", "0.5"),
    ],
)
def test_parse_relation_decision_rejects_invalid_numeric_fields(field, value):
    payload = valid_relation_payload(**{field: value})

    with pytest.raises(ValueError, match=field):
        parse_relation_decision(payload)


def test_parse_relation_decision_rejects_missing_and_extra_fields():
    missing = valid_relation_payload()
    del missing["comparison_sections"]
    extra = valid_relation_payload(unexpected_field="value")

    with pytest.raises(ValueError, match="Missing relation decision fields"):
        parse_relation_decision(missing)
    with pytest.raises(ValueError, match="Unexpected relation decision fields"):
        parse_relation_decision(extra)


def test_parse_relation_decision_rejects_malformed_comparison_sections():
    missing_section = VALID_COMPARISON_SECTIONS.copy()
    del missing_section["lineage_comparison"]
    wrong_type = VALID_COMPARISON_SECTIONS.copy()
    wrong_type["method_comparison"] = 42

    with pytest.raises(ValueError, match="Missing comparison_sections fields"):
        parse_relation_decision(
            valid_relation_payload(comparison_sections=missing_section)
        )
    with pytest.raises(ValueError, match="comparison_sections.method_comparison"):
        parse_relation_decision(valid_relation_payload(comparison_sections=wrong_type))


def test_parse_relation_decision_supplies_fallback_explanation():
    decision = parse_relation_decision(
        valid_relation_payload(
            relation_type="USES_METHOD",
            problem_overlap=0.4,
            method_similarity=0.7,
            lineage_strength=0.2,
            final_score=0.47,
            confidence=0.6,
            explanation="",
            evidence_text="",
        )
    )

    assert decision.should_create_relation is True
    assert decision.explanation == "模型未返回关系说明，请人工复核该关系。"


def test_parse_relation_decision_rejects_unknown_relation_type():
    with pytest.raises(ValueError, match="Unsupported relation_type"):
        parse_relation_decision(valid_relation_payload(relation_type="SAME_AUTHOR"))


def test_weighted_final_score_clamps_and_weights_subscores():
    assert weighted_final_score(0.8, 0.7, 0.4) == 0.66
    assert weighted_final_score(2.0, -1.0, 0.5) == 0.475


def test_parse_relation_decision_uses_backend_weighted_final_score():
    decision = parse_relation_decision(
        valid_relation_payload(
            problem_overlap=0.8,
            method_similarity=0.7,
            lineage_strength=0.4,
            final_score=0.01,
            confidence=0.9,
            explanation="Both papers solve robot VLA generalization.",
        )
    )

    assert decision.should_create_relation is True
    assert decision.problem_overlap == 0.8
    assert decision.method_similarity == 0.7
    assert decision.lineage_strength == 0.4
    assert decision.score == 0.66
    assert decision.confidence == 0.9
