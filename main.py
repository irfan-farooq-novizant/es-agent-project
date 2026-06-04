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

    if not endpoint or not api_key:
        print("ERROR: Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY in .env")
        sys.exit(1)

    print(f"Using Azure OpenAI: {endpoint}")
    return OpenAIChatClient(
        azure_endpoint=endpoint,
        api_key=api_key,
        model=model,
    )


class ElasticsearchAgentService:
    def __init__(self):
        self.agent = None
        self.es_mcp = None

    async def start(self):
        load_dotenv()

        es_url = os.getenv("ES_URL", "https://localhost:9200")
        es_user = os.getenv("ES_USERNAME", "")
        es_pass = os.getenv("ES_PASSWORD", "")
        verify_ssl = os.getenv("ES_SSL_SKIP_VERIFY", "true")
        default_index = os.getenv("ES_DEFAULT_INDEX", "").strip()

        print("=" * 60)
        print("Starting Elasticsearch Agent Service")
        print("=" * 60)

        mcp_env = {
            "ES_URL": es_url,
            "ES_SSL_SKIP_VERIFY": verify_ssl,
            "OTEL_LOG_LEVEL": os.getenv("OTEL_LOG_LEVEL", "none"),
            "PATH": os.environ.get("PATH", ""),
            "NODE_PATH": os.environ.get("NODE_PATH", ""),
            "OTEL_SDK_DISABLED": "true",
            "ELASTIC_OTEL_NODE_DISABLED": "true",
        }

        if es_user:
            mcp_env["ES_USERNAME"] = es_user
        if es_pass:
            mcp_env["ES_PASSWORD"] = es_pass

        # Forward system envs for npx
        for key in ["HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE"]:
            if os.environ.get(key):
                mcp_env[key] = os.environ[key]

        client = get_chat_client()

        index_rules = (
            "Index Selection Rules: "
            "Always call list_indices FIRST with exactly: {\"indexPattern\":\"*\"}. "
            "Never assume or invent index names. "
            "Use only index names returned by list_indices. "
        )

        if default_index:
            index_rules += f"Prefer index '{default_index}' if available. "

        # Start MCP tool
        self.es_mcp = MCPStdioTool(
            name="elasticsearch",
            command="npx",
            args=["-y", "@elastic/mcp-server-elasticsearch"],
            env=mcp_env,
        )

        await self.es_mcp.__aenter__()

        # Create Agent
        self.agent = await Agent(
            client=client,
            name="ElasticsearchAgent",
            instructions=(
                "You are an automated Data Retrieval Assistant connected to Elasticsearch via MCP. "
                "Follow strict tool schema rules. "
                + index_rules
            ),
        ).__aenter__()

        print("✅ Agent ready")

    async def ask(self, question: str) -> str:
        if not self.agent or not self.es_mcp:
            raise Exception("Agent not started")

        result = await self.agent.run(question, tools=self.es_mcp)
        return result.text

    async def shutdown(self):
        if self.agent:
            await self.agent.__aexit__(None, None, None)
        if self.es_mcp:
            await self.es_mcp.__aexit__(None, None, None)


# ✅ Simple test runner (no loop)
async def test():
    service = ElasticsearchAgentService()
    await service.start()

    try:
        question = "List available indices"
        print(f"\nQuestion: {question}")

        response = await service.ask(question)
        print(f"\nAnswer:\n{response}")

    finally:
        await service.shutdown()


if __name__ == "__main__":
    asyncio.run(test())