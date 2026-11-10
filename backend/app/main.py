"""WMS 智测平台系统 - FastAPI 入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .api.router import api_router
from .seed import init_and_seed
from .services.scheduler import start_scheduler, stop_scheduler

app = FastAPI(
    title="WMS 智测平台系统",
    description="仓储管理系统测试平台 - 用例/场景/执行/报告/看板",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.on_event("startup")
def startup():
    """启动时自动建表 + 种子数据 + 启动接口自动化调度器"""
    init_and_seed()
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
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.APP_PORT, reload=True)
