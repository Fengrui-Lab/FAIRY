# Jev / DeepSeek 四组基线交付报告

更新：2026-12-07。分支：`codex/jev-fixes03`。本文件保留离线准备阶段的配置说明；后续已从本机文档加载密钥并完成真实 API 冒烟。DeepSeek 可用，Jev 返回 HTTP 451 区域不可用，详见 [网络诊断](JEV_NETWORK_DIAGNOSTIC.zh-CN.md)。正式运行目录已升级为 `validation_runs/deepseek_jev_four_baselines_v2`；旧 v1 配置因代码指纹变化不再用于新运行。

## 1. 范围与代码来源

- 基底：Han 的 `FAIRY-1.0-Tool_Error_Prompt_LLM_Fixes03`，commit `1e71d132a80c2819180ba805b95cb4e8d7cd29c2`。
- Jev 来源：`jev-L3`，commit `e28eba97a1103ae67148b3064e6dfc638fb943a4`。
- 本轮是在已有迁移上完成实验准备和缺陷修复，保留 Fixes03 的 controller、工具和执行环境。
- 场景采用仓库的 `scripts/fullseason/l3_mini_20_scenario_ids.txt` 全部 20 个场景；未收到独立的“L3-mini clean-up”版本标识，不能声称已核对另一个外部版本。
- 四组均关闭 A2A 和 library mode，使用同一场景原生任务文本。原生任务含中文，未沿用覆盖不全的历史英文任务集。

## 2. 四组定义

| 标识 | 配置与行为 |
|---|---|
| `llm_only` | DeepSeek 通过 `farm_baseline_react` 选择工具及参数 |
| `jev_only` | Jev 通过 `farm_jev` 选择离散工具和参数，不启用 LLM fallback |
| `reflex_selective` | Jev 选择工具；置信度不足或参数需生成时，由 DeepSeek 在完整工具集中重新决策 |
| `our_hybrid` | Jev 工具与参数选择，低置信度或停滞时由 DeepSeek 接管；lean memory、plan note、budget note 开启 |

`reflex_selective` 是 [REFLEX 论文](https://arxiv.org/html/2609.26532v1) 选择控制逻辑在 FAIRY 中的适配：高置信度且可执行的动作直接执行，否则交给 LLM。目前参数仅在候选唯一时视为确定性可执行，多候选参数交给 LLM。这一保守实现可能导致较高 fallback 比例。它不是论文全部实验配置的复现，也未实现论文外部多轮实验的独立廉价 executor。旧 `--hybrid-mode reflex`（固定 Jev 工具、仅由 LLM 填参数）仍保留，但不混入本次四组结果。

统一默认：`deepseek-chat`、`jev-latest`，DeepSeek thinking disabled，temperature 0.1，输出上限 8192，工具调用上限 300，运行时限 3600 秒，请求超时 120 秒，fallback confidence 0.4，场景 seed 0。三个重复用于观察模型调用差异，不代表三个不同环境 seed。模型名称是服务端别名，不是固定日期快照。

## 3. 本轮已完成

- Jev SDK 请求超时接线；DeepSeek 在客户端创建时读取环境变量，避免导入时读取过早。
- 新增独立的 `reflex_selective` 路由；其 fallback 失败时不会继续执行缺少参数的动作。
- Hybrid plan 在 8 次决策或 7 个模拟日后过期；空 plan 清除旧计划。
- 中文任务的收获、播种、入库、报告终止检查关键词。
- 日志记录实际决策来源、fallback、token usage 完整性。usage 缺失或请求错误时，汇总将 token 标为缺失，不填零。
- outcome 增加 recovered yield 总公斤数；仓库库存另列，避免把两者混为同一指标。
- 四组批跑、独立工作目录、外层硬超时、断点续跑、保留失败尝试、配置和代码指纹、CSV/JSON/Markdown 汇总及产量/token 绘图入口。
- 锁定实验依赖，增加 `experiments` extra。

## 4. 验证结果

- 相关回归和四组 CLI 离线端到端测试：167 项通过，27 个子测试通过。
- 20/20 场景：oracle 原执行、workflow replay、插入 Jev snapshot 的 replay 最终 outcome 相同。这验证了这些轨迹的结果一致性，不等于证明所有中间状态完全无副作用。
- 20/20 oracle baseline 已生成。新增 recovered kg 与 oracle baseline 的最大差异为 0.004151 kg，来自 baseline 舍入。
- 20/20 假 Jev 菜单诊断完成，缺失工具 0 个；共 75 次 oracle 参数值不在离散菜单内。这是离散化限制，仍可能影响 Jev-only 表现；未把 oracle 特有答案注入菜单。
- 完整离线摘要见 [OFFLINE_AUDIT_2026-12-07.json](OFFLINE_AUDIT_2026-12-07.json)。假 Jev 诊断使用 oracle 引导，仅用于检查接口，不能作为模型性能结果或真实 token 成本。
- 未声明全仓库测试通过：基底的 `tests/test_time_control_migration.py` 依赖缺失的 `scripts/fullseason/build_time_control_references.py`，存在既有收集问题。

## 5. 指标与剩余限制

主指标为执行时已经记录的 `recovered_yield_kg_total` 和 API 返回的 total tokens。相对 oracle 损失为 `100 × (1 − recovered_kg / oracle_kg)`，不裁剪负数；这不是对未成熟植株做外推的 evaluator v2 指标。全部垄收获只表示收获覆盖，不等价于卸粮、干燥、入库及报告全部完成。

失败与超时保留在结果中；均值基于可用观测并显示覆盖数，缺失不填零。比较前必须检查四组覆盖率，不能只挑成功案例。Jev 和 DeepSeek 的 token 不代表相同单价，因此暂不将 token 总量称为美元成本。

离线准备阶段不能确认真实 key 权限和线上行为。后续 DeepSeek 冒烟已通过；Jev 在当前网络区域被服务拒绝，其 key 权限仍未验证。Hybrid 是否胜过 REFLEX 仍待完整四组实验。Jev 的离散状态和 LLM 的消息上下文也不是完全相同的观测表示，需要在实验报告中披露。计划过期、置信度阈值等仍需真实结果验证；不能预先写成性能提升结论。

## 6. 可直接执行的实验

工作目录为 `D:\coding\Farm\FAIRY-rafactor`。先在本机设置 `DEEPSEEK_API_KEY` 和 `TYPESAFE_API_KEY` 环境变量，Jev key 对应后者。不要提交密钥文件。安装依赖：

```powershell
uv sync --extra jev --extra experiments
```

已准备两个独立输出目录：`validation_runs/deepseek_jev_smoke_v1`（2 场景 × 4 组 × 1 次 = 8 次）与 `validation_runs/deepseek_jev_four_baselines_v2`（20 × 4 × 3 = 240 次）。以下旧冒烟命令记录准备阶段的流程；v1 已保留网络失败结果，不要将其当作当前可重跑入口。需要新冒烟时，用新输出目录重新 `--prepare` 后再 `--run`：

```powershell
.venv\Scripts\python.exe scripts\jev_baseline_suite.py --run --output-root validation_runs/deepseek_jev_smoke_v1 --workers 1
```

在 Jev 官方服务可用的环境中，检查错误、usage 完整性和轨迹后再运行正式四组。当前仅能使用 `--settings llm_only` 执行 DeepSeek 组；Jev 三组须先解决区域可用性：

```powershell
.venv\Scripts\python.exe scripts\jev_baseline_suite.py --run --output-root validation_runs/deepseek_jev_four_baselines_v2 --workers 1
.venv\Scripts\python.exe scripts\jev_baseline_suite.py --summarize --output-root validation_runs/deepseek_jev_four_baselines_v2
.venv\Scripts\python.exe scripts\jev_baseline_plot.py --root validation_runs/deepseek_jev_four_baselines_v2
```

同一输出目录不要同时启动两个 runner。重复运行会跳过已记录的完成、失败和超时；中断的尝试保留并创建下一次尝试。代码变更后必须用新目录重新 `--prepare`，不能覆盖旧配置或把修复前后结果混合。需要重新评测失败项时，应明确记录重跑原因和新实验版本。

正式运行完成前，汇总表保持 pending，不生成虚构结果图。真实运行后还需核验失败案例、完成度、各组覆盖率和配对比较，再决定是否支持“更好的产量/token 权衡”。

## 7. 文档导航与汇报顺序

- [MIGRATION_GUIDE.zh-CN.md](MIGRATION_GUIDE.zh-CN.md)：源码导航、迁移来源和接口说明。
- [REFACTOR_STATUS.zh-CN.md](REFACTOR_STATUS.zh-CN.md)：此前迁移审计；其中部分缺陷已由本报告记录的修复覆盖。
- [PROGRESS.zh-CN.md](PROGRESS.zh-CN.md)：历史 PROGRESS 中文翻译，保持历史记录原貌，不代表本轮实时状态。
- 本报告：当前交付状态、实验定义、验证和启动步骤。

下次汇报顺序建议：代码来源和四组定义 → 离线验证 → 真实 API 覆盖率 → recovered yield / tokens → 失败案例与方法局限。没有真实结果时明确汇报工程就绪，不写 Hybrid 已优于其他方法。

## 后续真实运行结果

已完成当前 60 次 LLM-only + detail=true 实验，未开启其他知识模式或 Jev 新批次。详见 [结果报告](results/deepseek_2026-12-07/REPORT.zh-CN.md) 和 [与 Fixed_03 报告的口径核对](BASELINE_MODE_ALIGNMENT.zh-CN.md)。

## 2026-12-08 单次四组结果

四组各20场景单次对比已完成。Jev 发送 X-Region: CN，固定 jev-1.14.0；中途451项按基础设施失败保留日志并恢复。新增60条轨迹的重放59条一致，1条Hybrid轨迹存在未解决差异。详见 [四组单次结果](results/four_baselines_single_2026-12-08/REPORT.zh-CN.md)。
