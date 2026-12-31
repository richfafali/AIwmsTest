# TLS 和非 root 模板：本机 TLS 已测，容器部署未验收

本说明不是上线授权。分支仍有业务安全缺口，不得部署生产。
新增 frontend.Dockerfile、nginx.conf.template、docker-compose.tls.yml，组合 database/application Compose。
应用和数据库不公开端口，ingress/database 为内部网络；只由入口绑定经批准网卡。
没有外部业务出站通道，不可为了任务直接移除隔离网络。

## 配置

- 独立审查并固定 NODE_IMAGE、NGINX_IMAGE 镜像摘要；原 Python/MySQL 镜像也须复核维护状态和摘要。
  当前没有已验收摘要；MySQL 8.0 的维护/EOL 核对仍阻断发布，不直接用旧卷试升级。
- 证书、私钥、DB/签名/数据密钥均置于仓库外受保护目录，仅只读挂给必要容器，不给应用挂迁移连接。
  文件型 Compose secret 的 uid/gid 在不同实现可能不生效，须实测 UID 10001 可读、其他宿主机主体不可读。
  不使用 chmod 777。secret 父目录可由宿主机 root 限制遍历，文件权限须与实际映射 UID 相匹配。
- 使用 scripts/render_tls_config.py，传 --hostname、--output（新的仓库外文件）；非标准 HTTPS 端口另传 --https-port。
  拒绝通配、URL、换行及 nginx 指令，不覆盖旧配置。CORS_ORIGINS 采用同一确切 HTTPS origin。
- 设置 TLS_BIND_ADDRESS、TLS_CERTIFICATE_FILE、TLS_PRIVATE_KEY_FILE、TLS_NGINX_CONFIG_FILE，及原应用必需配置。
  先在隔离环境组合三个 Compose 执行 config/build/启动。本机无 Compose 插件，config 实际退出 125；daemon 也不可用。

入口声明 UID/GID 10001，只读根、去 capabilities、no-new-privileges，仅 /tmp 可写。
监听非特权 8080/8443，由宿主机映射。固定域名 HTTP 308；未知 Host/SNI 拒绝；TLS 1.2/1.3，关闭 session tickets。
HTTPS 设置 HSTS、nosniff、no-referrer、DENY framing。HSTS 生效前确认全期 HTTPS，不默认 includeSubDomains。
代理剥离常用转发头，后端保持 --no-proxy-headers；入口和生产应用关闭文档，关闭访问日志、仅记 critical 错误。

## 真实验证与限制

本机仅在 /tmp 解包 nginx 1.22.1-9+deb12u9，通过 Debian 已签名索引及包 SHA-256 校验，未替换系统服务。
scripts/tls_acceptance.py 生成一日临时证书、loopback 端口、合成静态页面和 HTTP stub，没有真实业务或外部任务。
使用 --tls-only 的实际退出码为 0，覆盖 TLS 1.2/1.3、测试证书验证、固定跳转、HSTS、未知 HTTP/HTTPS Host/SNI、
转发头剥离、静态页面及 docs/redoc/openapi 404。替换仅涉及隔离端口/路径、worker 数及 loopback stub。

沙箱显示 UID 0 但禁止 setuid/chown；默认非 root 测试实际失败，不计通过。
--tls-only 的 root 模式仅在临时测试配置使用 root，并明确输出 UNVERIFIED；不改变部署模板。
CI 新增默认非 root proxy 测试，但未推送/运行。代理测试不代替完整应用容器 UID/挂载权限验收。
未验证镜像构建、容器 UID 10001、内网正反例、MySQL 权限、真实证书/入口和进程重启。

## 回滚

保留已审阅配置、证书及兼容镜像，隔离验证切换仍保留 HTTPS、范围边界和非 root。
不回退公开 DB/应用端口、任意代理信任或 root；HSTS 期间不回明文 HTTP。
schema 0005 不自动下迁，兼容版本须理解 scope 及所有密文格式，不手改版本绕过门禁。
生产证书/网络、真实恢复、密钥退役和上线仍须另批。
