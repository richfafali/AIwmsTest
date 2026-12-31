# 版本化 schema 与桥接回退（隔离 SQLite 已测，MySQL 待验收）

本说明不是生产执行授权。全路由授权、可信审计、MySQL 最小权限、备份恢复和部署仍未完成，
不能将本分支作为完整安全发布包。运行账号只做 CRUD/版本读取，不获得 DDL；迁移连接不得挂载进应用。
生产域名、网络、账号授权、真实数据和密钥操作必须另获批准。

## 版本与身份

- `0001_baseline` 冻结 25 张模型表（包括列、索引和约束），不引用后续应用模型，不写演示数据或用户。
- `0002_password_storage` 扩容两类数据库密码列到 TEXT，增加敏感变量及密码的加密撤回日志表。
- `0003_access_boundary` 新增 is_active/auth_version 和空 resource_grants；不修改 role、不创建授权，具体限制见 access-boundary.md。
- 生产启动仅读取 `alembic_version`，必须恰有一行且为 `0003_access_boundary`。
  连接错误、缺版本或落后版本在任何 seed/调度前拒绝；不会自动 stamp/upgrade。
- 操作脚本只使用 `MIGRATION_DB_URL` 或 `MIGRATION_DB_URL_FILE`，不读取应用连接作为回退。
  二者双源冲突拒绝；挂载规则同启动配置。推荐只读秘密挂载，不在命令行参数或仓库中写连接串。
  脚本不需要签名密钥/数据密钥；数据重包工具才需要显式密钥配置。

安装哈希锁后，从仓库根目录运行。以下命令仅面向新建隔离库或另获批准的迁移窗口。

```sh
PYTHONPATH=backend python3 scripts/migrate_db.py upgrade
PYTHONPATH=backend python3 scripts/migrate_db.py current
```

`upgrade` 对空库执行完整升级；对无版本的非空库拒绝。不要直接用 Alembic stamp head 绕过检查。
所有输出为事件和结果，不输出 URL、SQL 参数、数据或异常正文。失败返回非零。

## 已有库接管

1. 停止写入、调度和旧进程；由负责人核对环境、数据版本、旧密钥、备份恢复点和允许窗口。
   先完成加密全库备份并在隔离实例恢复验证；`--confirm-backup` 只是操作者声明，不是备份证据。
2. 用迁移身份执行只读结构比对：

   ```sh
   PYTHONPATH=backend python3 scripts/migrate_db.py verify-baseline
   ```

   与冻结基线比较表/列/类型、空值、服务端默认、索引、唯一约束和外键，并单独比较主键。
   额外表/列、不一致或已存在版本表均拒绝接管。此校验不证明触发器、存储过程、字符集、
   数据正确性、GRANT 或备份有效；这些仍须人工清点和隔离 MySQL 实测。
   若旧部署启动曾补列、使用不同 schema 或已建旧撤回日志表，必须先离线审议差异，不能忽略错误。
3. 比对通过且实际备份已验证后，才运行：

   ```sh
   PYTHONPATH=backend python3 scripts/migrate_db.py adopt-baseline --confirm-backup
   PYTHONPATH=backend python3 scripts/migrate_db.py upgrade
   PYTHONPATH=backend python3 scripts/migrate_db.py current
   ```

   接管只 stamp 0001，不授予用户角色或资源范围，不自动改写敏感数据。
4. 验证两列已为 TEXT 后再发布桥接写入代码。按 secret-storage.md 对各目标先 dry-run 再分批重包。
   记录已提交游标、记录数、关联、可读性和每次运行 ID。版本正确不等于数据已加密迁移完毕。

## 失败恢复与回退

迁移必须单实例、停写执行；当前没有分布式迁移锁。MySQL DDL 可能隐式提交，不能宣称整次升级可事务回滚。
0002 每列检查后扩容，已有撤回日志表先比对结构；失败时先检查实际结构及版本，修复原因后重跑 upgrade。
禁止手工把失败版本标成 head。SQLite 已验证升级重试与数据保持，MySQL 中断/并发/锁行为尚未验证。

不提供自动缩列/删除日志表 downgrade，命令会拒绝。扩容和密钥日志属于兼容桥接的一部分，
回滚应用时保留两者与所有读取密钥。数据撤回用原 run ID + target 的加密撤回工具，
后续编辑冲突须人工核对，不得强制覆盖；撤回不等于全库恢复。
若必须退到不能读 v2 的基线程序，应停写并恢复已验证的全库备份，不能把新密文交给旧程序。
真实恢复点/丢失窗口和责任人另获批准，不能承诺未经验证的 RTO/RPO。

## 实际验证边界

自动化测试使用新建临时 SQLite，覆盖空库升级、冻结 schema 比对、漂移拒绝、需备份确认才能接管、
版本门禁、重复升级、数据保留、破坏性回退拒绝，以及 SQLite backup API 恢复版本/合成关联/密文/撤回日志。
它不是 MySQL dump/restore、数据库 GRANT、网络限制、生产备份或恢复演练证据。
MySQL 验收需可运行的隔离实例，检查 CRUD 允许、DDL/GRANT/跨库/审计篡改拒绝，
并真实完成备份恢复、结构版本/记录数/关联/敏感字段可读性核对和耗时记录。

### GitHub Actions 临时 MySQL 验收

推送 `feature/**`、`main` 或创建、更新 PR 时，查看 **Security baseline → mysql-acceptance**。
工作流进入默认分支后也可在 Actions 手动触发。无需配置生产 Secrets 或数据库连接串。
任务在独立 Ubuntu 运行器上启动 MySQL 8.0，仅发布到 `127.0.0.1:13306`。root 仅限容器本机，
使用一次运行专用的非保密初始化值；迁移和业务账号随机生成。不要复用该配置部署应用。

`scripts/mysql_acceptance.py` 先在基线写入合成关联记录，再升级、重试、加密两列；验证业务账号
可执行指定表 CRUD，但不能建表、授权、修改版本或撤回日志、跨库读取。使用容器自带的
`mysqldump` 将备份在内存中恢复到独立空库，核对版本、表清单、关联、密文可读性和撤回日志，
最后验证原库数据撤回。脚本不读取应用连接串，不上传备份；任务结束后服务销毁。
以对应提交的绿色任务和日志为准。此项不验证生产授权、业务审计表、网络隔离或生产灾备。
