import hashlib
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException

from app.agents.service import AgentService
from app.api.ai import router as ai_router
from app.api.v1 import router
from app.core.config import ROOT, Settings
from app.core.documentation import install_chinese_openapi
from app.core.errors import DomainError
from app.db.migrate import initialize
from app.db.session import build_engine

logger = logging.getLogger("studyflow")
DOCS_DIR = Path(__file__).resolve().parent / "static" / "docs"


def create_app(settings=None, clock=None, llm_settings=None, llm_factory=None):
    settings = settings or Settings()
    engine = build_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(application):
        initialize(engine, settings.timezone)
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="StudyFlow · 个人学习与效率平台",
        version="0.4.0",
        lifespan=lifespan,
        description="中文接口文档：目标规划、专注计时、词汇复习、学习报表与旧数据迁移。",
        docs_url=None,
        redoc_url=None,
    )
    application.mount("/docs-assets", StaticFiles(directory=DOCS_DIR), name="docs-assets")
    application.mount(
        "/assets",
        StaticFiles(directory=settings.frontend_dist / "assets", check_dir=False),
        name="frontend-assets",
    )
    application.state.engine = engine
    application.state.frontend_dist = settings.frontend_dist
    application.state.clock = clock or (lambda: time.time_ns() // 1_000_000)
    application.state.agents = AgentService(
        engine,
        application.state.clock,
        settings_provider=(lambda: llm_settings) if llm_settings is not None else None,
        client_factory=llm_factory,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )

    @application.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    def error_response(request, status, code, message, details=None):
        return JSONResponse(
            status_code=status,
            content={
                "error": {
                    "code": code,
                    "message": message,
                    "request_id": getattr(request.state, "request_id", None),
                    "details": details or {},
                }
            },
            headers={"X-Request-ID": getattr(request.state, "request_id", "")},
        )

    @application.exception_handler(DomainError)
    async def domain_error(request, exc):
        return error_response(request, exc.status, exc.code, exc.message, exc.details)

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Exclude raw input and exception objects from the public error response.
        details = [
            {"location": list(e["loc"]), "message": e["msg"], "type": e["type"]}
            for e in exc.errors()
        ]
        return error_response(request, 422, "VALIDATION_ERROR", "请求参数不合法。", details)

    @application.exception_handler(IntegrityError)
    async def integrity_error(request, exc):
        return error_response(request, 409, "DATA_CONFLICT", "记录重复或违反数据约束。")

    @application.exception_handler(OperationalError)
    async def database_error(request, exc):
        if "locked" in str(exc.orig).lower() or "busy" in str(exc.orig).lower():
            return error_response(request, 503, "DATABASE_BUSY", "数据库繁忙，请稍后重试。")
        logger.exception("Database failure request=%s", request.state.request_id)
        return error_response(request, 500, "DATABASE_ERROR", "数据库操作失败。")

    @application.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error_response(request, exc.status_code, "HTTP_ERROR", str(exc.detail))

    @application.exception_handler(Exception)
    async def unexpected_error(request, exc):
        logger.exception("Unexpected failure request=%s", request.state.request_id)
        return error_response(request, 500, "INTERNAL_ERROR", "服务暂时无法处理请求。")

    @application.get("/", include_in_schema=False)
    def index():
        index_file = settings.frontend_dist / "index.html"
        if index_file.is_file():
            return FileResponse(
                index_file,
                media_type="text/html",
                headers={"Cache-Control": "no-cache", "Content-Language": "zh-CN"},
            )
        return RedirectResponse(url="/docs")

    @application.get("/docs", response_class=HTMLResponse, include_in_schema=False)
    def chinese_docs():
        return HTMLResponse(
            DOCS_DIR.joinpath("index.html").read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-cache", "Content-Language": "zh-CN"},
        )

    @application.get("/health", tags=["system"])
    def health():
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "service": "studyflow",
            "status": "ok",
            "version": "0.4.0",
            "database": "ok",
            "instance": hashlib.sha256(str(ROOT).encode("utf-8")).hexdigest()[:16],
            "pid": os.getpid(),
        }

    application.include_router(router)
    application.include_router(ai_router)
    install_chinese_openapi(application)
    return application


app = create_app()
