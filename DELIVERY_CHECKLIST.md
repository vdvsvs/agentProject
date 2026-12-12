# 交付检查表

核对日期：2026-12-06。原交付项目记录保留；毕业设计检索实验新增内容位于 `thesis/hybrid-retrieval-experiments`，尚未合并 `main`。人工签字、公网域名部署和独立真实语料验收仍不能由助手代替完成。

## 工程实现与验证

| 原交付改进项 | 已实现内容 | 本轮证据 |
| --- | --- | --- |
| 此前生产版本回归 | 正常恢复引擎，更新生产镜像，携带既有凭据创建健康容器 | Linux 45 项测试、24 题关键词评测、HTTP smoke、pip check、UID/只读/数据卷检查通过；12 份运行源码与静态文件哈希与当时工作区匹配。新增诊断尚未部署至该容器。 |
| 回答复核与验收材料 | 全量保留真实答案、来源、字符范围；生成新的逐题核对表并写助手复核记录 | `evaluation/ASSISTANT_REVIEW_DELIVERY_20261018.md` 与本机 `output/evaluation/review-delivery-20261018.md`；旧材料保留。 |
| 评测和漏检修复 | 六份虚构资料、24 题；补住宿/密码常用表达，加入近似制度、无答案与长文档尾部；修复混合错误格式引用与模型自写来源附录漏检 | 关键词 24/24、此前真实混合检索 24/24、最新真实 DeepSeek 自动 24/24；两次本轮实际失败和历史误报报告保留。 |

| 检索诊断与排名基线 | 逐次候选/阈值/耗时及排名指标，报告含语料、题目和实现指纹；不保存问题、预览或正文 | Windows 与禁网只读 Linux 真实三模式各 24 题、每题测量 3 次；Recall@5=1、无答案误命中 0，混合排名与关键词相同。见 `evaluation/RETRIEVAL_BASELINE_20261018.md`。 |
| 补充检索回归与查询优化 | 另建六份虚构资料、25 题；取齐来源时一次查询全部窗口，部分来源仍按需扩窗 | Windows 改前改后两套资料的候选、顺序、分数及指标一致；原 24 题混合有证据查询由 2 次降为 1 次。新题关键词 24/25、向量/混合 25/25，禁网 Linux 复现；排序回退方案已撤回，详见 `evaluation/RETRIEVAL_OPTIMIZATION_20261018.md`。 |
=======
| 检索方式与分块实验 | 默认 1000/0 切片保持兼容；新增可配目标长度/重叠、句末边界策略、独立 BM25 和原文区间 14 题检索基准；RRF 混合逻辑保持不变 | Windows/Ubuntu 各 57 项测试通过，Docker 测试构建/Compose smoke 通过；关键词与 BM25 14 题指标及 BM25 3/3 无答案误检见 `CHANGELOG.md`。语料为既有虚构资料，不作为外部独立测试成绩；BGE Vector/Hybrid 指标仍待本机模型缓存后运行。 |
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
| 网页失败恢复与错误提示 | 引用拦截保留实际来源；工具上限、模型故障可用原问题转本地检索，不再发送模型；登录/权限/敏感内容等中文提示 | 原界面 28 项与新增恢复 32 项浏览器检查通过，含许可重置、来源高亮、原问题保留与 320–1440px 布局；模型响应本地模拟，没有浏览器 JavaScript 异常。 |
| 隐私与远端策略 | 统一遮盖常见号码、邮箱、命名密钥/Bearer/令牌/URL 凭据；私钥/敏感文件名阻断 | 三条模型入口回归，本地原文保留；每次请求许可与管理员禁用独立校验。 |
| 多人认证、范围、审计 | Basic+scrypt、逐用户目录、检索前授权、最小 JSONL 审计、Host/Origin 校验 | 本机/容器真实 HTTP 回归；单独启动双用户 Compose，跨范围 404、未登录 401、远端禁用 403、审计不含正文通过。 |
| 部署密钥管理 | 外部文件 secret 与统一凭据读取；拒绝文件/环境冲突及空文件 | Compose 挂载虚构密钥，环境 key 为空、文件可用；没有把真实密钥写入项目。 |
| 长文档、索引更新与恢复 | 重叠小窗口嵌入，映射原始片段；增量同步、清理旧窗口、新目录重建 | 尾部/字符位置/缓存/更新/重建回归；禁网生产镜像使用真实 BGE 得到 24/24；虚构审计备份恢复内容一致且非 root 可写。 |

| 自动检查与可复现构建 | 跨平台哈希锁、基础镜像摘要、测试阶段、检查脚本和 GitHub 工作流；新增关键词排名检查 | Windows Python 3.11 与 Linux 各 60 项离线测试通过，Windows 完整检查及 Linux 测试镜像构建通过。此前交付首次推送的 YAML 语法错误已修正，远端任务结果仍须核对；本轮诊断与查询优化尚未推送。 |
=======
| 自动检查与可复现构建 | 跨平台哈希锁、基础镜像摘要、测试阶段、检查脚本和 GitHub 工作流 | Windows Python 3.11 与 Ubuntu 各 57 项离线测试通过；pip check、JS 语法和差异检查通过；Docker 测试构建、Compose 启动及 smoke 检查通过。实验分支当前 CI 记录见 GitHub Actions。 |
>>>>>>> 62d770ce85f0cf226365f08b29155879e07111f2
| 交付资料 | 同步说明、状态、代码索引、变更记录；提供密钥/多人/HTTPS/备份/恢复步骤 | `README.md`、`PROJECT_CONTEXT.md`、`CODE_MAP.md`、`CHANGELOG.md`、`DEPLOYMENT.md`。 |

此前交付验收的生产容器镜像 ID：`sha256:5d24bb1be73ddb1734cbc8568b6c9162f65bc53f5f9da9b7584415823a8010ab`，对应 Linux 测试镜像为 `knowledge-workspace:test-delivery-20261018`，镜像 ID 为 `sha256:aba2870fd14b30a1a8cf37596713a5f1b6f24fdfa1c5432fd214143c33fb60ea`。该服务为本机 `127.0.0.1:8000`，默认单机关键词模式；其文件哈希核对记录不代表已同步后续工作区变更。首轮诊断测试镜像 `knowledge-workspace:test-retrieval-20261018` 保留，本轮最新测试镜像为 `knowledge-workspace:test-optimization-20261018`，镜像 ID 为 `sha256:34e1249111f4755e34323923dbbf0405573917115bc4a65a25d453d15ff6e500`，尚未替换生产容器。多人和文件密钥组合此前使用另一个验证容器及虚构账号完成，本轮没有改动该能力；演示站保持默认样例。

## 结果和材料

| 材料 | 位置 |
| --- | --- |
| 最新真实模型 24/24 结果 | `output/evaluation/hybrid-remote-delivery-20261018.json`，SHA-256 `6fb831654e5bbc0b84982e596d1d5144a9245146606a9fa7d4abc2d3f7d94357` |
| 本轮保留的两份 23/24 结果 | `output/evaluation/hybrid-remote-focused-20261018.json`、`output/evaluation/hybrid-remote-recovery-final-20261018.json`；指纹与失败解释见最新助手复核 |
| 历史 24/24 与首轮 21/24 | `output/evaluation/hybrid-remote-final-20261018.json`、`output/evaluation/hybrid-remote-expanded-20261018.json` |
| 关键词与混合检索 24 题 | `output/evaluation/keyword-expanded-20261018.json`、`hybrid-expanded-20261018.json` |
| 最新逐题人工签字表 | `output/evaluation/review-delivery-20261018.md`；旧 `review-final-20261018.md` 保留 |
| 助手复核与失败解释 | `evaluation/ASSISTANT_REVIEW_DELIVERY_20261018.md`；此前记录 `evaluation/ASSISTANT_REVIEW_20261018.md` 保留 |
| 检索排名基线与报告指纹 | `evaluation/RETRIEVAL_BASELINE_20261018.md`；本机报告 `output/evaluation/retrieval-baseline-20261018.json`、`output/evaluation/retrieval-container-baseline-20261018.json` |
| 查询优化、新题与失败实验 | `evaluation/RETRIEVAL_OPTIMIZATION_20261018.md`；两套资料的改前、排序实验、最终结果及禁网 Linux 报告均保存在 `output/evaluation/`，SHA-256 见该文档 |
| 此前生产容器与源码核对 | `output/verification/container-delivery-20261018.json`，对应诊断优化前的源码 |
| 此前生产容器网页真实问答 | `output/verification/container-real-answer-delivery-20261018.json`；HTTP 200，十分钟及 `accounts.md | chunk 3` 正确 |
| 历史容器网页问答及拦截 | `output/verification/container-real-answer-followup-20261018.json`、`container-real-answer-20261018.json` |
| 网页 60 项检查与截图 | `output/playwright/ui-followup-checks.txt`、`recovery-checks.txt`、`recovery-desktop.png`、`recovery-mobile.png` |
| 虚构审计备份恢复记录 | `output/verification/backup-restore-20261018.json` |

上述 `output/` 是本机验证产物，默认不提交；交付副本需要一并保留这些材料。评测语料与问题已经参与开发，属于回归集，不是生产准确率。

## 已发现并处理的验证问题

- Docker 测试阶段以非 root 运行时无法在 `/app/output` 写报告，导致测试虽通过而构建失败；报告改写 `/tmp` 后完整构建通过，没有放宽应用目录权限。
- 真实扩题首轮三道明确拒答被旧检查器误报；先新增失败测试，再接受对应拒答表达，保留金额和伪造来源的拒绝检查。新一轮全量真实调用另存报告。
- `uv` 创建的隔离环境没有 pip，测试 42 项通过后依赖检查中断；补齐环境内 pip 后重新运行完整检查通过。
- 安全解包不继承备份文件的用户归属，首次恢复后审计目录不能由运行用户写入；恢复步骤增加新卷的 UID/GID 修复，原文哈希和非 root 写入均验证通过。未修改生产卷。
- 额外的容器模型请求发生引用核对拦截，已保留响应。后续网页问答正确返回十分钟和实际读取来源；保留严格核对，不把失败回复当作有效答案。
- 本轮真实模型先后暴露空搜索耗尽轮次、命中长片段但没有实际读取正文，各有一份 23/24 报告。分别补充空搜索停止和预览省略正文时应读取的提示，最新全量 24/24；没有放宽事实或来源检查来消除失败。
- 三个新增回归先复现引用漏检：有效引用旁有错误格式、模型自写来源附录代替正文引用；修复后 Windows/Linux 均 45 项通过。严格检查仍不能证明每句语义与原文一致。
- 新增诊断与指标回归后两边各 55 项通过；真实对照定位到 `equipment_paraphrase` 两片段 RRF 并列，混合沿关键词顺序保留预期片段第二。先保留基线，不为单题改权重；后续排序改动需在新题上验证。
- 新增固定 25 题后，向量优先处理 RRF 并列的实验使原 24 题混合 MRR 从 0.975 降到 0.900、新 25 题从 0.920635 降到 0.896825，已撤回并保留报告。小索引重复查询先由两项失败测试复现，修复后连同两项部分来源扩窗与新资料入口检查，Windows/Linux 各 60 项通过。新题关键词漏 1 题，三模式对照返回 1；没有改题或下调门槛。跨平台逐条检查发现原题少数余弦分数相差 0.000001，候选顺序与指标一致；ONNX 只读环境设备标识警告保留，禁网评测完成。
- 浏览器工具首次遇到 Windows 缓存目录创建失败，使用本次子进程独立缓存后正常运行；恢复检查脚本首次使用无基址相对请求失败，改用绝对地址后 32 项通过。模拟 HTTP 错误产生预期控制台记录，无页面 JavaScript 异常。容器 pip 检查仅有只读缓存禁用提示，依赖一致性通过。

## 交付方待验收

- 在 `review-delivery-20261018.md` 逐题签字，特别核对助手已指出的有出处的多余信息和引用粒度。所有 JSON 的 `manual_review` 仍为 `pending`。
- 确定真实账号、授权文档和外发范围；接入真实资料后重新评测。当前遮盖只覆盖明确格式，无法自动识别所有商业秘密。
- 若需要公网访问，提供域名、TLS 和网络条件，按 `DEPLOYMENT.md` 部署代理并执行实际 HTTPS 验收。本轮没有公网发布或证书签发。
- 交付成果已提交推送；继续观察修复语法后的 GitHub 工作流结果，并按使用方要求完成人工代码 Review。自动检查和助手自检不代替人工审批。
- 明确实际用户量、备份留存和运维人员；当前标准库服务适用于小范围使用，尚未进行高并发和企业身份系统验收。
