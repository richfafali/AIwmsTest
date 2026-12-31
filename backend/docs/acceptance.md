# 安全整改第 5 轮：局部进展，全量验收未完成

工作项 issue-1798676596742920878；基线 main c82fb46；分支 feature/requirement-1-20261231-0023。
保留本地 40d4caa、2551d44，未 reset/clean。最新远端 main 未变；为历史核对先检查 shallow=true，
已执行 fetch --unshallow origin，随后确认两个提交仍为祖先。未推送、创建 PR、合并或操作生产。

本轮补充：启用模块 SQL scope 过滤/父子校验/混合批量拒绝；范围与角色前端同步；
负责人独立元数据 DTO；事务内可信审计；52 项显式启用动作/158 项全入口清单；TLS 模板及本机合成验收。
迁移 head=0005_resource_scopes，旧角色、授权和业务 scope 映射均不自动改变。完整边界见 access-boundary.md。

## 本轮真实证据

所有 DB/账号/密钥/数据均为合成或临时 SQLite；业务测试子进程阻断 socket，TLS 仅 loopback stub。
复用交接 /tmp/aiwms-round3-locked 和既有 node_modules，不声称本轮洁净重装依赖。
代码提交 SHA 及逐项追踪以工作区根 implementation.md 为准；本表证据对应本轮最终本地代码。

| 命令/检查 | 实际结果 | evidence/ 文件及限制 |
| --- | --- | --- |
| PYTHONPATH=/tmp/aiwms-round3-locked:backend python3 -m unittest discover -s backend/tests -v | 45 项 OK，退出 0 | round5-backend-tests.txt；SQLite 不代 MySQL |
| npm run test:security | 5 项通过，退出 0 | round5-frontend-tests.txt；非浏览器 E2E |
| npm run build | 退出 0 | round5-frontend-build.txt；保留 chunk/动态导入警告 |
| tls_acceptance.py --tls-only + 临时 nginx | 退出 0，TLS/入口正反例通过；UID 未验证 | round5-tls-tests.txt，tls-deployment.md |
| check_secrets.py（既有 detect-secrets 环境） | 0 候选，退出 0 | round5-secrets.txt；当前源码树，排除 dist/历史 |
| pip_audit --path /tmp/aiwms-round3-locked | 无已知公告，退出 0 | round5-python-audit.json；非全部维护/EOL 核对 |
| npm audit --audit-level=moderate --json | 退出 0 | round5-npm-audit.json；同上 |
| compileall、git diff --check | 退出 0 | 本地语法/空白自查，不是独立评审 |
| PyYAML 6.0.3 解析工作流及 4 个 Compose | 通过 | round5-environment.txt；不等于引擎验收 |
| Docker Compose config（合成参数） | 125，缺 Compose 插件 | round5-compose.txt；没有 build/up |
| docker daemon、setuid/chown | 不可用/权限不足 | 非 root 容器及 MySQL 未运行，不计通过 |

round5-backend-attempt1.txt 保留本轮初次失败：延迟 include 路由只暴露相对 path，导致审计动作解析拒绝；
以及新增表后测试计数未更新。已用有效 OpenAPI 模板解析并修正 schema 计数，未削弱业务断言。
后续 scope 夹具只为新建合成库显式创建成员，并保留原角色/功能断言。round5-scope-attempt1.txt、
round5-scope-targeted.txt 是过程记录；最终准据为 round5-backend-tests.txt。

## 逐项判定

| ID | 状态 | 仍未完成/未验证及下一步 |
| --- | --- | --- |
| P0-01 | 局部通过 | 当前源码扫描通过；历史/全部构建产物/日志清点与真实轮换未完成，真实轮换另批 |
| P0-02 | 合成 SQLite 通过 | 保留旧读/认证加密/迁移轮换撤回测试；真实数据/旧密钥/备份未提供，MySQL 未运行 |
| P0-03 | 合成 SQLite 通过 | 0004/0005 空表、NULL 映射、重试/漂移和禁止破坏性回退测试通过；MySQL DDL 待 CI |
| P0-04 | 未验证 | MySQL 脚本新增审计 SELECT/INSERT 成功、UPDATE/DELETE 拒绝及恢复检查，未实际运行；完整应用账号/内网正反例仍缺 |
| P0-05 | 局部通过 | 本机 TLS、伪造头、Host/SNI、文档和 CORS 正反例通过；应用镜像/容器 UID/挂载/内网未验收 |
| P1-01 | 局部通过 | 两端公告审计无已知发现；所有传递依赖/工具/镜像维护与 EOL、摘要核对未闭环 |
| P1-02 | 部分实现，未全量通过 | 启用模块 SQL 范围与父子/批量已测，元数据与主要按钮同步；用户/授权管理、批准映射工具、全部隔离模块仍缺，尚非逐路由四角色允许矩阵 |
| P1-03 | 局部通过 | 停用/过期/篡改/版本和成员撤回、禁用 scope 通过；后台可信主体/逐步骤重授权、账号管理流程未完成 |
| P1-04 | 未完成 | 错误边界/trace 与新审计/元数据白名单通过；成功响应、快照、报告、Excel、历史自由日志的全路径秘密/PII 脱敏仍缺 |
| P1-05 | 部分实现 | 同事务审计/写入失败业务回滚/导出/登录/范围查询已测；系统登录审计入口、拒绝/失败业务/离线/后台覆盖、保留和真实 DB 不可篡改仍缺 |
| P2-CI | 未远端验证 | 新增 TLS job、保留 MySQL 与原检查；未经新的推送批准，不触发 Actions |
| P2-功能/恢复 | 局部通过 | 原登录/用例/手工执行/报告/Excel 回归保留；后台取消/调度重启、所有外部 stub、浏览器 E2E、MySQL 恢复未验证 |
| 独立评审/PR | 未完成 | 自查不代独立评审；无可审阅远端 PR，不虚构链接 |
| 生产事项 | 未执行 | 真实密钥、线上网络/用户授权、真实恢复和上线均须另批 |

旧报告的“OAuth 缺 workflow scope”仅为历史。用户已确认当前凭证有 workflow/push 权限、Actions 已启用；
本轮遵守上一轮推送审批超时后的禁止重试，不验证或绕过凭证，不推送。凭证不再被作为当前失败理由。
未完成的工程项不能用人工批准或 SQLite/TLS 局部成功替代。当前不满足 pass，仍禁止发布。

后续由实施负责人完成上述代码缺口；业务/系统负责人批准真实角色/范围映射；运维/安全负责人批准生产项；
独立评审人另行审阅，不虚构身份或签字。推进顺序：完成本地缺口与隔离回归→独立评审→另获推送批准→
只推整改分支→据真实 Actions/MySQL run 记录验收→创建面向 main 的 PR，禁止直接合并。
