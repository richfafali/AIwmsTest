# 部分整改交接：禁止生产部署

本分支已实现认证加密桥接和版本化迁移（隔离 SQLite 已测）；完整资源权限、可信审计、HTTPS、容器运行和 MySQL 恢复验收仍待完成。
当前 Compose 仅为数据库配置改进，**不是完整生产部署方案**。旧 Windows 一键脚本也未完成新版配置适配，不能用于发布。

数据库基线取消公开端口和默认密码，使用 `MYSQL_ROOT_PASSWORD_FILE` 指向仓库外的受保护文件，
并显式设置 `MYSQL_DATABASE`。Compose 将该文件只读挂载给 MySQL；应用不得使用 root 身份。
迁移/运行/备份账号的具体 GRANT 和内网连通测试尚未实现，不要把启动成功当成最小权限验证。
可选 `docker-compose.application.yml` 提供内部 database 网络上的应用模板；迁移命令见 backend/docs/schema-migrations.md。
开发确需本机端口时，显式叠加 `docker-compose.development.yml`（仅绑定 127.0.0.1）。
开发、测试和生产必须使用不同 Compose project、数据库、卷、账号和密钥；不得将现有数据目录作为测试夹具。

基线移除了 init.sql 的自动挂载；该旧文件仍含演示数据且不是版本化迁移，不应在已有库或生产执行。
原 bind mount `./mysql-data` 改成项目命名卷：**不得直接在已有部署执行 up**，否则会看到一个空的新卷。
必须先识别实际旧卷、备份并在隔离实例完成恢复及一致性核对，再由运维批准显式的数据卷切换。
本节点没有移动、删除或恢复任何真实数据库文件。

配置文件语法仅通过 PyYAML 静态解析；环境无 Docker daemon 和 Compose 插件，未验证插值、启动、网络或运行身份。
MySQL 基础镜像目前仍是 8.0 标签，维护状态与固定镜像摘要尚待评审，不宣称完成镜像供应链整改。

## 回退与恢复边界

本次没有迁移真实数据或修改真实授权；合成认证加密桥接、轮换和撤回已本地测试，见 backend/docs/secret-storage.md。
不要轮换旧数据密钥，不要把删除密钥/恢复旧固定秘密当作回滚。
代码回退会重新引入旧不安全默认值，不能作为安全上线方案；失败时保持生产发布阻断。
依赖升级与错误契约必须前后端同批验证，原锁文件版本存在已知公告，不应以回退依赖来解除安全门禁。
数据库恢复必须使用经批准、隔离验证过的备份；本次未完成该演练，不提供未经验证的恢复命令。

## 本地检查与 CI

Linux x86_64、Python 3.11 使用：

```sh
python3 -m pip install --require-hashes -r backend/requirements-test.lock
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
python3 -m pip install pip-audit==2.10.1 detect-secrets==1.5.0
python3 -m pip_audit --progress-spinner off
python3 scripts/check_secrets.py
cd frontend
npm ci --ignore-scripts
npm run build
npm audit --audit-level=moderate
```

Python 锁文件由以下命令生成，包含当前平台所选 wheel 的 SHA-256；不保证其他平台可重装：

```sh
python3 scripts/lock_python.py backend/requirements.txt backend/requirements.lock
python3 scripts/lock_python.py backend/requirements-test.txt backend/requirements-test.lock
```

工具本身传递依赖尚未锁定。CI 固定 action 提交、Python 与 Node 版本，失败不忽略；
但工作流尚未在远端执行，分支保护必需状态需要管理员配置，不能只靠 YAML 声称已阻止合并。
CI 已增加临时 MySQL/恢复与部分权限测试，实际运行状态以本轮报告为准；浏览器 E2E、完整权限矩阵、历史秘密检查仍缺，不构成完整 P2 验收。
秘密扫描只输出位置和类型、不联网验证候选；逐行允许项仅为合成测试值与 UI 标签，未整体豁免测试目录。
扫描 0 候选不等于无秘密：真实历史秘密和所有生成产物仍需单独清点，扫描器不能证明其不存在。
依赖清单见 backend/docs/evidence/dependency-inventory.json；维护/EOL 审核仍标 pending，公告扫描不能替代它。


## 非 root 应用模板（未运行验证）

`backend.Dockerfile` 使用 UID/GID 10001；可选应用 Compose 禁 root、只读根、去 capabilities、
no-new-privileges、无对外端口，仅通过内部数据库网络访问 MySQL。uvicorn 禁用代理头信任与 access log，
避免访问日志记录带敏感 query 的 URL。外部 TLS 入口、证书、HTTPS 跳转、可信来源网络尚未提供/验收，
禁止直接公开 8181 或用该模板代替完整生产部署。

先在仓库外准备仅非 root 运行身份可读的 runtime DB URL、签名密钥和 keyring 文件；
Compose 本地 secrets 的 uid/gid/mode 行为依平台而异，不能只声明模式就当成权限已生效。
迁移身份不挂载给应用。另行安装迁移工具并在受批准的离线窗口升级到 0003；应用不执行 DDL。

使用 `docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.application.yml config --quiet`
检查插值，再由隔离环境执行 build/up、UID/只读根/secret 可读性/健康检查/业务回归。
本轮 Docker daemon 不可用，未执行镜像构建或容器验证；基础镜像未锁 digest，维护状态待核对。
已有数据卷切换、真实用户范围映射、真实凭据轮换及上线仍需分别批准。
