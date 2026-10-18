"""Connect LangGraph to the knowledge server through actual MCP stdio calls."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from graph_agent import invoke_agent_graph


def server_parameters(args):
    return StdioServerParameters(
        command=sys.executable,
        args=[
            str(Path(__file__).with_name("mcp_server.py")),
            "--docs", str(args.docs.resolve()), "--search-mode", args.search_mode,
            "--index-dir", str(args.index_dir.resolve()),
            "--embedding-cache", str(args.embedding_cache.resolve()),
            "--min-similarity", str(args.min_similarity),
        ],
    )


class MCPKnowledgeTools:
    def __init__(self, session):
        self.session = session

    async def _call(self, name, arguments):
        result = await self.session.call_tool(name, arguments)
        if result.is_error:
            raise RuntimeError(f"MCP tool failed: {name}")
        if not isinstance(result.structured_content, dict):
            raise RuntimeError(f"MCP tool returned no structured data: {name}")
        return result.structured_content

    async def search(self, query):
        result = await self._call("search", {"query": query})
        if "error" in result:
            raise ValueError(result["error"])
        return result["results"]

    async def read(self, path, chunk_id):
        return await self._call("read", {"path": path, "chunk_id": chunk_id})


async def invoke_mcp_agent(question, args, client, model):
    async with stdio_client(server_parameters(args)) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=30) as session:
            await session.initialize()
            catalog = await session.list_tools()
            if not {"search", "read", "list_documents"} <= {tool.name for tool in catalog.tools}:
                raise RuntimeError("Knowledge server did not expose the required MCP tools")
            return await invoke_agent_graph(question, MCPKnowledgeTools(session), client, model)


def run_mcp_agent(question, args, client, model):
    return asyncio.run(invoke_mcp_agent(question, args, client, model))["answer"]
