"""用例导入导出服务"""
import io
import json
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session
from ..crud.test_case import create_case, get_cases_by_ids
from ..crud.test_case import get_cases
from ..schemas.test_case import TestCaseCreate, StepBase
from fastapi import HTTPException
from .excel_safety import validate_archive, escape_formulas, MAX_ROWS, MAX_COLUMNS


def export_cases(db: Session, fmt: str = "xlsx", wms_module=None, priority=None, status=None, keyword=None) -> tuple:
    """导出用例，返回 (content_bytes, filename, media_type)"""
    # 获取全部符合条件的用例
    result = get_cases(db, page=1, size=100000, wms_module=wms_module, priority=priority, status=status, keyword=keyword)
    cases = result["items"]

    if fmt == "json":
        data = []
        for c in cases:
            data.append({
                "case_no": c.case_no,
                "title": c.title,
                "wms_module": c.wms_module,
                "sub_module": c.sub_module,
                "case_type": c.case_type,
                "priority": c.priority,
                "pre_condition": c.pre_condition,
                "expected_result": c.expected_result,
                "status": c.status,
                "tags": c.tags,
                "creator": c.creator,
            })
        content = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        return content, f"test_cases.{fmt}", "application/json"

    # xlsx / csv 默认 xlsx
    wb = Workbook()
    ws = wb.active
    ws.title = "测试用例"
    ws.append(["用例编号", "标题", "WMS模块", "子模块", "类型", "优先级", "前置条件", "预期结果", "状态", "创建人"])
    for c in cases:
        ws.append([
            c.case_no, c.title, c.wms_module, c.sub_module or "", c.case_type,
            c.priority, c.pre_condition or "", c.expected_result or "", c.status, c.creator or "",
        ])
    buf = io.BytesIO()
    escape_formulas(wb)
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue(), "test_cases.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def import_cases_from_xlsx(db: Session, file_bytes: bytes) -> dict:
    """从 xlsx 导入用例，返回 {success, failed, errors}"""
    validate_archive(file_bytes)
    try:
        wb = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True, keep_links=False)
    except Exception:
        raise HTTPException(422) from None
    ws = wb.active
    if ws is None or ws.max_column > MAX_COLUMNS or ws.max_row > MAX_ROWS + 1:
        wb.close()
        raise HTTPException(413)
    rows = list(ws.iter_rows(min_row=2, max_row=min(ws.max_row, MAX_ROWS + 1), values_only=True))
    wb.close()
    success = 0
    errors = []
    for idx, row in enumerate(rows, 2):
        if not row or len(row) < 10:
            errors.append(f"第{idx}行: 列数不足")
            continue
        if not row[1]:
            continue
        try:
            title = str(row[1]).strip()
            wms_module = str(row[2]).strip() if row[2] else "库存"
            priority = str(row[5]).strip() if row[5] else "P2"
            case_type = str(row[4]).strip() if row[4] else "功能"
            status = str(row[8]).strip() if row[8] else "已发布"
            payload = TestCaseCreate(
                title=title,
                wms_module=wms_module,
                sub_module=str(row[3]).strip() if row[3] else None,
                case_type=case_type,
                priority=priority,
                pre_condition=str(row[6]).strip() if row[6] else None,
                expected_result=str(row[7]).strip() if row[7] else None,
                status=status,
                creator=str(row[9]).strip() if row[9] else "导入",
                steps=[],
            )
            create_case(db, payload)
            success += 1
        except Exception:
            db.rollback()
            errors.append(f"第{idx}行: 导入失败")
    return {"success": success, "failed": len(errors), "errors": errors}
