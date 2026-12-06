# Fixes03 上 Jev / Hybrid 迁移状态与缺陷审计

审计对象：`codex/jev-fixes03` 的代码提交 `66d3a67`。本文为复核，不声称已执行新的在线实验，也没有修改决策行为。

## 结论与完成边界

已完成兼容迁移和针对性离线回归，可继续开发、执行离线测试；还不能称为四组 baseline 已实现并验证完毕。具体来说，这是以新基底保留运行、工具、错误和评估框架，迁入旧分支决策层的 integration port，不是已经完成职责拆分、通用 schema 适配或实验协议冻结的全面架构重构。

## 已实现功能

| 项目 | 实现状态 | 证据与边界 |
|---|---|---|
| 独立分支与 worktree | 完成 | 基底 1e71d13；来源 e28eba9；共同祖先 a7654d8；新工作区 FAIRY-rafactor；原工作区未提交知识库修改未带入 |
| Jev-only | 代码完成 | farm_jev + TypeSafeJevClient；不传 fallback-model；runner 有 jev_only |
| Full Hybrid | 代码完成 | 工具/参数最低置信度、重复且不变、done 多次被拒触发；LLM 可重选工具与自由填参 |
| 旧 reflex 消融 | 原样保留 | 低工具置信度时固定 Jev 工具，仅由 LLM 填参；不等同论文 REFLEX |
| better hybrid | 原样保留，默认关闭 | lean memory、plan note、budget note、fallback reasoning；继承其已知局限 |
| LLM 主导、Jev 工具 | 代码完成 | farm_llm_jev / ask_jev；属于额外消融，不是主 Hybrid |
| 状态与候选 | 完成旧版接入 | snapshot/history、fan-out 参数预问、有限候选、等待菜单、英文任务 override |
| 结束检查 | 完成接入 | Jev、fallback 各有计数；普通 LLM 用 done-check 显式开启 |
| Fixes03 接口 | 已适配 | 两种 Jev controller 透传 include_tool_relations 和 max_llm_call_retries；保留新版执行/错误循环与 provider 修复 |
| 日志与评估 | 格式接入 | Jev、fallback 分开记 tokens；runtime_metrics、runtime_log、workflow 沿用；新版 run_artifacts 和评分器未覆盖 |
| A2A | 不在本轮迁移范围 | 源分支专家实现未迁入；基底原有 A2A 保留。历史 A2A 文档保留用于追溯 |
| 文档 | 完成 | MIGRATION_GUIDE.zh-CN.md 导航、本文状态审计、PROGRESS.zh-CN.md 历史译本 |

## 如何迁入、为何可行、如何适配

1. 在两个本地仓库核对 HEAD 和共同祖先，通过本地 fetch 将来源对象导入基底仓库。未向远端确认最新状态。
2. 从 Fixes03 HEAD 新建 codex/jev-fixes03 worktree，不 checkout 或覆盖原 FAIRY 的脏工作区。
3. 对共同祖先至 jev-L3 的选择性路径差异生成 patch，使用三方应用。新增 Jev 包、TypeSafe adapter、历史脚本/测试/文档；不是整分支替换。
4. 手动解决 Agent、BaseAgent、CLI、controller builder 的冲突：保留新版 retry_changes_request=True、provider 元数据、tool-relations 与重试参数；追加 Jev 参数、reasoning 和 done-check。移除新专家依赖，将 A2A CLI 路径恢复到基底。
5. 为 JevAgent 和 LLMDrivenJevAgent 补上新构造参数透传。普通 LLM 仍走原 builder；Jev 通过覆写 chat_completion 返回兼容的 tool-call 消息。
6. 工具执行继续由 Fixes03 Agent.run/call_function 完成，使用相同 simulator、workflow、错误契约、预算与产物生成。这就是不重写仿真器也能迁移的主要可行性依据。
7. 新版农场工具、tool_utils、run_artifacts、rebatch_fos_from_traces 未被旧文件替换。评分接口可复用不代表产量数值已验证等价，仍需新版 oracle/replay 对照。

## 已知缺陷与优先级

P1 表示正式比较前应处理；P2 表示需要披露或后续加强，不表示已发生数据损坏。

| 优先级 | 缺陷/风险 | 当前证据 | 影响与建议 |
|---|---|---|---|
| P1 | 旧 reflex 与论文方法不一致 | jev_agent.py:334 的分支固定工具、只补参数 | 当前只能称 legacy REFLEX-style 消融；按论文拆清置信门控、可执行判断、参数 executor、strong fallback，再定义独立 baseline |
| P1 | 四组实验参数未统一 | runner 的 LLM 为 medium/8192，基础 Hybrid 没有 fallback-reasoning-effort，输出上限沿 CLI 默认；parallel-tool-calls 也不同 | 不能用旧配置直接证明方法优势；生成冻结 manifest，显式记录模型、reasoning、上限、prompt、done-check、信息输入 |
| P1 | 过期计划缺少失效机制 | _store_plan 只保存时间和文本，空计划保留旧值；_state 每轮继续附加 | 历史报告记录 166 次等待近两年；增加计划有效期、阶段/状态变化失效、执行进度或不推进检测，配失败回归 |
| P1 | 整场 timeout 不是强制中断单次 SDK 请求 | Agent 在请求前后检查，TypeSafe client 构造只传 model，没有透传 BaseLLM.request_timeout | 不应宣称 3600 秒必定停止；SDK 自身默认超时未核实，需按其真实接口接入请求期限和总剩余预算，测试挂起/超时恢复 |
| P1 | 断点判断过弱且无配置指纹 | run_one 只要 run_report.json 存在就跳过；目录仅 setting+scenario；子进程非零只打印 | 失败、旧配置或其他重复可能被误当完成；按状态和配置 hash 判定，独立 repeat_id，非零退出汇总为失败 |
| P1 | 正式 clean-up/no-library 配置尚未冻结 | runner 默认 20 去掉一个任务缺失场景，实际 19；只传 agent_task_override | no-library 依赖默认值，未显式断言；核对 clean-up 名单、任务译文、场景参数和 oracle 版本，禁止静默跳场景 |
| P2 | 菜单不是通用 schema 编译器 | menu.py 使用工具类名、私有常量和参数名；描述只取首段；EmptyMenuError 时跳过工具；不支持的文本参数可能 ValueError | 新工具/参数不会自动获得完整支持；做每场景菜单覆盖检查，记录缺失工具、合法候选和新工具关系信息是否进入 Jev |
| P2 | 输入信息与提示语义不完全对称 | snapshot 直接读取内部状态和机器信息；Jev _ask 只发 state/questions；fallback 发 system message | 同任务文本不代表同信息预算。需要披露快照免费提供的信息；tool-relations 参数透传不代表 Jev 菜单包含全部关系说明 |
| P2 | done-check 是启发式，不保证任务完成 | 以英文 plant/harvest/store/report 等词匹配；最多拒绝两次；Jev 和 helper 分别计数 | 可能误判或最终仍提前结束；应按统一规则报告完成判据、拒绝次数和最终实际收获/入库状态 |
| P2 | usage 缺失会变成 0 | _ask / _llm_decide 对缺失 token 属性使用默认 0 | 会把缺失误写为免费；区分 missing/zero，增加 usage_complete，确认 SDK 单位和返回字段；失败请求成本无法由本地成功日志完整恢复 |
| P2 | 监控字段语义易误读 | after_agent_run 的 llm_calls 实为 Jev 请求；jev_decisions 为总动作决策计数，包含 fallback | 不应直接按字段名算 Jev 占比，应依据 jev_action.source 和明确的计算口径重建 |
| P2 | 结构仍耦合 | 约千行 JevAgent 同时负责路由、候选、记忆、计划、计量 | 下一阶段拆 StateBuilder / DecisionPolicy / FallbackExecutor / UsageRecorder，先有行为回归再拆 |

补充：fallback 请求异常目前记录后保留 Jev 选择，不会自动再试完整替代决策；Jev 请求异常则向外抛，由基底重试整次决策。因此“继承 Fixes03 重试”不意味着两种模型拥有相同恢复语义。

## 尚未完成的验证与交付

- TypeSafe 的真实 SDK/API smoke test：当前 worktree 环境查询显示 typesafe_sdk 尚未安装。pyproject 已声明 jev extra，但之前安装的是测试和主依赖。在线前需 `uv sync --extra jev` 并验证真实 response.choices/usage 结构。
- 新基底下完整 L3-mini 菜单覆盖、snapshot 有无副作用、oracle replay 等价与 recovered yield 单位核对。旧报告的验证不能替代新版验证。
- 论文 REFLEX 的准确实现及与 Our Hybrid 的差异表。
- 四组统一 runner、明确 repeats/seed、配置及代码 hash、无 library/A2A 的显式校验、原始 usage 完整性校验。
- 四组真实运行、完整成功/失败矩阵、产量与 tokens 汇总、统计分析及图表。当前没有新结果。
- 源报告中的英文任务部分未审核，缺失一个场景；原工作区的未提交知识库修改不在新分支。

## 已有验证及其限度

上一轮执行的六个测试文件共 153 passed、27 subtests passed；它们覆盖 Jev/Hybrid 分支、Responses 转换、Fixes03 错误契约和迁移 smoke。包含一项新测试检查 farm_jev 透传工具关系和零重试配置。Windows 路径测试改为平台无关断言。部分构造客户端的测试需要假的 OPENAI_API_KEY 占位值，不发送真实请求。

CLI 列表和四组旧配置 dry-run 已通过。test_time_control_migration.py 因基底缺少 scripts/fullseason/build_time_control_references.py 无法收集，不在通过数中。

本轮仅复核代码与翻译文档，没有新跑这些测试，也没有修复上表中的算法/runner 缺陷。离线通过证明接入路径基本兼容，不能证明在线服务、全季稳定性或四组公平性。

## 建议完成顺序与验收标准

1. 定义论文 REFLEX 与 Our Hybrid，冻结四组配置；验收：逐项差异可以对应到代码。
2. 修复 timeout、断点恢复、usage 缺失；验收：模拟挂起、非零退出、残留报告、缺失 usage 均不会被计为成功或 0 成本。
3. 完成新版场景/菜单/快照/oracle 离线核对；验收：所有选定场景有任务、菜单覆盖清单与一致评分口径。
4. 安装 Jev extra，四组小规模在线 smoke；验收：动作、交接、终止、产物、tokens 能逐条追踪。
5. 固定代码与 manifest 后跑全量；验收：四组每场景每重复均有状态、日志、指标或明确失败原因，再生成产量和成本比较。
