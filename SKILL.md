---
name: photo-to-simulink-workflow
description: |
  把 Simulink 框图照片（或截图）复现为可运行 .slx 模型的最优方法论总纲。当用户发来框图照片并说
  "按我的方法复现 / 拍照复现 Simulink / 看图建模型 / 复现这个框图 / 照片转 Simulink"时使用。
  本 skill 定义思维链、六阶段流水线、双反馈闭环与诚实边界；具体执行（知识库、代码模板、端口名、
  环境路径）交由 simulink-screenshot-to-model skill 完成。当用户质疑方法可靠性或要求溯源时，
  引用 references/paper-facts.md 中的论文核实数据。
agent_created: true
triggers:
  - 按我的方法复现这张图
  - 拍照复现 simulink
  - 照片转 simulink 模型
  - 看图建 simulink 模型
  - 复现这个 simulink 框图
  - 我发的 simulink 截图
---

# 照片复现 Simulink · 最优方法论

这是"从框图照片复现 Simulink 模型"的**方法论总纲**——定义怎么想、怎么判、边界在哪。
具体动手（Block 知识库、库路径、端口真实名、代码模板、环境路径）交给执行层 skill：
`simulink-screenshot-to-model`。本 skill 管"大脑"，那个 skill 管"手"。

## 一句话心法

**照片定拓扑、层级定边界、参数定行为、知识库定端口、双闭环兜底、MCP 落地、主干物理+旁路标签。**

最后一句是**布线规整的铁律**（阶段 3.5，纯视觉层）：算法主干用物理直连保住可读的流向，观测旁路与跨级扇出用 Goto/From 标签避免绕线；只动摆位和走线方式，**绝不改信号连接关系与任何参数**。官方 API（arrangeSystem / routeLine / 延迟布线）+ 完整坐标模板见执行层 skill 的 `references/layout_and_routing.md`。

**建模规范基线**：从拍照到交付的每一层都受 MAB v6.0（原 MAAB）建模规范约束——命名字符、信号流方向、模块尺寸、字号、Goto/From 作用域、禁止悬空线与重叠交叉等，完整 167 条速查表与官方 PDF 在执行层 skill 的 `references/modeling_guidelines_full.md` 与 `references/mab_guidelines_v6.pdf`。遇到"图这样画合不合规"的疑问，先查速查表 ⭐ 条目，再查 PDF 逐字原文，不凭印象作答。

## 本方法论的来路与可信度（回答"为什么信这套"时先读这里）

这套流程不是拍脑袋，是从公开方案调研 + 精读 SimuGen 论文原文（arXiv 2506.15695，PDF 已下载
并逐段核对）后综合而来。可信度分三档，**对用户必须如实区分，不得混淆**：

| 档位 | 内容 | 依据 |
|---|---|---|
| 论文实证 | 6 角色分工、双闭环、8 项合规检查、Debug 判决树、截图驱动 | 论文正文 + 附录 C 原始 prompt，数字已逐条核实 |
| 环境增量 | MATLAB MCP 直连（省 Python 中间层，报错即时读改） | 本地实测 MCP 桥通，SimuGen 原版没有 |
| 未验证扩展 | 用用户给的层级说明处理 Subsystem | 方向合理，但论文评测集强制无 Subsystem，**无数据支撑** |

关键实证数字（详见 `references/paper-facts.md`）：o4-mini 平均 94.5%；去掉 Reviewer 掉到 86.21%，
去掉 Debug Locator 掉到 83.9%，两个都去掉只剩 51.7%。**双闭环是准确率的主要来源，禁止跳过。**

## 何时用、怎么用

1. 收到照片 + 用户说明 → 先走"阶段 0 输入闸门"，判断图像质量、索取层级与关键参数。
2. 按六阶段流水线推进，每阶段开始时向用户同步在做什么。
3. 遇判定分歧，查 `references/methodology.md` 中对应阶段的思维链细节。
4. 被质疑方法可靠性、或需要报数字来源 → 查 `references/paper-facts.md`，不要凭记忆报数。
5. 真正搭建模型、写代码、查端口 → 切到 `simulink-screenshot-to-model` skill 执行。

## 六阶段流水线 + 双闭环

```
阶段0 输入闸门 → 阶段1A 列Block → 阶段1B 解析连线
     → 阶段2 Reviewer(8项合规) ──false──► [闭环一] 定向放大原图重认 → 回阶段1
     → 阶段3 Builder(MCP直连)
     → 阶段3.5 布局布线(主干物理+旁路标签, 不改逻辑)
     → 阶段4 Executor+Debug ──Investigator_error──► [闭环二] 重审连线描述 → 回阶段1B/2
     → 阶段5 Report Writer(四段式)
```

| 闭环 | 回退路径 | 触发条件 | 论文消融影响 |
|---|---|---|---|
| 闭环一 | Reviewer → Investigator，定向裁切放大原图对应区域重读 | `unit_test_pass = false` | 94.5% → 86.21% |
| 闭环二 | Debug → Investigator+Reviewer 重审描述，**不给改码建议** | `Investigator_error = true` | 94.5% → 83.9% |

两个都去掉 → 51.7%。每轮闭环都要向用户同步"第几轮、遇到什么"，迭代上限 6 轮。

## 阶段 0：输入闸门（图像质量）

- 看照片前先判质量。模糊、倾斜、反光、密集到分不清端口的照片**不要硬认**——直接告诉用户哪块看不清，请其重拍或补文字。
- 向用户索取三样：照片（定拓扑）、层级结构（定 Subsystem 边界，纯视觉最弱项）、关键参数（增益/分子分母/初始条件，定行为）。缺失时按"诚实边界"处理，不瞎猜。
- **分层输入协议（多层照片，2026-12-26 端到端实测后固化；同日增补向导模式）**：
  - **向导模式（默认，推荐）**：AI 主动指挥拍摄，**深度优先逐棵收齐**。流程：
    1. 顶层一张 → 识别 → 回"子系统清单（名称+端口数）"请用户确认；
    2. 逐条指挥拍摄，指令必须带**完整导航路径 + 预期端口数**：
       "请打开 `根 ▸ A` 拍它的内部，它应该有 2 个端口（1 入 1 出）"；
    3. 每收到一张**立即验收**：质量闸门 + 端口对账（内部 In1/Out1 数 = 顶层该子系统边界端口数）→
       当场复述该层结构请用户确认；内部若又发现子系统，插入指挥队列继续深度优先；
    4. 一棵子树收齐明确宣布："A 已全部收齐，现在开始 B"；全部收齐后复述整棵层级树，
       确认后才进 Builder。
  - **结构化台账（大规模必做，2026-12-26 十模块×五层实测后固化）**：每层识别完立即追加写入
    `executor_ledger.json`（格式见 `scripts/reconcile.py` 文件头注释）：每层的 blocks
    （名称/类型/in/out/subsystem）、lines、params_unknown。收齐后跑
    `scripts/reconcile.py executor_ledger.json` 做机械对账（引用完整性、块名唯一、连线端点存在、
    父子端口数对账、待补参数引用），**AI 只看差异报告**——数数级校验归脚本，判断归 AI。
    台账同时是抗上下文压缩的重建依据：长会话中重建以台账为准，不必回读全部照片。
  - **闭环一前置（2026-12-26 修订）**：层内识别凡遇参数/端口标注不确定，**当场**就用
    `crop_zoom.py` 定向放大重读——不要等 Reviewer 报问题、更不要先声明占位再事后补救；
    放大后仍不可读才记入该层 `params_unknown`（附 reason）。
  - **模板确认（大规模提速）**：某层与已确认层疑似同构时，向用户一句确认
    "X 的内部和 Y 的一样吗？"——确认后复用识别结果；`reconcile.py` 机械兜底，
    防"看着一样其实差一条线"。
  - **参数补充单**：进 Builder 前把各层 `params_unknown` 汇总成一张清单请用户**一次性**填写；
    用户不提供的用声明过的占位值交付并在四段式报告中列出，不逐块零散追问。
  - **批量模式（备选）**：用户一次发齐所有层级图，AI 用端口对账认领归属
    （多个候选都匹配才追问消歧），缺哪层明说；跨层校验 Goto/From 标签与命名一致性。
  - 通用铁律：对不上带具体疑点退回重拍，**绝不猜层级**；手机拍照建议拍进 Simulink
    编辑器面包屑路径让照片自证层级、传原图防压缩、拍前放大画面；
    屏幕/截图导出建议 **150dpi 以上**（110dpi 实测曾把两位数增益渲染成残损字形）。

## 结构 vs 行为的硬边界（精读澄清，不可含糊）

- 论文准确率只算 block + connection 匹配率，`set_param` 严格限定在影响端口数量/连线的参数。
- 故本方法**只保证结构复现，不保证跑出正确物理结果**。
- 增益值、传递函数系数等行为参数属论文范围之外：用户明确提供才写入，并说明这是超出论文的扩展。
- 绝不未经用户确认就用猜测的行为参数 `set_param`——那会把"结构正确"伪装成"行为正确"。

## 识别与判决要点（详细推理见 references/methodology.md）

- **Investigator 两轮**：Round1 列全部 Block（含无标注但被使用的，同类型多实例主动编号，名称禁含 `/`）；Round2 先认视觉端口标签再映射知识库真实端口名，严格"左输出 <-> 右输入"，一个输出连多输入从输出侧写成多条。
- **端口复用**：只有"专用输入端口"不可重复连；物理端口（LConn/RConn 等）可复用；判断只依据知识库明确标注，不推断。端口数依赖参数时（如 Sum 的 `Inputs`）才声明参数。
- **Reviewer 8 项**：只查"是否符合 Simulink 建模标准"，**查不了连线正确性**；其价值是逼 Investigator 重查。输出 `Investigator_unit_test_pass` 布尔闸门。
- **Debug 判决树**：先比对代码连线配置与 Investigator 描述是否一致 → 再查端口参数 → 再查路径等其它原因 → 都不是才判 `Investigator_error=true` 并回退重审。
- **放大复核**：Reviewer 指出问题后，定向裁切放大原图对应区域重读（这是论文 o4-mini 的机制，非本方法独创，勿当用户 unaware 的亮点吹嘘）。

## 与用户交互契约

- 每阶段开始同步"正在做什么"；阶段 0 看不清就问，不硬猜。
- 调试时同步轮次与问题；闭环触发时说明为什么要退回。
- 交付：能打开的 `.slx`（按用户规则放 D 盘数据区，如 `D:\workbubby\`）+ 四段式报告（做什么 / 主要步骤 / 每步理论与数学模型 / 每步如何代码实现）。
- 除用户要求外，不用 `set_param` 改行为参数。

## Bundled references

- `references/methodology.md` — 六阶段每阶段的完整思维链、决策依据、常见失败模式。
- `references/paper-facts.md` — SimuGen 论文精读核实的数据、附录 C 判决细节、来源与已知局限，供溯源。
- 布线规范（阶段 3.5）在**执行层 skill** `simulink-screenshot-to-model/references/layout_and_routing.md`，本总纲不重复。
- 完整建模规范（MAB v6.0，167 条 + 官方 PDF）在**执行层 skill** `simulink-screenshot-to-model/references/modeling_guidelines_full.md` 与 `references/mab_guidelines_v6.pdf`，本总纲不重复。

## Bundled scripts（确定性工具，判断归 agent、机械归脚本）

- `scripts/crop_zoom.py` — **闭环一定向放大专用**。两步定位法：先 `--grid` 生成带相对坐标刻度的网格图，
  读出问题区域坐标后用 `--unit frac --region x,y,w,h` 裁切放大（默认 3x LANCZOS，带 margin 防切边）。
  需 Pillow；本机专用解释器 `D:\instal\venvs\simulink-skill-tools\Scripts\python.exe`。
- `scripts/check_slx.m` — **阶段 3.5 / 阶段 5 交付验收专用**。只读检查 4 项：悬空线、未连接端口、
  模块重叠、连线交叉（分支线共享端点不算交叉）。`result = check_slx('model')` 返回结构体并打印报告。
  2026-12-26 分级修订：`pass` 闸门只卡**悬空/未连接/重叠**三项结构错误；**连线交叉为 advisory**
  （排版美观问题，大规模串联+反馈拓扑自动布局常有固有交叉，不阻塞交付），另设 `result.advisory`
  表示"零提示"。已在 MATLAB R2024b 实测：悬空线、4 处未连接端口、重叠对、真实交叉与
  分支线不误报均验证通过。
- `scripts/reconcile.py` — **向导模式识别台账机械对账专用**。校验 `executor_ledger.json`：
  层引用完整性、块名唯一、连线端点存在、父子端口数对账（子层 In*/Out* 计数 vs 父层声明）、
  params_unknown 引用、重复连线。用法 `python reconcile.py executor_ledger.json`，
  退出码 0=PASS / 1=FAIL；AI 只看差异报告。实测：故意错误（端口数不符/引用不存在块/重复线）
  全部命中，正确台账 PASS。
