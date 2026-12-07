# Fixed_03 报告与当前 LLM-only 实验口径核对

依据：用户提供的 [Experiment Baselines Comparison Report — 2026-11-24](<D:/qq文件夹/丰瑞/11月/Experiment Baselines_Comparison Report-261124-EN.md>)，以及本工作区代码、冻结配置和真实运行日志。

## 核心判断

当前实验是有效的 **LLM-only + detail=true** 实验；它不是 B 模式，也不能称为报告中 DeepSeek-flash 结果的严格复现。之前将“without library”直接选择为 detail=true，只是一个实现选择，不是该要求唯一确定的实验协议。此前关于 library 的表述过于笼统，应以用户明确的 **B+G(v1) 问题版本** 为本项目讨论中的具体指代。

两个实验维度必须分开：

- **决策方法**：LLM-only、Jev-only、REFLEX selective、Jev+LLM Hybrid。
- **知识输入模式**：B、B+P、B+G(v1)、B+O、detail=true。

LLM-only 表示没有 Jev 参与决策，不表示没有知识、没有任务内计划，也不自动表示模式 B。四种决策方法要公平比较，应固定同一种知识输入模式；不能把方法差异和知识输入差异混在一起。

## 五种知识输入模式

| 报告标签 | 含义 | 当前批次是否采用 |
|---|---|---|
| B | 基础任务 briefing；structured components=[] | 否 |
| B+P | B + 当前场景的具体计划 scenario_specific_plan | 否 |
| B+G(v1) | B + structured-knowledge/v1 的跨场景综合指南 cross_scenario_detailed；用户指出这是有问题的 library 版本 | 否 |
| B+O | B + 从其他 L3 场景检索的原始 L2 skill cards，establishment/management/harvest 配额 1/2/1 | 否 |
| detail=true | 原始完整详细任务 briefing，替代 B；可能已包含明确操作步骤和场景知识 | **是** |

代码里的 legacy `detailed_briefing="library"`、structured guidelines 的 `source="library"`，与本次讨论中“library 指 B+G(v1)”不是可直接互换的字符串。尤其 B+O 本身也涉及知识卡检索，却是报告里的独立模式；不能把所有检索模式统称为应排除的 B+G(v1)。

## 当前批次与报告的差异

| 维度 | 2026-11-24 报告 | 当前批次 |
|---|---|---|
| 决策方法 | ReAct / ARE，LLM 控制 | farm_baseline_react，LLM 控制 |
| DeepSeek 模型标识 | deepseek-flash | deepseek-chat |
| 知识模式 | 五种分别运行 | 只运行 detail=true |
| 重复 | 每场景每条件 1 次 | 每场景 3 次，环境 seed 0 |
| thinking / 温度 | disabled / 0.1 | disabled / 0.1 |
| A2A / 输出上限 / 工具上限 | false / 8192 / 300 | false / 8192 / 300 |
| Oracle 平均 recovered kg | 7,949.47 | 7,949.4745 |
| recovered yield 来源 | 已有轨迹 replay + FOS，带 extrapolate；原报告无额外推进日 | live outcome 已与 60 条已有轨迹 replay 核对；额外推进日为 0 |

没有依据证明 deepseek-chat 与报告的 deepseek-flash 是相同后端模型。报告附带的原始数据链接指向作者机器，本地尚不能核对原始模型响应、逐场景 Oracle 文件或首轮 prompt 的哈希。因此同配置项相符、Oracle 均值相符，不等于完整实验条件逐项一致。

## “测试正确”的范围

已经确认的是 API 调用、工具执行、原生详细 briefing、token usage 保存和产量汇总链路可工作，且该批次未启用 B+G(v1)。这不代表它已经复现 B，也不代表四种方法已经完成性能比较。

与原报告一致，`completed` 只说明运行正常结束；64 垄全部收获不自动意味着所有粮食均卸载、入库或达到安全水分。Recovered yield 也可能包含未卸载粮食。不能将这三个概念合并为农业任务成功。

Tokens 应按每场景完整调用累加，包含缓存输入及重复对话历史；三次重复先按场景汇总，再对 20 场景等权汇总。所有场景重复数均为 3 时，这等于直接对 60 个运行取平均。Tokens 不直接等价于货币费用。

## 当前执行边界

按用户最新指示，仅完成已启动的 20×3 LLM-only 批次，随后整理已有结果；不追加 B、B+P、B+G(v1)、B+O 或其他模型实验，不开启 Jev 三组新实验。Jev 三组目前仍因 HTTP 451 区域限制没有有效结果。

后续若要重做四种方法的公平比较，应先明确固定哪个允许的知识模式，以及 DeepSeek 的确切模型标识；不能由“排除 B+G(v1)”自动推导出必须采用 B 或 detail=true。本文件只是口径澄清，不授权或启动后续实验。

本批已完成后的记录：60/60 正常结束，59/60 完整收获、卸粮与入库，1 次零收获，1 次湿粮入库；离线重放 60/60 终态一致，0 跳过动作、0 额外推进日。完整指标见 [本批结果](results/deepseek_2026-12-07/REPORT.zh-CN.md)。
