# Jev / Hybrid 导航与 Fixes03 迁移审计

历史迁移记录日期：2026-12-06。2026-12-09 补充：当前模式、命令、改动地图和测试限制请先阅读 [当前使用指南](README.md)；正式四组结果见 [英文报告](results/four_baselines_single_2026-12-08/REPORT.en.md)。以下迁移记录中的“尚未运行”描述仅代表当时状态。

## 提交与工作区

- 基底：FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03，`1e71d132a80c2819180ba805b95cb4e8d7cd29c2`。
- 来源：jev-L3，`e28eba97a1103ae67148b3064e6dfc638fb943a4`。
- 共同祖先：`a7654d87ee6f4e0ade1c3f74a6014cd4c9ac127c`。
- 新分支：`codex/jev-fixes03`；工作区 `D:/coding/Farm/FAIRY-rafactor`。
- 以上为本地 HEAD 核对，未向远端确认是否有新提交。来源对象通过本地 fetch 导入。
- 原 FAIRY 中三个 structured_knowledge JSON 修改及未跟踪的中文 replication 文档留在原工作区，未带入本分支。

## 建议阅读顺序

| 文档 | 用途与注意事项 |
|---|---|
| [recap.md](recap.md) | 初代 Jev、15 个小任务的入门解释；不是当前 L3 状态 |
| [review.md](review.md) | 实验主线，重点阅读 L3-mini、消融、better hybrid；后续 A2A 不属于本轮 |
| [PROGRESS.md](PROGRESS.md) | 按时间追踪实现修正、实验条件变化，适合解释历史数字为何不同 |
| [better_hybrid.md](better_hybrid.md) | lean memory、plan note、budget note、medium reasoning 的动机与结果 |
| [results/summary.md](results/summary.md) | 早期小任务汇总，配套 comparison.csv |
| [tasks_en/REVIEW.md](tasks_en/REVIEW.md) | 英文任务审核；任务覆盖并不等于 clean-up 后完整场景集 |
| [../replication/README.md](../replication/README.md) | 新基底的运行、产物、重评估说明 |

## 代码导航与调用路径

`fairy/cli.py` → `BaseLLM.llm_builder` → `build_controller_agent` → `JevAgent` → 继承的 `Agent.run` → 新版工具执行及日志 → run_report / workflow → 新版评分脚本。

| 文件 | 关键入口与职责 |
|---|---|
| fairy/controllers/agent_builder.py | CONTROLLER_FAMILIES、build_controller_agent；注册 farm_jev / farm_llm_jev |
| fairy/agents/llm/typesafe_client.py | TypeSafeJevClient.system_one；惰性导入 SDK，使用 TYPESAFE_API_KEY |
| fairy/agents/jev/jev_agent.py | chat_completion / _decide / _llm_decide / _state / _ask / after_agent_run |
| fairy/agents/jev/menu.py | build_tool_menus；将工具及参数离散化为 Choice 候选 |
| fairy/agents/jev/snapshot.py | build_snapshot；压缩农场状态、历史结果、ridge 范围 |
| fairy/agents/jev/done_check.py | done_problems；检查未完成种植、收获、卸粮、入库和报告 |
| fairy/agents/jev/llm_driven_agent.py | 另一个消融：LLM 自主调用 ask_jev；不是本轮主 Hybrid |
| scripts/jev_run_l3mini.py | 批量运行入口、场景列表、模型设置、任务覆盖、断点跳过 |
| scripts/jev_run_small15.py | 早期小任务 runner |
| scripts/jev_offline_check.py / jev_probe.py | 离线菜单检查 / API 探测；probe 可能调用服务 |
| scripts/jev_hybrid_summary.py / jev_compare_table.py / jev_compare_better_hybrid.py | 历史结果汇总；模型价格和路径须按新实验复核 |
| scripts/rebatch_fos_from_traces.py | 保留 Fixes03 版本，负责现行产量和 FOS 重评估 |

## 决策与路由梳理

1. Jev 接收任务、代码生成的 farm snapshot、近期动作；history 模式是旧版本消融。
2. 选择工具，同时预问可能工具的参数；选中未预问的工具时再请求参数。
3. 默认 full Hybrid 使用工具与参数中的最低置信度；低置信度、重复且无状态变化、done 多次被拒等条件触发 LLM。
4. full 模式允许 LLM 重选工具并自由填写参数。无 fallback_model 时为 Jev-only。
5. 旧 reflex 模式只用工具置信度判断，低置信度时仍固定 Jev 工具，让 LLM 填参数。它是历史消融，不等于论文的完整 fallback；本次保留原行为便于复现，不宣称论文复现完成。
6. better hybrid 的 lean memory 减少历史状态；plan_note 通过临时 next_steps 参数交接计划，执行前删除；budget_note 加入剩余动作提示，均默认关闭。

## 两边接口差异与迁移决定

| 维度 | Fixes03 / 来源差异 | 本次处理 |
|---|---|---|
| controller 注册 | Fixes03 有 tool-relations 与 agent 重试配置；来源增加 Jev 两种 controller | 合并入口；farm_jev 显式透传新基底的关系开关与重试配置 |
| tool schema | Fixes03 更新工具描述、错误契约与关系；Jev 将 schema 转为菜单 | 保留新版 tool_utils、toolset_builder、农场工具；迁入菜单适配 |
| 错误处理 | Fixes03 增强工具错误与请求重试；旧分支 retry_changes_request=False | 保留新版 True 与执行循环，只追加 done-check；Jev API/fallback 错误由其事件日志记录 |
| prompt | Fixes03 支持新版 system prompt；Jev 增加决策、fallback、fill 指令 | 保留基底 prompt 选择，新增 Jev 私有指令，不回滚基底 |
| 状态 | Fixes03 任务 briefing / structured context；来源 snapshot/history 与英文 override | 新增 agent_task_override，优先替换 agent 任务；不改变仿真初始状态 |
| 终止 | 基底预算、超时；来源可见工作检查，最多拒绝两次 | 共用 Agent.run 限制，LLM done-check 显式开启；Jev 原检查保留 |
| 模型接口 | 来源加入 TypeSafe、OpenAI Responses 和 reasoning 配置 | 合并适配器，保留 Fixes03 其他 provider 修复 |
| 日志 | 来源 Jev 请求、fallback、decision、telemetry、tokens | 使用原 runtime_metrics 形状；保留新版 run_artifacts |
| 评估 | 基底场景、物理、oracle 和评分均有更新 | 不覆盖场景实现及评分器；旧报告仅作历史参考 |
| A2A | 来源有 shared-trace/专家扩展 | 不迁入专家实现；CLI A2A 路径恢复为 Fixes03，runner 去掉新专家设置 |

## 历史结果应怎样解读

better_hybrid.md 记录：LLM alone 与 old hybrid 各 19 次，新 Hybrid 为 19 场景 × 3 次。平均 grain loss 为 6.4%、7.3%、7.4%；每 19 次成本为 $1.19、$2.37、$1.76。这不是新基底结果，而且重复数、日期、并发设置不同。文档也承认旧 fallback reasoning 与 LLM-alone 不同，不能直接用这些数字证明产量改善。

## 新 baseline 前必须固定的口径

- 四组同一 clean-up 场景集、任务、预算、seed、模型及 reasoning；显式关闭 A2A，确认 scenario kwargs 没有启用 library mode。
- 旧 runner 20 场景中跳过缺失英文任务的一个，实际 19 个；不可默认为新版完整清单。
- runner 只要 run_report 存在就跳过，不代表成功；新实验使用新 output root，失败状态另行核查。
- 本次新增 jev_only 设置。旧 ablation_hybrid_reflex 保留，正式论文 REFLEX 尚需按方法重新核对实现。
- recovered yield kg 与 recovered_yield_loss/v2 不可混写；oracle 必须来自相同新版代码。
- tokens 分列 Jev、LLM、cached input、output；历史美元价格不能直接当作现价。
- 本迁移未调用付费模型，也未宣称完成 clean-up 场景的全量 baseline。

## 验证记录

- 2026-12-06：Jev、better hybrid、LLM-driven Jev、OpenAI Responses、Fixes03 error contract、migration smoke 共 **153 passed，27 subtests passed**。
- 测试命令：`uv run --with pytest python -m pytest tests/test_jev_agent.py tests/test_jev_better_hybrid.py tests/test_llm_driven_jev.py tests/test_openai_responses.py tests/test_error_contract.py tests/test_fairy_migration_smoke.py -q`。构造部分客户端需要测试专用的 OPENAI_API_KEY 占位值，测试没有发送实际模型请求。
- 修正一个既有测试的 Windows 路径断言为 `str(Path(...))`；生产结果导出行为不变。
- 新增测试确认 farm_jev 不丢失 Fixes03 的 tool-relations 开关与零重试配置；farm_llm_jev 同样透传这些配置。
- CLI controller 列表通过，四种历史设置命令 dry-run 通过。
- 新基底的农场 tools、tool_utils、run_artifacts 与 rebatch 评分脚本相对基底无差异。
- `test_time_control_migration.py` 未能收集：依赖 `scripts/fullseason/build_time_control_references.py`，该文件不在基底提交中；不计入上述通过数。
- 未验证 TypeSafe 在线服务、实际模型 token usage，以及完整 L3 clean-up 场景结果。旧 runner 中的四组命令仍是历史配置，不能直接视为已统一 reasoning 和信息输入的正式实验方案。

## 补充阅读（迁移后的复核）

- [PROGRESS 完整中文译本](PROGRESS.zh-CN.md)：保留源项目历史，覆盖 34 个二级章节、32 张表；不代表本分支新实验。
- 早期迁移完成度与缺陷审计已移至 `D:/coding/Farm/文档/FAIRY-jev-fixes03/intermediate-2026-12-09/REFACTOR_STATUS.zh-CN.md`；其状态已被[当前使用指南](README.md)及正式结果报告更新。
