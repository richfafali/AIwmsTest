"""API 路由聚合"""
from fastapi import APIRouter, Depends
from ..core.access import authorize_request
from .auth import router as auth_router
from .test_cases import router as cases_router
from .scenarios import router as scenarios_router
from .test_plans import router as plans_router
from .executions import router as execs_router
from .defects import router as defects_router
from .reports import router as reports_router
from .dashboard import router as dashboard_router
from .env_configs import router as env_configs_router
from .env_variables import router as env_variables_router
from .env_db_configs import router as env_db_configs_router
from .wms import router as wms_router
from .oms import router as oms_router
from .logs import router as logs_router
from .api_debug import router as api_debug_router
from .api_cases import router as api_cases_router
from .api_flows import router as api_flows_router
from .api_runs import router as api_runs_router
from .api_tasks import router as api_tasks_router
from .stock import router as stock_router
from .load_test import router as load_test_router
from .audit_events import router as audit_router
from .env_metadata import router as env_metadata_router

api_router = APIRouter(dependencies=[Depends(authorize_request)])
api_router.include_router(auth_router, prefix="/auth", tags=["认证"])
api_router.include_router(cases_router, prefix="/test-cases", tags=["测试用例"])
api_router.include_router(scenarios_router, prefix="/scenarios", tags=["业务场景"])
api_router.include_router(plans_router, prefix="/test-plans", tags=["测试计划"])
api_router.include_router(execs_router, prefix="/executions", tags=["测试执行"])
api_router.include_router(defects_router, prefix="/defects", tags=["缺陷"])
api_router.include_router(reports_router, prefix="/reports", tags=["测试报告"])
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["数据看板"])
api_router.include_router(env_configs_router, prefix="/env-configs", tags=["环境配置"])
api_router.include_router(env_metadata_router, prefix="/env-configs", tags=["环境元数据"])
api_router.include_router(env_variables_router, prefix="/env-configs", tags=["环境变量"])
api_router.include_router(env_db_configs_router, prefix="/env-configs", tags=["数据库配置"])
api_router.include_router(wms_router, prefix="/wms", tags=["WMS操作"])
api_router.include_router(oms_router, prefix="/oms", tags=["OMS操作"])
api_router.include_router(logs_router, prefix="/logs", tags=["操作日志"])
api_router.include_router(api_debug_router, prefix="/api-debug", tags=["接口调试"])
api_router.include_router(api_cases_router, prefix="/api-cases", tags=["接口用例"])
api_router.include_router(api_flows_router, prefix="/api-flows", tags=["接口场景"])
api_router.include_router(api_runs_router, prefix="/api-runs", tags=["接口执行报告"])
api_router.include_router(api_tasks_router, prefix="/api-tasks", tags=["自动化任务"])
api_router.include_router(stock_router, prefix="/stocks", tags=["股票行情"])
api_router.include_router(load_test_router, prefix="/load-test", tags=["接口压测"])
api_router.include_router(audit_router, prefix="/audit-events", tags=["可信审计"])
