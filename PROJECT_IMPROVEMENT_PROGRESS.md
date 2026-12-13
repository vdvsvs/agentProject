# 毕业设计改进进度

状态仅使用 `TODO`、`IN_PROGRESS`、`BLOCKED`、`DONE`。

## 当前状态

- 当前分支：`thesis/hybrid-retrieval-experiments`
- 已完成：P0-1 独立检索数据集建设、P0-2 四路检索基线对照、P0-3 BM25 开发集校准、P0-4 分块参数实验
- 当前任务：P0-5 Embedding 模型对比
- 状态：`TODO`
- 基线：该实验分支现有全量回归为 57 项通过（前序工作记录）；本轮阶段验收以当前运行结果为准。

### 已完成阶段检查

- 24 题回答/引用回归集：六份虚构语料已参与系统迭代，属于回归集。
- 14 题 span 检索集：11 有答案、3 无答案；题目是新编，但语料参与过早期调参，属于回归测量。
- 已有能力：inclusive Python 字符区间、逐字 quote 校验、数据 SHA-256、跨 chunk 配置复用的 span gold。
- 代码默认切片参数：1000/0；`start/end` 均包含端点。
- 现有 Hybrid 基线：Keyword + Vector + RRF，BM25 为独立对照。

## 工作记录

### 2026-12-06 · 项目指南和阶段 1 数据审计

- 任务编号：P0-1（DONE）
- 具体改動：审计了现有 24 题回答集与 14 题 span 集，确认均使用参与过项目迭代的虚构语料；新增 5 份合成 Markdown、54 题开发/留出集、inclusive span 与 exact quote、版本及 SHA-256 manifest；评测器增加 `--cases` 和 `--docs-dir`；完善项目指南、任务清单、代码索引、评测说明和 AGENTS 规则。
- 涉及文件：`THESIS_GUIDE.md`、`PROJECT_IMPROVEMENT_BACKLOG.md`、`PROJECT_IMPROVEMENT_PROGRESS.md`、`AGENTS.md`、`eval_retrieval.py`、`test_eval_retrieval.py`、`evaluation/independent_v1/`、`evaluation/README.md`、`CODE_MAP.md`、`CHANGELOG.md`。
- 测试结果：`python -m pytest -q test_eval_retrieval.py` 为 5 passed；`python -m pytest -q` 为 58 passed；`git diff --check` 通过。
- 实验结果：2026-12-06，Windows PowerShell、本地 Python 项目环境、关键词模式、Top-K=5、默认 chunk 1000/0。合成 v1 开发集 28 题 Recall@5 0.916667、无答案误检率 1.0、平均查询耗时 0.523 ms、索引构建 0.004 s；留出集 26 题 Recall@5 0.925、无答案误检率 0.833333、平均查询耗时 0.510 ms、索引构建 0.004 s。指标仅用于流程验收；关键词无答案误检较高，且数据全为合成资料，不代表真实个人资料泛化。
- 尚未解决：还没有真实个人文档；留出集尚未用于四路对照；P@5 固定以 Top-5 分母，当前报告未计 P95 和索引大小；首轮基准构建流程为确定性合成脚本。
- 下一项任务：已转入 P0-2；使用同一 v1 留出集、语料、默认切片和 Top-K 对照四种检索。

### 2026-12-06 · P0-2 四路检索基线对照

- 任务编号：P0-2（DONE）
- 具体改动：评测器增加 P95（nearest-rank）、持久索引目录字节数和实际运行环境元数据；使用同一 v1 语料、1000/0 分块、Top-K=5、默认相似度阈值及现有 RRF k=60，分别运行四种方法的开发集/留出集。逐题报告保留在忽略目录；对照表和失败分析保存在 `evaluation/independent_v1/BASELINE_20261206.md`。
- 涉及文件：`eval_retrieval.py`、`test_eval_retrieval.py`、`evaluation/independent_v1/BASELINE_20261206.md`、`THESIS_GUIDE.md`、`PROJECT_IMPROVEMENT_BACKLOG.md`、`PROJECT_IMPROVEMENT_PROGRESS.md`、`evaluation/README.md`、`CODE_MAP.md`、`CHANGELOG.md`。
- 测试结果：指标辅助函数定向测试 1 passed；完整评测测试文件 6 passed；全量 `python -m pytest -q` 为 59 passed；数据集语料/题集哈希校验通过；`git diff --check` 通过。八份逐题报告均成功生成。
- 实验环境：2026-12-06，Windows 10 build 26200，Python 3.11.9，AMD64，14 logical CPUs；向量/混合使用 BAAI/bge-small-zh-v1.5 固定 revision、FastEmbed 0.9.0、ONNX Runtime 1.31.0 CPU。项目 Python 的 ONNX Runtime 安装不完整，使用仓库外隔离 venv 覆盖同锁定版本后完成；项目依赖文件未改。
- 留出集结果（P@5 / Recall@5 / MRR / 无答案误检率 / 均值与 P95 ms）：Keyword 0.220000 / 0.925000 / 0.925000 / 0.833333 / 0.846 / 1.268；BM25 0.230000 / 0.975000 / 0.950000 / 1.000000 / 0.187 / 0.312；Vector 0.240000 / 1.000000 / 0.975000 / 0.833333 / 8.366 / 10.310；Hybrid 0.240000 / 1.000000 / 0.975000 / 1.000000 / 9.394 / 11.823。Vector/Hybrid 持久索引均 923812 bytes；首次冷建索引分别 5.304/4.967 秒。完整 Dev/Test 表见基线文档。
- 分析：所有方法都漏掉多片段题 `multi_01` 的一个 gold span；Keyword 另漏掉录音室邮箱改写题；BM25 与 Hybrid 留出集无答案误检均 6/6。Hybrid 本轮没有显示高于 Vector 的 Recall 或 P@5，且延迟较高。结果仅代表小规模合成数据，不构成泛化结论。
- 尚未解决：数据仍是合成语料；小样本结果不稳定；Keyword/BM25 无持久索引，因此磁盘索引大小不适用，也未测内存占用。留出结果已作为当前版本冻结基线披露，下一阶段参数选择仅用开发集。
- 下一项任务：P0-3 已开始，只用开发集分析 BM25 中文双字切分、同义词扩展、k1/b 与拒答阈值；保留 P0-2 留出结果，不以其调参。

### 2026-12-06 · P0-3 BM25 参数与拒答校准

- 任务编号：P0-3（DONE）
- 具体改动：BM25 构造参数新增最低分阈值和同义扩展开关；评测 CLI 暴露 `--bm25-k1`、`--bm25-b`、`--bm25-min-score`、`--bm25-no-synonyms`，报告保存参数值；新增无穷/NaN 配置验证。默认配置仍为 k1=1.5、b=0.75、最低分 0、同义扩展开启，Hybrid 未改变。
- 涉及文件：`bm25_search.py`、`vector_search.py`、`eval_retrieval.py`、`test_bm25_search.py`、`evaluation/independent_v1/BM25_CALIBRATION_20261206.md`、`evaluation/README.md`、`THESIS_GUIDE.md`、`PROJECT_IMPROVEMENT_BACKLOG.md`、`PROJECT_IMPROVEMENT_PROGRESS.md`、`CODE_MAP.md`、`CHANGELOG.md`。
- 测试结果：两个新行为测试先按预期失败，实现后 `test_bm25_search.py` 为 8 passed；全量回归在本次文档记录更新后重跑。
- 开发集实验：Windows 10 build 26200、Python 3.11.9、BM25 CPU 内存检索、1000/0、Top-5。比较 k1={1.2,1.5,2.0} 与 b={0.5,0.75,1.0} 的 9 组参数；均有答案 Recall@5=0.916667、无答案误检=4/4。对比同义扩展开/关，总体 P@5/Recall/MRR/FPR 完全相同（0.183333/0.916667/0.895833/1.0）。阈值扫描 0、1、2、3、4、5、6、8、10、12、15、20；阈值 10 时 Dev Recall@5=0.75、MRR=0.75、FPR=1/4；阈值 12 时 Recall=0.666667、FPR=0。
- 留出集冻结验证：候选 k1=2.0、b=0.5、阈值 10、同义扩展开启，P@5=0.14、Recall@5=0.625、MRR=0.7、FPR=1/6；原默认留出基线 Recall@5=0.975、FPR=6/6。该权衡降低了误检但召回损失过大，因此不采纳为默认值，只保留为可复现的显式实验参数。真实资料上应另行校准。
- 尚未解决：合成开发/留出题规模小；默认 BM25 无答案误检依旧偏高；同义词扩展收益在当前题集中未体现；阈值分数受语料和词项分布影响，不能迁移为通用阈值。
- 下一项任务：P0-4，在同一固定数据集和检索方法下比较 500/50、800/80、1000/0、1000/100；不使用 P0-2 留出结果调参。

### 2026-12-06 · P0-4 分块参数实验

- 任务编号：P0-4（DONE）
- 具体改动：评测报告新增 Chunk 数量、平均原文长度、原文重复覆盖比例，以及 Top-K 中同一 gold span 的重复相关候选统计。发现通用 v1 中“长文档”段落被空行切成短段，四组配置均生成相同 116 个 chunk；该轮结果判定为不具备有效对照条件并明确排除。新增独立长段落专项合成语料与 14 题 span 标注，未改动已封存的 v1 语料。
- 涉及文件：`eval_retrieval.py`、`test_eval_retrieval.py`、`evaluation/chunking_v1/`、`evaluation/README.md`、`THESIS_GUIDE.md`、`PROJECT_IMPROVEMENT_BACKLOG.md`、`PROJECT_IMPROVEMENT_PROGRESS.md`、`CODE_MAP.md`、`CHANGELOG.md`。
- 测试结果：新增 chunk 统计和重复候选统计测试覆盖边界，`python -m pytest -q` 为 66 passed；dataset quote/offset/hash 检查通过；`git diff --check` 通过。
- 实验环境：2026-12-06，Windows 10 build 26200、Python 3.11.9、14 logical CPUs；Hybrid、Top-K=5、默认 BGE CPU 环境。专项 corpus SHA-256 `2cf3103250e4d5c8a050b5431ac8311e97d024540ea9cc9e16702dcb6320761e`；cases SHA-256 `8f7334b57caa15a793a12d5e707e65c43cdbea7016b84a2cff648ee59682c2d1`。
- 结果（500/50、800/80、1000/0、1000/100）：chunk 数 15/10/7/8，平均长度 475.933/715.900/919.857/892.375，重叠冗余 0.098053/0.100573/0/0.098053，Recall@5 1.0/0.916667/1.0/1.0，无答案误检率均为 0.5，Top-5 平均重复相关候选 0.166667/0/0/0。索引字节数 665764/649380/608420/632996；建索引秒数 6.947/6.481/5.886/6.118；均值/P95 查询毫秒 10.185/14.994、11.458/18.201、10.468/13.914、10.166/13.327。完整结果及失败题见 `evaluation/chunking_v1/RESULTS_20261206.md`。
- 分析：专用语料上 Overlap 增加约 9.8%–10.1% 的重复字符覆盖；1000/100 的 Chroma 目录比 1000/0 大约 4.04%。仅 500/50 在 Top-5 出现少量重复相关候选；800/80 漏一题。14 题单文档合成实验不足以选定通用最佳配置。
- 尚未解决：专项语料只有一份长文档和 14 题，缺少真实个人资料与不同 Markdown 结构类型；性能计时有模型启动和本机波动。所有切片配置仍是实验设置，未改生产默认 1000/0。
- 下一项任务：P0-5 Embedding 模型对比；先确认可用候选及本机资源，在相同测试数据和环境下比较；模型下载与运行成本需明确控制，不调用远端服务。

## 阶段结论规则

每项任务完成后追加日期、编号、改动文件、真实测试/实验命令及结果、未解决事项和下一项任务。失败结果保留并解释；没有运行的实验写“未运行”。只有验收标准满足后才将对应 backlog 状态改为 `DONE`。
