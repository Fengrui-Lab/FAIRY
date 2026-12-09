# 四组基线：L3-mini 20 场景，每场景一次

> **2026-12-09 更新：回放差异已解决。** 修复继承自 Fixes03 的同时间戳待处理输入问题后，80/80 条终态复核一致；原始产量和 tokens 不变。见[修复说明与新证据](REPLAY_RESOLUTION.en.md)。下文保留 12 月 8 日历史记录，其中“差异未解决”的状态已被本更新取代；旧 FOS 补充指标未重新计算。

**状态：四组运行已完成；新增 60 条轨迹的终态复核 59 条一致、1 条存在未解决差异。表中使用真实运行值，比较结论暂定。**

本次对比包含 80 个运行结果：LLM-only 使用已有批次全部场景的第 1 次结果；Jev-only、REFLEX selective、Hybrid 各新运行 20 次。未按表现挑选重复，未重跑模型执行失败案例；仅重试零工具执行、HTTP 451 的基础设施失败，保留全部尝试日志。

共同输入模式为 detail=true，原始详细 briefing；不是 B，也没有使用 B+G(v1)。A2A=false。DeepSeek 请求名 deepseek-chat，thinking disabled；Jev 固定 jev-1.14.0，发送 X-Region: CN。300 次工具调用上限，环境 seed 0。

| 方法 | 场景数 | 平均 recovered kg | 平均 total tokens | 平均 recovered loss % | 完整收获并入库 | 湿粮入库运行 |
|---|---:|---:|---:|---:|---:|---:|
| llm_only | 20 | 7170.89 | 4,568,101 | 10.27 | 19/20 | 0 |
| jev_only | 20 | 0.00 | 2,711,544 | 100.00 | 0/20 | 0 |
| reflex_selective | 20 | 7111.78 | 6,567,940 | 10.11 | 18/20 | 3 |
| our_hybrid | 20 | 7457.68 | 3,152,768 | 6.37 | 20/20 | 0 |

## 运行与核验

新增三组的 60 条轨迹均离线重放，未产生额外模型调用。逐次终态一致性、实际库存及湿粮证据保存在 terminal_audit.json；FOS 回放指标见 summary_v2.csv。LLM-only 的 20 条第 1 次轨迹已在此前完整重放中验证。

- llm_only：结束原因 {'agent_finished': 20}。
- jev_only：结束原因 {'max_tool_calls': 13, 'agent_finished': 7}。
- reflex_selective：结束原因 {'agent_finished': 18, 'max_tool_calls': 2}。
- our_hybrid：结束原因 {'agent_finished': 20}。

## 解读边界

这是当前 FAIRY 适配实现的单次场景对比，不支持统计显著性或模型普遍能力结论。REFLEX selective 仅适配选择控制逻辑：需要生成参数时调用完整 LLM，不能称为论文全配置复现。Jev 参数独立选择可能产生越界组合，例如 64 垄田块中的 [45,108]，工具会拒绝；未在正式批次中途裁剪参数或改策略。当前中文详细任务和快照表示也会影响模型表现。

Tokens 包含全部调用和重复上下文。缓存 tokens 是输入的子集，不能再加一次。Jev 与 DeepSeek 单价不同，token 总量不能直接当作美元成本。达到调用上限、零收获和不完整收获均保留；agent_finished 不代表农业任务全部成功。

LLM-only 的代码来源和复用条件见 llm_reuse_provenance.json；新旧共同任务、预算、Oracle、seed 和知识配置已核对一致，改动仅涉及 Jev 请求头及 runner 默认重复次数。

[逐场景结果 CSV](results.csv) · [完整配置](manifest.json) · [汇总统计](statistics.json)

![Yield versus tokens](yield_tokens.png)

## 复核异常与基础设施重试

Hybrid / scenario_full_season_hb_staggered_wetjune_canopy_disease：真实运行 recovered yield 5414.473896 kg；批量重放约 5510.61 kg；单独重放 5442.164282 kg。差异涉及仓库库存、回收产量和平均田间损失，尚未确定根因。未修改模型运行结果，未重跑该模型实验。详见 mismatch_detail.json 与 terminal_audit.json。其余新增 59 条终态在 1e-6 容差内一致。

原批次有 30 项在零工具执行时被 HTTP 451 拒绝；服务恢复后仅重试这 30 项，所有尝试记录见 attempt_ledger.json。最终每方法每场景只采用一条有效执行结果。
