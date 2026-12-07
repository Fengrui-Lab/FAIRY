# L3-mini 四组基线真实运行结果（部分完成）

日期：2026-12-07。LLM-only 已完成；三组 Jev 实验被服务端 HTTP 451 区域限制阻塞。不能据此进行四组优劣比较。

代码 commit：`af94f11593813c6c429c5cbc59a5d9697a55033a`。20 个 canonical L3-mini 场景，每场景 3 次，环境 seed 0。A2A 关闭，library mode 关闭；原生详细 briefing 不属于 library 注入。

| 方法 | 有效运行 / 计划 | 平均 recovered yield (kg) | 平均 total tokens | 状态 |
|---|---:|---:|---:|---|
| LLM-only + detail=true (deepseek-chat) | 60/60 | 7467.78 | 5,167,602 | 完成 |
| Jev-only | 0/60 | — | — | HTTP 451 |
| REFLEX selective FAIRY 适配 | 0/60 | — | — | HTTP 451 |
| Jev+LLM Hybrid | 0/60 | — | — | HTTP 451 |

全部垄完成收获：59/60；平均 oracle-relative recovered yield：93.80%。总 tokens：310,056,113，其中 cached input tokens：305,381,119，output tokens：711,816。缓存属于输入 token 的子集，不能再次加到总数中。

工具错误 440 次；LLM 错误 0 次；知识库命中 0 次。多工具响应被既有单工具规则规范化 156 次；保留首个调用，完整记录模型返回的其余调用。

## 各场景结果

下表为三次重复的均值和样本标准差。重复使用相同环境 seed；标准差反映这些模型运行的差异，不是不同环境 seed 的泛化估计。

| 场景（省略 scenario_full_season_） | Recovered kg，均值 ± SD | Total tokens，均值 ± SD | Oracle recovery %，均值 |
|---|---:|---:|---:|
| hb_organic_residue_weed_establishment | 6603.31 ± 314.82 | 4,907,140 ± 687,290 | 86.28 |
| hb_organic_patch_weed_mechanical_capacity | 7015.20 ± 114.42 | 4,077,598 ± 427,068 | 82.72 |
| hb_micronutrient_deficiency_flowering_patch | 8176.60 ± 362.93 | 3,987,524 ± 254,686 | 95.09 |
| hb_local_soil_constraint_nutrition_patch | 8175.12 ± 358.83 | 3,500,249 ± 284,742 | 106.14 |
| heinong84_edge_low_fertility | 7983.85 ± 158.39 | 5,468,681 ± 1,532,552 | 95.14 |
| hb_cloudy_wet_low_radiation_biomass | 6199.93 ± 10.31 | 4,198,466 ± 1,253,975 | 99.71 |
| hb_poordrainage_wetjune_disease_trafficability | 7256.71 ± 510.79 | 5,918,276 ± 613,438 | 90.34 |
| hb_staggered_wetjune_canopy_disease | 5898.56 ± 356.74 | 8,108,673 ± 1,835,960 | 87.58 |
| hb_soy_after_soy_wetjune_disease | 6842.05 ± 312.10 | 6,123,054 ± 2,198,942 | 91.79 |
| hb_dryr5r6_hn58_std_waterlimit | 7938.31 ± 427.81 | 6,822,121 ± 414,794 | 94.80 |
| hb_drought_recovery_false_disease_signal | 7137.06 ± 169.76 | 6,406,312 ± 899,915 | 98.49 |
| hb_heinong58_resistant_biotic_water_budget_priority | 6596.02 ± 300.29 | 7,751,548 ± 473,420 | 95.43 |
| hb_hn60_high_fastdrain_dryr5r6 | 7767.10 ± 130.74 | 3,952,764 ± 605,818 | 92.44 |
| hb_dryr5r6_insect_threshold_waterstress | 8178.68 ± 139.45 | 4,117,759 ± 1,041,397 | 100.26 |
| hb_dryer_capacity_batch_harvest_storage | 8032.24 ± 280.73 | 5,777,779 ± 2,163,692 | 97.91 |
| hb_grain_moisture_sensor_failure_harvest | 9209.74 ± 0.00 | 3,964,603 ± 872,576 | 98.95 |
| hb_laterain_shattering_drying_tradeoff | 7825.89 ± 0.00 | 3,132,350 ± 780,817 | 98.63 |
| hb_cool_august_lategrain_laterain | 10208.91 ± 13.28 | 4,175,538 ± 824,061 | 99.80 |
| hb_compacted_headland_stand_recovery | 7342.03 ± 88.18 | 4,249,236 ± 213,294 | 97.64 |
| hb_hn50_hn84_hn58_mixed_stress | 4968.27 ± 4302.65 | 6,712,366 ± 5,684,111 | 66.81 |

## 统计口径与限制

Recovered yield 使用运行时记录的市场水分口径公斤数；仓库库存另列，未用 evaluator v2 对未收获作物外推。相对 oracle 比率不裁剪到 100%，oracle 是参考策略而非数学最优上界。全部垄收获并不单独证明所有任务条件均满足；详细停止原因、工具错误及库存见原始结果。

API 请求失败保留为基础设施错误，不填成零产量。正式 Jev 三组尚未启动，results 中为 pending，availability.json 中记录 blocked_region_451。两个独立 DeepSeek 冒烟场景不计入正式 60 次。

REFLEX 项为 selective-control FAIRY 适配，不是论文完整实验配置；本次没有足够数据检验 Hybrid 优于 REFLEX 的假设。本批知识模式为 detail=true，不是 B。模型使用 deepseek-chat / jev-latest 服务别名，非固定日期快照；不能默认等同于用户报告中的 deepseek-flash。未提供另一个独立的 L3-mini clean-up commit，本次以仓库 canonical 全20名单为准。

数据文件：[results.csv](results.csv)、[statistics.json](statistics.json)、[manifest.json](manifest.json)、[quality_audit.json](quality_audit.json)。完整运行日志保存在工作区 validation_runs/deepseek_jev_four_baselines_v2。网络诊断见 [JEV_NETWORK_DIAGNOSTIC.zh-CN.md](../../JEV_NETWORK_DIAGNOSTIC.zh-CN.md)。

## 已有轨迹的离线复核

按原报告的 replay + FOS（extrapolate=True）口径复核全部 60 条已有轨迹；没有新模型调用。60/60 终态与原报告在 1e-6 容差内一致，跳过动作总数 0，额外推进天数总计 0。完整收获、卸粮并入库 59/60；存在湿粮入库记录的运行 1 次，不能声称全部安全入库。

混合品种场景第 1 次运行零收获：模型先按小区施肥耗尽 2600 kg 肥料，遗漏了播种前必需的 base_fertilize 操作；库存不足且无法补充，最终未播种即停止。该案例保留在均值中，没有重跑。

离线指标：[summary_v2.csv](summary_v2.csv)；逐次终态、粮仓与湿粮证据：[terminal_audit.json](terminal_audit.json)。

与 Fixed_03 历史报告的知识模式和模型差异见 [口径核对](../../BASELINE_MODE_ALIGNMENT.zh-CN.md)。本批仅对应 LLM-only + detail=true；不代表 B，不是 B+G(v1)，也不自动代表所有“without library”条件。

![LLM-only yield and tokens](yield_tokens.png)

FOS 回放平均 recovered yield 为 7,467.7797 kg，平均 recovered yield loss 为 6.2025%；与 live outcome 的逐次产量最大差异为 0.004825 kg（两位小数舍入）。
