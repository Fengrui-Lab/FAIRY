# DeepSeek A2A 正式结果（2026-12-12）

40/40次已完成，每组20场景各1次；40个attempt，无重复试跑收费。终态回放40/40一致（容差1e-6）。模型配置已逐份核实；两组均manager deepseek-chat/thinking disabled，Hybrid局部同模型，Jev固定jev-1.14.0。无structured library，任务与原四基线一致。

| 方法 | 完整收获 | 平均 recovered kg | 平均 loss % | 中位 loss % | 平均总tokens | 平均分钟 |
|---|---:|---:|---:|---:|---:|---:|
| a2a_jev | 20/20 | 7447.81 | 6.22 | 5.87 | 5613619 | 3.36 |
| a2a_hybrid | 19/20 | 7097.77 | 10.52 | 6.44 | 4329602 | 3.08 |

完整收获定义为harvested_ridges==ridges，不等同于收获全部入库或任务全条件完成。两组20次均agent_finished，不能把该状态直接当成功。loss按原四基线manifest中各场景oracle产量计算后取均值。tokens包括manager和全部专家，不等于货币成本。

Jev专家共2146个job、213次hand-back；Hybrid共1659个job、0次hand-back。局部LLM减少交回manager，但本批次未带来更高平均产量；不因低表现重跑。

未完整收获：a2a_hybrid / scenario_full_season_hb_dryer_capacity_batch_harvest_storage，0/64垄，0.00 kg。

API错误事件计数：{}。

原四基线平均kg：LLM-only 7170.89，Jev-only 0，REFLEX selective 7111.78，单agent Hybrid 7457.68。本次为单次配对观察，不能据均值宣称统计显著或架构普遍优越。Manos为旧基底、英语19场景、gpt-6-luna，不能直接作为同条件对照。纯LLM experts正式组未运行。

证据：同目录manifest.json、results.json、statistics.json、batch_replay_checks.json、smoke_replay.json及40个原始run bundle。源码尚未提交推送。
