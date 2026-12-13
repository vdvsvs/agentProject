# 企业知识库问答

只读、本地运行的知识库问答工作台。默认使用 `sample_docs/` 中的虚构企业制度；打开网页即可搜索文档、查看原文与来源。配置模型后，可显式授权将问题及工具读取的片段发送给模型服务商并生成回答。模型回答仍需人工核对引用。

项目目标与进度见 [项目背景与现状](PROJECT_CONTEXT.md)；改动见 [变更记录](CHANGELOG.md)，代码分工见 [代码功能索引](CODE_MAP.md)。

默认知识库现有 20 份虚构 Markdown 文档。可按 [手动搜索检验清单](SEARCH_TRIALS.md) 尝试 28 个问题，覆盖金额、时间、适用对象、跨文档对比、通知冲突及无答案情况；参考结果留在知识库之外，避免被当作来源检索。新增文档后需重启服务并刷新网页。

## 本地启动

本机桌面快捷方式“企业知识库问答”可双击启动：使用已缓存的模型运行混合检索，打开 `http://127.0.0.1:8001`。服务在后台运行，关闭网页不会停止服务；再次双击会重新打开页面。启动失败会弹窗提示，日志位于 `output/verification/desktop-*.log`。该快捷方式通过 `scripts/launch_desktop.py` 启动，使用默认虚构样例资料，模型回答仍需在网页明确授权。

需要 Python 3.11+。在本目录运行：

```powershell
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python web_server.py
```

浏览器打开 `http://127.0.0.1:8000`。服务默认只监听本机；关闭终端服务即停止。检索、原文预览和无答案提示无需模型密钥。服务启动时以 UTF-8 加载指定目录下的 Markdown；若文件不可读或编码错误，服务会明确失败，避免在缺少文档的情况下继续提供不完整检索。文档更新后重启服务即可刷新。可用 `python web_server.py --docs "路径" --port 8001` 选择另一组文档和端口。默认单机模式无需登录；小范围多人使用可启用密码认证、用户目录隔离和审计，配置见 [部署与维护](DEPLOYMENT.md)。

网页左侧可按文件名筛选文档；样例知识库提供快捷问题，点击后可编辑并提交。输入问题后可按 `Ctrl/Cmd + Enter` 提交，点击来源卡片查看原文与引用高亮；“新的提问”清空当前结果。手机上通过左上角按钮展开文档库，参考来源显示在结果下方。

模型回答被引用核对拦截、达到工具轮次上限或模型请求失败时，可点击“改用本地检索”。它使用上次实际提交的问题，在本机重新检索并清除远端许可；即使输入框已编辑，也不会把新文字误当成恢复问题。引用拦截时保留本次实际读取的来源，仍可打开原文。登录、权限、敏感内容和模型服务错误会给出对应的中文处理提示。

若页面显示“本地服务未连接”或无法读取文档，在项目目录重新运行 `python web_server.py`，保持服务终端运行，再刷新页面或重新打开文档。网页更新后首次可按 `Ctrl + F5` 强制刷新，清除旧版浏览器缓存。

## 向量与混合检索

保留关键词基线，新增本机 CPU 运行的 `BAAI/bge-small-zh-v1.5` 嵌入模型和持久化 Chroma 索引。第一次先显式下载模型；此步骤只下载模型文件，不读取或上传知识库文档。

```powershell
python vector_search.py --download-model
# Hugging Face 无法访问时，可显式使用 ModelScope 的固定版本，校验 SHA-256
python vector_search.py --download-model --model-source modelscope
python web_server.py --search-mode hybrid
```

下载成功后，向量计算与查询全部在本机完成，运行时不自动下载模型。可选 `--search-mode keyword|bm25|vector|hybrid`；默认仍是 `keyword`。`bm25` 是独立的 Okapi BM25 词项统计基线，中文使用重叠双字切词并保留词频；`hybrid` 继续使用原关键词+向量倒数排名融合（RRF，k=60），不会被 BM25 替换。没有候选时明确返回依据不足。通过 `--chunk-size` 与 `--chunk-overlap` 可设置原文片段目标长度和相邻重叠，单位为 Python 字符；默认 1000/0 保持原有固定长度行为。切片先按 Markdown 空行分段；自定义参数时，在每个长度窗口的最后 40% 范围优先选择句末标点，找不到再按长度硬切，并按 overlap 回退下一片段。`start/end` 是原文 Python 字符索引，`end` 包含末位。当前未对 Markdown 表格和代码块做专门解析，过长结构块仍可能被硬切。非默认分块配置的向量索引使用独立 Chroma 集合。

模型与索引默认保存在已排除提交的 `.knowledge_cache/`。可用 `--embedding-cache`、`--index-dir` 指定其他位置；两者都必须位于只读文档目录之外。支持缓存复用和启动时增量更新，旧片段会从索引移除；不同文档目录使用独立集合。文档变更后重启服务，避免运行时混用新旧来源。模型文件也可放在 `--embedding-cache` 指定的目录，目录须包含完整 ONNX 模型与分词文件。

默认 `--min-similarity 0.48` 是在本仓库虚构样例上校准的阈值，不是通用标准。降低阈值可能增加误匹配，换资料后应重新评测。长片段按最多 480 个 UTF-8 字节、重叠 20 字符分窗建立向量，避免原先只嵌入开头而漏掉尾部；检索去重后仍返回原片段编号和字符范围。索引属于文档的派生数据，使用私人资料时也应按私人资料管理缓存。更新和恢复操作见 [部署与维护](DEPLOYMENT.md)。

## 检索方法对比与分块实验

新增的 `evaluation/retrieval_cases.json` 使用 14 道新编写的检索问题，标注依据是 `path + 原文字符 start/end`，而不是易随切片变化的 `chunk_id`。它覆盖常规事实、同一文档不同片段、多片段冲突、资料不足、长文档尾部和无答案问题。当前语料仍是项目内虚构资料，且资料曾用于早期调参；这是一套可复跑的查询留出对照，不等于完全独立的真实业务测试集。

同一语料、同一分块配置、同一 Top-K 下分别运行四种检索方法：

```powershell
python eval_retrieval.py --suite spans --search-mode keyword --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/keyword-1000-0.json
python eval_retrieval.py --suite spans --search-mode bm25 --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/bm25-1000-0.json
python eval_retrieval.py --suite spans --search-mode vector --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/vector-1000-0.json
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/hybrid-1000-0.json

# 单独比较不同分块配置，四种检索方式均使用相同配置
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 500 --chunk-overlap 50 --output output/evaluation/hybrid-500-50.json
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 800 --chunk-overlap 80 --output output/evaluation/hybrid-800-80.json
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 1000 --chunk-overlap 100 --output output/evaluation/hybrid-1000-100.json
```

报告写入被 Git 忽略的 `output/evaluation/`，记录语料和题集 SHA-256、参数、索引构建时间、查询延迟、Precision@5、Recall@5、MRR 和无答案误检率。切片参数是实验变量而非预设最优值；论文中应报告实际跑出的结果。为了形成严格的独立测试，最终还应另留未参与开发调参的语料和问题，并对每种方法使用完全相同的测试范围。

## 模型回答

Windows 本机运行 `python configure_credential.py`，将 API Key 存入当前用户的 Credential Manager；也支持 `KNOWLEDGE_AGENT_API_KEY` 或 `KNOWLEDGE_AGENT_API_KEY_FILE`，两者不能同时非空配置。`model_config.json` 只保存模型、服务地址和凭据名称。配置完成后刷新网页，选择“模型回答”并勾选远端发送许可。没有密钥时仍可使用本地检索。每次模型调用有 30 秒超时，完整问答可能有多轮调用；实际用量与费用以服务商为准。状态中的 `model_ready` 仅表示凭据可读取且当前用户允许外发，不代表已实时验证远端连接。

```text
问题 -> LangGraph model 节点 -> 条件分支
     -> tools 节点执行 search / read -> 结果回写 -> model 节点
     -> finish（回答或依据不足）/ limit（达到轮次上限）
```

授权只作用于当前请求。问题、搜索命中的文件名、预览及实际读取的片段可能发送给模型。手写循环、LangGraph 和本仓库的 MCP 客户端统一遮盖中国大陆手机号、18 位身份证号、邮箱、命名密钥字段、Bearer、常见令牌前缀及 URL 用户密码格式；PEM 私钥直接阻断发送。敏感文件名也会阻断，避免改名后无法定位来源。本地原文、字符位置和来源显示保持原样。这些规则不能识别所有人名、商业秘密、未标记密码或变形格式；私人资料外发前仍须检查。管理员可按用户禁用远端模型。

模型按 `[path | chunk N]` 引用实际读取的片段，`start/end` 是字符位置。若回答缺少可识别引用、引用未读取片段，或在有效引用旁混入可识别的错误格式引用，应用会显示引用未通过核对并保留实际来源。模型自写的“已读取来源”附录会先移除，不能代替正文引用。此检查核对格式与片段身份，不能证明每项结论受引用支持，也不能识别所有非标准引用；仍应点击原文核对。文档文本视为不可信数据，提示词不构成绝对的安全隔离；使用私人资料前先确认服务商的数据政策。

网页模型回答默认使用 LangGraph，保留 `--workflow loop` 手写循环作为对照。图状态记录对话、工具轮次、搜索结果范围和实际读取来源；只允许读取当前请求搜索命中的片段，最多执行五轮工具调用。状态仅驻留本次请求，不启用检查点持久化或外部 LangSmith 追踪。

## MCP 只读工具

`mcp_server.py` 使用 MCP 2.x SDK，通过本地 stdio 暴露 `search`、`read` 和 `list_documents`，复用同一套检索与目录限制。`read` 需要先在当前进程会话中搜索出对应片段，越界路径与未知片段会被拒绝。服务不调用远端模型、不写入源文档；仅支持本地 stdio，不开放网络端口。

在支持 MCP 的客户端中配置服务器启动命令即可接入；将下列路径替换为实际项目和已授权文档目录。使用向量模式前先完成模型下载。

```json
{
  "mcpServers": {
    "knowledge-base": {
      "command": "python",
      "args": [
        "E:/agentProject/mcp_server.py",
        "--docs", "E:/agentProject/sample_docs",
        "--search-mode", "hybrid"
      ]
    }
  }
}
```

也可直接让命令行 Agent 通过真实 MCP 协议调用知识库工具：

```powershell
python demo_agent.py --question "忘记密码怎么重置" --agent --allow-remote --workflow langgraph --mcp --search-mode hybrid
```

此命令由 LangGraph 编排模型与工具循环，MCP 客户端负责协议握手、工具发现与调用，独立子进程执行本地检索。只有明确使用 `--allow-remote` 才会向模型发送问题及工具结果。其他 MCP 客户端也能读取获准片段，使用私人资料前应核对客户端自己的模型发送策略。当前接入三个知识库工具，网页查询与外部数据库查询尚未实现。

MCP 服务本身向本地客户端返回原文；上述脱敏和回答引用检查位于本仓库的模型客户端，不能视为其他 MCP 客户端已具备同样保护。

## Docker

启动 Docker Desktop，确认使用 Linux 容器，在项目目录运行：

```powershell
docker compose up -d --build --wait
docker compose ps
```

打开 `http://127.0.0.1:8000`。默认关键词检索，无需密钥或下载模型。容器只含虚构样例，以非 root 用户运行；应用文件系统只读，临时文件写入 `/tmp`，模型及索引写入独立的 `knowledge-data` 卷。健康检查确认本地监听端口可连接，不验证文档完整性、密码或模型服务；功能检查用 `python scripts/container_smoke.py`。查看日志用 `docker compose logs --tail 50 web`；停止用 `docker compose down`，模型与索引卷会保留。

若 8000 端口被占用，先设置 `$env:KNOWLEDGE_PORT = "8001"` 再启动，访问对应端口。代码或样例变更后重新执行带 `--build` 的启动命令。

构建默认使用固定 SHA-256 的官方 Python 镜像和 PyPI，Python 包按锁文件及哈希安装。Docker Hub 或 PyPI 无法访问时，可在本机已被 Git 忽略的 `.env` 配置可达镜像地址；这两个设置只影响构建下载来源，不改变运行时模型服务。镜像站也应保留同一摘要，避免浮动标签改变构建输入。

```dotenv
KNOWLEDGE_PYTHON_IMAGE=docker.m.daocloud.io/library/python:3.11-slim@sha256:e88e9763f943ec1834f992a4b51e0f24500486803e8bc534e5767af9ea65f6ce
KNOWLEDGE_PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
```

容器不能读取 Windows Credential Manager。模型凭据通过当前终端的 `KNOWLEDGE_AGENT_API_KEY` 环境变量传入；可用下列隐藏输入方式配置，再重建容器。Compose 未配置密钥时仍能本地检索；每次模型请求仍须在页面明确授权。

```powershell
$env:KNOWLEDGE_AGENT_API_KEY = Read-Host "Model API key" -MaskInput
docker compose up -d --wait
Remove-Item Env:KNOWLEDGE_AGENT_API_KEY
```

服务地址与模型名称仍读取镜像中的 `model_config.json`，修改后需重新构建。不要把密钥写入该文件、镜像、命令历史或提交到 Git。隐藏输入需要 PowerShell 7；移除终端环境变量后，后续重建需重新输入密钥。

启用向量或混合检索时，先显式下载模型到持久卷，再切换检索方式；构建镜像不会下载嵌入模型、复制本地缓存或私人文档。

```powershell
docker compose run --rm --no-deps web python vector_search.py --download-model --embedding-cache /data/models --model-source modelscope
$env:KNOWLEDGE_SEARCH_MODE = "hybrid"
docker compose up -d --wait
```

索引在启动时建立并保存在 `/data/index`；可将 `hybrid` 改为 `vector`。新终端默认回到 `keyword`，需重新设置环境变量。停止服务不删除模型与索引。

需要使用自己的文档时，可以复用镜像并只读挂载明确授权的目录：

```powershell
docker run --rm -p 127.0.0.1:8001:8000 --mount "type=bind,source=E:/path/to/docs,target=/docs,readonly" knowledge-workspace:local python web_server.py --host 0.0.0.0 --docs /docs
```

将示例路径替换为实际文档目录；挂载范围应只包含准备给界面和所选模型查看的资料。此命令默认关键词检索；如需容器模型回答，可额外使用 `--env KNOWLEDGE_AGENT_API_KEY` 传入当前终端已配置的密钥。

2026-10-14 已在本机 Docker Desktop 的 Linux 容器中完成镜像构建、Compose 启动及健康检查。首次直接拉取 Docker Hub 超时，改用上述镜像地址后构建成功，本机 `.env` 已保存这两个构建设置。真实网页 14 项检查通过，覆盖样例文档、检索来源、无答案、越界读取、远端许可与容器权限；容器内 14 项离线回归测试及依赖一致性检查通过，含真实 Chroma 和 MCP 子进程。测试工具仅临时装到容器 `/tmp`，未加入运行镜像；当日未请求真实远端模型，也未验证容器中真实嵌入模型的语义效果。2026-10-15 从本机 Credential Manager 将凭据注入 Compose 运行环境，真实网页模型回答成功并返回 `accounts.md` 的两条来源；没有将密钥写入项目文件，重新创建容器时需再次注入。

2026-10-18 Docker Desktop 经正常启动恢复，未清理旧 socket、重置引擎或删除镜像/数据卷。此前交付的生产镜像携带现有凭据重新创建 Compose 容器并健康启动；45 项 Linux 测试、24 题关键词评测、网页 HTTP 检查、运行权限及依赖检查通过，容器内 12 份运行源码与静态文件的哈希与当时工作区一致。此前真实嵌入模型在禁网容器内完成 24/24 混合检索，包含长片段尾部；文件密钥与多人部署组合也已用虚构账号验证。新增检索诊断在独立测试镜像验证，尚未替换该生产容器。完整证据和仍需人工确认的项目见 [交付检查表](DELIVERY_CHECKLIST.md)。

## 命令行与验证

原有命令行演示仍可使用：

```powershell
python demo_agent.py --question "忘记密码怎么重置"
python demo_agent.py --question "忘记密码怎么重置" --agent --allow-remote
```

安装开发检查依赖后，可用 pytest 一次运行全部离线回归检查（含真实本地 HTTP、Chroma 和 MCP stdio 测试，不调用远端模型）：

```powershell
python -m pip install --require-hashes --only-binary=:all: -r requirements-dev.lock
python scripts/verify.py
```

原有脚本也可分别运行；其中 `test_knowledge_agent.py` 使用临时样例文档，不依赖本机笔记：

```powershell
python test_demo_agent.py
python test_knowledge_agent.py
python test_web_server.py
python test_vector_search.py
python test_graph_agent.py
python test_mcp.py
python eval_demo.py
python eval_demo.py --search-mode vector
python eval_demo.py --search-mode hybrid
```

## 评测与边界

`evaluation/` 提供另一套完全虚构的六份资料和 24 道验收题，精确到片段，覆盖同义问法、多片段、相近制度、同文档错段、资料不足、制度冲突、文档指令和长片段尾部。使用方式和人工评分边界见 [独立资料验收](evaluation/README.md)。

```powershell
python eval_answers.py --search-mode hybrid --output output/evaluation/hybrid-offline.json
# 显式允许仅用 evaluation/docs 的虚构资料调用真实模型
python eval_answers.py --allow-remote --search-mode hybrid --output output/evaluation/hybrid-remote.json
```

2026-10-18 扩展资料 Top-5 精确片段检索：关键词和混合均为 24/24；未修改相似度阈值。真实 DeepSeek 历史扩题首轮为 21/24，三道拒答因检查器漏认表达而失败，修复后 24/24。本轮继续收紧回答范围与引用格式，中间两次全量评测均为 23/24，实际暴露空搜索耗尽轮次、命中长片段但漏读正文；修正提示词后最新 `hybrid-remote-delivery-20261018.json` 为 24/24，所有历史报告保留。逐题复核见 [最新助手复核](evaluation/ASSISTANT_REVIEW_DELIVERY_20261018.md)，少量有出处的多余信息和引用粒度仍待人工判断，不能视为生产准确率。

离线检查现为 60 项，Windows Python 3.11 与 Linux Docker 均通过；包含 HTTP 边界、用户隔离、文件密钥、脱敏、长片段、真实 Chroma、MCP 子进程、检索诊断和排名指标，以及小索引查询次数与补充资料选择。此前网页 28 项原有检查与 32 项失败恢复检查全部通过，模型响应在浏览器本地模拟，检索和原文通过真实本地 HTTP 验证。真实远端调用单独记录，不属于离线或浏览器测试。

`eval_demo.py` 包含 12 道有答案题、3 道无答案题，另增加 4 道同义问法。指标是 Top-3 文档来源命中数和无答案误匹配数；这些核心案例未通过时进程返回非零状态。关键词模式的同义问法结果作为基线报告，不作为失败门槛；向量和混合模式则须命中这些额外问法。样例文档、问题和相似度阈值共同参与开发，该结果不代表回答准确率、真实业务召回率或生产安全性，也不保证命中片段足以支持答案。离线测试使用模拟模型，**不证明真实 API 在当前环境可用**；`test_knowledge_agent.py` 使用临时样例，不依赖本机早期 Vault 目录。

原样例评测使用默认阈值 0.48；2026-10-18 词汇扩展后关键词同义问法由 0/4 改善为 1/4，向量和混合的 4/4 为 2026-10-14 的运行记录：

| 检索方式 | 原有题目 Top-3 来源命中 | 无答案误匹配 | 同义问法来源命中 |
| --- | --- | --- | --- |
| 关键词 | 12/12 | 0/3 | 1/4 |
| 向量 | 12/12 | 0/3 | 4/4 |
| 混合 | 12/12 | 0/3 | 4/4 |

既有失败例：“登录口令想不起来了怎么办”在原始语义候选中未返回密码重置片段；本轮词汇扩展补充了关键词候选，尚未承诺所有同义问法均可召回。模型可能需要改写查询继续搜索，不能只凭文档名回答；直接读取未搜索命中的重置片段会被来源检查拒绝。

`test_vector_search.py` 用真实 Chroma 和可控向量检查持久化、增量更新、目录隔离、无答案与禁止联网；它不评测真实模型的语义质量。`test_mcp.py` 启动真实 stdio 子进程，验证握手、工具发现、只读权限及 LangGraph 联动；模型输出仍使用模拟数据。重排序、长期记忆、外部网页/数据库工具尚未实现。

## 检索诊断与排名评测

`eval_retrieval.py` 在现有虚构 24 题上测量相关片段的排名，输出 Recall@K、MRR、二元相关性 nDCG、完整证据率、无答案误命中率和 p50/p95 查询耗时。默认仅运行关键词，不调用远端模型；向量与混合模式复用已下载的本地嵌入模型，运行时不下载。可手动比较三种方式：

```powershell
Set-Location -LiteralPath 'E:\agentProject'
python .\eval_retrieval.py
python .\eval_retrieval.py --compare
python .\eval_retrieval.py --search-mode hybrid --case equipment_paraphrase
```

新增 `evaluation/challenge/` 六份虚构资料、25 道固定题，用于补充同义问法、近似制度、多片段与资料不足检查。默认 `--suite regression` 保留原 24 题；可选新资料集：

```powershell
python .\eval_retrieval.py --compare --suite challenge
python .\eval_retrieval.py --search-mode hybrid --suite challenge
```

2026-10-18 实测新题关键词为 24/25，向量与混合均为 25/25；关键词漏掉“到现场听课一天的补贴是多少钱？”。因此新题的三模式 `--compare` 返回 1 并保存完整报告，单独混合模式通过。题目由助手设计并在排序实验前固定，属于补充回归资料，不代表真实业务验收。

默认 Top-5，每题预热一次后测量三次。可用 `--top-k`、`--repeats`、`--warmup` 调整；`--output` 指定新的报告文件，默认在 `output/evaluation/` 创建带 UTC 时间的文件，已有报告不会被覆盖。每次测量保留关键词、向量和融合候选的排名、分数、阈值过滤数量及阶段耗时，诊断不保存问题、预览或正文；会保存这套虚构资料的来源路径及片段编号。它只在该命令中写报告，网页和 MCP 不会自动记录查询。更多口径见 [评测说明](evaluation/README.md)。

2026-10-18 Windows 与禁网 Linux 容器三模式对照均完成，见 [检索基线](evaluation/RETRIEVAL_BASELINE_20261018.md) 和 [本轮优化与实验记录](evaluation/RETRIEVAL_OPTIMIZATION_20261018.md)。原 24 题混合排名指标与关键词相同，新 25 题能观察到向量对同义问法的补充。需要取齐全部来源时直接查询所有向量窗口，省去小索引的重复扩窗；原 24 题混合检索的 60 次有证据测量从每次 2 次查询降为 1 次，候选顺序和分数保持一致。采用向量排名打破 RRF 并列的实验因排名回退已撤回；增加重排前仍需未参与调参的业务题验证。

任一题在任一次测量中未找齐预期证据，或无答案题返回候选，命令均返回非零。`scripts/verify.py` 与 Docker 测试阶段已接入单次关键词检查。现有资料已经参与开发，结果用于回归和定位排序问题，不代表新业务召回率或模型回答准确率。

`knowledge_agent.py` 末尾保留早期本机 Vault 练习入口，不用于网页产品和他人复现演示。
