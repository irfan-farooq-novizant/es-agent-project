# Elasticsearch Agent — Microsoft Agent Framework + MCP

This project connects a conversational AI agent to your local Elasticsearch cluster
using the Microsoft Agent Framework and Model Context Protocol (MCP).

You can ask natural language questions like:
- "List all indices"
- "Search the orders index for recent documents"
- "Show me the field mappings for the products index"

---

## Prerequisites

1. **Elasticsearch** running locally at `http://localhost:9200`
2. **Python 3.11+** installed
3. **Node.js 18+** installed (needed to run the Elastic MCP server)
4. **An OpenAI API key** (or Azure OpenAI — see section below)

### Verify before starting

```bash
# Check Python
python --version      # should be 3.11+

# Check Node.js
node --version        # should be 18+

# Check Elasticsearch is running
curl http://localhost:9200
```

---

## Setup Steps

### Step 1 — Clone / Copy this folder

Copy this entire `es-agent-project` folder to your machine.

### Step 2 — Create a virtual environment

```bash
cd es-agent-project
python -m venv .venv
```

Activate it:

- **Windows:**  `.venv\Scripts\activate`
- **Mac/Linux:**  `source .venv/bin/activate`

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Configure environment variables

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Then edit `.env`:

```
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxx
ES_URL=http://localhost:9200
ES_USERNAME=elastic
ES_PASSWORD=your_password_here
```

If your Elasticsearch has NO authentication (security disabled), you can leave
`ES_USERNAME` and `ES_PASSWORD` empty.

### Step 5 — Run the agent

```bash
uv run uvicorn api:app --reload
```

This starts the FastAPI server with auto-reload enabled for development.

Once it is running, you can access the API locally, for example:

- `http://127.0.0.1:8000/health`
- `http://127.0.0.1:8000/docs`

---

## Using Azure OpenAI Instead of OpenAI

If you want to use Azure OpenAI instead:

1. Install the Azure identity package:
   ```bash
   pip install azure-identity
   ```

2. Log in to Azure:
   ```bash
   az login
   ```

3. Update your `.env`:
   ```
   USE_AZURE=true
   FOUNDRY_PROJECT_ENDPOINT=https://<resource>.services.ai.azure.com/api/projects/<project-id>
   FOUNDRY_MODEL=gpt-4o-mini
   ```

4. Run:
   ```bash
   uv run uvicorn api:app --reload
   ```

---

## Project Structure

```
es-agent-project/
├── README.md              # This file
├── requirements.txt       # Python dependencies
├── .env.example           # Template for environment variables
├── main.py                # Agent service implementation
└── api.py                 # FastAPI app entrypoint
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `npx` not found | Install Node.js from https://nodejs.org |
| Connection refused on 9200 | Make sure Elasticsearch is running |
| OpenAI API error | Check your `OPENAI_API_KEY` in `.env` |
| MCP server times out on first run | First run downloads the npm package — wait 30-60 seconds |
| `JSONRPCMessage` / Pydantic validation errors on startup | Set `OTEL_LOG_LEVEL=none` in `.env` to prevent OTEL logs from polluting the MCP stdio stream |
| `mcp` module not found | Run `pip install "mcp --pre"` |
