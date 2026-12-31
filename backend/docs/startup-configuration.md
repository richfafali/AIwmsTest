# 启动配置（局部整改，禁止据此上线）

显式设置 APP_ENV=development|test|production、DB_URL、SECRET_KEY、CORS_ORIGINS。
SECRET_KEY 由秘密管理流程生成并注入，至少 32 字符且具有足够多样性；不能使用示例值。
CORS_ORIGINS 是非空精确来源 JSON 数组，不接受通配符、路径、用户信息、查询串。
生产只接受 HTTPS 来源和非 root/admin MySQL 账号；此校验不能代替实际 GRANT/网络验证。
生产还要求有效 DATA_KEYRING 与 DATA_ACTIVE_KID，敏感数据配置和兼容迁移见 [secret-storage.md](secret-storage.md)。

DB_URL、SECRET_KEY、DATA_KEYRING、LEGACY_DATA_KEY 支持同名 `_FILE` 秘密挂载。
文件须为常规 UTF-8 文件、非空、最多 64 KiB，去末尾换行；双源冲突、错误编码或读取失败拒绝。
不要将秘密文件放进源码/镜像；挂载只读，访问权限和真实轮换由部署方另行管理。
配置诊断只给字段名和随机 trace_id，不输出值或文件路径。配置加载先于数据库/业务导入。

初始化与调度默认关闭。AUTO_INIT=true 仅允许 development，且只创建空表，不写账号、演示数据或外部任务。
测试和生产拒绝 AUTO_INIT，测试还拒绝调度。生产默认无 Swagger/ReDoc/OpenAPI。
APP_ENV 缺失不会降级到开发。生产启动以只读查询检查 Alembic 版本，缺失、未知或落后版本拒绝启动，
不启动调度。新库/已有库接管见 [schema-migrations.md](schema-migrations.md)；应用不自动迁移或补列。
开发/测试/生产需要独立数据库、卷、账号、密钥；目前代码不保证任意 DB_URL 指向隔离测试库。
关闭调度也不能阻止手动外部任务，不能把它当出站防火墙。

安装与验证从仓库根目录执行：

```sh
python3 -m pip install --require-hashes -r backend/requirements-test.lock
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

锁文件仅在本轮 Linux x86_64/CPython 3.11 验证；其他平台需重新锁定及验收。
测试使用临时合成数据，不能连接真实环境。生产配置正例通过网络阻断测试验证零自动初始化。

API 错误使用真实 HTTP 状态、集中业务码、安全 message、data=null、服务端 trace_id，
响应头 X-Trace-ID；不信任客户端追踪号。前端适配 JSON/blob 错误。
只有新错误边界日志使用固定字段，原业务日志、成功响应、执行报告尚未全量脱敏。
流式响应开始后的异常无法改状态，客户端须检查完整性。

OMS 两类 ESB OnlineToken 从对应环境的 esb_online_token_031 / esb_online_token_046 敏感变量供给。
真实凭据轮换、真实数据迁移、权限调整、网络变更、恢复和上线均须另获授权。
此分支仍缺全量权限、审计、MySQL 迁移/恢复实测和完整部署验收，不可作为安全发布包。
代码退回基线会恢复不安全默认值，不是已验证的安全回滚。
