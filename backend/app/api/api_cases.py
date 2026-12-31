"""接口用例库 API"""
import json
from datetime import datetime
from fastapi import APIRouter, Depends, Query, UploadFile, File, Response
from sqlalchemy.orm import Session
from ..deps import get_db
from ..models.api_automation import ApiCase, ApiCaseDataset, ApiCaseVersion, ApiRunStep, ApiRun
from ..schemas.api_automation import ApiCaseCreate, ApiCaseUpdate, ApiDatasetCreate
from ..schemas.common import ok, fail
from ..crud import api_automation as crud
from ..services.api_executor import run_single_case

router = APIRouter()


@router.get("")
def list_cases(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=500),
    system_name: str = None,
    module: str = None,
    status: str = None,
    priority: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    return ok(crud.get_cases(db, page, size, system_name, module, status, priority, keyword))


@router.post("")
def create_case(payload: ApiCaseCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    case = ApiCase(case_no=crud.next_case_no(db), **data)
    db.add(case)
    db.commit()
    db.refresh(case)
    crud.save_version(db, case, case.creator or "系统")
    return ok({"id": case.id, "case_no": case.case_no}, "创建成功")


@router.get("/export")
def export_cases(
    system_name: str = None,
    module: str = None,
    status: str = None,
    keyword: str = None,
    db: Session = Depends(get_db),
):
    result = crud.get_cases(db, 1, 500, system_name, module, status, None, keyword)
    items = []
    for c in result["items"]:
        items.append({
            "case_no": c.case_no, "name": c.name, "system_name": c.system_name,
            "module": c.module, "priority": c.priority, "status": c.status,
            "method": c.method, "url": c.url, "headers": c.headers, "params": c.params,
            "body_type": c.body_type, "body": c.body, "form_data": c.form_data,
            "assert_rules": c.assert_rules, "extract_rules": c.extract_rules,
            "pre_condition": c.pre_condition, "post_action": c.post_action,
            "tags": c.tags,
        })
    content = json.dumps(items, ensure_ascii=False, indent=2)
    headers = {"Content-Disposition": 'attachment; filename="api_cases.json"'}
    return Response(content=content, media_type="application/json", headers=headers)


@router.post("/import")
async def import_cases(file: UploadFile = File(...), db: Session = Depends(get_db)):
    raw = await file.read()
    try:
        items = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return fail("文件格式错误，需为 UTF-8 JSON 数组", 400)
    if not isinstance(items, list):
        return fail("JSON 顶层需为数组", 400)
    success = 0
    for it in items:
        if not isinstance(it, dict) or not it.get("url"):
            continue
        case = ApiCase(
            case_no=crud.next_case_no(db),
            name=it.get("name") or it.get("url")[:200],
            system_name=it.get("system_name") or "OMS",
            module=it.get("module"), priority=it.get("priority") or "P2",
            status=it.get("status") or "已生效", method=it.get("method") or "GET",
            url=it.get("url"), headers=it.get("headers"), params=it.get("params"),
            body_type=it.get("body_type") or "json", body=it.get("body"),
            form_data=it.get("form_data"), assert_rules=it.get("assert_rules"),
            extract_rules=it.get("extract_rules"), pre_condition=it.get("pre_condition"),
            post_action=it.get("post_action"), tags=it.get("tags"), creator="导入",
        )
        db.add(case)
        success += 1
    db.commit()
    return ok({"success": success, "failed": len(items) - success},
              f"导入完成: 成功 {success} 条")


@router.get("/{case_id}")
def get_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(ApiCase).filter(ApiCase.id == case_id).first()
    if not case:
        return fail("接口用例不存在", 404)
    return ok(case)


@router.put("/{case_id}")
def update_case(case_id: int, payload: ApiCaseUpdate, db: Session = Depends(get_db)):
    case = db.query(ApiCase).filter(ApiCase.id == case_id).first()
    if not case:
        return fail("接口用例不存在", 404)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(case, k, v)
    case.updated_at = datetime.now()
    db.commit()
    db.refresh(case)
    crud.save_version(db, case, case.updater or "系统")
    return ok({"id": case.id}, "更新成功")


@router.delete("/{case_id}")
def delete_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(ApiCase).filter(ApiCase.id == case_id).first()
    if not case:
        return fail("接口用例不存在", 404)
    db.query(ApiCaseVersion).filter(ApiCaseVersion.case_id == case_id).delete()
    db.query(ApiCaseDataset).filter(ApiCaseDataset.case_id == case_id).delete()
    db.delete(case)
    db.commit()
    return ok(message="删除成功")


@router.post("/{case_id}/copy")
def copy_case(case_id: int, db: Session = Depends(get_db)):
    case = db.query(ApiCase).filter(ApiCase.id == case_id).first()
    if not case:
        return fail("接口用例不存在", 404)
    new = ApiCase(
        case_no=crud.next_case_no(db), name=f"{case.name}(副本)", system_name=case.system_name,
        module=case.module, priority=case.priority, status="草稿", method=case.method,
        url=case.url, headers=case.headers, params=case.params, body_type=case.body_type,
        body=case.body, form_data=case.form_data, file_field=case.file_field,
        assert_rules=case.assert_rules, pre_condition=case.pre_condition,
        post_action=case.post_action, pre_script=case.pre_script, post_script=case.post_script,
        extract_rules=case.extract_rules, env_config_id=case.env_config_id, tags=case.tags,
        creator=case.creator,
    )
    db.add(new)
    db.commit()
    db.refresh(new)
    return ok({"id": new.id, "case_no": new.case_no}, "复制成功")


@router.post("/{case_id}/run")
def run_case(case_id: int, payload: dict = None, db: Session = Depends(get_db)):
    case = db.query(ApiCase).filter(ApiCase.id == case_id).first()
    if not case:
        return fail("接口用例不存在", 404)
    env_config_id = (payload or {}).get("env_config_id")
    run = run_single_case(db, case, env_config_id, operator=(payload or {}).get("operator") or "系统")
    step = (db.query(ApiRunStep).filter(ApiRunStep.run_id == run.id)
            .order_by(ApiRunStep.id).first())
    return ok({"run": run, "step": step}, "执行完成")


@router.get("/{case_id}/versions")
def list_versions(case_id: int, db: Session = Depends(get_db)):
    rows = (db.query(ApiCaseVersion).filter(ApiCaseVersion.case_id == case_id)
            .order_by(ApiCaseVersion.version.desc()).all())
    return ok({"items": rows, "total": len(rows)})


@router.get("/{case_id}/datasets")
def list_datasets(case_id: int, db: Session = Depends(get_db)):
    rows = (db.query(ApiCaseDataset).filter(ApiCaseDataset.case_id == case_id)
            .order_by(ApiCaseDataset.id.desc()).all())
    return ok({"items": rows, "total": len(rows)})


@router.post("/{case_id}/datasets")
def create_dataset(case_id: int, payload: ApiDatasetCreate, db: Session = Depends(get_db)):
    ds = ApiCaseDataset(case_id=case_id, name=payload.name, rows=payload.rows or [])
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ok({"id": ds.id}, "已保存数据集")


@router.delete("/{case_id}/datasets/{ds_id}")
def delete_dataset(case_id: int, ds_id: int, db: Session = Depends(get_db)):
    ds = db.query(ApiCaseDataset).filter(ApiCaseDataset.id == ds_id,
                                         ApiCaseDataset.case_id == case_id).first()
    if not ds:
        return fail("数据集不存在", 404)
    db.delete(ds)
    db.commit()
    return ok(message="删除成功")
