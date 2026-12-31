"""数据库初始化：自动建表 + 种子数据"""
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from .database import engine, SessionLocal, Base
from .models import TestCase, TestStep, Scenario, ScenarioStep, TestPlan, TestPlanCase, TestExecution, Defect, User, EnvConfig, EnvVariable
from .models import ApiCase, ApiFlow, ApiFlowStep, ApiTask
from .core.security import hash_password
from .core.crypto import encrypt


def init_db():
    """创建所有表（如不存在）"""
    Base.metadata.create_all(bind=engine)


def _ensure_columns():
    """为已存在的表补齐新增列（create_all 不会修改既有表结构）"""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    alters = []
    if "api_debug_requests" in tables:
        cols = {c["name"] for c in insp.get_columns("api_debug_requests")}
        if "temp_variables" not in cols:
            alters.append("ALTER TABLE api_debug_requests ADD COLUMN temp_variables JSON NULL")
        if "csv_enabled" not in cols:
            alters.append("ALTER TABLE api_debug_requests ADD COLUMN csv_enabled INTEGER DEFAULT 0")
    if "api_debug_history" in tables:
        cols = {c["name"] for c in insp.get_columns("api_debug_history")}
        if "variables_snapshot" not in cols:
            alters.append("ALTER TABLE api_debug_history ADD COLUMN variables_snapshot JSON NULL")
    if not alters:
        return
    with engine.begin() as conn:
        for stmt in alters:
            conn.execute(text(stmt))
        print(f"[seed] 已补齐接口调试新增字段 {len(alters)} 个")


def seed_data():
    """插入种子数据（仅当表为空时）"""
    db = SessionLocal()
    try:
        # 创建默认管理员账号
        if db.query(User).count() == 0:
            db.add(User(username="admin", password_hash=hash_password("admin123"),
                        display_name="管理员", role="admin"))
            db.commit()
            print("[seed] 默认账号已创建: admin / admin123")

        if db.query(TestCase).count() > 0:
            # 用例数据已存在，但环境配置/变量可能未初始化，单独处理
            _seed_env_configs(db)
            _seed_env_variables(db)
            _seed_api_automation(db)
            return  # 已有数据，跳过

        # 用例
        cases = [
            TestCase(case_no="TC-2026-0001", title="采购入库-正常收货", wms_module="入库",
                     sub_module="采购入库", case_type="功能", priority="P0",
                     pre_condition="已生成采购订单且供应商已发货",
                     expected_result="入库单状态变为已收货，库存数量增加",
                     status="已发布", creator="系统"),
            TestCase(case_no="TC-2026-0002", title="采购入库-数量超订单", wms_module="入库",
                     sub_module="采购入库", case_type="功能", priority="P1",
                     pre_condition="采购订单数量100",
                     expected_result="系统提示超收并按允收上限收货",
                     status="已发布", creator="系统"),
            TestCase(case_no="TC-2026-0003", title="销售出库-拣货校验", wms_module="出库",
                     sub_module="销售出库", case_type="功能", priority="P0",
                     pre_condition="存在可用库存且已下达出库单",
                     expected_result="拣货成功并扣减库存，出库单状态流转为已拣货",
                     status="已发布", creator="系统"),
            TestCase(case_no="TC-2026-0004", title="盘点-盈亏调整", wms_module="盘点",
                     sub_module="动态盘点", case_type="功能", priority="P1",
                     pre_condition="完成盘点且存在差异",
                     expected_result="系统生成盘点差异单，审批后调整库存账面",
                     status="已发布", creator="系统"),
            TestCase(case_no="TC-2026-0005", title="调拨-跨库位移库", wms_module="调拨",
                     sub_module="库内调拨", case_type="功能", priority="P2",
                     pre_condition="源库位与目标库位均有库存容量",
                     expected_result="调拨完成后源库位减少、目标库位增加",
                     status="已发布", creator="系统"),
            TestCase(case_no="TC-2026-0006", title="库存预警-下限触发", wms_module="库存",
                     sub_module="安全库存", case_type="接口", priority="P1",
                     pre_condition="商品安全库存设置为50",
                     expected_result="库存低于50时触发预警通知",
                     status="已发布", creator="系统"),
        ]
        db.add_all(cases)
        db.flush()

        steps = [
            TestStep(case_id=1, step_no=1, action="登录WMS系统进入入库模块", expected="成功进入入库管理页面"),
            TestStep(case_id=1, step_no=2, action="扫描采购订单条码调出入库单", expected="展示待收货入库单明细", test_data="PO-2026-0001"),
            TestStep(case_id=1, step_no=3, action="录入实际收货数量并确认", expected="入库单状态变为已收货，库存增加100", test_data="100"),
            TestStep(case_id=2, step_no=1, action="加载采购订单PO-2026-0001", expected="订单数量100", test_data="100"),
            TestStep(case_id=2, step_no=2, action="录入收货数量120并提交", expected="系统提示超收，按允收上限110收货", test_data="120"),
            TestStep(case_id=3, step_no=1, action="进入出库模块选择出库单", expected="展示待拣货出库单", test_data="SO-2026-0001"),
            TestStep(case_id=3, step_no=2, action="执行拣货并扫描库位", expected="拣货成功，库存扣减", test_data="A-01-02"),
            TestStep(case_id=4, step_no=1, action="执行动态盘点任务", expected="生成盘点结果"),
            TestStep(case_id=4, step_no=2, action="确认盘点差异并提交审批", expected="生成盘点差异单，库存待调整"),
            TestStep(case_id=5, step_no=1, action="新建调拨单选择源/目标库位", expected="调拨单创建成功"),
            TestStep(case_id=5, step_no=2, action="执行移库并确认", expected="源库位减少目标库位增加"),
            TestStep(case_id=6, step_no=1, action="调用库存预警接口", expected="返回预警状态"),
            TestStep(case_id=6, step_no=2, action="将库存调整为45", expected="触发下限预警通知", test_data="45"),
        ]
        db.add_all(steps)

        scenarios = [
            Scenario(scenario_no="SC-2026-0001", name="采购入库全流程", system="WMS", wms_module="入库",
                     description="从采购订单到上架的完整入库流程", scenario_type="正向", difficulty="中等", estimated_duration=30),
            Scenario(scenario_no="SC-2026-0002", name="订单出库与发货", system="WMS", wms_module="出库",
                     description="从出库单到发货确认的全流程", scenario_type="正向", difficulty="中等", estimated_duration=25),
            Scenario(scenario_no="SC-2026-0003", name="库存盘点异常处理", system="WMS", wms_module="盘点",
                     description="盘点发现差异并完成调整的异常处理流程", scenario_type="异常", difficulty="复杂", estimated_duration=40),
            Scenario(scenario_no="SC-2026-0004", name="销售订单转单与审核", system="特服", wms_module="订单来源",
                     description="特服系统销售订单转单、审核全流程", scenario_type="正向", difficulty="中等", estimated_duration=25),
            Scenario(scenario_no="SC-2026-0005", name="发货单审核", system="特服", wms_module="订单管理",
                     description="按销售订单号查询待审核发货单并完成审核", scenario_type="正向", difficulty="简单", estimated_duration=15),
            Scenario(scenario_no="SC-2026-0006", name="非标派单自动派单", system="非标派单", wms_module="派单管理",
                     description="非标订单自动派单全流程", scenario_type="正向", difficulty="中等", estimated_duration=20),
            Scenario(scenario_no="SC-2026-0007", name="储运单创建与审核", system="OMS", wms_module="储运管理",
                     description="储运单创建、审核与查询流程", scenario_type="正向", difficulty="中等", estimated_duration=25),
            Scenario(scenario_no="SC-2026-0008", name="供应商采购对账", system="SRM", wms_module="采购管理",
                     description="供应商采购收货与对账流程", scenario_type="正向", difficulty="中等", estimated_duration=30),
        ]
        db.add_all(scenarios)
        db.flush()

        scn_steps = [
            ScenarioStep(scenario_id=1, step_no=1, case_id=1, action="采购订单收货", expected="入库单已收货，库存增加"),
            ScenarioStep(scenario_id=1, step_no=2, action="质量检验", expected="质检通过"),
            ScenarioStep(scenario_id=1, step_no=3, action="上架入库", expected="商品上架到指定库位"),
            ScenarioStep(scenario_id=2, step_no=1, case_id=3, action="出库拣货", expected="拣货成功，库存扣减"),
            ScenarioStep(scenario_id=2, step_no=2, action="复核打包", expected="复核完成并打包"),
            ScenarioStep(scenario_id=2, step_no=3, action="发货确认", expected="出库单状态为已发货"),
            ScenarioStep(scenario_id=3, step_no=1, case_id=4, action="执行盘点并发现差异", expected="生成盘点差异单"),
            ScenarioStep(scenario_id=3, step_no=2, action="差异审批", expected="审批通过"),
            ScenarioStep(scenario_id=3, step_no=3, action="库存账面调整", expected="库存调整完成"),
            ScenarioStep(scenario_id=4, step_no=1, action="转销售订单", expected="生成销售订单号"),
            ScenarioStep(scenario_id=4, step_no=2, action="审核销售订单", expected="上游 rt_code=0，审核成功"),
            ScenarioStep(scenario_id=5, step_no=1, action="查询待审核发货单", expected="命中 UNDER_REVIEW 发货单"),
            ScenarioStep(scenario_id=5, step_no=2, action="调用发货单审核接口", expected="上游 rt_code=0，审核成功"),
            ScenarioStep(scenario_id=6, step_no=1, action="非标订单自动派单", expected="派单成功"),
            ScenarioStep(scenario_id=7, step_no=1, action="创建储运单", expected="储运单创建成功"),
            ScenarioStep(scenario_id=7, step_no=2, action="储运单审核", expected="审核通过"),
            ScenarioStep(scenario_id=8, step_no=1, action="采购收货对账", expected="对账完成"),
        ]
        db.add_all(scn_steps)

        plans = [
            TestPlan(plan_no="PL-2026-0001", name="WMS V2.1 入库模块回归测试", wms_module="入库",
                     version="V2.1", status="已完成", start_date=None, end_date=None, owner="张三"),
            TestPlan(plan_no="PL-2026-0002", name="WMS V2.2 出库模块验收测试", wms_module="出库",
                     version="V2.2", status="执行中", start_date=None, end_date=None, owner="李四"),
        ]
        db.add_all(plans)
        db.flush()

        pc = [
            TestPlanCase(plan_id=1, case_id=1, assigned_to="张三"),
            TestPlanCase(plan_id=1, case_id=2, assigned_to="张三"),
            TestPlanCase(plan_id=2, case_id=3, assigned_to="李四"),
            TestPlanCase(plan_id=2, case_id=5, assigned_to="王五"),
        ]
        db.add_all(pc)

        from datetime import datetime
        execs = [
            TestExecution(plan_id=1, case_id=1, executor="张三", execution_status="通过",
                          actual_result="收货流程正常，库存正确增加", executed_at=datetime(2026, 9, 2, 10, 30), duration=120),
            TestExecution(plan_id=1, case_id=2, executor="张三", execution_status="失败",
                          actual_result="超收提示未按允收上限收货，直接全量收货", executed_at=datetime(2026, 9, 2, 14, 0), duration=90,
                          remark="需修复超收校验逻辑"),
            TestExecution(plan_id=2, case_id=3, executor="李四", execution_status="通过",
                          actual_result="拣货扣减库存正常", executed_at=datetime(2026, 9, 16, 9, 15), duration=100),
            TestExecution(plan_id=2, case_id=5, executor="王五", execution_status="未执行", duration=0),
        ]
        db.add_all(execs)
        db.flush()

        db.add(Defect(defect_no="DEF-2026-0001", execution_id=2, case_id=2,
                      title="采购入库超收校验缺失", severity="严重", status="处理中",
                      reporter="张三", assignee="开发-赵六"))

        db.commit()
        print("[seed] 种子数据已插入")

        # 环境配置种子数据
        _seed_env_configs(db)
        # 接口自动化种子数据
        _seed_api_automation(db)
    except Exception as e:
        db.rollback()
        print(f"[seed] 种子数据插入失败: {e}")
    finally:
        db.close()


def _seed_env_configs(db: Session):
    """预置 STG / UAT 两套环境配置（1 本系统 + 4 WMS + 4 SRM）"""
    if db.query(EnvConfig).count() > 0:
        return

    configs = []
    for env_type in ("STG", "UAT"):
        suffix = env_type.lower()
        # 本系统
        configs.append(EnvConfig(
            name=f"本系统({env_type})", category="本系统", site=None, system_type=None,
            env_type=env_type, db_host="127.0.0.1", db_port=3306, db_name=f"wms_test_{suffix}",
            db_user="root", db_password="root", status="启用", remark="WMS 智测平台自身数据库"))
        # WMS 4 套
        wms_systems = [
            ("东莞", "FA", "东莞 FAWMS"),
            ("东莞", "型材", "东莞型材 WMS"),
            ("苏州", "FA", "苏州 FAWMS"),
            ("苏州", "型材", "苏州型材 WMS"),
        ]
        for site, sys_type, label in wms_systems:
            configs.append(EnvConfig(
                name=f"{label}({env_type})", category="WMS", site=site, system_type=sys_type,
                env_type=env_type, db_host="127.0.0.1", db_port=3306,
                db_name=f"wms_{site}_{sys_type}_{suffix}".lower(),
                db_user="root", db_password="root", status="启用", remark=f"{label} {env_type} 环境"))
        # SRM 4 套
        srm_systems = [
            ("东莞", "FA", "东莞 FASRM"),
            ("东莞", "型材", "东莞型材 SRM"),
            ("苏州", "FA", "苏州 FASRM"),
            ("苏州", "型材", "苏州型材 SRM"),
        ]
        for site, sys_type, label in srm_systems:
            configs.append(EnvConfig(
                name=f"{label}({env_type})", category="SRM", site=site, system_type=sys_type,
                env_type=env_type, db_host="127.0.0.1", db_port=3306,
                db_name=f"srm_{site}_{sys_type}_{suffix}".lower(),
                db_user="root", db_password="root", status="启用", remark=f"{label} {env_type} 环境"))
        # OMS 5 套
        oms_systems = [
            ("东莞", "特服系统", "特服系统"),
            ("东莞", "非标派单", "非标派单"),
            ("东莞", "储运单", "储运单"),
            ("东莞", "订单查询", "订单查询"),
            ("东莞", "基础信息", "基础信息"),
        ]
        oms_db_keys = {"特服系统": "tf", "非标派单": "fbpd", "储运单": "cyd", "订单查询": "ddcx", "基础信息": "jcxx"}
        for site, sys_type, label in oms_systems:
            configs.append(EnvConfig(
                name=f"{label}({env_type})", category="OMS", site=site, system_type=sys_type,
                env_type=env_type, db_host="127.0.0.1", db_port=3306,
                db_name=f"oms_{oms_db_keys[label]}_{suffix}",
                db_user="root", db_password="root", status="启用", remark=f"OMS {label} {env_type} 环境"))

    db.add_all(configs)
    db.commit()
    print(f"[seed] 环境配置已插入 {len(configs)} 条")

    # 预置环境变量
    _seed_env_variables(db)


def _seed_env_variables(db: Session):
    """为每个环境配置预置默认变量（登录账号密码、API地址等）"""
    if db.query(EnvVariable).count() > 0:
        return

    configs = db.query(EnvConfig).all()
    variables = []
    for cfg in configs:
        prefix = "wms" if cfg.category == "WMS" else ("srm" if cfg.category == "SRM" else "app")
        # 认证类
        variables.append(EnvVariable(
            env_config_id=cfg.id, var_key=f"{prefix}_username", var_value="admin",
            var_type="string", category="auth", description=f"{prefix} 登录用户名"))
        variables.append(EnvVariable(
            env_config_id=cfg.id, var_key=f"{prefix}_password", var_value=encrypt("admin123"),
            var_type="secret", category="auth", is_encrypted=1, description=f"{prefix} 登录密码"))
        # 接口类
        variables.append(EnvVariable(
            env_config_id=cfg.id, var_key=f"{prefix}_base_url", var_value="http://127.0.0.1:8080",
            var_type="string", category="api", description=f"{prefix} 服务地址"))
        variables.append(EnvVariable(
            env_config_id=cfg.id, var_key=f"{prefix}_timeout", var_value="30",
            var_type="number", category="api", description="请求超时（秒）"))

    db.add_all(variables)
    db.commit()
    print(f"[seed] 环境变量已插入 {len(variables)} 条")


def _seed_api_automation(db: Session):
    """预置接口自动化示例：特服销售订单查询/审核用例 + 场景编排 + 回归任务"""
    if db.query(ApiCase).count() > 0:
        return
    auth_headers = [
        {"key": "Authorization", "value": "Bearer ${token}", "enabled": True},
        {"key": "X-Resource-Code", "value": "yhd-crm-orderManage-saleOrder", "enabled": True},
    ]
    assert_200_ok = [
        {"type": "status", "operator": "=", "expected": 200},
        {"type": "json", "target": "rt_code", "operator": "=", "expected": 0},
    ]
    c1 = ApiCase(
        case_no="APIC-2026-0001", name="特服-查询销售订单", system_name="特服", module="订单来源",
        priority="P0", status="已生效", method="GET", url="/order/api/order/queryOrderAndDetail",
        headers=auth_headers, params=[{"key": "orderNo", "value": "${orderNo}", "enabled": True}],
        body_type="json", assert_rules=assert_200_ok,
        extract_rules=[{"name": "orderNo", "path": "data.orderNo"}], creator="系统",
    )
    c2 = ApiCase(
        case_no="APIC-2026-0002", name="特服-审核销售订单", system_name="特服", module="订单来源",
        priority="P0", status="已生效", method="POST", url="/order/api/order/agree",
        headers=auth_headers, body_type="json", body='{"orderNo":"${orderNo}"}',
        assert_rules=assert_200_ok, extract_rules=[], creator="系统",
    )
    db.add_all([c1, c2])
    db.flush()

    flow = ApiFlow(
        flow_no="APIF-2026-0001", name="特服-销售订单转单与审核", system_name="特服", module="订单来源",
        description="查询销售订单并调用审核接口，验证整条链路（对应业务场景库 SC-2026-0004）",
        scenario_id=4, status="已生效", fail_strategy="stop", creator="系统",
    )
    db.add(flow)
    db.flush()
    db.add_all([
        ApiFlowStep(flow_id=flow.id, step_no=1, api_case_id=c1.id, name="查询销售订单",
                    extract_rules=[{"name": "orderNo", "path": "data.orderNo"}]),
        ApiFlowStep(flow_id=flow.id, step_no=2, api_case_id=c2.id, name="审核销售订单",
                    extract_rules=[]),
    ])
    db.add(ApiTask(task_no="APIT-2026-0001", name="特服销售订单链路-每日回归",
                   target_type="flow", target_ids=[flow.id], trigger_type="manual",
                   enabled=1, owner="系统"))
    db.commit()
    print("[seed] 接口自动化种子数据已插入")


def init_and_seed():
    """建表 + 补齐新增列 + 种子"""
    init_db()
    _ensure_columns()
    seed_data()
