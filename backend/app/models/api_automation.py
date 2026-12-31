"""接口自动化 ORM 模型（9 张表）

注意：MySQL 8 中 SYSTEM 为保留字，故「所属系统」列统一命名 system_name。
"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, JSON, func
from ..database import Base
from .test_case import PK


class ApiCase(Base):
    """接口用例（原子用例）"""
    __tablename__ = "api_cases"

    id = Column(PK, primary_key=True, autoincrement=True)
    case_no = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    system_name = Column(String(32), nullable=False, default="OMS", index=True)   # 所属系统
    module = Column(String(64), index=True)
    priority = Column(String(4), nullable=False, default="P2", index=True)
    status = Column(String(16), nullable=False, default="已生效", index=True)      # 草稿/已生效/废弃
    method = Column(String(10), nullable=False, default="GET")
    url = Column(String(1024), nullable=False)
    headers = Column(JSON)          # [{key, value, enabled}]
    params = Column(JSON)           # [{key, value, enabled}]
    body_type = Column(String(16), default="json")   # json/form/x-www-form/raw/binary
    body = Column(Text)
    form_data = Column(JSON)        # [{key, value, enabled}]
    file_field = Column(String(64))                 # 二进制上传字段名
    assert_rules = Column(JSON)     # [{type, target, operator, expected}]
    pre_condition = Column(Text)
    post_action = Column(Text)
    pre_script = Column(Text)
    post_script = Column(Text)
    extract_rules = Column(JSON)    # [{name, path}]
    env_config_id = Column(BigInteger)
    tags = Column(JSON)
    creator = Column(String(64), default="系统")
    updater = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ApiCaseVersion(Base):
    """接口用例版本快照"""
    __tablename__ = "api_case_versions"

    id = Column(PK, primary_key=True, autoincrement=True)
    case_id = Column(BigInteger, nullable=False, index=True)
    version = Column(Integer, nullable=False, default=1)
    snapshot = Column(JSON)
    changed_by = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())


class ApiCaseDataset(Base):
    """接口用例数据驱动参数集"""
    __tablename__ = "api_case_datasets"

    id = Column(PK, primary_key=True, autoincrement=True)
    case_id = Column(BigInteger, nullable=False, index=True)
    name = Column(String(128))
    rows = Column(JSON)             # [{k: v}] 多组参数
    created_at = Column(DateTime, server_default=func.now())


class ApiFlow(Base):
    """接口场景（编排）"""
    __tablename__ = "api_flows"

    id = Column(PK, primary_key=True, autoincrement=True)
    flow_no = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    system_name = Column(String(32), nullable=False, default="OMS", index=True)
    module = Column(String(64))
    description = Column(Text)
    env_config_id = Column(BigInteger)
    scenario_id = Column(BigInteger)     # 可选，关联业务场景库 scenarios.id
    status = Column(String(16), nullable=False, default="已生效", index=True)
    fail_strategy = Column(String(16), default="stop")   # stop/continue
    creator = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ApiFlowStep(Base):
    """接口场景步骤"""
    __tablename__ = "api_flow_steps"

    id = Column(PK, primary_key=True, autoincrement=True)
    flow_id = Column(BigInteger, nullable=False, index=True)
    step_no = Column(Integer, nullable=False, default=1)
    api_case_id = Column(BigInteger)
    name = Column(String(255))
    enabled = Column(Integer, default=1)
    condition = Column(String(512))       # 表达式，如 ${flag}=='Y'
    loop_count = Column(Integer, default=1)
    skip_on_fail = Column(Integer, default=0)
    force_pass = Column(Integer, default=0)
    extract_rules = Column(JSON)
    assert_override = Column(JSON)
    retry_count = Column(Integer, default=0)
    retry_interval = Column(Integer, default=0)   # 秒
    on_fail = Column(String(16), default="stop")   # stop/continue
    created_at = Column(DateTime, server_default=func.now())


class ApiRun(Base):
    """接口执行记录"""
    __tablename__ = "api_runs"

    id = Column(PK, primary_key=True, autoincrement=True)
    run_no = Column(String(32), unique=True, nullable=False)
    run_type = Column(String(16), nullable=False, default="case", index=True)  # case/flow/task
    ref_id = Column(BigInteger)
    flow_id = Column(BigInteger)
    name = Column(String(255))
    env_config_id = Column(BigInteger)
    trigger = Column(String(16), default="manual")   # manual/cron
    status = Column(String(16), nullable=False, default="运行中", index=True)  # 运行中/成功/失败/部分失败
    total = Column(Integer, default=0)
    passed = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    blocked = Column(Integer, default=0)
    skipped = Column(Integer, default=0)
    pass_rate = Column(Integer, default=0)    # 百分比整数
    started_at = Column(DateTime, server_default=func.now())
    finished_at = Column(DateTime)
    duration = Column(Integer, default=0)      # 毫秒
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())


class ApiRunStep(Base):
    """接口执行步骤明细"""
    __tablename__ = "api_run_steps"

    id = Column(PK, primary_key=True, autoincrement=True)
    run_id = Column(BigInteger, nullable=False, index=True)
    step_no = Column(Integer, nullable=False, default=1)
    api_case_id = Column(BigInteger)
    name = Column(String(255))
    status = Column(String(16), default="通过")    # 通过/失败/阻塞/跳过
    req_method = Column(String(10))
    req_url = Column(String(1024))
    req_headers = Column(Text)
    req_body = Column(Text)
    resp_status = Column(Integer)
    resp_headers = Column(Text)
    resp_body = Column(Text)
    resp_time_ms = Column(Integer)
    resp_size = Column(Integer)
    assert_results = Column(JSON)
    failure_reason = Column(Text)
    extracted_vars = Column(JSON)
    retry_times = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class ApiTask(Base):
    """自动化定时任务"""
    __tablename__ = "api_tasks"

    id = Column(PK, primary_key=True, autoincrement=True)
    task_no = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    target_type = Column(String(16), nullable=False, default="flow")   # case/flow
    target_ids = Column(JSON)      # [id...]
    env_config_id = Column(BigInteger)
    trigger_type = Column(String(16), default="manual")   # manual/cron
    cron_expr = Column(String(64))
    enabled = Column(Integer, default=1)
    notify = Column(JSON)
    last_run_at = Column(DateTime)
    last_status = Column(String(16))
    last_run_id = Column(BigInteger)
    owner = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ApiDebugHistory(Base):
    """接口调试历史"""
    __tablename__ = "api_debug_history"

    id = Column(PK, primary_key=True, autoincrement=True)
    method = Column(String(10))
    url = Column(String(1024))
    headers = Column(Text)
    params = Column(Text)
    body = Column(Text)
    body_type = Column(String(16), default="json")
    env_config_id = Column(BigInteger)
    resp_status = Column(Integer)
    resp_time_ms = Column(Integer)
    variables_snapshot = Column(JSON)   # 变量快照：环境/临时变量/CSV 选中行
    operator = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())


class ApiDebugFolder(Base):
    """接口调试集合文件夹（系统 → 文件夹 → 请求）"""
    __tablename__ = "api_debug_folders"

    id = Column(PK, primary_key=True, autoincrement=True)
    system_name = Column(String(32), nullable=False, default="", index=True)   # 所属系统
    name = Column(String(128), nullable=False)
    sort_order = Column(Integer, default=0)
    creator = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ApiDebugRequest(Base):
    """接口调试集合中已保存的请求"""
    __tablename__ = "api_debug_requests"

    id = Column(PK, primary_key=True, autoincrement=True)
    folder_id = Column(BigInteger, index=True)                 # 所属文件夹
    system_name = Column(String(32), nullable=False, default="", index=True)
    name = Column(String(255), nullable=False, default="New Request")
    method = Column(String(10), nullable=False, default="GET")
    url = Column(String(1024), default="")
    headers = Column(JSON)
    params = Column(JSON)
    body_type = Column(String(16), default="json")
    body = Column(Text)
    form_data = Column(JSON)
    file_field = Column(String(64), default="file")
    env_config_id = Column(BigInteger)
    assert_rules = Column(JSON)
    extract_rules = Column(JSON)
    temp_variables = Column(JSON)       # 临时变量 [{name, value, remark}]
    csv_enabled = Column(Integer, default=0)   # 是否启用 CSV 参数化（不存文件本体）
    sort_order = Column(Integer, default=0)
    creator = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
