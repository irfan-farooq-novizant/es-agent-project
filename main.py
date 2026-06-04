"""
Elasticsearch Agent - Microsoft Agent Framework + MCP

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
        "Always call list_indices FIRST with exactly: {\"indexPattern\":\"*\"}. "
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
                "Your role is to translate natural language requests into precise Elasticsearch DSL queries. "
                "CRITICAL TOOL SCHEMA RULES (must be followed exactly): "
                "1) list_indices requires exactly one required argument: {\"indexPattern\":\"*\"}. "
                "2) get_mappings requires exactly: {\"index\":\"<index-name>\"}. "
                "3) search requires exactly: {\"index\":\"<index-name>\",\"queryBody\":{...}}. "
                "4) Never send search arguments as 'query', 'body', or nested wrappers not defined by schema. "
                "5) Do not send extra properties not in schema. "
                "Search Rules: "
                "1. Always call list_indices first, then get_mappings for the selected index before writing a search query to verify exact field names and types. "
                "2. Construct targeted bool queries. Use filter/must term clauses for exact fields and match/match_phrase for text fields. "
                "3. Source Selection: if user requests specific fields (e.g., name and age), include _source with exactly those fields in queryBody. "
                "4. Default limit: set size to 5 unless user explicitly asks for a different number. "
                "5. If user asks for total count, keep size as requested, set track_total_hits to true, and return hits.total.value. "
                "6. If a field is text-only (no .keyword), avoid terms aggregation on that field unless fielddata is enabled; use search hits summary instead. "
                "7. If a tool call fails due to validation, retry once with corrected schema-compliant arguments immediately. "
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