# photo-to-simulink-workflow

把 **Simulink 框图照片（或截图）复现为可运行 `.slx` 模型**的方法论总纲 skill。

这不是代码库，是一套经过论文精读核实、并在本地 MATLAB MCP 环境落地的**工作流规范**：定义怎么想、怎么判、边界在哪。具体动手（Block 知识库、库路径、端口名、代码模板、环境路径）由执行层 skill `simulink-screenshot-to-model` 完成——本仓库管"大脑"，那个 skill 管"手"。

## 一句话心法

> **照片定拓扑、层级定边界、参数定行为、知识库定端口、双闭环兜底、MCP 落地、主干物理 + 旁路标签。**

## 流水线

```mermaid
flowchart LR
    A[阶段0 输入闸门<br>图像质量] --> B[阶段1A 列 Block]
    B --> C[阶段1B 解析连线]
    C --> D{阶段2 Reviewer<br>8 项合规}
    D -- false --> R[闭环一<br>定向放大原图重认]
    R --> B
    D -- true --> E[阶段3 Builder<br>MCP 直连搭建]
    E --> F[阶段3.5 布局布线<br>主干物理+旁路标签<br>不改逻辑]
    F --> G{阶段4 Executor<br>+ Debug 判决树}
    G -- Investigator_error --> R2[闭环二<br>重审连线描述]
    R2 --> C
    G -- ok --> H[阶段5 Report Writer<br>四段式报告]
```

## 双闭环为什么不能省

论文（SimuGen, arXiv:2506.15695）消融实验数据，o4-mini 平均 94.5%：

| 配置 | 准确率 |
|---|---|
| 完整双闭环 | **94.5%** |
| 去掉 Reviewer（闭环一） | 86.21% |
| 去掉 Debug Locator（闭环二） | 83.9% |
| 两个都去掉 | **51.7%** |

**双闭环是准确率的主要来源，禁止跳过。**

## 可信度三档（对用户必须如实区分）

| 档位 | 内容 | 依据 |
|---|---|---|
| 论文实证 | 6 角色分工、双闭环、8 项合规检查、Debug 判决树、截图驱动 | 论文正文 + 附录 C 原始 prompt，数字已逐条核实 |
| 环境增量 | MATLAB MCP 直连（省 Python 中间层，报错即时读改）、阶段 3.5 布线规整 | 本地实测，论文没有 |
| 未验证扩展 | 用用户给的层级说明处理 Subsystem | 方向合理，但论文评测集强制无 Subsystem，**无数据支撑** |

## 硬边界：结构复现 ≠ 行为复现

论文准确率只算 block + connection 匹配率。增益值、传递函数系数等**行为参数只有用户明确提供才写入**，绝不未经确认就用猜测值 `set_param`——那会把"结构正确"伪装成"行为正确"。

## 仓库结构

```
├── SKILL.md                    # skill 入口：心法、流水线、交互契约
├── references/
│   ├── methodology.md          # 六阶段每阶段的完整思维链与判决依据
│   ├── paper-facts.md          # SimuGen 论文精读核实的数据与已知局限
├── scripts/
│   ├── crop_zoom.py            # 闭环一定向裁切放大（两步网格定位法）
│   └── check_slx.m             # .slx 交付验收：悬空线/未连接端口/重叠/交叉 4 项检查
└── (执行层 skill 另有 layout_and_routing.md、modeling_guidelines_full.md 等)
```

### 工具脚本（判断归 agent、机械归脚本）

- **crop_zoom.py**：Reviewer 指出问题区域后，先 `--grid` 生成坐标网格图定位，再按相对坐标裁切放大原图对应区域，替代"重看整图"。
- **check_slx.m**：交付前只读检查悬空线、未连接端口、模块重叠、连线交叉，输出结构化报告与 `pass` 布尔闸门。MATLAB R2024b 实测通过。

## 使用

本仓库对应 WorkBuddy skill `photo-to-simulink-workflow`，安装到 `~/.workbuddy/skills/` 即可。触发语：**"按我的方法复现这张图" / "拍照复现 simulink" / "照片转 simulink 模型"** 等。

## 局限声明

- 方法基于 SimuGen（arXiv:2506.15695），"最优"指**对本机环境最合适**，非宇宙第一；工业界大量方案闭源，调研未穷尽。
- 论文评测集 9 个案例、Block 5–14 个、连线 5–20 条；超过此密度需格外警惕识别质量。
- 详见 `references/paper-facts.md` 中的论文自身局限与已知不一致记录。
