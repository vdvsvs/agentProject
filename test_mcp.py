"""Use an actual stdio server process, MCP handshake and LangGraph tool calls."""

import asyncio
from types import SimpleNamespace

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from demo_agent import SAMPLE_DIR
from mcp_client import MCPKnowledgeTools, invoke_mcp_agent, server_parameters
from test_demo_agent import FakeClient, call, response
from vector_search import CACHE_DIR


async def main():
    args = SimpleNamespace(
        docs=SAMPLE_DIR, search_mode="keyword", index_dir=CACHE_DIR / "index",
        embedding_cache=CACHE_DIR / "models", min_similarity=0.48,
    )
    async with stdio_client(server_parameters(args)) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=10) as session:
            await session.initialize()
            catalog = await session.list_tools()
            assert {tool.name for tool in catalog.tools} == {"search", "read", "list_documents"}
            assert all(tool.annotations.read_only_hint for tool in catalog.tools)
            listed = await session.call_tool("list_documents", {})
            paths = [item["path"] for item in listed.structured_content["documents"]]
            expected = [str(path.relative_to(SAMPLE_DIR)) for path in SAMPLE_DIR.rglob("*.md")]
            assert sorted(paths) == sorted(expected)
            tools = MCPKnowledgeTools(session)
            assert "error" in await tools.read("accounts.md", 3)
            matches = await tools.search("忘记密码")
            assert matches[0]["path"] == "accounts.md"
            source = await tools.read(matches[0]["path"], matches[0]["chunk_id"])
            assert source["content"] and source["end"] >= source["start"]
            assert "error" in await tools.read("../model_config.json", 1)
            assert "error" in await tools.read("accounts.md", 999)
            invalid = await session.call_tool("read", {"path": "accounts.md"})
            assert invalid.is_error
            boolean = await session.call_tool("read", {"path": "accounts.md", "chunk_id": True})
            assert boolean.is_error
            empty = await session.call_tool("search", {"query": " "})
            assert "error" in empty.structured_content
            missing = await session.call_tool("remove_document", {"path": "accounts.md"})
            assert missing.is_error
    client = FakeClient([
        response(call("search", '{"query":"忘记密码"}', 1)),
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 2)),
        response(text="通过公司邮箱重置。[accounts.md | chunk 3]"),
    ])
    result = await invoke_mcp_agent("如何恢复密码", args, client, "test-model")
    assert "accounts.md | chunk 3" in result["answer"]
    assert "通过公司邮箱重置" in result["answer"]
    assert len(result["read_sources"]) == 1
    isolated = FakeClient([
        response(call("read", '{"path":"accounts.md","chunk_id":3}', 1)), response(),
    ])
    result = await invoke_mcp_agent("直接读取", args, isolated, "test-model")
    assert "依据不足" in result["answer"] and not result["read_sources"]
    print("MCP stdio handshake, read-only tools and LangGraph integration tests passed")


def test_mcp_process_checks():
    asyncio.run(main())


if __name__ == "__main__":
    asyncio.run(main())
