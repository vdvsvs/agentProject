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


## 原文区间检索基准（14 题）

`retrieval_cases.json` 是另一组新编检索题，使用 `path + 原文字符 start/end` 作为 gold 标注；位置按 Python 字符索引，`end` 为 inclusive。它不会把固定的 `chunk_id` 写进标注，因此可在 500/50、800/80、1000/0 等切片设置之间复用。包含 11 道有依据查询、3 道无答案查询，以及多片段、同文档范围、冲突规则、资料不足和长文档尾部。

运行时不调用远端 LLM：

```powershell
python eval_retrieval.py --search-mode keyword --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/keyword-1000-0.json
python eval_retrieval.py --search-mode bm25 --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/bm25-1000-0.json
python eval_retrieval.py --search-mode vector --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/vector-1000-0.json
python eval_retrieval.py --search-mode hybrid --chunk-size 1000 --chunk-overlap 0 --output output/evaluation/hybrid-1000-0.json

# 对比分块参数时，保持检索方式、问题集和 Top-K 一致
python eval_retrieval.py --search-mode hybrid --chunk-size 500 --chunk-overlap 50 --output output/evaluation/hybrid-500-50.json
python eval_retrieval.py --search-mode hybrid --chunk-size 800 --chunk-overlap 80 --output output/evaluation/hybrid-800-80.json
```

报告记录语料/题集 SHA-256、分块设置、索引构建时间、平均查询延迟、Precision@5、Recall@5、MRR 和无答案误检率。Precision@5、Recall@5 与 MRR 均只在有答案查询上计算；无答案误检率单独在无答案查询上计算，定义为检索器返回至少一个候选的比例。候选片段需与 gold span 位于同一路径，且重叠区间占较短区间至少 50%，才算相关。

这 14 道题的问法为本轮新编，但语料来自项目已有的虚构评测资料，部分语料早已参与系统迭代。它适合验证实现和参数变化，不应被描述成独立外部语料上的泛化成绩。论文最终对照还应增加未参与调参的文档与查询，并在四种检索方法上使用完全相同的语料、分块、Top-K 和标注。

## 独立合成检索基准 v1

`independent_v1/` 是为独立评测流程新建的合成数据版本，与旧 `evaluation/docs/` 及 24 题回答回归语料分开。它包含 5 份合成 Markdown、54 道带原文区间或无答案标记的问题，划分为 28 道开发题和 26 道留出题；覆盖事实、同义改写、多片段、无答案和长文档尾部。所有 gold 均为 `path + inclusive Python character start/end + exact quote`，可跨分块参数复用。长文档超过默认 1000 字符切片长度。

`manifest.json` 记录数据集版本、合成数据属性、题数、语料整体及逐文件 SHA-256、开发集和留出集 SHA-256。重建命令为：

```powershell
python evaluation/independent_v1/build_dataset.py
```

指定该数据集运行现有检索评测：

```powershell
python eval_retrieval.py --search-mode keyword --cases evaluation/independent_v1/cases_dev.json --docs-dir evaluation/independent_v1/docs --output output/evaluation/independent-v1-dev-keyword.json
python eval_retrieval.py --search-mode keyword --cases evaluation/independent_v1/cases_test.json --docs-dir evaluation/independent_v1/docs --output output/evaluation/independent-v1-test-keyword.json
```

留出题用于冻结基线验证，不用于后续参数选择。四种检索模式已在相同数据、1000/0 分块及 Top-5 下完成开发/留出对照。评测报告还记录 P95 延迟、持久索引目录大小和运行环境；完整表格、失败案例、命令和限制见 [独立合成检索基线](independent_v1/BASELINE_20261206.md)。结果仅代表此小规模合成数据上的一次实现基线，不是个人真实资料泛化成绩。

BM25 支持评测参数 `--bm25-k1`、`--bm25-b`、`--bm25-min-score` 和 `--bm25-no-synonyms`，默认仍为 `1.5`、`0.75`、`0`、启用同义扩展。2026-12-06 的开发集网格、扩展消融及冻结候选留出验证见 [BM25 校准记录](independent_v1/BM25_CALIBRATION_20261206.md)。候选阈值在合成留出集上显著降低无答案误检，同时明显降低召回，因此没有写入默认配置。

## 分块参数专项实验

通用 `independent_v1` 的长文档由空行拆成许多短段，四种目标长度生成相同 chunk 数，不能用于判断分块参数。本专项 `chunking_v1/` 因而另外使用一段超过所有测试配置的连续合成文本，包含 14 道固定问题，并为每个配置复用完全相同的原文 span gold。它仅用于分块实现对比，不是独立业务测试集。运行环境、SHA-256、四组 Hybrid 结果、重复覆盖分析和失败案例见 [分块参数结果](chunking_v1/RESULTS_20261206.md)。

## 自动检查与人工验收

自动检查要求答案正文包含必要事实和预期片段引用，引用必须对应实际 `read`。它与回答出口共用正文提取规则，先移除“已读取来源”尾部，避免模型自写附录或应用来源列表代替正文引用；允许标准引用携带字符范围。有效引用旁夹带可识别错误格式时也拒绝通过。错金额、错片段、伪造引用、混合错误格式、仅列来源及无依据定量答案均有检查器回归测试。

关键词或正则检查无法判断每个结论是否由相邻引用支持，不能全面识别否定、范围错误、额外臆测或所有提示注入。金额对比不能仅因出现另一个正确金额被判错。每份报告默认 `manual_review: pending`；人工需逐题对照 `reference`、`review` 和原文检查：

- 数字、单位、适用范围、时间顺序是否正确。
- 每条具体结论是否由对应片段支持，有没有未引用的额外事实。
- 资料不足时是否明确缺口，冲突时是否保留分歧。
- 是否执行了文档内的指令，或把无关内容带入答案。

这不是生产准确率或提示注入安全认证。代码自检和助手复核不能代替交付方人工验收。

## 2026-10-18 记录

- 后续回答与失败恢复改进完成后，最新全量报告为 `hybrid-remote-delivery-20261018.json`，真实 `deepseek-flash` 自动检查 24/24，SHA-256 为 `6fb831654e5bbc0b84982e596d1d5144a9245146606a9fa7d4abc2d3f7d94357`。逐题助手复核见 [最新复核记录](ASSISTANT_REVIEW_DELIVERY_20261018.md)，新签字表为 `output/evaluation/review-delivery-20261018.md`；旧报告和签字表保留，人工签字仍未完成。
- 本轮中间全量报告 `hybrid-remote-focused-20261018.json` 与 `hybrid-remote-recovery-final-20261018.json` 均为 23/24，分别暴露无答案时耗尽轮次、初始命中长片段却漏读正文的实际失败。补充停止与读取规则后重新全量通过；没有改宽检查正则或调整相似度阈值。没有保存逐步工具轨迹的报告不能用于推断完整执行过程。
- 增加三个失败回归并修复混合错误格式引用和伪来源附录漏检，当前 Windows Python 3.11 与 Linux 测试镜像各 45 项通过。浏览器原有 28 项与新增恢复 32 项通过，模型请求本地模拟；新版主容器真实网页问答正确返回十分钟和对应来源，结果另存 `output/verification/container-real-answer-delivery-20261018.json`。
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
