import asyncio
from fastapi import FastAPI
from pydantic import BaseModel

from main import ElasticsearchAgentService

app = FastAPI()

service = ElasticsearchAgentService()


# ✅ Request model
class AskRequest(BaseModel):
    question: str


# ✅ Response model
class AskResponse(BaseModel):
    success: bool
    answer: str | None = None
    error: str | None = None


# ✅ Startup hook (starts agent once)
@app.on_event("startup")
async def startup_event():
    print("🚀 Starting Agent Service...")
    await service.start()


# ✅ Shutdown hook
@app.on_event("shutdown")
async def shutdown_event():
    print("🛑 Shutting down Agent Service...")
    await service.shutdown()


# ✅ Health check
@app.get("/health")
async def health():
    return {"status": "ready"}


# ✅ Main endpoint
@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    try:
        answer = await service.ask(req.question)
        return AskResponse(success=True, answer=answer)
    except Exception as e:
        return AskResponse(success=False, error=str(e))
