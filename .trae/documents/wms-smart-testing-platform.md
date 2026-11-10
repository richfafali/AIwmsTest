# WMS 智测平台系统 - 实施方案

## Context（背景）

用户需要在空目录 `d:\IdeaProjects\AIProjects\AIwmsTest` 中从零搭建一个 WMS（仓储管理系统）相关的智测平台系统。该系统用于管理 WMS 业务（入库/出库/盘点/调拨/库存）的测试用例、业务场景、测试执行与报告，并通过数据看板可视化测试进度与质量。要求前后端分离、支持本地部署浏览、Windows 上一键启动。

技术栈（已与用户确认）：
- 后端：Python + FastAPI + SQLAlchemy ORM
- 前端：Vue 3 + Element Plus + Vite + Pinia + Vue Router + ECharts
- 数据库：MySQL 8.0（通过 docker-compose 本地部署，init.sql 初始化）

## 项目目录结构

根目录 `d:\IdeaProjects\AIProjects\AIwmsTest\`：

```
backend/                        # FastAPI 后端
  app/
    __init__.py
    main.py                     # 入口: app、CORS、路由聚合、/api/health
    config.py                   # Settings 读 .env (DB_URL, CORS_ORIGINS)
    database.py                 # engine/SessionLocal/Base
    deps.py                     # get_db() 依赖
    core/enums.py               # 枚举: Priority/WmsModule/ExecStatus 等
    models/                     # ORM: test_case/scenario/test_plan/execution/defect
    schemas/                    # Pydantic: common(统一响应/分页) + 各模块
    crud/                       # 数据访问层
    services/                   # 业务编排: report_service/import_export_service/dashboard_service
    api/                        # 路由: test_cases/scenarios/test_plans/executions/reports/dashboard
  requirements.txt
  .env.example
frontend/                       # Vue 3 前端
  src/
    main.js, App.vue
    router/index.js             # 路由表 + 菜单元信息
    stores/                     # Pinia
    api/                        # axios 封装 (http.js + 各模块)
    views/
      layout/ (MainLayout.vue, Sidebar.vue)
      dashboard/DashboardView.vue
      cases/ (CaseListView, CaseFormView)
      scenarios/ (ScenarioListView, ScenarioFormView)
      plans/ (PlanListView, PlanDetailView)
      executions/ExecutionView.vue
      reports/ReportView.vue
    components/
      charts/ (KpiCards, ProgressChart, PassRateTrendChart, ModuleCoverageChart, DefectTrendChart, PriorityPieChart)
      common/ (StepEditor.vue, PageTable.vue)
    assets/styles.css
  vite.config.js                # proxy /api -> http://localhost:8000
  package.json
deploy/                         # 部署
  docker-compose.yml            # MySQL 8.0 容器
  init.sql                      # 建库 + 建表 DDL + 种子数据
  start.bat                     # Windows 一键启动
  stop.bat                      # 一键停止
```

## 数据库 Schema 设计 (MySQL wms_test)

字符集 utf8mb4，引擎 InnoDB，所有表带 created_at/updated_at。共 8 张表：

- **test_cases**：用例主表。case_no(唯一)、title、wms_module(入库/出库/盘点/调拨/库存)、sub_module、case_type(功能/接口/性能)、priority(P0-P3)、pre_condition、expected_result、status(草稿/评审中/已发布/废弃)、tags(JSON)、creator
- **test_steps**：用例步骤。case_id(FK CASCADE)、step_no、action、expected、test_data
- **scenarios**：业务场景。scenario_no、name、wms_module、description、scenario_type(正向/异常/边界)、difficulty、estimated_duration
- **scenario_steps**：场景步骤。scenario_id(FK CASCADE)、step_no、case_id(可选关联, FK SET NULL)、action、expected
- **test_plans**：测试计划。plan_no、name、wms_module、version、status(待执行/执行中/已完成/已挂起)、start_date、end_date、owner
- **test_plan_cases**：计划-用例多对多。plan_id+case_id 联合唯一、assigned_to。关联时自动插入未执行执行记录
- **test_executions**：执行记录。plan_id、case_id、executor、execution_status(未执行/通过/失败/阻塞/跳过)、actual_result、executed_at、duration、remark
- **defects**：缺陷。defect_no、execution_id、case_id、title、severity(致命/严重/一般/轻微)、status(新建/处理中/已修复/已验证/已关闭/已拒绝)、reporter、assignee

关键索引：test_cases(wms_module, priority, status)、test_executions(plan_id, case_id, execution_status)、defects(status, severity)。init.sql 同时插入少量 WMS 种子用例与示例场景，首启即有数据可看。建表以 init.sql 为唯一真源，后端不调用 create_all。

## 后端 API 设计 (前缀 /api，统一响应 {code,message,data})

- **/api/health**：健康检查
- **测试用例 /api/test-cases**：GET 列表分页筛选(wms_module/priority/status/keyword) | POST 创建(含steps) | GET/PUT/DELETE {id} | GET /export(xlsx/csv/json) | POST /import(multipart xlsx)
- **业务场景 /api/scenarios**：GET 列表 | POST 创建(含steps) | GET/PUT/DELETE {id} | GET {id}/preview-cases
- **测试计划 /api/test-plans**：GET 列表 | POST 创建 | GET/PUT/DELETE {id} | POST {id}/cases 批量关联 | DELETE {id}/cases/{case_id} | POST {id}/start
- **测试执行 /api/executions**：GET 列表(plan_id/status/executor) | GET/PUT {id}(更新结果,失败可带缺陷) | POST /batch-update | POST {id}/defects
- **缺陷 /api/defects**：GET 列表 | PUT {id}
- **报告 /api/reports**：GET /plan/{plan_id}(聚合:总数/通过/失败/通过率/缺陷/按模块分组) | GET /plan/{plan_id}/export(xlsx)
- **看板 /api/dashboard**：GET /overview | /execution-progress | /pass-rate-trend?days=30 | /module-coverage | /defect-trend?days=30 | /priority-distribution

## 前端页面/路由

| 路由 | 页面 | 菜单 |
|---|---|---|
| /dashboard | DashboardView | 数据看板 |
| /cases, /cases/new, /cases/:id/edit | CaseList/CaseForm | 用例管理 |
| /scenarios, /scenarios/new, /scenarios/:id/edit | ScenarioList/ScenarioForm | 业务场景库 |
| /plans, /plans/:id | PlanList/PlanDetail | 测试计划 |
| /executions/:planId | ExecutionView | (从计划详情进入) |
| /reports/:planId | ReportView | (从计划详情进入) |

关键组件：MainLayout(三段式布局+侧边栏)、StepEditor(用例/场景复用的步骤增删行)、PageTable(分页表格封装)。Element Plus 表格沿用 fit=true、列居中、显式列宽约定。

## 看板图表 (ECharts)

KpiCards(总用例/计划/执行数、整体通过率、待处理缺陷)、ProgressChart(环形-执行进度)、PassRateTrendChart(折线-近30天通过率)、ModuleCoverageChart(分组柱状-模块用例数vs已执行数+通过率折线)、DefectTrendChart(堆叠折线-新增/修复/关闭)、PriorityPieChart(饼图-P0~P3分布)。图表组件 onMounted 初始化 + watch setOption + beforeUnmount dispose。

## 本地部署策略 (Windows 一键启动)

- **MySQL**：deploy/docker-compose.yml 用 mysql:8.0 镜像，端口 3307:3306（避开本地 MySQL 冲突），root 密码 root，库 wms_test，挂载 init.sql 到 /docker-entrypoint-initdb.d/ 首启自动建表，mysql-data 卷持久化。
- **后端**：venv + pip install -r requirements.txt + 配置 .env(DB_URL=mysql+pymysql://root:root@127.0.0.1:3307/wms_test, CORS_ORIGINS=["http://localhost:5173"]) + uvicorn app.main:app --reload --port 8000。Swagger 文档 http://localhost:8000/docs。
- **前端**：npm install + vite.config.js proxy /api -> http://localhost:8000 + npm run dev -> http://localhost:5173。
- **CORS**：CORSMiddleware allow_origins 读 .env，allow_credentials=True。
- **一键脚本**：deploy/start.bat 自动起 MySQL→等健康→建 venv→起后端→起前端→打开浏览器；deploy/stop.bat 停止全部。

## 实施顺序

1. **阶段0 脚手架**：目录结构 + docker-compose/init.sql + backend 骨架(config/database/main/health/requirements) + frontend 脚手架(装依赖/vite代理/main/MainLayout/路由骨架/http.js)。验证三服务起来、前后端联通。
2. **阶段1 测试用例管理**：test_case 模型/schema/crud/api + StepEditor + CaseList/CaseForm + 导入导出。
3. **阶段2 业务场景库**：scenario 模型/schema/crud/api + ScenarioList/ScenarioForm(复用StepEditor)。
4. **阶段3 测试执行与报告**：test_plan/execution/defect 模型/schema/crud + test_plans/executions/defects/reports API + report_service + PlanList/PlanDetail/Execution/Report 页面。
5. **阶段4 数据看板**：dashboard_service + dashboard API + 5 图表组件 + KpiCards + DashboardView 布局。
6. **阶段5 收尾**：start.bat/stop.bat + 端到端联调 + 种子数据验收。

依赖：阶段0→1；阶段1→2/3；阶段3→4。

## 关键文件（待创建）

- `deploy/init.sql` — MySQL 建表 DDL 与种子数据，数据模型基线
- `backend/app/main.py` — FastAPI 入口、CORS、路由聚合、健康检查
- `backend/app/database.py` — SQLAlchemy engine/SessionLocal/Base
- `frontend/vite.config.js` — 前端代理 /api→后端
- `deploy/start.bat` — Windows 一键启动
- 辅助：backend/app/models/*（ORM 须与 init.sql 严格一致）、frontend/src/router/index.js、frontend/src/api/http.js、backend/app/services/dashboard_service.py

## 验证步骤

1. `docker compose up -d` 起库→healthy→确认 8 张表 + 种子数据
2. `curl http://localhost:8000/api/health` 返回 ok；/docs 见全部接口
3. 打开 http://localhost:5173 看板加载无跨域报错
4. 用例闭环：新增(含步骤)→列表→编辑→导出 xlsx→删除→重新导入
5. 场景闭环：新建场景→关联用例为步骤→详情预览
6. 执行闭环：建计划→关联用例→启动→执行标记通过/失败(录缺陷)→查看报告→导出
7. 看板联动：执行数据后刷新，5 图表数据与报告一致
8. 一键启停：关停→运行 start.bat→自动拉起三服务→浏览器打开看板
9. 重置：`docker compose down -v`→重新 start.bat→init.sql 重建+种子回归
