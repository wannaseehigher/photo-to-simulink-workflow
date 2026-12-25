# SimuGen 论文精读事实表（供溯源）

来源：SimuGen: Multi-modal Agentic Framework for Constructing Block Diagram-Based Simulation Models，
arXiv:2506.15695（https://arxiv.org/abs/2506.15695 ）。PDF 当前存于本机
`C:/Users/Administrator/WorkBuddy/2026-12-17-21-48-02/papers/simugen.pdf`（**本机路径，换机器请从
arXiv 重新下载**），文本提取于同目录 `simugen_read/content.md`（1039 行）。所有数字均逐段核对过原文。

## 核心数据（已核实，可放心引用）

| 数据 | 数值 | 原文位置 |
|---|---|---|
| 角色数 | 6 个：Investigator / Unit Test Reviewer / Block Builder / Executor / Debug Locator / Report Writer | 第4页 §3.1（第6页另称"five agents"，疑未把 Executor 计入，原文自身不一致） |
| o4-mini 平均准确率 | 94.5% | Table 2 |
| GPT-4.1 平均准确率 | 83.2% | Table 2 |
| 去掉 Reviewer | 86.21% | Table 4 "w/o Unit Test Reviewer" |
| 去掉 Debug Locator | 83.9% | Table 4 "w/o Debug Locator" |
| 两个都去掉 | 51.7% | Table 4 "w/o All" |
| 平均成本/耗时 | $0.17 / 275.41 秒 | Table 3 |
| 准确率定义 | ½·(block匹配率 + connection匹配率) | 公式(1)，第7页 |
| 数据库规模 | 50 种 Block 的 Full Block Description + ChromaDB RAG | 第5页 §3.2、附录 D |
| 评测集 | 9 个案例，Block 5–14 个、连线 5–20 条，4 个领域 | Table 1 |

## 附录 C 原始 prompt 判决细节（已核实）

- **Investigator Round 1**：列全部 Block（含无标注但被使用的）；同类型多实例主动编号；名称禁含 `/`；
  图中"NEVER include a SUBSYSTEM"；末尾输出 `{ "request_blocks": [...] }` JSON。
- **Investigator Round 2**：先定视觉标签再映射真实端口名；`<->` 左输出右输入不可翻转；
  扇出从输出侧写多条；专用输入端口不可重复连（例外 Electrical Reference / Solver Configuration）；
  端口数依赖参数时才声明（如 Sum 的 `Inputs`）。
- **Unit Test Reviewer 8 项**：①Block列表存在 ②多余Block ③名称格式 ④连线格式 ⑤参数校验
  ⑥重复连接 ⑦连接类型 ⑧完整端口。输出 `{ "Investigator_unit_test_pass": bool }`。
- **Block Builder**：只用 add_block/add_line；set_param 严格限于端口数/连接相关参数；代码完整无省略。
- **Debug Locator**：定位 5–10 行可疑代码 + 5–10 行相关代码；先比对代码连接配置与 Investigator
  描述是否一致 → 查端口参数 → 查其它原因 → 都不是则判 `Investigator_error=true`，**此时不给改码建议**，
  回退让 Investigator+Reviewer 重审。
- **Report Writer**：四段式（做什么 / 主要步骤 / 每步理论与数学模型 / 每步如何代码实现）。

## 论文自身局限与已知不一致（如实记录）

- 论文自报准确率是**结构匹配度**，作者自己承认这不等于仿真物理行为正确。
- 评测集强制无 Subsystem，因此"层级说明处理嵌套"无数据支撑。
- 状态事件（State Event）类准确率偏低（o4-mini 73.3%），作者归因于预训练中事件类 Block 图像不足。
- 第4页说 6 agents，第6页说 5 agents，原文不一致。
- "图相似度 94.64%"是 **DiagramDiff**（流程图重建）的数字，不是 SimuGen——切勿混用。

## 我之前纠正过的不严谨（防止重犯）

1. "8 项校验"曾混用本地 skill 的变体版与论文权威版——**以本文件的论文版为准**。
2. "放大图像复核"曾说是本方法独有优势——论文 o4-mini 本就会按 Reviewer 反馈 zoom in，**非独有**。
3. "层级先验补 Subsystem"是设计增量，**未经论文验证**，不得当作已证实优势宣称。
4. 曾把 DiagramDiff 的 94.64% 与 SimuGen 数字并列，易误导——**分属不同任务，不可混列**。

## 调研过的其它方案（背景，非本方法依据）

SimuGen（arXiv 2506.15695，主依据）、MathWorks Copilot + Agentic Toolkit（官方生成式 AI 路线）、
Vi-Graph（Qwen3-VL-2B 微调，图相似度 0.581→0.740）、Flowchart2Mermaid（arXiv 2512.02170）、
SeeTheFlow（结构先验，连接 F1 +30pp）、DiagramDiff/DTRT/PGA-SFT（CVPR 2026）、
白板转代码 ResNet-50（89% 分类准确率）、传统 OCR+OpenCV（图相似度 0.738）。
注意：未穷尽"全世界最优"，工业界大量方案闭源；本 method 的"最优"指**对本机环境最合适**，非宇宙第一。
