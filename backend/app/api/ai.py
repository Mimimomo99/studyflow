from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from app.api.v1 import Key, Limit, Offset
from app.schemas.ai import LearningReviewRequest, MemoryRequest

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.get("/status")
def status(request: Request):
    return request.app.state.agents.status()


@router.post("/test", status_code=201)
async def test_connection(request: Request, key: Key = None):
    return await request.app.state.agents.generate("connection_test", None, key)


@router.post("/memory-context", status_code=201)
async def memory_context(data: MemoryRequest, request: Request, key: Key = None):
    return await request.app.state.agents.generate("memory_context", data, key)


@router.post("/learning-review", status_code=201)
async def learning_review(data: LearningReviewRequest, request: Request, key: Key = None):
    return await request.app.state.agents.generate("learning_review", data, key)


@router.get("/runs")
def list_runs(request: Request, limit: Limit = 20, offset: Offset = 0):
    return request.app.state.agents.list_runs(limit, offset)


@router.get("/runs/{run_id}")
async def get_run(run_id: int, request: Request):
    return await run_in_threadpool(request.app.state.agents.get_run, run_id)
