# 代码功能索引

从使用入口开始找代码；下表记录当前实际职责，文件改名或职责变化时同步更新。

| 功能部分 | 文件 | 主要职责 |
| --- | --- | --- |
| Windows 桌面启动 | `scripts/launch_desktop.py` | 桌面快捷方式后台启动本机 8001 端口的混合检索网页，等待就绪后打开浏览器；复用已运行的样例服务，启动日志保存在忽略提交的 `output/verification/`，失败弹窗提示。 |
| 网页工作台 | `web/index.html`、`web/app.css`、`web/app.js` | 响应式文档侧栏、文件名筛选、样例快捷提问与键盘提交；展示检索和模型回答的加载、无依据与失败状态，逐次确认远端许可，查看来源卡片与高亮原文。引用拦截、轮次上限及模型故障可用原问题转本地检索，HTTP 失败给出中文处理提示。 |
| 本地接口与静态服务 | `web_server.py` | 加载指定目录、提供原有只读 HTTP 接口及禁止缓存的页面资源；有界读取 POST 正文、超时/Host/Origin 校验与安全响应头；接入可选认证、目录权限及独立审计，默认以 LangGraph 执行模型回答。 |
| 多人权限与审计 | `web_access.py`、`test_web_access.py` | scrypt 密码哈希、HTTP Basic、先授权目录再检索、逐用户外发策略；最小 JSONL 审计与真实 HTTP 的跨用户隔离、伪造 Host/Origin、密钥文件回归。 |
| 网页接口集成测试 | `test_web_server.py` | 用本地 HTTP 服务和模拟模型检查页面缓存、请求校验、连续拒绝请求的连接稳定性、正文长度/截断/超时、文档范围、远端许可与实际来源。 |
| 演示入口与工具调用 | `demo_agent.py` | 命令行参数、问题关键词、`search` / `read` 工具、模型工具循环、来源核对及远端发送许可；提示词约束回答范围、冲突与无答案表达、空搜索停止和命中后读取正文。 |
| 工具参数与来源权限 | `agent_tools.py` | 校验模型工具参数，跟踪本次请求或 MCP 会话搜索与读取的片段；统一在模型发送前遮盖预览和正文、检查敏感文件名。回答出口核对引用身份与可识别错误格式，先剥离模型自写来源附录；网页、手写循环、图编排和评测器复用。 |
| 向量及混合检索 | `vector_search.py` | 缓存中文嵌入模型、Chroma 持久化与启动增量同步；按 UTF-8 字节分窗覆盖长片段，去重恢复原片段身份；需要取齐全部来源时一次查询全部窗口，部分来源仍按需扩窗。缓存和索引在文档根外，提供余弦过滤、倒数排名融合及入口共用参数。内部检索流程可按次收集嵌入、向量候选、关键词候选和融合排名，默认不保存诊断。 |
| 图编排 | `graph_agent.py` | LangGraph 状态、模型/工具节点、来源权限、条件终止及五轮工具上限；支持本地同步和 MCP 异步工具。 |
| MCP 服务及接入 | `mcp_server.py`、`mcp_client.py` | MCP 2.x stdio 服务暴露三个只读知识库工具；客户端通过协议调用并接入 LangGraph。 |
| 自动回归检查 | `test_*.py`、`scripts/verify.py`、`.github/workflows/checks.yml` | 离线回归、检索排名评测、依赖/JS/差异/文件长度检查及 Windows/Linux 自动工作流；覆盖真实 HTTP、Chroma 和 MCP 子进程，不依赖私人笔记或远端模型。 |
=======
| BM25 检索 | `bm25_search.py` | 对相同文档片段使用中文重叠双字词项，保留词频并按 Okapi BM25（k1=1.5、b=0.75）排序；作为独立基线，不改变原混合算法。 |
| 向量及混合检索 | `vector_search.py` | 缓存中文嵌入模型、Chroma 持久化与启动增量同步；按 UTF-8 字节分窗覆盖长片段，去重恢复原片段身份；缓存和索引在文档根外，提供余弦过滤、倒数排名融合及入口共用参数；非默认切分参数使用独立 Chroma 集合。 |
| 图编排 | `graph_agent.py` | LangGraph 状态、模型/工具节点、来源权限、条件终止及五轮工具上限；支持本地同步和 MCP 异步工具。 |
| MCP 服务及接入 | `mcp_server.py`、`mcp_client.py` | MCP 2.x stdio 服务暴露三个只读知识库工具；客户端通过协议调用并接入 LangGraph。 |
| 自动回归检查 | `test_*.py`、`scripts/verify.py`、`.github/workflows/checks.yml` | 离线回归、依赖/JS/差异/文件长度检查及 Windows/Linux 自动工作流；覆盖真实 HTTP、Chroma 和 MCP 子进程，不依赖私人笔记或远端模型。 |
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
| 交付缺口回归 | `test_delivery_regressions.py` | 检查住宿同义问法、邮箱/密钥遮盖、私钥阻断、长片段尾部与原始字符范围、增量更新及新索引重建一致性。 |
| 文档切分 | `chunking.py` | 统一处理默认 1000/0 固定切分、实验长度/重叠配置、句末边界优先与原文 inclusive 字符区间；`knowledge_agent.py` 重新导出兼容函数。 |
| 文档处理与模型能力 | `knowledge_agent.py` | UTF-8 读取、证据构造、手机号/证件/邮箱/常见凭据格式遮盖和私钥阻断；统一环境变量、外部文件和 Windows Credential Manager 凭据读取；保留早期 Vault 练习入口。 |
| 模型凭据配置 | `configure_credential.py`、`model_config.json` | 将 API Key 写入 Windows Credential Manager；JSON 仅保存模型地址、名称及凭据名称。 |
<<<<<<< HEAD
| 虚构演示数据 | `sample_docs/*.md`、`SEARCH_TRIALS.md` | 20 份示例文档，涵盖账号、请假、报销、支持及入职、设备、差旅、通讯、培训、会议室、访客、远程办公、备份、发布、采购、归档、寄送和门禁冲突。默认演示仅读取 `sample_docs/`；根目录清单提供 28 个手动搜索问题与参考来源，不进入索引。 |
| 可复现评测 | `eval_demo.py` | 在同一套样例题和同义问法上比较关键词、向量及混合检索；原题及无答案用例是所有模式的失败门槛，同义问法用于验证语义检索收益；不评测模型回答质量。 |
| 检索诊断与排名评测 | `eval_retrieval.py`、`test_retrieval_diagnostics.py`、`evaluation/RETRIEVAL_BASELINE_20261018.md`、`evaluation/RETRIEVAL_OPTIMIZATION_20261018.md` | 默认运行原虚构 24 题，`--suite challenge` 选择补充 25 题，复用实际检索与资料校验；比较 Recall@K、MRR、二元相关性 nDCG、完整证据率、无答案误命中及预热后的重复查询耗时。按类别汇总，保留逐次候选、阶段耗时、阈值及语料/题目/实现指纹；报告不含问题、预览和正文，不覆盖旧文件。回归覆盖查询次数，实验记录保留排序回退及 Windows/Linux 差异，不改变 HTTP/MCP 契约。 |
| 独立资料与回答验收 | `evaluation/docs/`、`evaluation/cases.json`、`evaluation/README.md`、`eval_answers.py` | 六份虚构资料、24 题 Top-5 精确片段及可选真实回答检查；支持按题筛选，保留实际读取、事实、拒答和来源指纹；内部资料加载器供检索评测复用，原回答入口保持默认资料和行为。自动通过不代表语义正确。 |
| 补充检索回归资料 | `evaluation/challenge/docs/`、`evaluation/challenge/cases.json` | 六份虚构资料、18 个片段、25 题，覆盖同义表达、近似制度、多片段与资料不足；排序实验前固定，不为通过检查改题、预期来源、阈值或词汇表。关键词已知漏 1 题，三模式对照如实返回失败；没有评测真实模型回答。 |
=======
| 虚构演示数据 | `sample_docs/*.md` | 账号、请假、报销、支持四类示例制度；默认演示仅读取这个目录。 |
| 可复现评测 | `eval_demo.py`、`eval_retrieval.py`、`evaluation/retrieval_cases.json` | 比较关键词、BM25、向量和混合检索；另以 path + 原文字符区间标注 14 道查询，计算 P@5、Recall@5、MRR、无答案误检率和耗时；原题及无答案用例是所有模式的失败门槛，同义问法用于验证语义检索收益；不评测模型回答质量。 |
| 独立资料与回答验收 | `evaluation/docs/`、`evaluation/cases.json`、`evaluation/README.md`、`eval_answers.py` | 六份虚构资料、24 题 Top-5 精确片段及可选真实回答检查；支持按题筛选，保留实际读取、事实、拒答和来源指纹；自动通过不代表语义正确。 |
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
| 回答复核材料 | `evaluation/prepare_review.py`、`evaluation/ASSISTANT_REVIEW_20261018.md`、`evaluation/ASSISTANT_REVIEW_DELIVERY_20261018.md` | 从已保存真实报告生成不覆盖旧材料的逐题签字表；记录各轮助手复核结论、报告 SHA-256、历史失败和人工待验收边界。 |
| 模型边界与验收器检查 | `test_model_boundary.py`、`test_answer_sources.py`、`test_eval_answers.py` | 验证问题/片段脱敏、敏感文件名阻断、MCP 原文保留、缺失和未读取引用拦截；检查错误事实、错误片段、混合错误格式及模型自写来源附录不能通过验收。 |
| 演示离线测试 | `test_demo_agent.py` | 用模拟模型检查检索、工具参数、来源、路径限制和轮次上限；无需真实 API。 |
| 早期本地练习 | `evaluate_search.py`、`knowledge_agent.py` 的命令行入口 | 使用本机 Vault 目录，仅供个人练习；`test_knowledge_agent.py` 已改为临时样例，可离线复跑。 |
| 项目说明与部署 | `README.md`、`DEPLOYMENT.md`、`DELIVERY_CHECKLIST.md` | 启动入口、部署/密钥/多人/HTTPS/审计、备份及索引重建步骤，逐项列出实际验证与人工或公网待验收事项。 |
| 依赖与容器配置 | `requirements*.txt`、`requirements*.lock`、`Dockerfile`、`compose*.yaml`、`.dockerignore` | 固定基础镜像和跨平台哈希依赖；生产/测试阶段分离，本机端口、非 root、只读、持久卷及可选文件密钥/多人挂载。 |
| 运行检查与代理模板 | `scripts/container_smoke.py`、`deploy/Caddyfile`、`deploy/workspace-users.example.json` | 对运行中的默认演示做无模型 HTTP 检查；提供同机 TLS 代理和必须替换哈希的账号配置模板。 |
| 背景、协作与历史 | `PROJECT_CONTEXT.md`、`AGENTS.md`、`CHANGELOG.md`、`CODE_MAP.md`、`.gitignore` | 项目目标与现状、Agent 工作约定、变更记录、功能索引和提交排除规则。 |

主流程：网页与命令行共用文档读取及 `search` / `read` 来源结构，通过 `vector_search.py` 选择关键词、向量或混合检索；网页模型回答默认进入 `graph_agent.py`。命令行也可经 `mcp_client.py` 连接独立 `mcp_server.py`，在 LangGraph 内执行真正的 MCP 工具调用。`web/` 仍使用原接口展示来源和原文；模型请求仍须显式远端授权。
