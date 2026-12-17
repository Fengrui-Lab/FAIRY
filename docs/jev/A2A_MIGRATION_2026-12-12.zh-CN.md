# A2A 迁移与离线验证（2026-12-12）

## 版本与范围

- 已用 git worktree repair 修复旧 Farm/FAIRY 路径；实际主库为 Farm/FAIRY_Fixed03。没有初始化仓库、覆盖已有改动或提交推送。
- 远端只读 ls-remote 核实 Fengrui-Lab/FAIRY：Fixes03 = 1e71d132a80c2819180ba805b95cb4e8d7cd29c2；jev-L3 = e28eba97a1103ae67148b3064e6dfc638fb943a4；迁移分支起点 = bedfe8a5758cd6a65b6999ad252d7a96b30a18d7。
- 本文的 Han fixes 指已确认的 FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03；未把其他名称的 v3 分支当成已确认基底。
- 审计范围为共同祖先 a7654d8 到来源 e28eba97 的全部变更文件，逐文件清单见 A2A_MIGRATION_INVENTORY.json。来源所有变更路径现在均存在；相同文件与有意保留的目标差异分开记录。

## 本次迁入

JevExpertAgent、JevAppAgentBuilder、SharedTraceAppAgent、attach_main_agent、共享轨迹收集、CLI 五个扩展参数、三种 A2A launcher 设置、历史 A2A 汇总脚本、来源两份 A2A 测试。补入回放过滤（仅显式 shared_trace 时跳过专家委派和 FinalAnswer）及 oracle 脚本 Windows 路径修复。

单 agent Jev、legacy reflex、reflex_selective、Hybrid、LLM-driven Jev、Responses、task override、done check、menu/snapshot、研究文档及英语任务此前已迁入；继续保留目标的中文 done check、region、usage-completeness、plan expiry、tool-relations、重试和 physics 修复。没有覆盖环境/评分器为旧版。

## 相对来源的边界修复

- 专家单 job 上限进一步受 manager 全局剩余预算限制，避免最后一个 job 超预算。
- 专家继承 Fixes03 tool-relations / retries 配置。
- job 状态保留 action_limit / timeout，不被 job_summary 的 finished 覆盖。
- 累计专家 llm_turn_count，不再固定为零。runtime_metrics 跨 job 累计，manager 与 expert 分列；相加才是整体模型用量，不能把 manager metrics 当全量。
- 来源计数约定保留：有动作的委派总计专家动作数；零动作委派仍计一次 manager 调用，防止空任务循环。FinalAnswer 也属于工具调用。此口径需在正式协议中公开。

## 离线证据

来源 A2A 16 项测试通过；新增 7 项集成测试覆盖全局剩余预算、过期超时零模型调用、跨 job metrics、显式共享回放过滤，以及 Jev / Hybrid / LLM experts 三种 CLI 到 run_report 的完整链路（全部使用 scripted clients）。

完整回归命令：

```powershell
$env:PYTHONUTF8='1'
$env:OPENAI_API_KEY='offline-test-placeholder'
.venv/Scripts/python.exe -m pytest tests --ignore=tests/test_time_control_migration.py --basetemp=D:/coding/Farm/pytest-a2a-final -q --tb=short
```

最终结果：**257 passed，933 subtests passed**；仅一项第三方 pytest 弃用警告。`git diff --check` 通过。

日志包只读清点为 48 份 run_report：Jev shared 23、Hybrid shared 22、LLM shared 3；包含试跑，不能把全部文件直接当作 19×1 正式统计。

已知限制：tests/test_time_control_migration.py 仍依赖来源及基底均缺失的 scripts/fullseason/build_time_control_references.py，因此明确排除该模块，不宣称无条件全库通过。未通过编造 reference builder 来绕开依赖。

首次回归遇到系统临时目录权限问题，改用工作区专用 basetemp。期间发现 run budget 字段与专家配置同名，已分离并通过对应回归。

## 正式运行前

未调用真实模型；没有修改既有 80 个正式结果。历史 launcher 保留英语 task override / 19 场景行为，不可直接作为约定的 20 场景中文 detail=true 正式 runner；正式 manifest 和运行协议属于下一阶段，尚未冻结。

scripts/jev_a2a_summary.py 的价格是来源历史价格，仅用于复核历史报告，不是现价报价。iclr_validation_runner 未添加来源过时价格条目。

Manos 的 review §17–19（已存在于本库）记载 Hybrid $2.03、19/19、9.6% loss；这些不是当前基底实测。用户日志包位于 D:/coding/Farm/实验结果/jev_a2a_runs/jev_a2a_runs，保持只读。

## 逐文件清单

| 文件 | 处理 |
|---|---|
| `docs/jev/PROGRESS.md` | 来源一致 |
| `docs/jev/a2a_log.md` | 来源一致 |
| `docs/jev/better_hybrid.md` | 来源一致 |
| `docs/jev/recap.md` | 来源一致 |
| `docs/jev/results/comparison.csv` | 来源一致 |
| `docs/jev/results/summary.md` | 来源一致 |
| `docs/jev/review.md` | 来源一致 |
| `docs/jev/status_report.html` | 来源一致 |
| `docs/jev/tasks_en/REVIEW.md` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_drone_survey.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_drone_survey_plus.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_fertilizer.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_field_prep.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_field_prep_planting.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_field_prep_plus.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_harvest.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_irrigation.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_pesticide.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_pesticide_outbreak.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_pesticide_outbreak_plus.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_planting.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_planting_plus.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_survey_fertilizer_irrigation.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_farm_world_survey_pesticide_irrigation.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_cloudy_wet_low_radiation_biomass.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_compacted_headland_stand_recovery.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_cool_august_lategrain_laterain.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_drought_recovery_false_disease_signal.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_dryer_capacity_batch_harvest_storage.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_dryr5r6_hn58_std_waterlimit.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_dryr5r6_insect_threshold_waterstress.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_grain_moisture_sensor_failure_harvest.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_heinong58_resistant_biotic_water_budget_priority.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_hn60_high_fastdrain_dryr5r6.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_laterain_shattering_drying_tradeoff.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_local_soil_constraint_nutrition_patch.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_micronutrient_deficiency_flowering_patch.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_organic_patch_weed_mechanical_capacity.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_organic_residue_weed_establishment.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_poordrainage_wetjune_disease_trafficability.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_soy_after_soy_wetjune_disease.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_hb_staggered_wetjune_canopy_disease.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_full_season_heinong84_edge_low_fertility.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_l1_hb_coldspring_heihe50_harvest_store_ready.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_l1_hb_heihe43_apply_targeted_herbicide.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_l1_hb_wetcold_high_residue_planting_execution.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_l2_hb_coldspring_heihe50_harvest_drydown_store.txt` | 来源一致 |
| `docs/jev/tasks_en/scenario_l2_hb_wetcold_high_residue_replant_recovery.txt` | 来源一致 |
| `fairy/agents/agent/agent.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/agent/base_agent.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/jev/__init__.py` | 来源一致 |
| `fairy/agents/jev/a2a_expert.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/jev/done_check.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/jev/jev_agent.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/jev/llm_driven_agent.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/jev/menu.py` | 来源一致 |
| `fairy/agents/jev/snapshot.py` | 来源一致 |
| `fairy/agents/llm/base_llm.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/llm/openai_llm.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/agents/llm/typesafe_client.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/cli.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/controllers/agent_builder.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/controllers/app_agent.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/controllers/engine.py` | 合并保留 Fixes03 / 当前修复 |
| `fairy/scenarios/scenario.py` | 合并保留 Fixes03 / 当前修复 |
| `pyproject.toml` | 合并保留 Fixes03 / 当前修复 |
| `scripts/build_oracle_baselines.py` | 来源一致 |
| `scripts/iclr_validation_runner.py` | 保留目标版本；来源历史模型价格未加入现行价格表 |
| `scripts/jev_a2a_summary.py` | 来源一致 |
| `scripts/jev_compare_better_hybrid.py` | 来源一致 |
| `scripts/jev_compare_table.py` | 来源一致 |
| `scripts/jev_hybrid_summary.py` | 来源一致 |
| `scripts/jev_offline_check.py` | 来源一致 |
| `scripts/jev_probe.py` | 来源一致 |
| `scripts/jev_run_l3mini.py` | 合并保留 Fixes03 / 当前修复 |
| `scripts/jev_run_small15.py` | 来源一致 |
| `scripts/rebatch_fos_from_traces.py` | 合并保留 Fixes03 / 当前修复 |
| `tests/test_a2a_hybrid_experts.py` | 来源一致 |
| `tests/test_a2a_jev.py` | 来源一致 |
| `tests/test_jev_agent.py` | 合并保留 Fixes03 / 当前修复 |
| `tests/test_jev_better_hybrid.py` | 来源一致 |
| `tests/test_llm_driven_jev.py` | 来源一致 |
| `tests/test_openai_responses.py` | 合并保留 Fixes03 / 当前修复 |
