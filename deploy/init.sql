-- WMS 智测平台系统 数据库初始化脚本
-- 数据库: wms_test  字符集: utf8mb4  引擎: InnoDB

CREATE DATABASE IF NOT EXISTS wms_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE wms_test;

-- ========== 测试用例主表 ==========
CREATE TABLE IF NOT EXISTS test_cases (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    case_no         VARCHAR(32)  NOT NULL UNIQUE COMMENT '用例编号 TC-2026-0001',
    title           VARCHAR(255) NOT NULL COMMENT '用例标题',
    wms_module      VARCHAR(32)  NOT NULL COMMENT '入库/出库/盘点/调拨/库存',
    sub_module      VARCHAR(64)  DEFAULT NULL COMMENT '子模块',
    case_type       VARCHAR(16)  DEFAULT '功能' COMMENT '功能/接口/性能',
    priority        VARCHAR(4)   NOT NULL DEFAULT 'P2' COMMENT 'P0/P1/P2/P3',
    pre_condition   TEXT         DEFAULT NULL COMMENT '前置条件',
    expected_result TEXT         DEFAULT NULL COMMENT '预期结果',
    status          VARCHAR(16)  NOT NULL DEFAULT '已发布' COMMENT '草稿/评审中/已发布/废弃',
    tags            JSON         DEFAULT NULL COMMENT '标签数组',
    creator         VARCHAR(64)  DEFAULT '系统',
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_cases_module (wms_module),
    INDEX idx_cases_priority (priority),
    INDEX idx_cases_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试用例主表';

-- ========== 用例步骤表 ==========
CREATE TABLE IF NOT EXISTS test_steps (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    case_id     BIGINT       NOT NULL,
    step_no     INT          NOT NULL DEFAULT 1,
    action      TEXT         NOT NULL COMMENT '操作描述',
    expected    TEXT         DEFAULT NULL COMMENT '该步骤预期',
    test_data   TEXT         DEFAULT NULL COMMENT '测试数据',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_steps_case FOREIGN KEY (case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    INDEX idx_steps_case (case_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用例步骤表';

-- ========== 业务场景表 ==========
CREATE TABLE IF NOT EXISTS scenarios (
    id                  BIGINT AUTO_INCREMENT PRIMARY KEY,
    scenario_no         VARCHAR(32)  NOT NULL UNIQUE COMMENT 'SC-2026-0001',
    name                VARCHAR(255) NOT NULL,
    `system`            VARCHAR(32)  NOT NULL DEFAULT 'WMS' COMMENT '所属系统:OMS/特服/非标派单/WMS/SRM',
    wms_module          VARCHAR(32)  NOT NULL,
    description         TEXT         DEFAULT NULL,
    scenario_type       VARCHAR(16)  DEFAULT '正向' COMMENT '正向/异常/边界',
    difficulty          VARCHAR(16)  DEFAULT '中等' COMMENT '简单/中等/复杂',
    estimated_duration  INT          DEFAULT 0 COMMENT '预计分钟',
    creator             VARCHAR(64)  DEFAULT '系统',
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_scn_system (`system`),
    INDEX idx_scn_module (wms_module)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='业务场景表';

-- ========== 场景步骤表 ==========
CREATE TABLE IF NOT EXISTS scenario_steps (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    scenario_id   BIGINT   NOT NULL,
    step_no       INT      NOT NULL DEFAULT 1,
    case_id       BIGINT   DEFAULT NULL COMMENT '可选关联用例',
    action        TEXT     DEFAULT NULL,
    expected      TEXT     DEFAULT NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sstep_scenario FOREIGN KEY (scenario_id) REFERENCES scenarios(id) ON DELETE CASCADE,
    CONSTRAINT fk_sstep_case FOREIGN KEY (case_id) REFERENCES test_cases(id) ON DELETE SET NULL,
    INDEX idx_sstep_scenario (scenario_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='场景步骤表';

-- ========== 测试计划表 ==========
CREATE TABLE IF NOT EXISTS test_plans (
    id           BIGINT AUTO_INCREMENT PRIMARY KEY,
    plan_no      VARCHAR(32)  NOT NULL UNIQUE,
    name         VARCHAR(255) NOT NULL,
    wms_module   VARCHAR(32)  DEFAULT NULL,
    version      VARCHAR(32)  DEFAULT NULL COMMENT '被测版本号',
    status       VARCHAR(16)  NOT NULL DEFAULT '待执行' COMMENT '待执行/执行中/已完成/已挂起',
    start_date   DATE         DEFAULT NULL,
    end_date     DATE         DEFAULT NULL,
    owner        VARCHAR(64)  DEFAULT '系统',
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_plans_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试计划表';

-- ========== 计划-用例关联表 ==========
CREATE TABLE IF NOT EXISTS test_plan_cases (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    plan_id     BIGINT      NOT NULL,
    case_id     BIGINT      NOT NULL,
    assigned_to VARCHAR(64) DEFAULT NULL,
    created_at  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pc_plan FOREIGN KEY (plan_id) REFERENCES test_plans(id) ON DELETE CASCADE,
    CONSTRAINT fk_pc_case FOREIGN KEY (case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    UNIQUE KEY uk_plan_case (plan_id, case_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='计划-用例关联表';

-- ========== 测试执行记录表 ==========
CREATE TABLE IF NOT EXISTS test_executions (
    id               BIGINT AUTO_INCREMENT PRIMARY KEY,
    plan_id          BIGINT       NOT NULL,
    case_id          BIGINT       NOT NULL,
    executor         VARCHAR(64)  DEFAULT NULL,
    execution_status VARCHAR(16)  NOT NULL DEFAULT '未执行' COMMENT '未执行/通过/失败/阻塞/跳过',
    actual_result    TEXT         DEFAULT NULL,
    executed_at      DATETIME     DEFAULT NULL,
    duration         INT          DEFAULT 0 COMMENT '耗时秒',
    remark           TEXT         DEFAULT NULL,
    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_exec_plan FOREIGN KEY (plan_id) REFERENCES test_plans(id) ON DELETE CASCADE,
    CONSTRAINT fk_exec_case FOREIGN KEY (case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    INDEX idx_exec_plan (plan_id),
    INDEX idx_exec_case (case_id),
    INDEX idx_exec_status (execution_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='测试执行记录表';

-- ========== 缺陷表 ==========
CREATE TABLE IF NOT EXISTS defects (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    defect_no   VARCHAR(32)  NOT NULL UNIQUE COMMENT 'DEF-2026-0001',
    execution_id BIGINT      DEFAULT NULL,
    case_id     BIGINT       DEFAULT NULL,
    source_type VARCHAR(16)  DEFAULT 'manual' COMMENT 'manual/api（接口自动化联动）',
    api_case_id BIGINT       DEFAULT NULL,
    api_flow_id BIGINT       DEFAULT NULL,
    api_run_step_id BIGINT   DEFAULT NULL,
    title       VARCHAR(255) NOT NULL,
    severity    VARCHAR(16)  DEFAULT '一般' COMMENT '致命/严重/一般/轻微',
    status      VARCHAR(16)  NOT NULL DEFAULT '新建' COMMENT '新建/处理中/已修复/已验证/已关闭/已拒绝',
    reporter    VARCHAR(64)  DEFAULT '系统',
    assignee    VARCHAR(64)  DEFAULT NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_def_exec FOREIGN KEY (execution_id) REFERENCES test_executions(id) ON DELETE SET NULL,
    CONSTRAINT fk_def_case FOREIGN KEY (case_id) REFERENCES test_cases(id) ON DELETE SET NULL,
    INDEX idx_def_status (status),
    INDEX idx_def_severity (severity)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='缺陷表';

-- ========== 种子数据 ==========
INSERT INTO test_cases (case_no, title, wms_module, sub_module, case_type, priority, pre_condition, expected_result, status, tags, creator) VALUES
('TC-2026-0001', '采购入库-正常收货', '入库', '采购入库', '功能', 'P0', '已生成采购订单且供应商已发货', '入库单状态变为已收货，库存数量增加', '已发布', '["冒烟","核心"]', '系统'),
('TC-2026-0002', '采购入库-数量超订单', '入库', '采购入库', '功能', 'P1', '采购订单数量100', '系统提示超收并按允收上限收货', '已发布', '["边界"]', '系统'),
('TC-2026-0003', '销售出库-拣货校验', '出库', '销售出库', '功能', 'P0', '存在可用库存且已下达出库单', '拣货成功并扣减库存，出库单状态流转为已拣货', '已发布', '["冒烟","核心"]', '系统'),
('TC-2026-0004', '盘点-盈亏调整', '盘点', '动态盘点', '功能', 'P1', '完成盘点且存在差异', '系统生成盘点差异单，审批后调整库存账面', '已发布', '[]', '系统'),
('TC-2026-0005', '调拨-跨库位移库', '调拨', '库内调拨', '功能', 'P2', '源库位与目标库位均有库存容量', '调拨完成后源库位减少、目标库位增加', '已发布', '[]', '系统'),
('TC-2026-0006', '库存预警-下限触发', '库存', '安全库存', '接口', 'P1', '商品安全库存设置为50', '库存低于50时触发预警通知', '已发布', '["接口"]', '系统');

INSERT INTO test_steps (case_id, step_no, action, expected, test_data) VALUES
(1, 1, '登录WMS系统进入入库模块', '成功进入入库管理页面', NULL),
(1, 2, '扫描采购订单条码调出入库单', '展示待收货入库单明细', 'PO-2026-0001'),
(1, 3, '录入实际收货数量并确认', '入库单状态变为已收货，库存增加100', '100'),
(2, 1, '加载采购订单PO-2026-0001', '订单数量100', '100'),
(2, 2, '录入收货数量120并提交', '系统提示超收，按允收上限110收货', '120'),
(3, 1, '进入出库模块选择出库单', '展示待拣货出库单', 'SO-2026-0001'),
(3, 2, '执行拣货并扫描库位', '拣货成功，库存扣减', 'A-01-02'),
(4, 1, '执行动态盘点任务', '生成盘点结果', NULL),
(4, 2, '确认盘点差异并提交审批', '生成盘点差异单，库存待调整', NULL),
(5, 1, '新建调拨单选择源/目标库位', '调拨单创建成功', NULL),
(5, 2, '执行移库并确认', '源库位减少目标库位增加', NULL),
(6, 1, '调用库存预警接口', '返回预警状态', NULL),
(6, 2, '将库存调整为45', '触发下限预警通知', '45');

INSERT INTO scenarios (scenario_no, name, `system`, wms_module, description, scenario_type, difficulty, estimated_duration, creator) VALUES
('SC-2026-0001', '采购入库全流程', 'WMS', '入库', '从采购订单到上架的完整入库流程', '正向', '中等', 30, '系统'),
('SC-2026-0002', '订单出库与发货', 'WMS', '出库', '从出库单到发货确认的全流程', '正向', '中等', 25, '系统'),
('SC-2026-0003', '库存盘点异常处理', 'WMS', '盘点', '盘点发现差异并完成调整的异常处理流程', '异常', '复杂', 40, '系统'),
('SC-2026-0004', '销售订单转单与审核', '特服', '订单来源', '特服系统销售订单转单、审核全流程', '正向', '中等', 25, '系统'),
('SC-2026-0005', '发货单审核', '特服', '订单管理', '按销售订单号查询待审核发货单并完成审核', '正向', '简单', 15, '系统'),
('SC-2026-0006', '非标派单自动派单', '非标派单', '派单管理', '非标订单自动派单全流程', '正向', '中等', 20, '系统'),
('SC-2026-0007', '储运单创建与审核', 'OMS', '储运管理', '储运单创建、审核与查询流程', '正向', '中等', 25, '系统'),
('SC-2026-0008', '供应商采购对账', 'SRM', '采购管理', '供应商采购收货与对账流程', '正向', '中等', 30, '系统');

INSERT INTO scenario_steps (scenario_id, step_no, case_id, action, expected) VALUES
(1, 1, 1, '采购订单收货', '入库单已收货，库存增加'),
(1, 2, NULL, '质量检验', '质检通过'),
(1, 3, NULL, '上架入库', '商品上架到指定库位'),
(2, 1, 3, '出库拣货', '拣货成功，库存扣减'),
(2, 2, NULL, '复核打包', '复核完成并打包'),
(2, 3, NULL, '发货确认', '出库单状态为已发货'),
(3, 1, 4, '执行盘点并发现差异', '生成盘点差异单'),
(3, 2, NULL, '差异审批', '审批通过'),
(3, 3, NULL, '库存账面调整', '库存调整完成'),
(4, 1, NULL, '转销售订单', '生成销售订单号'),
(4, 2, NULL, '审核销售订单', '上游 rt_code=0，审核成功'),
(5, 1, NULL, '查询待审核发货单', '命中 UNDER_REVIEW 发货单'),
(5, 2, NULL, '调用发货单审核接口', '上游 rt_code=0，审核成功'),
(6, 1, NULL, '非标订单自动派单', '派单成功'),
(7, 1, NULL, '创建储运单', '储运单创建成功'),
(7, 2, NULL, '储运单审核', '审核通过'),
(8, 1, NULL, '采购收货对账', '对账完成');

INSERT INTO test_plans (plan_no, name, wms_module, version, status, start_date, end_date, owner) VALUES
('PL-2026-0001', 'WMS V2.1 入库模块回归测试', '入库', 'V2.1', '已完成', '2026-09-01', '2026-09-05', '张三'),
('PL-2026-0002', 'WMS V2.2 出库模块验收测试', '出库', 'V2.2', '执行中', '2026-09-15', '2026-09-25', '李四');

INSERT INTO test_plan_cases (plan_id, case_id, assigned_to) VALUES
(1, 1, '张三'),
(1, 2, '张三'),
(2, 3, '李四'),
(2, 5, '王五');

INSERT INTO test_executions (plan_id, case_id, executor, execution_status, actual_result, executed_at, duration, remark) VALUES
(1, 1, '张三', '通过', '收货流程正常，库存正确增加', '2026-09-02 10:30:00', 120, NULL),
(1, 2, '张三', '失败', '超收提示未按允收上限收货，直接全量收货', '2026-09-02 14:00:00', 90, '需修复超收校验逻辑'),
(2, 3, '李四', '通过', '拣货扣减库存正常', '2026-09-16 09:15:00', 100, NULL),
(2, 5, '王五', '未执行', NULL, NULL, 0, NULL);

INSERT INTO defects (defect_no, execution_id, case_id, title, severity, status, reporter, assignee) VALUES
('DEF-2026-0001', 2, 2, '采购入库超收校验缺失', '严重', '处理中', '张三', '开发-赵六');


-- ======================================================================
-- 接口自动化测试模块（新增）
-- 说明：system_name 用于「所属系统」，避免 MySQL 8 SYSTEM 保留字冲突
-- ======================================================================

-- ========== 接口用例（原子） ==========
CREATE TABLE IF NOT EXISTS api_cases (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    case_no       VARCHAR(32)  NOT NULL UNIQUE COMMENT 'APIC-2026-0001',
    name          VARCHAR(255) NOT NULL,
    system_name   VARCHAR(32)  NOT NULL DEFAULT 'OMS' COMMENT 'OMS/特服/非标派单/WMS/SRM',
    module        VARCHAR(64)  DEFAULT NULL,
    priority      VARCHAR(4)   NOT NULL DEFAULT 'P2',
    status        VARCHAR(16)  NOT NULL DEFAULT '已生效' COMMENT '草稿/已生效/废弃',
    method        VARCHAR(10)  NOT NULL DEFAULT 'GET',
    url           VARCHAR(1024) NOT NULL,
    headers       JSON         DEFAULT NULL COMMENT '[{key,value,enabled}]',
    params        JSON         DEFAULT NULL,
    body_type     VARCHAR(16)  DEFAULT 'json' COMMENT 'json/form/x-www-form/raw/binary',
    body          TEXT         DEFAULT NULL,
    form_data     JSON         DEFAULT NULL,
    file_field    VARCHAR(64)  DEFAULT NULL,
    assert_rules  JSON         DEFAULT NULL COMMENT '[{type,target,operator,expected}]',
    pre_condition TEXT         DEFAULT NULL,
    post_action   TEXT         DEFAULT NULL,
    pre_script    TEXT         DEFAULT NULL,
    post_script   TEXT         DEFAULT NULL,
    extract_rules JSON         DEFAULT NULL COMMENT '[{name,path}]',
    env_config_id BIGINT       DEFAULT NULL,
    tags          JSON         DEFAULT NULL,
    creator       VARCHAR(64)  DEFAULT '系统',
    updater       VARCHAR(64)  DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_apic_system (system_name),
    INDEX idx_apic_module (module),
    INDEX idx_apic_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口用例表';

-- ========== 接口用例版本快照 ==========
CREATE TABLE IF NOT EXISTS api_case_versions (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    case_id     BIGINT   NOT NULL,
    version     INT      NOT NULL DEFAULT 1,
    snapshot    JSON     DEFAULT NULL,
    changed_by  VARCHAR(64) DEFAULT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apicv_case (case_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口用例版本表';

-- ========== 接口用例数据驱动参数集 ==========
CREATE TABLE IF NOT EXISTS api_case_datasets (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    case_id     BIGINT   NOT NULL,
    name        VARCHAR(128) DEFAULT NULL,
    rows        JSON     DEFAULT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apicd_case (case_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口用例数据集表';

-- ========== 接口场景（编排） ==========
CREATE TABLE IF NOT EXISTS api_flows (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    flow_no       VARCHAR(32)  NOT NULL UNIQUE COMMENT 'APIF-2026-0001',
    name          VARCHAR(255) NOT NULL,
    system_name   VARCHAR(32)  NOT NULL DEFAULT 'OMS',
    module        VARCHAR(64)  DEFAULT NULL,
    description   TEXT         DEFAULT NULL,
    env_config_id BIGINT       DEFAULT NULL,
    scenario_id   BIGINT       DEFAULT NULL COMMENT '可选，关联业务场景库 scenarios.id',
    status        VARCHAR(16)  NOT NULL DEFAULT '已生效',
    fail_strategy VARCHAR(16)  DEFAULT 'stop' COMMENT 'stop/continue',
    creator       VARCHAR(64)  DEFAULT '系统',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_apif_system (system_name),
    INDEX idx_apif_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口场景表';

-- ========== 接口场景步骤 ==========
CREATE TABLE IF NOT EXISTS api_flow_steps (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    flow_id        BIGINT       NOT NULL,
    step_no        INT          NOT NULL DEFAULT 1,
    api_case_id    BIGINT       DEFAULT NULL,
    name           VARCHAR(255) DEFAULT NULL,
    enabled        TINYINT      DEFAULT 1,
    `condition`    VARCHAR(512) DEFAULT NULL COMMENT '表达式，如 ${flag}==Y',
    loop_count     INT          DEFAULT 1,
    skip_on_fail   TINYINT      DEFAULT 0,
    force_pass     TINYINT      DEFAULT 0,
    extract_rules  JSON         DEFAULT NULL,
    assert_override JSON        DEFAULT NULL,
    retry_count    INT          DEFAULT 0,
    retry_interval INT          DEFAULT 0,
    on_fail        VARCHAR(16)  DEFAULT 'stop',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apifs_flow (flow_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口场景步骤表';

-- ========== 接口执行记录 ==========
CREATE TABLE IF NOT EXISTS api_runs (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_no        VARCHAR(32)  NOT NULL UNIQUE COMMENT 'APIR-20261019-0001',
    run_type      VARCHAR(16)  NOT NULL DEFAULT 'case' COMMENT 'case/flow/task',
    ref_id        BIGINT       DEFAULT NULL,
    flow_id       BIGINT       DEFAULT NULL,
    name          VARCHAR(255) DEFAULT NULL,
    env_config_id BIGINT       DEFAULT NULL,
    `trigger`     VARCHAR(16)  DEFAULT 'manual' COMMENT 'manual/cron',
    status        VARCHAR(16)  NOT NULL DEFAULT '运行中' COMMENT '运行中/成功/失败/部分失败',
    total         INT          DEFAULT 0,
    passed        INT          DEFAULT 0,
    failed        INT          DEFAULT 0,
    blocked       INT          DEFAULT 0,
    skipped       INT          DEFAULT 0,
    pass_rate     INT          DEFAULT 0,
    started_at    DATETIME     DEFAULT NULL,
    finished_at   DATETIME     DEFAULT NULL,
    duration      INT          DEFAULT 0,
    operator      VARCHAR(64)  DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apir_type (run_type),
    INDEX idx_apir_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口执行记录表';

-- ========== 接口执行步骤明细 ==========
CREATE TABLE IF NOT EXISTS api_run_steps (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    run_id         BIGINT       NOT NULL,
    step_no        INT          NOT NULL DEFAULT 1,
    api_case_id    BIGINT       DEFAULT NULL,
    name           VARCHAR(255) DEFAULT NULL,
    status         VARCHAR(16)  DEFAULT '通过' COMMENT '通过/失败/阻塞/跳过',
    req_method     VARCHAR(10)  DEFAULT NULL,
    req_url        VARCHAR(1024) DEFAULT NULL,
    req_headers    TEXT         DEFAULT NULL,
    req_body       TEXT         DEFAULT NULL,
    resp_status    INT          DEFAULT NULL,
    resp_headers   TEXT         DEFAULT NULL,
    resp_body      MEDIUMTEXT   DEFAULT NULL,
    resp_time_ms   INT          DEFAULT NULL,
    resp_size      INT          DEFAULT NULL,
    assert_results JSON         DEFAULT NULL,
    failure_reason TEXT         DEFAULT NULL,
    extracted_vars JSON         DEFAULT NULL,
    retry_times    INT          DEFAULT 0,
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apirs_run (run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口执行步骤明细表';

-- ========== 自动化定时任务 ==========
CREATE TABLE IF NOT EXISTS api_tasks (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    task_no       VARCHAR(32)  NOT NULL UNIQUE COMMENT 'APIT-2026-0001',
    name          VARCHAR(255) NOT NULL,
    target_type   VARCHAR(16)  NOT NULL DEFAULT 'flow' COMMENT 'case/flow',
    target_ids    JSON         DEFAULT NULL,
    env_config_id BIGINT       DEFAULT NULL,
    trigger_type  VARCHAR(16)  DEFAULT 'manual' COMMENT 'manual/cron',
    cron_expr     VARCHAR(64)  DEFAULT NULL,
    enabled       TINYINT      DEFAULT 1,
    notify        JSON         DEFAULT NULL,
    last_run_at   DATETIME     DEFAULT NULL,
    last_status   VARCHAR(16)  DEFAULT NULL,
    last_run_id   BIGINT       DEFAULT NULL,
    owner         VARCHAR(64)  DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='自动化定时任务表';

-- ========== 接口调试历史 ==========
CREATE TABLE IF NOT EXISTS api_debug_history (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    method        VARCHAR(10)  DEFAULT NULL,
    url           VARCHAR(1024) DEFAULT NULL,
    headers       TEXT         DEFAULT NULL,
    params        TEXT         DEFAULT NULL,
    body          TEXT         DEFAULT NULL,
    body_type     VARCHAR(16)  DEFAULT 'json',
    env_config_id BIGINT       DEFAULT NULL,
    resp_status   INT          DEFAULT NULL,
    resp_time_ms  INT          DEFAULT NULL,
    variables_snapshot JSON    DEFAULT NULL,
    operator      VARCHAR(64)  DEFAULT NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口调试历史表';

-- ========== 接口调试集合文件夹 ==========
CREATE TABLE IF NOT EXISTS api_debug_folders (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    system_name VARCHAR(32)  NOT NULL DEFAULT '',
    name        VARCHAR(128) NOT NULL,
    sort_order  INT          DEFAULT 0,
    creator     VARCHAR(64)  DEFAULT '系统',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY idx_dbg_folder_sys (system_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口调试集合文件夹表';

-- ========== 接口调试集合请求 ==========
CREATE TABLE IF NOT EXISTS api_debug_requests (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    folder_id      BIGINT       DEFAULT NULL,
    system_name    VARCHAR(32)  NOT NULL DEFAULT '',
    name           VARCHAR(255) NOT NULL DEFAULT 'New Request',
    method         VARCHAR(10)  NOT NULL DEFAULT 'GET',
    url            VARCHAR(1024) DEFAULT '',
    headers        JSON         DEFAULT NULL,
    params         JSON         DEFAULT NULL,
    body_type      VARCHAR(16)  DEFAULT 'json',
    body           TEXT         DEFAULT NULL,
    form_data      JSON         DEFAULT NULL,
    file_field     VARCHAR(64)  DEFAULT 'file',
    env_config_id  BIGINT       DEFAULT NULL,
    assert_rules   JSON         DEFAULT NULL,
    extract_rules  JSON         DEFAULT NULL,
    temp_variables JSON         DEFAULT NULL,
    csv_enabled    TINYINT      DEFAULT 0,
    sort_order     INT          DEFAULT 0,
    creator        VARCHAR(64)  DEFAULT '系统',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY idx_dbg_req_folder (folder_id),
    KEY idx_dbg_req_sys (system_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接口调试集合请求表';

-- ========== 股票行情监控表 ==========
CREATE TABLE IF NOT EXISTS stock_watches (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    market      VARCHAR(8)   NOT NULL DEFAULT 'sh' COMMENT '市场:sh/sz/bj',
    code        VARCHAR(16)  NOT NULL COMMENT '股票代码,如600668',
    name        VARCHAR(64)  DEFAULT NULL COMMENT '股票名称',
    sort_order  INT          DEFAULT 0,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_stock_market_code (market, code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='股票行情监控表';

-- ========== 接口自动化种子数据 ==========
INSERT INTO api_cases (case_no, name, system_name, module, priority, status, method, url, headers, params, body_type, body, assert_rules, extract_rules, creator) VALUES
('APIC-2026-0001', '特服-查询销售订单', '特服', '订单来源', 'P0', '已生效', 'GET', '/order/api/order/queryOrderAndDetail',
 '[{"key":"Authorization","value":"Bearer ${token}","enabled":true},{"key":"X-Resource-Code","value":"yhd-crm-orderManage-saleOrder","enabled":true}]',
 '[{"key":"orderNo","value":"${orderNo}","enabled":true}]', 'json', NULL,
 '[{"type":"status","operator":"=","expected":200},{"type":"json","target":"rt_code","operator":"=","expected":0}]',
 '[{"name":"orderNo","path":"data.orderNo"}]', '系统'),
('APIC-2026-0002', '特服-审核销售订单', '特服', '订单来源', 'P0', '已生效', 'POST', '/order/api/order/agree',
 '[{"key":"Authorization","value":"Bearer ${token}","enabled":true},{"key":"X-Resource-Code","value":"yhd-crm-orderManage-saleOrder","enabled":true}]',
 NULL, 'json', '{"orderNo":"${orderNo}"}',
 '[{"type":"status","operator":"=","expected":200},{"type":"json","target":"rt_code","operator":"=","expected":0}]',
 '[]', '系统');

INSERT INTO api_flows (flow_no, name, system_name, module, description, scenario_id, status, fail_strategy, creator) VALUES
('APIF-2026-0001', '特服-销售订单转单与审核', '特服', '订单来源', '查询销售订单并调用审核接口，验证整条链路（对应业务场景库 SC-2026-0004）', 4, '已生效', 'stop', '系统');

INSERT INTO api_flow_steps (flow_id, step_no, api_case_id, name, enabled, loop_count, on_fail, extract_rules) VALUES
(1, 1, 1, '查询销售订单', 1, 1, 'stop', '[{"name":"orderNo","path":"data.orderNo"}]'),
(1, 2, 2, '审核销售订单', 1, 1, 'stop', '[]');

INSERT INTO api_tasks (task_no, name, target_type, target_ids, trigger_type, cron_expr, enabled, owner) VALUES
('APIT-2026-0001', '特服销售订单链路-每日回归', 'flow', '[1]', 'manual', NULL, 1, '系统');

