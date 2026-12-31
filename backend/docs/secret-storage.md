# 敏感变量存储与离线迁移（局部实现，禁止直接上线）

本实现覆盖 `env_variables` 的敏感变量、`env_configs.db_password` 和
`env_db_configs.db_password`；尚未覆盖请求模板、执行快照或报告。
全量权限、可信审计、MySQL 迁移和生产恢复验收仍是发布阻断项。

## 配置与兼容

安装使用 `python3 -m pip install --require-hashes -r backend/requirements.lock`。
生产还必须注入 `DATA_KEYRING` 或 `DATA_KEYRING_FILE`（JSON 对象，kid 到 Fernet key），
以及 `DATA_ACTIVE_KID`。kid 仅允许 1–64 个字母、数字、下划线或短横线。
用 `cryptography.fernet.Fernet.generate_key()` 在秘密管理流程中生成各数据密钥，
不要将生成结果放进源码、终端记录、构建参数或工单。与 `SECRET_KEY` 分别生成和管理。
开发/测试无密钥环可启动，但敏感变量及非空数据库密码读写都会拒绝；不会生成临时存储密钥。

新写入格式为 `enc:v2:<kid>:<Fernet token>`，token 内同时认证 kid 和值。
活动 kid 用于写入，其余 kid 只用于读取。错误密钥、缺失 kid、损坏或未知格式均失败，
不把失败结果当明文。空字符串也以认证格式保存。

旧 `enc:` 格式通过只读适配器兼容，必须另注入 `LEGACY_DATA_KEY` 或其 `_FILE`。
不再读取内置默认值或隐式复用当前签名密钥。旧部署使用什么密钥必须由数据负责人经安全渠道确认；
即便曾使用默认值，也必须显式安全供给，报告不记录它。缺旧密钥时旧记录保持原样且读取失败，
不得自动覆盖。部署桥接代码前必须供给并验证该配置，否则既有业务可能不可用。
旧格式无完整性保护，**成功 UTF-8 解码不能证明旧密钥正确或数据未损坏**；
必须先用可信合成/授权样本核对原值，不能承诺自动识别所有错误旧密钥。

API/内部 upsert 对 token/password/secret/authorization/cookie/api-key 等键强制敏感分类；
已是敏感变量不能通过改类型或内部默认参数降为明文。列表按分类脱敏，包括尚未迁移的明文旧记录。
此分类不代替业务字段清单复核，任意自定义键需显式 `var_type=secret`。
`******` 更新表示保留，新建敏感变量不能把遮罩当密码。尚无显式清除操作。

## 合成环境或另获授权后的迁移

下列步骤不是生产执行授权。本轮只对临时 SQLite 合成数据执行过；MySQL 锁、权限、
DDL/备份恢复仍未验证。必须停掉旧写入进程，先做已验证的加密全库备份及一致性检查。
下面命令从仓库根目录运行；应用配置和所有密钥只通过秘密注入，不用 CLI 参数。
离线工具另外要求 `MIGRATION_DB_URL` 或 `MIGRATION_DB_URL_FILE`（互斥），
不回退使用应用 DB_URL。迁移连接只授予必要数据和撤回日志权限，DDL 阶段另用建表身份。

1. 先用桥接版读取可信旧样本，核对所有旧密钥；确认敏感键清单与明文接纳范围。
2. 先按 [schema-migrations.md](schema-migrations.md) 接管/升级 schema，
   版本迁移会扩容密码列并创建两类加密撤回日志表，应用启动不执行 DDL。
   旧变量独立工具仍保留以下命令，仅供未采用版本迁移的隔离测试，不可绕过已有库接管：

   ```sh
   PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-run --create-journal --apply
   ```

   不要先在未接管的业务库创建额外表再盲目 stamp；基线校验会拒绝不一致 schema。
3. 默认仅 dry-run，一个命令只处理一个批次，报告只含运行 ID、扫描/变更数和 next_id：

   ```sh
   PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-run --batch-size 100
   ```

   有审议通过的明文旧敏感变量时才加 `--allow-plaintext`。这不会允许损坏的 `enc:` 被当明文。
4. 检查备份和 dry-run 后，加 `--apply` 写入。每批数据更新和加密撤回副本在同一事务；
   行锁及原值比较防止覆盖并发修改，冲突/异常回滚整批。只有事务成功后才记录 next_id。
   后续批用 `--after-id <已提交 next_id>`；直到 scanned=0。失败批从之前已提交位置重试。
   当前活动 kid 且标记正确的行会先验证可读再跳过，重试不重复重写。
5. 轮换时保留旧、新 kid，把活动项改到新 kid，用新的 run ID 从头重包。
   验证所有批次、全部敏感记录、引用和旧 kid 剩余数量，不能只看末批 changed=0。
   自定义键和敏感字段总清单仍须单独核对。

撤回日志的旧值也用活动密钥认证加密；备份、日志表、密钥均须受限访问。
这张表不是可信业务审计，也不是全库备份。运行账号不应拥有其写入权限。

## 回退

优先回到此桥接版本，保留旧/新数据密钥和显式旧密钥；该版本能读取轮换前后 v2。
不能直接把 v2 密文交给 c82fb46。若需撤销某批数据转换，先停写、备份，再从末次运行开始逆序撤销：

```sh
PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-run --rollback
PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-run --rollback --apply
```

同样分批并用 `--after-id` 续作。恢复原始存储字节及原分类，重复撤回幂等。
如果记录已被用户编辑、删除或后续轮换，拒绝覆盖并回滚当前批；先处理后续运行或人工核对，
不要强制跳过冲突。撤回会恢复原有明文/旧格式风险，只用于批准的故障恢复，不能称安全降级。
必须退回旧程序时需停写并恢复已验证全库备份，明确恢复点/丢失窗口并取得审批。
未确认在线数据、撤回日志和所有保留备份的读取依赖前，不得删除任何旧密钥。

测试命令 `PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v`。
覆盖合成旧值、明文显式接纳、空值、Unicode、认证失败、kid 绑定、批次中断、失败事务、
重复执行、轮换双读、精确撤回及防覆盖。SQLite 结果不证明 MySQL/真实数据兼容或全库恢复。

## 数据库密码列

`0002_password_storage` 把两列从 VARCHAR(128) 扩为 TEXT，**必须先升级数据库再部署新写入代码**。
ORM 类型在写入时加密，在内部驱动调用前解密；所有现有 cfg.db_password 调用保留明文使用契约。
两类 API 输出 DTO 始终序列化为 `******`，不回传密文或明文。更新收到遮罩时保留原始存储字节；
新建时拒绝遮罩。子配置 null 保持 null，空字符串写成认证密文；父配置拒绝显式 null。
这只解决存储与序列化，不代替尚未完成的四角色/资源鉴权。连接测试表单目前要求显式提供密码，
不能把遮罩直接当真实密码测试；该前端交互尚需后续调整和验收。

这两列历史上存明文，因此只在此明确边界兼容明文读取；任何 `enc:` 前缀都必须按相应格式解密，
损坏、缺 key、未知版本仍拒绝。旧明文不会在普通读请求中被重写。
使用下列目标分别处理两张表，默认 dry-run，明文接纳须审议后显式开启：

```sh
PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-passwords --target env_configs --allow-plaintext
PYTHONPATH=backend python3 scripts/rewrap_secrets.py approved-passwords --target env_db_configs --allow-plaintext
```

确认后加 `--apply`；每个目标独立保存 next_id 并分批续作。切换 active kid 后用新 run ID 轮换。
撤回时同样指定原 target 和 run ID，再加 `--rollback`，先 dry-run 后 apply。
密码撤回日志按 run_id/表名/行 ID 区分，避免两张表同 ID 冲突；旧值加密保存。
已发生后续编辑/删除或后续轮换时整批拒绝覆盖。撤回可能恢复旧明文，必须仅用于批准恢复，
保留扩容列和全部读取密钥，不执行破坏性缩列。离线工具只输出计数、目标、运行 ID 和游标。
