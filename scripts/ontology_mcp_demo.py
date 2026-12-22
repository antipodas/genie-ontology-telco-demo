#!/usr/bin/env python3
"""
Unity Ontology from an external agent, through MCP.

Any agent (LangGraph, Claude, Cursor, your own code) can read the same business
context that Genie One uses: it connects to the Genie One MCP server
(system.ai.genie_one_mcp) and calls the Unity Ontology tools.

What this script does:
  1. Lists the tools the server exposes.
  2. ontology_list_domains: the domains the caller can see (all pages, not only the first one).
  3. ontology_search: business context for a trap question (official churn definition).
  4. genie_ask: asks the question end to end and prints Genie One's answer.

Usage:
  pip install mcp databricks-sdk
  python3 scripts/ontology_mcp_demo.py --profile <profile> [--question "..."] [--skip-ask]

The caller needs EXECUTE on system.ai.genie_one_mcp, USE CATALOG on system and
USE SCHEMA on system.ai. Every call runs with the caller's own permissions.
"""
import argparse
import asyncio
import contextlib
import json

from databricks.sdk import WorkspaceClient
from mcp.client.session import ClientSession

try:  # MCP Python SDK 1.x
    from mcp.client.streamable_http import streamablehttp_client

    def connect(url, headers):
        return streamablehttp_client(url, headers=headers)
except ImportError:  # MCP Python SDK 2.x
    import httpx2
    from mcp.client.streamable_http import streamable_http_client

    @contextlib.asynccontextmanager
    async def connect(url, headers):
        async with httpx2.AsyncClient(headers=headers, timeout=120) as http:
            async with streamable_http_client(url, http_client=http) as streams:
                yield streams


def structured(result):
    """structuredContent in MCP SDK 1.x, structured_content in 2.x."""
    return getattr(result, "structuredContent", None) if hasattr(result, "structuredContent") else getattr(result, "structured_content", None)


DEFAULT_Q = "How is Viewo Telecom's official churn calculated and what was it in 2025?"
DEFAULT_SEARCH = "Viewo Telecom official churn"
DOMAIN_PREFIX = "Unity Ontology Demo"
DOMAIN_PAGE_SIZE = 1000  # maximum accepted by ontology_list_domains (the default is only 100)


def tool_schema(tool) -> dict:
    """inputSchema in MCP SDK 1.x, input_schema in 2.x."""
    return (getattr(tool, "inputSchema", None) if hasattr(tool, "inputSchema") else getattr(tool, "input_schema", None)) or {}


def show(result, limit=1800):
    data = structured(result)
    if data is None:
        data = [getattr(c, "text", str(c)) for c in result.content]
    text = json.dumps(data, ensure_ascii=False, indent=1) if not isinstance(data, str) else data
    print(text[:limit] + (" …" if len(text) > limit else ""))
    return data


async def list_all_domains(session) -> tuple[list, int]:
    """Follows next_page_token until it is absent: each call returns one backend page."""
    domains, token, pages = [], None, 0
    while True:
        args = {"page_size": DOMAIN_PAGE_SIZE}
        if token:
            args["page_token"] = token
        data = structured(await session.call_tool("ontology_list_domains", args)) or {}
        pages += 1
        domains += data.get("domains", [])
        token = data.get("next_page_token")
        if not token:
            return domains, pages


async def main(profile: str, question: str, search_query: str, skip_ask: bool):
    w = WorkspaceClient(profile=profile)
    url = f"{w.config.host.rstrip('/')}/ai-gateway/mcp-services/system.ai.genie_one_mcp?o={w.get_workspace_id()}"
    print(f"MCP server: {url.split('?')[0]}\n")
    async with connect(url, w.config.authenticate()) as streams:
        read, write = streams[0], streams[1]
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = {t.name: t for t in (await session.list_tools()).tools}
            print("1) Tools:", ", ".join(sorted(tools)), "\n")

            if "ontology_list_domains" in tools:
                print("2) ontology_list_domains (only the demo domains)")
                domains, pages = await list_all_domains(session)
                mine = [d for d in domains if (d.get("display_name") or "").startswith(DOMAIN_PREFIX)]
                print(f"   {len(domains)} domains visible (read in {pages} page(s)), {len(mine)} from this demo")
                for d in mine:
                    print(f"   · {d['display_name']}: {(d.get('description') or '')[:110]}")
                print()

            if "ontology_search" in tools:
                args = {"user_question": question, "search_query": search_query, "max_results": 5}
                props = tool_schema(tools["ontology_search"]).get("properties", {})
                args = {k: v for k, v in args.items() if not props or k in props}
                print(f"3) ontology_search({args})")
                show(await session.call_tool("ontology_search", args), 3000)
                print()

            if not skip_ask and "genie_ask" in tools:
                print(f"4) genie_ask: {question}")
                state = structured(await session.call_tool("genie_ask", {"question": question}))
                while state and state.get("status") == "in_progress":
                    await asyncio.sleep(3)
                    state = structured(await session.call_tool("genie_poll_response", {
                        "conversation_id": state["conversation_id"], "response_id": state["response_id"]}))
                print("   status:", (state or {}).get("status"))
                print("  ", ((state or {}).get("final_answer") or "")[:1500])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--question", default=DEFAULT_Q)
    ap.add_argument("--search-query", default=DEFAULT_SEARCH, help="Keywords for ontology_search")
    ap.add_argument("--skip-ask", action="store_true", help="Only call the ontology tools, not genie_ask")
    a = ap.parse_args()
    asyncio.run(main(a.profile, a.question, a.search_query, a.skip_ask))
