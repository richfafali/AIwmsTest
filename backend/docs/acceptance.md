# 安全基线整改中间交付：验收未完成

工作项 `issue-1798676596742920878`；基线 main `c82fb46`；分支
`feature/requirement-1-20261231-0023`。本报告不是发布批准，不得合入或部署生产。

## 当前实现与本地证据

保留交接全部改动，包含 security.yml、mysql_acceptance.py 和迁移文档；
本轮新增默认拒绝请求边界、四角色资格判断、精确 path 授权、is_active/auth_version，
关闭公共注册、隔离无可信主体的外部/后台执行和旧日志接口；增加前端能力导航与报告入口，
移除默认账号提示，提供非 root 应用模板。没有读取真实用户、回填角色/授权或操作真实数据库。

本地 Linux/Python 3.11 的哈希锁依赖目录运行以下检查：

| 检查 | 实际结果 | 证据（evidence/ 下） |
| --- | --- | --- |
| `PYTHONPATH=/tmp/aiwms-round3-locked:backend python3 -m unittest discover -s backend/tests -v` | 39 项通过，退出 0 | round4-backend-tests.txt |
| `npm run test:security`（frontend） | 3 项通过，退出 0 | round4-frontend-tests.txt |
| `npm run build`（frontend） | 通过，退出 0；保留 chunk/动态导入警告 | round4-frontend-build.txt |
| `scripts/check_secrets.py`（现有 detect-secrets 工具环境） | 当前树 0 候选，退出 0；不含历史及所有生成物 | round4-secrets.txt |
| `python3 -m compileall -q backend/app backend/tests scripts` | 退出 0 | 本轮命令记录 |
| `git diff --check` | 退出 0 | 本轮命令记录 |
| PyYAML 解析工作流与三个 Compose | 通过；不是 Docker/Actions 执行 | 本轮命令记录 |

`round4-backend-attempt1.txt` 保留本轮中间失败记录（当时一个功能测试漏配合成资源授权，
且导入 TestCase 类导致重复收集）；已修正夹具、按模块导入，并保留完整功能断言。
新增权限测试覆盖有效 OpenAPI 的 154 个 method/path 条目中所有非公开认证路径的匿名拒绝，
以及四角色典型允许/拒绝、未授权 ID、导入导出、停用、令牌过期/篡改、角色/授权撤回和会话版本。
真实报告查看和下载包含 viewer 允许路径，后台隔离不计为后台业务验收通过。

## 逐项判定与未完成原因

| 项目 | 状态 | 剩余工作 |
| --- | --- | --- |
| P0-01 | 局部通过 | 真实历史秘密/构建产物/日志的完整清点和生产出站配置仍缺 |
| P0-02 | 合成 SQLite 通过，真实/MySQL 待验收 | 保留认证加密、旧读桥接、列扩展、分批重包/轮换/撤回；真实密钥/数据/备份操作未授权未执行 |
| P0-03 | SQLite 配置/版本迁移通过，MySQL 待验收 | 新 head 为 0003，生产不自动 DDL/seed；MySQL 证据以实际 Actions 为准 |
| P0-04 | 未完成 | MySQL 权限/恢复脚本存在，需实际运行；完整账号/内网正反例和审计只追加权限仍缺 |
| P0-05 | 部分通过 | CORS/文档关闭通过；HTTPS/代理/TLS 模板和实测未完成，非 root 模板未运行 |
| P1-01 | 局部通过 | 锁文件和历史公告扫描保留；全部维护/EOL、工具及镜像依赖锁定与核对仍缺 |
| P1-02 | 未完成 | access-boundary.md 明确 exact-path 临时授权不替代 scope SQL 过滤/父子批量校验；负责人环境允许路径、用户管理和全部按钮仍缺 |
| P1-03 | 部分通过 | 请求停用/角色/授权/版本实时检查通过；持久后台主体、逐步重授权、账号管理 API 尚缺，任务隔离 |
| P1-04 | 未完成 | 错误边界/trace 已测；成功响应、所有自由日志、报告及快照的全路径秘密/PII 脱敏仍缺 |
| P1-05 | 未完成 | 旧客户端日志不能写/删，但独立可信审计存储、同事务关键操作审计和限权查询仍缺 |
| P2-CI | 未远端运行 | 推送被 GitHub 拒绝：OAuth 缺 workflow scope，实际 runs=[]；无分支保护变更 |
| P2-功能/恢复 | 部分通过 | 登录/用例/手工执行/报告/Excel/合成密文及 SQLite 恢复通过；调度、后台取消、浏览器 E2E、全部外部 stub 和 MySQL 实测仍缺 |
| 独立评审 | 未完成 | 自查不是非实现者评审；需独立评审及问题关闭记录 |
| PR | 未创建 | OAuth 缺 workflow scope 导致分支未发布；不删除工作流绕过，不伪造 PR 链接 |
| 生产事项 | 未执行 | 真实轮换、线上网络/授权、生产恢复和上线均需另获授权 |

本轮代码提交为 `40d4caa`；交付操作证据见 evidence/round4-delivery.txt。
根目录 implementation.md 为最新交付记录。后续远端运行编号、提交 SHA 和 PR 链接
在交付记录中如实填写；不得将本地 SQLite 成功或 YAML 可解析替代 MySQL/部署验收。
完整范围权限、可信审计、全路径脱敏等是明确未完成实现，不能以待人工审批代替修复。
