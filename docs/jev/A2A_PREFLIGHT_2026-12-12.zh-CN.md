# A2A 审查与 DeepSeek 协议（2026-12-12）

## 新增 time-control 模块

`build_time_control_references.py` 为离线参考包生成器，生产 fairy 路径没有导入它。仅手动执行 main 时，才在上下文内冻结 TimeManager.real_time_passed，生成新目录；不是永久修改仿真时钟。导入 comparable 不执行生成任务、不调 API、不重写既有 oracle。comparable 忽略随机标识和构建元数据，保留 duration_s、grain_kg；baseline_comparable 另外忽略 donothing.duration_s（构建耗时）。不要把新冻结时钟参考包替换原四基线的 oracle 而不另立协议。

补全后全库测试：400 passed + 933 subtests；DeepSeek 配置修改后：401 passed + 933 subtests；另新增 runner 测试 2 passed。全部不再排除 time-control 模块。未发现新增模块导致生产结果变化的证据，不构成停跑条件。

## 20 vs 19

两组 Manos 正式目录 full / hybrid_full 各 19 个 run_report，ID 集合一致；相对于当前 canonical 20，仅少 scenario_full_season_hb_hn50_hn84_hn58_mixed_stress。来源 runner 明确因缺英语任务而跳过。其他 19 个 ID 相同不代表旧环境/工具/评分实现相同：Manos 来源分支与当前 Fixes03 不同。本次主要与当前四 baseline 比较；Manos 数据用于历史参照。

该 mixed-stress 曾是原四 baseline 中 LLM-only 零收获场景，不能为了好看排除。主表统计全部20；可补共同19的配对统计并明确标记。

## 日志包

路径包含双层目录：实验结果/jev_a2a_runs/jev_a2a_runs。
- full：Jev experts，19场景各1次。
- hybrid_full：Hybrid experts，19场景各1次。
- hybrid_test：3次；test1：1次；test2：6次。不得混入正式均值。
- 所有48份报告中纯LLM experts只有3份试跑，没有19场景正式组。
- 正式报告：gpt-6-luna manager、medium reasoning、Responses；Jev模型记录为jev-latest，不能仅凭别名证明实际固定版本。
- temperature 0.1、8192输出、300工具预算、3600秒、seed0、manager parallel=false、8个app专家、每job最多10。
- scenario_kwargs 只有英语 agent_task_override，不能把它说成当前原始中文 detail=true输入。
- 旧重试为5次、retry_changes_request=false；本次沿用四baseline的2次和Fixes03错误反馈。
- 旧 expert_llm_turn_count 固定0不代表专家没有模型调用；应看逐调用runtime_metrics。
- 成本 $2.03 / $2.69 是来源历史价格结果；不用于本次 DeepSeek 费用。

## 模式关系

| 模式 | 全局决策 | app内部决策 | Jev低置信度 |
|---|---|---|---|
| 原LLM-only | 单个LLM直接操作全部工具 | 无专家 | 不适用 |
| 原Jev-only | 单个Jev操作全部工具 | 无专家 | 无LLM |
| 原REFLEX selective | 单个Jev + LLM | 无专家 | 全局LLM接管，允许重选工具 |
| 原Hybrid | 单个Jev + LLM计划/记忆 | 无专家 | 全局LLM接管 |
| A2A Jev | LLM manager分派job | Jev专家 | 交回manager |
| A2A Hybrid | LLM manager分派job | 每app Jev+独立局部LLM | 局部LLM处理并写计划 |
| A2A LLM experts | LLM manager分派job | 每app纯LLM | 不适用 |

纯LLM experts对照可隔离分工架构与Jev路由的效果；原单agent LLM-only不能替代此对照。但Manos正式两组未包含它，本次未获明确选择前不启动其完整批次。

## 当前冻结协议

输出：validation_runs/a2a_deepseek_single_v1。两组a2a_jev/a2a_hybrid，20场景，各一次。manager及Hybrid局部均deepseek-chat，thinking disabled；Jev固定jev-1.14.0/CN。中文detail=true、无structured library、seed0、300全局、10每job、3600秒、8192输出、temperature0.1、2次agent重试、120秒请求超时。20份任务哈希已逐一验证与原四baseline manifest相同。代码哈希包含未提交新增Python文件。

manager与experts tokens分列后相加；缺失usage保留未知。历史汇总脚本的美元价格不适用。零动作委派计一次manager工具调用，有动作的委派累计专家动作。

先用organic_residue场景运行两组试跑，检查真实模型、局部fallback、预算、错误与终态回放；若有效直接纳入正式批次，不重复收费。低产量/正常工具错误不作为挑选性重跑理由。基础设施或回放异常暂停批次。
