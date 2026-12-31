"""Safe error contract. Never serialize exception text or user input."""
from contextvars import ContextVar
import logging
from uuid import uuid4

from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

trace_id = ContextVar("trace_id", default="")
logger = logging.getLogger("aiwms.security")
MESSAGES = {
    400: "请求不合法", 401: "未登录或登录已过期", 403: "无权执行此操作",
    404: "资源不存在", 405: "请求方法不允许", 409: "资源状态冲突",
    413: "上传内容过大", 422: "参数不合法", 429: "请求过于频繁",
    500: "服务暂时不可用", 502: "上游服务暂时不可用", 503: "服务暂时不可用",
}
ERROR_CODES = {
    400: 1001, 401: 1002, 403: 1003, 404: 1004, 409: 1005, 422: 1006,
    413: 1007, 429: 1008, 405: 1009, 500: 2000, 502: 2001, 503: 2002,
}


def error_response(status):
    if status not in MESSAGES:
        status = 400 if 400 <= status < 500 else 500
    return JSONResponse(status_code=status, content={
        "code": ERROR_CODES[status], "message": MESSAGES[status], "data": None,
        "trace_id": trace_id.get(),
    }, headers={"X-Trace-ID": trace_id.get(), **(
        {"WWW-Authenticate": "Bearer"} if status == 401 else {})})


class ErrorBoundary:
    """Outermost ASGI wrapper; handles streaming without sending a second status."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid4().hex
        token = trace_id.set(request_id)
        started = False
        complete = False

        async def traced_send(message):
            nonlocal started, complete
            if message["type"] == "http.response.start":
                started = True
                message = dict(message)
                message["headers"] = [(k, v) for k, v in message.get("headers", [])
                                      if k.lower() != b"x-trace-id"]
                message["headers"].append((b"x-trace-id", request_id.encode("ascii")))
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                complete = True
            await send(message)

        try:
            await self.app(scope, receive, traced_send)
        except Exception:
            # Fixed fields only: no exception, URL, headers, bodies or SQL parameters.
            logger.error("event=request_failed result=error trace_id=%s", request_id)
            if started:
                if not complete:
                    await send({"type": "http.response.body", "body": b"", "more_body": False})
            else:
                await error_response(500)(scope, receive, traced_send)
        finally:
            trace_id.reset(token)


def install_error_handlers(app):
    async def http_error(request, exc):
        return error_response(exc.status_code)

    async def validation_error(request, exc):
        return error_response(422)

    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_middleware(ErrorBoundary)
