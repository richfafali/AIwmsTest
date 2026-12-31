"""通用响应模型"""
from typing import Any, Optional, List, Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel):
    code: int = 0
    message: str = "ok"
    data: Optional[Any] = None


class PageData(BaseModel):
    items: List[Any] = []
    total: int = 0
    page: int = 1
    size: int = 10


def ok(data: Any = None, message: str = "ok") -> dict:
    return {"code": 0, "message": message, "data": data}


def fail(message: str = "error", code: int = 1, data: Any = None):
    # Legacy callers sometimes pass raw upstream exceptions and diagnostic data.
    # Neither is safe to expose. Use a stable status-derived contract instead.
    from ..core.errors import error_response
    return error_response(code if 400 <= code <= 599 else 400)
