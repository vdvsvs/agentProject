# 部署与维护

适用于本机演示和经过 HTTPS 反向代理的小范围多人使用。当前版本使用标准库 HTTP 服务和 HTTP Basic 认证；尚未进行公网容量、单点登录或企业权限体系验收。默认仍绑定本机端口，原有网页请求字段保持不变。

## 构建与检查

推荐 Python 3.11，另需 Node.js 检查前端语法、Docker Desktop 运行 Linux 容器。运行依赖和开发依赖分别锁在 `requirements.lock`、`requirements-dev.lock`，含传递依赖和 SHA-256；更新直接依赖后需要重新生成并复测锁文件。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-dev.lock
.\.venv\Scripts\python.exe scripts/verify.py
docker build --target test -t knowledge-workspace:test .
docker compose up -d --build --wait
python scripts/container_smoke.py
```

`Dockerfile` 默认固定基础镜像摘要。镜像代理配置也应带同一摘要；已有 `.env` 若仍使用浮动标签，需要自行更新该公开构建参数。`test` 阶段运行 60 项离线测试、24 题检索验收及单次关键词排名诊断，报告写入 `/tmp`；默认 `production` 阶段不含测试资料、开发工具或本机缓存。开发环境可用 `python eval_retrieval.py --compare` 生成三种检索方式的基线，需先下载嵌入模型；加 `--suite challenge` 选择新增 25 题，关键词已知漏 1 题，三模式对照按规则返回 1。报告属于本地评测产物，不会自动开启网页或 MCP 查询日志；本轮查询优化仅在工作区和独立测试镜像验证，未替换生产容器。

`.github/workflows/checks.yml` 在 Windows/Linux 上安装锁文件并运行离线检查，另构建测试镜像并检查运行中的网页容器。该工作流不使用真实凭据或远端模型。2026-10-18 已首次推送，首轮因 YAML 语法错误未进入任务执行；该错误已复现并修正，远端任务结果须在 GitHub Actions 中单独核对。

## 文件密钥

正式运行优先把模型密钥保存在项目目录之外的 UTF-8 文件，通过 Compose secret 挂载。文件内容只有 API Key；用操作系统权限限制读取，避免放到共享盘、知识库或版本库。

```powershell
$env:KNOWLEDGE_API_KEY_PATH = 'E:/knowledge-secrets/model-api-key.txt'
docker compose -f compose.yaml -f compose.secrets.yaml up -d --build --wait
```

组合文件会清空 `KNOWLEDGE_AGENT_API_KEY`，改用 `/run/secrets/model_api_key`。文件为空、不可读，或环境变量与文件同时配置时明确报错；不会静默选择另一把密钥。未配置这两种来源的本机程序仍使用 Windows Credential Manager。

Compose 文件密钥是只读文件挂载，不是加密保险库；能控制宿主机或 Docker 的管理员仍能读取。不要输出完整容器环境或含凭据的配置。轮换时更新外部文件并重新创建容器；故障排查只检查文件可读和请求结果，不打印文件正文。

## 多人认证与目录隔离

先在宿主机准备一个授权文档根目录，例如 `E:/knowledge-docs`，其下有 `team-a/`、`team-b/`。每个用户绑定其中一个目录；需要公共资料时将相同资料放进各自获准目录。目录及符号链接不得越出授权根。所有文档仍须是 UTF-8 Markdown。

运行两次以下命令，分别输入至少 12 字符的密码，保存输出的哈希；输入本身不会回显。

```powershell
python web_access.py
```

复制 `deploy/workspace-users.example.json` 到项目外，例如 `E:/knowledge-secrets/workspace-users.json`，将占位符替换为真实哈希。记录只有 `password_hash`、`docs`、`allow_remote` 三个配置字段。示例默认不是可直接运行的账号文件；不要把明文密码写进 JSON。

```powershell
$env:KNOWLEDGE_USERS_PATH = 'E:/knowledge-secrets/workspace-users.json'
$env:KNOWLEDGE_DOCS_PATH = 'E:/knowledge-docs'
$env:KNOWLEDGE_PUBLIC_ORIGIN = 'https://knowledge.example.com'
$env:KNOWLEDGE_API_KEY_PATH = 'E:/knowledge-secrets/model-api-key.txt'
docker compose -f compose.yaml -f compose.secrets.yaml -f compose.multiuser.yaml config --quiet
docker compose -f compose.yaml -f compose.secrets.yaml -f compose.multiuser.yaml up -d --wait
```

将示例域名替换为自己的 HTTPS 域名，值中不带路径或尾部 `/`。不使用远端模型时可以省去 `compose.secrets.yaml`，并将所有用户 `allow_remote` 设为 `false`。

浏览器使用原生登录窗口。页面、静态资源、文档、检索和模型接口都要求认证。密码用带随机盐的 scrypt 校验，授权目录在检索之前确定；同名文件不会跨目录串读。管理员禁止外发时，网页不启用模型；允许外发的用户仍须逐次勾选许可。修改用户目录、密码或权限后重新创建服务容器。

用户配置与文档根分别挂载为只读；模型缓存、索引和审计位于 `/data`。每个授权目录独立建立检索集合。账号配置可把某用户授权到根目录 `.`，这意味着该用户能够读取根下全部资料，配置时需核对实际业务范围。

## HTTPS 和访问边界

在同一台宿主机运行 Caddy，使用 `deploy/Caddyfile`，把 `KNOWLEDGE_DOMAIN` 设置为自己的域名。域名 DNS、证书签发条件及 80/443 网络规则需要部署方准备。代理指向本机 `127.0.0.1:8000`；若修改应用端口，同步修改 Caddy 上游端口。

应用仅接受本机 Host 或明确配置的公开域名；模型接口核对 Origin，不信任任意转发头。Basic 密码必须经 HTTPS 传输。即使启用多人认证，也不要绕过代理直接开放应用端口。

本轮验证了 HTTPS origin 配置、来源拒绝和代理组合的应用侧行为；未在真实公网域名签发证书或部署 Caddy。当前服务不包含账号自助注册、密码找回、细粒度文档 ACL、租户配额或集中审计平台。需要这些能力时，应先确定实际用户规模和组织身份系统。

## 审计与运行检查

多人配置要求审计文件，默认 `/data/audit/events.jsonl`。每条只记录 UTC 时间、用户名、操作类型、HTTP 状态和耗时；不记录问题、正文、路径、密钥或模型原始异常。审计位置必须在文档根之外，启动时确认可写。记录的耗时截至响应头发送，不能作为完整模型流式耗时。

```powershell
docker compose ps
docker compose logs --tail 50 web
python scripts/container_smoke.py
```

以上 smoke 脚本针对默认单机虚构演示。启用多人配置后，应分别用两个账号检查文档列表、跨目录读取被拒绝、远端禁用和审计事件；`test_web_access.py` 已包含对应 HTTP 回归。健康状态只证明进程可以接受 TCP 连接，不能替代上述功能验收。

认证并行校验有限制，但没有完整的公网限流、容量配额和拒绝服务保护。审计轮转、磁盘空间监控及告警应由宿主机运维管理；使用私人资料时，审计备份也需控制读取权限。

## 文档更新与索引恢复

1. 更新挂载目录中的 Markdown，保留可回退的文档副本；不要在服务运行中期待自动刷新。
2. 重启服务。程序重新加载原文，为新增或改变的窗口计算向量，移除已失效窗口；原始片段 ID 和字符范围仍以当前文档为准。
3. 用固定问题核对片段、原文、无答案和文档总数。权限配置改变时同样需要重启。

索引损坏时保留旧索引，指定一个新的、位于文档根之外的目录重建，例如：

```powershell
python web_server.py --docs 'E:/knowledge-docs/team-a' --search-mode hybrid --index-dir 'E:/knowledge-cache/rebuilt-20261018' --embedding-cache 'E:/knowledge-cache/models'
```

重建只需原始文档和已缓存的嵌入模型，不向远端发送资料。容器可用新的 `/data/index-rebuilt-20261018`，在部署覆盖文件中更换 `--index-dir` 参数；核对一致后再决定旧索引的保留周期。代码已验证更新、缓存复用、尾部事实召回及新目录重建结果一致。当前没有后台自动刷新或无停机切换。

## 备份、回退与交付

保留三类资料：授权文档的版本副本、项目外的用户/密钥配置、容器 `/data`。文档与配置分别按其敏感等级备份。索引可重建，但审计记录不能依靠原文重建；嵌入模型缓存能减少断网恢复时的准备工作。

备份 `/data` 前停止写入，使用一个新建的备份目录。以下针对默认 Compose 项目名 `agentproject`；实际项目名不同需替换筛选值。

```powershell
$dataVolumes = @(docker volume ls --filter label=com.docker.compose.project=agentproject --filter label=com.docker.compose.volume=knowledge-data --format '{{.Name}}')
if ($LASTEXITCODE -ne 0 -or $dataVolumes.Count -ne 1) { throw 'Expected exactly one data volume' }
$dataVolume = $dataVolumes[0]
$backupDir = 'E:/knowledge-backups/20261018'
New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
docker compose stop web
if ($LASTEXITCODE -ne 0) { throw 'Could not stop the service' }
try {
    docker run --rm --user 0 --network none --mount "type=volume,source=$dataVolume,target=/source,readonly" --mount "type=bind,source=$backupDir,target=/backup" knowledge-workspace:local python -c "import tarfile; archive = tarfile.open('/backup/data.tar', 'w'); archive.add('/source', arcname='.'); archive.close()"
    if ($LASTEXITCODE -ne 0) { throw 'Data backup failed' }
} finally {
    docker compose start web
    if ($LASTEXITCODE -ne 0) { throw 'Could not restart the service' }
}
```

只从可信的自有备份恢复到新的空卷，保留旧卷用于回退；不要直接覆盖运行中的卷。以下卷名必须尚不存在，备份目录与上一步一致：

```powershell
$restoreVolume = 'knowledge-restore-20261018'
$existingVolumes = @(docker volume ls --format '{{.Name}}')
if ($LASTEXITCODE -ne 0 -or $existingVolumes -contains $restoreVolume) { throw 'Use a new volume name' }
docker volume create $restoreVolume
if ($LASTEXITCODE -ne 0) { throw 'Could not create the restore volume' }
docker run --rm --user 0 --network none --mount "type=volume,source=$restoreVolume,target=/restore" --mount "type=bind,source=$backupDir,target=/backup,readonly" knowledge-workspace:local python -c "import tarfile; archive = tarfile.open('/backup/data.tar'); archive.extractall('/restore', filter='data'); archive.close()"
if ($LASTEXITCODE -ne 0) { throw 'Restore failed; keep the new volume for inspection' }
docker run --rm --user 0 --network none --mount "type=volume,source=$restoreVolume,target=/restore" knowledge-workspace:local chown -R 10001:10001 /restore
if ($LASTEXITCODE -ne 0) { throw 'Could not set the restored volume ownership' }
docker run --rm --network none --mount "type=volume,source=$restoreVolume,target=/restore" knowledge-workspace:local python -c "import os; assert os.access('/restore', os.W_OK); print('Restored volume is writable')"
if ($LASTEXITCODE -ne 0) { throw 'Restored volume is not writable' }
```

安全解包会丢弃存档中的用户归属，必须将新恢复卷归属设置为运行用户 UID/GID 10001，否则审计目录可能只可由 root 写入。本轮虚构审计恢复演练实际发现并修正了这一问题；恢复前后审计内容 SHA-256 相同，非 root 写入通过。之后在部署覆盖文件中切换命名卷映射，先检查文档、检索、权限和审计，再授权虚构资料的真实模型验证。

每次发布记录源代码版本、基础镜像摘要、锁文件和镜像 ID。回退时恢复对应文档/配置版本并使用此前保留的镜像，不混用新文档与旧索引。新镜像先运行测试阶段，再启动并检查；只有这些检查通过才交给使用方做逐题签字。

当前工程验证记录见 `DELIVERY_CHECKLIST.md`；逐题签字表位于本机 `output/evaluation/review-final-20261018.md`。不把助手检查、自动分数或模板文件当作公网部署和业务方验收已经完成。
