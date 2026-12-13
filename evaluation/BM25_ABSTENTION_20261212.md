# 2026-12-12 BM25 严格拒答校准

本轮按已选定的“优先降低无答案误命中”策略，仅给独立 BM25 的候选打分增加最低分过滤，没有改变 Keyword + Vector + RRF Hybrid、公共方法参数、返回字段或题集。原工作区未提交改动保留；没有提交、推送、部署或调用远端模型。

## 环境与设置

- Windows 10.0.26200，Python 3.11.9，Intel64 Family 6 Model 154，14 个逻辑处理器。
- 运行目录：`E:\agentProject`；使用默认 `python`，BM25 为本地标准库实现，不依赖 Embedding 或 LLM。
- Tokenizer、k1=1.5、b=0.75 不变；chunk_size=1000、chunk_overlap=0、Top-K=5。
- `spans`：六份虚构 Markdown，11 个切片，11 道有答案题、3 道无答案题。
- 语料 SHA-256：`952c44069eadf8284564139a3d18211f191036dd48c9bc4ab5334152a1e0dc8e`。
- span 题集 SHA-256：`d1f633cb2d54f466966fea5e8b34f66d0aec7b03e6d7fee99105a5c8f61dba21`。

最低分为 `8 * log(1 + (N - 0.5)/1.5) / log(8)`，N 是切片数，即用词项只出现于一个切片时的最大 IDF 比例调整分数规模。N=11 时门槛为 8.0；小语料不直接套用基准的绝对分数。分数在六位小数舍入前过滤。该缩放只是工程策略，不是已证明跨语料有效的标准化公式。

校准前无答案题最高候选分数分别为 `no_equity=2.393011`、`no_catering=7.758297`、`no_wifi=0.717017`。目标集最低正确片段分数为 `equipment_return=8.009893`，与最高无答案分数间隔很窄，阈值有明显的语料依赖和过拟合风险。

## 实际结果

| 题集与指标 | 不过滤 | 严格门槛 |
| --- | ---: | ---: |
| spans 有答案 Recall@5 | 1.0 | 1.0 |
| spans 有答案 P@5（分母固定 5） | 0.236364 | 0.236364 |
| spans 有答案 MRR | 0.954545 | 0.954545 |
| spans 无答案误命中 | 3/3 | 0/3 |
| spans 有答案实际返回片段相关比例 | 13/37 | 13/17 |
| regression 通过题数 | 24/24 | 23/24 |
| regression Recall@5 / MRR | 1.0 / 0.975 | 0.95 / 0.925 |
| regression 无答案误命中 | 0/4 | 0/4 |
| challenge 通过题数 | 25/25 | 16/25 |
| challenge Recall@5 / MRR | 1.0 / 0.896825 | 0.595238 / 0.595238 |
| challenge 无答案误命中 | 0/4 | 0/4 |

`regression` 和 `challenge` 每题预热 1 次、测量 3 次，不将重复次数算成独立题数。challenge 的不过滤对照是在同一进程内临时设置 `MIN_BM25_SCORE=0` 后调用现有评测入口取得，没有修改源码；其实现指纹指向含门槛源码，复现时必须同时记录该临时设置。

历史 regression 唯一新增误拒为 `long_document_tail`，原正确分数为 5.187733。challenge 未通过题为 `challenge_production_approval`、`challenge_offline_training`、`challenge_online_training`、`challenge_visitor_booking`、`challenge_visitor_return`、`challenge_p2_timing`、`challenge_small_purchase`、`challenge_purchase_acceptance`、`challenge_training_comparison`。两个严格评测命令都返回 1，完整保留失败报告，未放宽通过条件。

## 验证与产物

- 新增有答案召回检查与三道无答案拒答检查，先观察无门槛实现失败，再校准过滤；最终全量 pytest 75 项通过。
- 现有评测命令：`python eval_retrieval.py --suite spans --search-mode bm25`、`--suite regression --search-mode bm25` 和 `--suite challenge --search-mode bm25`，分别另存报告。
- 原始报告在忽略提交的 `output/evaluation/`：`bm25-policy-before.json`、`bm25-policy-final.json`、`bm25-regression-before.json`、`bm25-regression-final2.json`、`bm25-challenge-unfiltered.json`、`bm25-challenge-final2.json`。

这是严格拒答与召回率的显式取舍，不是无损改进。校准集已参与调参，不能称为独立测试集；尤其 challenge 的显著召回损失说明，不应直接外推到其他资料。后续需要独立语料验收与人工审查，而不是仅根据三道无答案题宣称 BM25 可以可靠判断答案存在。

## 本轮复查：长文档与 challenge 召回

本轮没有接受新的评分或查询改写，先在 `test_bm25_search.py` 增加了两条聚焦回归：一条锁定 `long_document_tail` 与 `no_catering` 的原始分数顺序，防止用降低门槛换取长文档召回；另一条锁定 challenge 当前严格门槛下的九个漏题。相关测试通过，但它们记录的是已测边界，不代表这些漏题是期望行为。

复查结果与现有报告一致：`spans` 为 Recall@5=1.0、P@5=0.236364、MRR=0.954545、无答案误命中 0/3；`regression` 为通过 23/24、Recall@5=0.95、MRR=0.925、无答案误命中 0/4；`challenge` 为通过 16/25、Recall@5=0.595238、MRR=0.595238、无答案误命中 0/4。三份本轮报告分别为 `output/evaluation/bm25-spans-investigation.json`、`bm25-regression-investigation.json` 和 `bm25-challenge-investigation.json`；两个有答案题集命令按既定失败门槛返回 1。

针对候选方案做了只读计算探针，未改写源码：

- 把 `b` 从 0.75 降到 0.25 并保留 8.0 门槛，可把长尾片段分数从约 5.19 提高到约 10.16，但 regression 仍为 0.95，且漏题从长尾转移到其他短片段；这不是无损修复。
- 在 `b=0.75` 下把门槛降到 4.0，regression 有答案召回可回到 1.0，challenge 有答案 Recall@5 可到约 0.952，但 `no_catering` 的 7.758297 分候选会被放行，破坏三题无答案 0/3 的硬约束。
- 临时加入面向 challenge 词汇的同义扩展能提高部分题分数，但同样会抬高 `no_catering`，且扩展词表直接由这组固定虚构资料反推，属于明显过拟合，不纳入实现。

因此当前实现保持不变：单一 BM25 分数门槛无法同时覆盖长文档尾部、challenge 同义改写和三题严格拒答。后续可在独立语料上单独评估长度校正、受控同义词资源或二阶段证据判别；在此之前不能把本轮 challenge 召回损失包装成通用结论。
