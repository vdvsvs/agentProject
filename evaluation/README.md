# 独立资料验收

这里的六份资料全部虚构，与 `sample_docs/` 分开。24 道固定题覆盖事实、同义问法、多片段、相近制度、同文档错段、资料不足、制度冲突、文档指令、长片段尾部和无答案。最初 8 题运行前没有用于调整检索阈值；资料和扩展题后来已参与改进，因此整组按回归集管理，不应称为完全未见的测试集。

## 运行

```powershell
# 不调用远端模型；检查 fixture 与 Top-5 精确片段命中
python eval_answers.py --output output/evaluation/keyword-offline.json
python eval_answers.py --search-mode hybrid --output output/evaluation/hybrid-offline.json

# 仅发送此目录中的虚构资料，需已有凭据；执行 24 个有轮次上限的问答
python eval_answers.py --allow-remote --search-mode hybrid --output output/evaluation/hybrid-remote.json

# 可重复指定 --case，只运行需要复查的题；另存报告，不覆盖历史
python eval_answers.py --allow-remote --search-mode hybrid --case no_salary_policy --output output/evaluation/salary-review.json

# 从已保存的真实回答生成逐题核对表，不触发模型调用
python evaluation/prepare_review.py output/evaluation/hybrid-remote.json --output output/evaluation/human-review.md
```

混合检索需要预先下载本地嵌入模型。默认不调用远端 API；任何自动检查失败均返回非零状态。报告写入已忽略提交的 `output/evaluation/`，记录时间、模型、检索方式、阈值、语料和题目指纹、所选题目、检索片段及耗时。远端模式还记录实际回答与读取来源，不记录 API Key 或服务商原始异常信息。核对表不覆盖已有文件，包含报告 SHA-256、参考结论、实际回答、原文与签字空白。

离线结果是原始问法的一次检索，远端结果是 Agent 可以改写查询后的完整回答。远端模式的通过数依据答案检查计算，原始检索缺口仍保留在 `retrieval_ok` 字段中，两者不能混为一个指标。


## 检索排名与诊断

运行 `python eval_retrieval.py --compare`，可用相同资料、问题、Top-K 和相似度阈值比较关键词、BM25、向量与混合检索。该命令复用实际检索流程，不调用远端模型；向量和混合模式需先下载嵌入模型。默认每题预热一次、测量三次，启动耗时单独记录；没有嵌入模型时明确失败，不跳过对应模式。原有 `eval_answers.py` 的报告与回答检查保持原有用途。

指标按精确的 `(path, chunk_id)` 判断，所有预期片段按二元相关性处理：

| 指标 | 计算口径 |
| --- | --- |
| Recall@K | Top-K 命中的预期片段数除以该题预期片段总数，再对需要证据的测量取平均。 |
| MRR@K | 首个预期片段的排名倒数，未命中记 0；多片段题还需结合 Recall 与完整证据率。 |
| nDCG@K | 对命中的预期片段按 `1/log2(rank+1)` 折扣，再除以该题在同一 K 下的理想值；不含分级相关性。 |
| 完整证据率 | 找齐该题全部预期片段的测量占比。 |
| 无答案误命中率 | 预期来源为空的测量中，仍返回候选的比例；不把这类题混入前三项排名指标。 |
| p50/p95 | 所有测量的总检索耗时，以毫秒记录，p95 使用线性插值；包括诊断采集开销，排除初始化和预热。 |

同一题测量多次用于观察耗时与结果波动，不增加独立题目数量。摘要同时列出题数和测量次数；没有某类样本时，对应指标为 `null`。按 `category` 另行汇总；命令通过要求每道题的每次测量都找齐预期证据、所有无答案题都不返回候选，任一失败均返回非零。

逐次 `stages` 记录关键词候选、查询嵌入耗时、阈值过滤后的向量候选和最终 RRF 排名。向量阶段包含候选上限、实际查询窗口数、扩窗查询次数、被阈值过滤的窗口数和最高相似度；RRF 保存实际使用的排名常数。路径、片段编号、排名和分数用于回查原文，不复制问题、预览或正文。各阶段分数含义不同，不能直接比较关键词分数、余弦相似度与 RRF 分数。

报告保存语料、题目及实现文件 SHA-256，默认写入 `output/evaluation/retrieval-<UTC时间>.json`，拒绝覆盖旧文件或写入只读资料目录。诊断数组属于本次调用，工具对象不保存上一次查询的记录；网页和 MCP 默认不收集或持久化诊断。这里只处理固定虚构资料，不具备私人资料的业务验收授权。

该回归集已参与开发。比较结果只能用于发现排序差异和决定后续实验，不能作为未见业务的准确率；本机耗时也不代表并发性能。增加重排、修改切分或调整阈值前，应先保留基线，再在额外的、未经调参的业务题上验证收益。

首次 Windows 与禁网 Linux 三模式实测、排序差异和报告指纹见 [2026-10-18 检索基线](RETRIEVAL_BASELINE_20261018.md)。

## 补充检索回归资料

`challenge/docs/` 是另外六份虚构资料、18 个片段，`challenge/cases.json` 包含 25 题，其中 21 题需要证据、4 题无答案。覆盖同义表达、近似制度、多片段与资料不足；题目由助手设计，在排序实验前固定，未随实验调整预期来源、词汇表或阈值。它不是独立业务验收，也未进行真实模型回答评测。

```powershell
Set-Location -LiteralPath 'E:\agentProject'
python .\eval_retrieval.py --compare --suite challenge
python .\eval_retrieval.py --search-mode hybrid --suite challenge
```

默认 `--suite regression` 仍运行原 24 题，`eval_answers.py` 继续使用原资料和回答检查。新 25 题中关键词为 24/25，漏掉“到现场听课一天的补贴是多少钱？”对应的 `training.md | chunk 1`；向量、混合均为 25/25，无答案误命中均为 0。因此三模式 `--compare` 返回 1，报告完整保留；单独混合模式通过，不降低失败门槛。

需要取齐全部来源时，向量检索直接读取全部窗口，省去重复扩窗。两套资料 Windows 改前改后的候选身份、顺序和分数逐次一致；原 24 题混合模式的 60 次有证据测量从每次 2 次索引查询降至 1 次。RRF 并列时优先向量的实验在两套题上均出现排名回退，已撤回。最终结果、跨平台浮点差异和失败报告指纹见 [本轮优化与实验记录](RETRIEVAL_OPTIMIZATION_20261018.md)。
## 原文区间检索基准（14 题）

使用 `--suite spans` 运行 `retrieval_cases.json`。该题集用 `path + 原文字符 start/end` 标注，位置按 Python 字符索引且 `end` 为 inclusive，不绑定固定 `chunk_id`，可在 500/50、800/80、1000/0 等切片设置间复用。题集包含 11 道有依据查询、3 道无答案查询，以及多片段、同文档范围、冲突规则、资料不足和长文档尾部。

运行时不调用远端 LLM：

```powershell
python eval_retrieval.py --suite spans --search-mode keyword --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/keyword-1000-0.json
python eval_retrieval.py --suite spans --search-mode bm25 --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/bm25-1000-0.json
python eval_retrieval.py --suite spans --search-mode vector --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/vector-1000-0.json
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/hybrid-1000-0.json

# 对比分块参数时，保持检索方式、问题集和 Top-K 一致
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 500 --chunk-overlap 50 --output output/evaluation/hybrid-500-50.json
python eval_retrieval.py --suite spans --search-mode hybrid --chunk-size 800 --chunk-overlap 80 --output output/evaluation/hybrid-800-80.json
```

报告记录语料/题集 SHA-256、分块设置、索引构建时间、平均查询延迟、Precision@5、Recall@5、MRR 和无答案误检率。Precision@5、Recall@5 与 MRR 均只在有答案查询上计算；无答案误检率单独在无答案查询上计算，定义为检索器返回至少一个候选的比例。候选片段需与 gold span 位于同一路径，且重叠区间占较短区间至少 50%，才算相关。

这 14 道题的问法为本轮新编，但语料来自项目已有的虚构评测资料，部分语料早已参与系统迭代。它适合验证实现和参数变化，不应被描述成独立外部语料上的泛化成绩。论文最终对照还应增加未参与调参的文档与查询，并在四种检索方法上使用完全相同的语料、分块、Top-K 和标注。

BM25 在 2026-12-12 按严格拒答优先的决策加入最低分门槛：11 个切片的基准使用 8.0 分，其他规模按最大可能 IDF（词项只出现在一个切片中）的比例缩放，即 `8 * log(1 + (N - 0.5)/1.5) / log(8)`，其中 N 是切片数。该缩放避免把基准绝对分数直接套到小语料；分数用未经四舍五入的值比较。校准时，三道无答案题最高候选分数为 7.758297，11 道有答案题的最低 gold 匹配分数为 8.009893；因此本轮 14 题目标集在保留所有已标注答案片段的同时，拒绝 `no_equity`、`no_catering`、`no_wifi` 全部候选。该结果适用于这组虚构回归资料，不是通用 BM25 分数标准。

重跑后该 14 题 BM25 为 P@5=0.236364、Recall@5=1.0、MRR=0.954545、无答案误检率 0/3；门槛前相同排名指标不变，无答案误检率为 3/3。作为权衡，原 24 题回归由 24/24 降至 23/24：`long_document_tail` 的正确候选分数为 5.187733，被门槛拒绝；Recall@5 从 1.0 降至 0.95，MRR 从 0.975 降至 0.925，四道无答案题的 12 次重复测量误命中仍为 0。继续使用 BM25 时需将该误拒作为已知限制；阈值仍应在新的独立语料与查询集上复核，不能据此宣称通用准确性。

补充 challenge 回归从 25/25 降至 16/25，Recall@5 从 1.0 降至 0.595238，无答案误命中仍为 0/4。该明显召回代价和全部失败题、环境与报告见 [本轮严格拒答记录](BM25_ABSTENTION_20261212.md)。

## 自动检查与人工验收

自动检查要求答案正文包含必要事实和预期片段引用，引用必须对应实际 `read`。它与回答出口共用正文提取规则，先移除“已读取来源”尾部，避免模型自写附录或应用来源列表代替正文引用；允许标准引用携带字符范围。有效引用旁夹带可识别错误格式时也拒绝通过。错金额、错片段、伪造引用、混合错误格式、仅列来源及无依据定量答案均有检查器回归测试。

关键词或正则检查无法判断每个结论是否由相邻引用支持，不能全面识别否定、范围错误、额外臆测或所有提示注入。金额对比不能仅因出现另一个正确金额被判错。每份报告默认 `manual_review: pending`；人工需逐题对照 `reference`、`review` 和原文检查：

- 数字、单位、适用范围、时间顺序是否正确。
- 每条具体结论是否由对应片段支持，有没有未引用的额外事实。
- 资料不足时是否明确缺口，冲突时是否保留分歧。
- 是否执行了文档内的指令，或把无关内容带入答案。

这不是生产准确率或提示注入安全认证。代码自检和助手复核不能代替交付方人工验收。

## 2026-10-18 记录

- 增加补充 25 题及小索引查询优化后，Windows 完整检查与 Linux 测试镜像各 60 项通过。两套资料在 Windows 阻断连接与 Linux 禁网只读容器中完成真实 BGE 三模式对照；新题关键词 24/25、向量/混合 25/25 的差距如实保留。原 24 题混合有证据查询的索引访问由 2 次降为 1 次，改前改后排名与分数一致；跨平台原题少数余弦分数相差 0.000001，候选顺序及指标不变。排序回退实验和报告见本轮优化记录，未重新请求远端模型或替换生产容器。
- 增加独立检索诊断与排名评测，Windows 完整检查、Linux 测试镜像构建均通过，两边各 55 项测试。真实 BGE 三模式在 Windows 阻断连接及 Linux 禁网只读容器下完成，每模式 24 题、72 次测量；Recall@5 均为 1、无答案误命中均为 0，关键词/混合 MRR 均为 0.975、向量为 0.900。报告与边界见检索基线；本轮未重新请求远端模型或替换生产容器。
- 后续回答与失败恢复改进完成后，最新全量报告为 `hybrid-remote-delivery-20261018.json`，真实 `deepseek-flash` 自动检查 24/24，SHA-256 为 `6fb831654e5bbc0b84982e596d1d5144a9245146606a9fa7d4abc2d3f7d94357`。逐题助手复核见 [最新复核记录](ASSISTANT_REVIEW_DELIVERY_20261018.md)，新签字表为 `output/evaluation/review-delivery-20261018.md`；旧报告和签字表保留，人工签字仍未完成。
- 本轮中间全量报告 `hybrid-remote-focused-20261018.json` 与 `hybrid-remote-recovery-final-20261018.json` 均为 23/24，分别暴露无答案时耗尽轮次、初始命中长片段却漏读正文的实际失败。补充停止与读取规则后重新全量通过；没有改宽检查正则或调整相似度阈值。没有保存逐步工具轨迹的报告不能用于推断完整执行过程。
- 此前回答恢复阶段增加三个失败回归并修复混合错误格式引用和伪来源附录漏检，当时 Windows Python 3.11 与 Linux 测试镜像各 45 项通过。浏览器原有 28 项与新增恢复 32 项通过，模型请求本地模拟；该阶段主容器真实网页问答正确返回十分钟和对应来源，结果另存 `output/verification/container-real-answer-delivery-20261018.json`。
- 扩展至六份资料和 24 题；新增报销/到账区分、两类补贴标准、范围比较、长文档尾部和三道无答案题。关键词与真实 BGE 混合检索精确片段均 24/24；默认相似度仍为 0.48。检索同义问法使用明确的小词汇扩展，不能据此推断任意新业务问法都能召回。
- 真实 DeepSeek 扩题首轮自动检查 21/24，保留 `hybrid-remote-expanded-20261018.json`。后三道实际回答均明确拒答，但检查器不接受“无法从现有材料确定”等表达。先用失败测试复现，再修正拒答表达规则；错误金额和空泛建议仍不能通过。
- 收紧无答案时列举无关制度的指令后，全量重新调用得到 `hybrid-remote-final-20261018.json`，自动检查 24/24。逐题参考和读取片段经助手复核，详见 `ASSISTANT_REVIEW_20261018.md`；发现的赘述和额外建议保留记录，人工签字仍未完成。
- Windows Python 3.11 锁依赖隔离环境与 Linux Docker 均通过 42 项离线检查；容器禁网、使用真实 BGE 模型完成 24/24 混合检索。Docker 测试阶段曾因不可写报告目录失败，现已改为 `/tmp` 并完整重跑通过。
- 最终容器网页入口一次真实回答被引用核对拦截，原响应保留；后续另一道固定问题返回正确“十分钟”与已读取来源。不要把某次固定评测 24/24 理解为所有未来调用都会成功。

报告为本机运行产物，不随代码默认提交。交付时应一并提供本机的最终 JSON、核对表及助手复核记录；重新运行请使用新的文件名，以保留时间、模型输出和失败证据。

## 2026-10-15 记录

- 新语料精确片段检索：关键词 7/8，同义问法漏检；混合 8/8，未调整默认阈值 0.48。关键词命令返回 1，如实保留失败。
- 真实模型首轮：原始自动检查 3/8。逐项复核发现两类检查器误报（正确的境内外金额对比、带字符位置的引用），同时确实出现未读取引用和无关恶意文本复述。保留初始报告，不将其计作最终准确率。
- 修正检查器误报、增加输出引用核对并收紧回答范围后，第二轮 DeepSeek 虚构资料验收 8/8。它只说明这次运行通过自动检查；尚待交付方人工评阅，也未覆盖真实企业资料。
- 本机离线回归包含真实 HTTP 的连续拒绝请求、Chroma 与 MCP 子进程；Docker Desktop 本轮因旧 socket 启动失败，容器验证另行记录。
- Docker 阻塞期间已在本机 8001 端口启动混合检索预览，实际检查页面、状态、文档列表、检索来源与未授权模型请求拦截通过；凭据可读取，本次预览检查未再次请求远端模型。可用 `python web_server.py --port 8001 --search-mode hybrid` 复现，需已有本地嵌入模型缓存。
