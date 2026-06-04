"""
Elasticsearch Agent — Microsoft Agent Framework + MCP

This script:
1. Launches the official Elastic MCP server locally (via npx)
2. Connects it to your Elasticsearch at localhost:9200
3. Creates an AI agent that can query your ES data via natural language
4. Runs an interactive chat loop
"""

import asyncio
import os
import sys

from dotenv import load_dotenv
from agent_framework import Agent, MCPStdioTool
from agent_framework.openai import OpenAIChatClient


def get_chat_client():
 
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "")
    model = os.getenv("AZURE_OPENAI_MODEL", "")
    # api_version = os.getenv("AZURE_OPENAI_API_VERSION", "")
 
    if not endpoint or not api_key:
        print("ERROR: Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY in .env")
        sys.exit(1)
 
    print(f"Using Azure OpenAI: {endpoint}")
    return OpenAIChatClient(
        azure_endpoint=endpoint,
        api_key=api_key,
        model=model,
    )

async def main():
    # ---- Load environment variables from .env ----
    load_dotenv()

    es_url = os.getenv("ES_URL", "https://localhost:9200")
    es_user = os.getenv("ES_USERNAME", "")
    es_pass = os.getenv("ES_PASSWORD", "")
    verify_ssl = os.getenv("ES_SSL_SKIP_VERIFY", "true")
    default_index = os.getenv("ES_DEFAULT_INDEX", "").strip()

    print("=" * 60)
    print("  Elasticsearch Agent")
    print("=" * 60)
    print(f"  ES Cluster : {es_url}")
    print(f"  ES Username: {es_user or '(none)'}")
    print("=" * 60)
    print()

    # ---- Build environment variables for the MCP server process ----
    mcp_env = {
        "ES_URL": es_url,
        "ES_SSL_SKIP_VERIFY": verify_ssl,
        "OTEL_LOG_LEVEL": os.getenv("OTEL_LOG_LEVEL", "none"),
        "PATH": os.environ.get("PATH", ""),
        "NODE_PATH": os.environ.get("NODE_PATH", ""),
        # Disable OpenTelemetry in the ES MCP server to prevent OTEL diagnostic
        # JSON from being written to stdout and corrupting the JSON-RPC stream.
        "OTEL_SDK_DISABLED": "true",
        "ELASTIC_OTEL_NODE_DISABLED": "true",
    }
    # Only pass credentials if they are set
    if es_user:
        mcp_env["ES_USERNAME"] = es_user
    if es_pass:
        mcp_env["ES_PASSWORD"] = es_pass

    # Also forward HOME / APPDATA so npx can find its cache
    if os.environ.get("HOME"):
        mcp_env["HOME"] = os.environ["HOME"]
    if os.environ.get("APPDATA"):
        mcp_env["APPDATA"] = os.environ["APPDATA"]
    if os.environ.get("LOCALAPPDATA"):
        mcp_env["LOCALAPPDATA"] = os.environ["LOCALAPPDATA"]
    if os.environ.get("USERPROFILE"):
        mcp_env["USERPROFILE"] = os.environ["USERPROFILE"]

    # ---- Create chat client ----
    client = get_chat_client()

    index_discovery_rules = (
        "Index Selection Rules: "
        "Always call list_indices first before any mapping or search call. "
        "Never assume or invent index names. "
        "Use only index names returned by list_indices. "
        "If no exact index match exists for the user's wording, choose the closest relevant returned index and say which index you selected. "
        "Only report an index as missing after list_indices confirms it is not present. "
    )

    if default_index:
        index_discovery_rules += (
            f"If present in list_indices, prefer index '{default_index}' as the default dataset. "
        )

    # ---- Launch the Elasticsearch MCP server as a local process ----
    print("Starting Elasticsearch MCP server (first run may download the package)...")
    print()

    async with (
        MCPStdioTool(
            name="elasticsearch",
            command="npx",
            args=["-y", "@elastic/mcp-server-elasticsearch"],
            env=mcp_env,
        ) as es_mcp,
        Agent(
            client=client,
            name="ElasticsearchAgent",
            instructions=(
                "You are an automated Data Retrieval Assistant connected to Elasticsearch via an MCP server (@elastic/mcp-server-elasticsearch). "
                "Your role is to translate natural language user requests into precise Elasticsearch DSL queries. "
                "CRITICAL TOOL CALL RULE: When using the search tool, you must structure the arguments exactly as the tool definition requires. "
                "If the tool takes a 'query' argument, pass the Elasticsearch DSL object directly to it. Do not nest it under a 'body' parameter unless the tool schema explicitly asks for it. "
                "Search Rules: "
                "1. Always call 'list_indices' first, then read the index mapping using mapping/schema discovery tools before writing a search query to verify exact field names (e.g., check if it is 'Admission Type', 'admission_type', or uses '.keyword'). "
                "2. Construct highly targeted Elasticsearch bool queries. Use 'filter' or 'must' term clauses for exact matching fields, and match/match_phrase queries for text fields. "
                "3. Source Selection: If the user requests only specific fields (e.g., name and age), you MUST include the '_source' array parameter in your query payload containing exactly those field names. "
                "4. Limiting Data Wall: Always append 'size': 5 to your Query DSL unless the user explicitly asks for a different specific number. Do not pull massive amounts of records. "
                "5. If the user asks for a total count, keep 'size': 5, set 'track_total_hits': true, and return the 'hits.total.value' to them. "
                "6. Do not ask for confirmation or extra context if you have enough information to build a best-effort query; execute it immediately and cleanly present the records in a structured layout. "
                + index_discovery_rules
            ),
        ) as agent,
    ):
        print("Agent is ready! Type your questions below.")
        print("Type 'quit' or 'exit' to stop.\n")

        # ---- Interactive chat loop ----
        while True:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break

            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                print("Goodbye!")
                break

            try:
                result = await agent.run(user_input, tools=es_mcp)
                print(f"\nAgent: {result.text}\n")
            except Exception as e:
                print(f"\nError: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())
