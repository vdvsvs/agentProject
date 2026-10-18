"""LangGraph model/tool workflow with evidence and bounded conditional branches."""

import asyncio
import inspect
import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith.run_helpers import tracing_context

from agent_tools import decode_tool_call, finish_answer, redact_model_result
from demo_agent import INSTRUCTIONS, MAX_STEPS, TOOLS
from knowledge_agent import redact_sensitive_data


class AgentState(TypedDict):
    history: list
    response: object
    steps: int
    searchable: set
    read_sources: dict
    answer: str


def build_agent_graph(tools, client, model):
    def model_node(state):
        return {"response": client.responses.create(
            model=model, instructions=INSTRUCTIONS, input=state["history"],
            tools=TOOLS, store=False,
        )}

    def route(state):
        calls = [item for item in state["response"].output if item.type == "function_call"]
        if not calls:
            return "finish"
        return "limit" if state["steps"] >= MAX_STEPS else "tools"

    async def tools_node(state):
        outputs = []
        searchable = set(state["searchable"])
        sources = dict(state["read_sources"])
        for call in state["response"].output:
            if call.type != "function_call":
                continue
            try:
                name, args = decode_tool_call(call)
            except (ValueError, TypeError):
                result = {"error": "Invalid tool name or arguments"}
            else:
                if name == "read" and (args["path"], args["chunk_id"]) not in searchable:
                    result = {"error": "Search for this excerpt before reading it"}
                else:
                    result = getattr(tools, name)(**args)
                    if inspect.isawaitable(result):
                        result = await result
                    if name == "search":
                        searchable.update((item["path"], item["chunk_id"]) for item in result)
                    elif "error" not in result:
                        sources[(result["path"], result["chunk_id"])] = result
            outputs.append({
                "type": "function_call_output", "call_id": call.call_id,
                "output": json.dumps(redact_model_result(result), ensure_ascii=False),
            })
        return {
            "history": state["history"] + list(state["response"].output) + outputs,
            "steps": state["steps"] + 1, "searchable": searchable, "read_sources": sources,
        }

    def finish(state):
        return {"answer": finish_answer(state["response"].output_text, state["read_sources"])}

    graph = StateGraph(AgentState)
    graph.add_node("model", model_node)
    graph.add_node("tools", tools_node)
    graph.add_node("finish", finish)
    graph.add_node("limit", lambda state: {"answer": "已达到工具调用轮次上限，未生成可信回答。"})
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", route, {name: name for name in ("tools", "finish", "limit")})
    graph.add_edge("tools", "model")
    graph.add_edge("finish", END)
    graph.add_edge("limit", END)
    return graph.compile()


async def invoke_agent_graph(question, tools, client, model):
    if not question.strip():
        raise ValueError("Question cannot be empty")
    # No checkpoint or external tracing: request history may contain private excerpts.
    with tracing_context(enabled=False):
        return await build_agent_graph(tools, client, model).ainvoke(
            {"history": [{"role": "user", "content": redact_sensitive_data(question)}], "steps": 0,
             "searchable": set(), "read_sources": {}, "answer": ""},
            config={"recursion_limit": 2 * MAX_STEPS + 5},
        )


def run_graph_agent(question, tools, client, model):
    return asyncio.run(invoke_agent_graph(question, tools, client, model))["answer"]
