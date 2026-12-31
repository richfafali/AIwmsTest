# 请求与资源范围边界：仍禁止生产发布

角色为 admin / test_lead / tester / viewer。未知角色拒绝登录和业务请求，公共注册关闭。
旧 role 不变，没有创建真实用户、成员资格或授权。每次请求重查 active、auth_version、当前角色及成员资格。

| 动作族 | admin | test_lead | tester | viewer |
| --- | --- | --- | --- | --- |
| 用例/场景/计划/手工执行/缺陷/看板 | 角色允许 | 角色允许 | 角色允许 | 拒绝 |
| 环境元数据独立接口 | 角色允许 | 角色允许 | 拒绝 | 拒绝 |
| 敏感配置、变量、数据库配置 | 角色允许 | 拒绝 | 拒绝 | 拒绝 |
| 报告 GET/Excel 下载 | 角色允许 | 角色允许 | 角色允许 | 角色允许 |
| 独立可信审计 GET | 角色允许 | 角色允许 | 拒绝 | 拒绝 |
| 旧日志读/写/删、外部连接测试 | 拒绝 | 拒绝 | 拒绝 | 拒绝 |
| API 自动化、定时调度、WMS/OMS、股票、压测 | 隔离 | 隔离 | 隔离 | 隔离 |

“角色允许”还需同时通过 approved_routes.json 的动作登记、当前有效 scope 成员资格和 exact method/path grant。
管理员不绕过范围。新路由不继承组权限。有效 OpenAPI 的 158 个 method/path 与 access-matrix.json 由回归比对。
定时任务管理目标上限为管理员/负责人，但当前全部调度仍隔离，不算负责人管理或触发允许路径通过。

## 范围与关联

X-Scope-ID 仅选择范围，服务端核对当前 ScopeMembership 与 Scope.is_active。read 不能写，write 也受角色和动作授权限制。
0005 创建空 scopes/scope_memberships，旧业务 scope_id 保持 NULL；NULL 不表示全局，旧 grant 不使未映射资源可见。
真实映射须负责人批准；没有按 owner/creator 文本自动回填。离线批准映射工具尚未实现。

请求 Session 在 SQL 中对查询、count、聚合、分页和 ORM 批量更新/删除加范围条件，
覆盖 TestCase/TestStep、Scenario/ScenarioStep、TestPlan/TestPlanCase、TestExecution、Defect、
EnvConfig/EnvVariable/EnvDbConfig、AuditEvent。子项同时约束父链；嵌套环境路径先检查父环境。
新写自动绑定已授权范围，拒绝改属范围、跨范围引用；混入不可见执行 ID 的批量更新整体拒绝。
NULL/0 环境全局变量仍只属于选定 scope，不跨范围。报告还需独立查看/下载 grant，viewer 不获得相关业务入口。

请求 Session 禁止原始非 ORM 语句。编号生成是固定例外：连接查询仅取全库 max(id) 标量，
保留原编号格式，不读取或返回其他范围业务行；原有并发编号竞争未在本轮改变。
离线迁移和合成夹具无请求上下文，不受事件过滤，不能当对外数据访问层。
未来后台和原始 SQL 路径必须单独复核；现有后台仍关闭，没有借此绕过权限。

## 元数据与审计

GET/POST /env-configs/metadata 和 PUT /env-configs/{id}/metadata 使用 extra=forbid DTO，
不接收 db_*、base_url、remark、变量。查询只投影元数据列，不解密密码；新增是无凭据环境壳。
敏感配置仍由管理员处理。元数据删除、完整环境生命周期管理未全部实现。

audit_events 仅保存主体 ID、scope、注册路由模板、资源 ID、事务结果、服务端 trace_id 和时间。
请求提交与审计同事务，审计失败则业务回滚；导出在释放文件前持久化审计，审计查询也记录访问。
“committed”表示该请求事务已提交，不保证文件已被客户端完整接收。登录成败不保存用户名或输入值。
登录审计 scope=NULL，当前项目范围查询不可见；管理员系统审计入口仍待实现，不能令 NULL 全员可见。
旧 OperationLog 不被导入可信表，旧客户端接口继续拒绝。ORM 更新/删除审计被拒；数据库必须额外只授 SELECT/INSERT。
尚缺拒绝/失败业务、离线和后台的完整持久审计，以及批准的保留/清理机制，不能称全路径审计通过。

## 前端与发布门禁

/auth/me 返回当前 scopes/能力，前端刷新并选择既有范围、附请求头；切换范围返回权限页、清理所选环境。
启用页面主要创建、编辑、删除、执行、导入/导出按钮检查 exact capability，read 成员隐藏写按钮。
前端仅用于体验；浏览器 E2E 尚未执行，不能替代服务端验证。

仍需带批准预览的用户/角色/停用/成员和资源授权管理、真实映射审批、隔离模块范围改造、
后台可信主体与逐步骤重授权、成功响应/报告/Excel/历史日志的全路径脱敏、完整审计覆盖、
MySQL/容器权限与恢复验收、独立评审和 PR。本分支仍禁止发布。
