"""Reject model citations that have no corresponding successful read."""

from demo_agent import KnowledgeTools, SAMPLE_DIR, run_agent
from graph_agent import run_graph_agent
from test_demo_agent import FakeClient, call, response


def test_unread_citation_is_not_delivered():
    for runner in (run_agent, run_graph_agent):
        client = FakeClient([
            response(call("search", '{"query":"忘记密码"}', 1)),
            response(call("read", '{"path":"accounts.md","chunk_id":3}', 2)),
            response(text="使用邮箱重置。[accounts.md | chunk 3] 还可以找支持部门。[support.md | chunk 1]"),
        ])
        answer = runner("忘记密码怎么办", KnowledgeTools(SAMPLE_DIR), client, "test-model")
        assert "依据不足" in answer
        assert "support.md | chunk 1" not in answer


def test_citation_metadata_is_not_confused_with_answer_text():
    from agent_tools import unverified_citations

    assert unverified_citations(
        "价格见 [travel.md | chunk 2，字符 72–109]", {("travel.md", 2): {}}
    ) == set()
    assert unverified_citations(
        "价格见 [travel.md | chunk 3，字符 72–109]", {("travel.md", 2): {}}
    ) == {("travel.md", 3)}


def test_answer_without_inline_citation_is_rejected():
    from agent_tools import finish_answer

    answer = finish_answer("Unsupported statement", {("travel.md", 2): {}})
    assert "引用未通过核对" in answer
    assert "Unsupported statement" not in answer


def test_malformed_citation_cannot_hide_beside_a_valid_citation():
    from agent_tools import finish_answer

    sources = {("accounts.md", 3): {}}
    for citation in (
        "[secret.md | chunk zero]",
        "[secret.md | chunk 0]",
        "[secret.md | chunk 2",
        "[secret.md | segment 2]",
    ):
        answer = finish_answer(f"十分钟。[accounts.md | chunk 3] 更多信息 {citation}", sources)
        assert "引用未通过核对" in answer, citation
        assert "secret.md" not in answer
    valid = "联系号码为 [PHONE REDACTED]。[accounts.md | chunk 3]"
    assert valid in finish_answer(valid, sources)


def test_model_source_appendix_cannot_replace_inline_evidence():
    from agent_tools import finish_answer

    answer = finish_answer(
        "Unsupported statement\n\n已读取来源：\n[accounts.md | chunk 3]",
        {("accounts.md", 3): {}},
    )
    assert "引用未通过核对" in answer
    assert "Unsupported statement" not in answer
