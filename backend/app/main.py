"""WMS 智测平台系统 - FastAPI 入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .api.router import api_router
from .seed import init_and_seed
from .services.scheduler import start_scheduler, stop_scheduler
from .core.errors import install_error_handlers
from .core.schema_version import require_schema_head
from .database import engine

app = FastAPI(
    title="WMS 智测平台系统",
    description="仓储管理系统测试平台 - 用例/场景/执行/报告/看板",
    version="1.0.0",
    docs_url=None if settings.APP_ENV == "production" else "/docs",
    redoc_url=None if settings.APP_ENV == "production" else "/redoc",
    openapi_url=None if settings.APP_ENV == "production" else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Scope-ID"],
)
install_error_handlers(app)

app.include_router(api_router, prefix="/api")


@app.on_event("startup")
def startup():
    """仅按显式配置初始化开发数据或启动调度器"""
    if settings.APP_ENV == "production":
        require_schema_head(engine)
    if settings.AUTO_INIT:
        init_and_seed()
    if settings.SCHEDULER_ENABLED:
        start_scheduler()


@app.on_event("shutdown")
def shutdown():
    """关闭调度器"""
    stop_scheduler()


@app.get("/api/health")
def health():
    return {"code": 0, "message": "ok", "data": {"status": "ok"}}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.APP_PORT, reload=settings.APP_ENV == "development")
