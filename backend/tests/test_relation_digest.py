from paperweave.relation_digest import build_relation_digest


def test_build_relation_digest_extracts_priority_sections_in_order():
    markdown = """
# Paper

## Q1: 这篇论文试图解决什么问题？
解决机器人长程泛化问题。

## Q2: 有哪些相关研究？
相关研究包括 VLA 和 imitation learning。

## Q3: 论文如何解决这个问题？
通过 attention-before-action 架构解决。

## Q5: 有什么可以进一步探索的点？
可以探索真实机器人长时序任务。

## Q6: 总结一下论文的主要内容
论文提出一种面向泛化的 VLA 策略。
"""

    digest = build_relation_digest(markdown)

    assert digest.q6_summary == "论文提出一种面向泛化的 VLA 策略。"
    assert digest.q5_future_work == "可以探索真实机器人长时序任务。"
    assert digest.q1_problem == "解决机器人长程泛化问题。"
    assert digest.q2_related_work == "相关研究包括 VLA 和 imitation learning。"
    assert digest.q3_solution == "通过 attention-before-action 架构解决。"
    assert list(digest.as_prompt_dict()) == [
        "q6_summary",
        "q5_future_work",
        "q1_problem",
        "q2_related_work",
        "q3_solution",
        "fallback",
    ]
    assert digest.combined_text().startswith("Q6 Summary: 论文提出一种面向泛化")


def test_build_relation_digest_matches_loose_headings_and_limits_sections():
    markdown = """
### Q6 总结
""" + ("主要内容 " * 500) + """

### 进一步探索
未来方向。

### 解决什么问题
具身智能数据稀缺。
"""

    digest = build_relation_digest(markdown, section_limit=40)

    assert digest.q6_summary is not None
    assert len(digest.q6_summary) == 40
    assert digest.q5_future_work == "未来方向。"
    assert digest.q1_problem == "具身智能数据稀缺。"


def test_build_relation_digest_uses_fallback_when_no_priority_sections_exist():
    digest = build_relation_digest(
        "plain markdown without question headings", fallback_text="abstract text"
    )

    assert digest.q6_summary is None
    assert digest.q5_future_work is None
    assert digest.q1_problem is None
    assert digest.q2_related_work is None
    assert digest.q3_solution is None
    assert digest.fallback == "abstract text"
    assert digest.combined_text() == "Fallback: abstract text"
