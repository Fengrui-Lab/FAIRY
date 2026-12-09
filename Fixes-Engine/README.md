# 物理引擎明确缺陷清单

记录日期：2026-12-07。

以下 8 项是此前通过最小复现确认、并经代码核对仍保留对应问题逻辑的明确缺陷，涵盖生长、损伤、自然失水及水量／种子守恒。本文件记录缺陷与改动建议，不代表已完成修复。

| 缺陷 | 简单说明 | 对应文件 | 改动建议 |
|---|---|---|---|
| **1. 未成熟大豆在严寒中仍持续生长、增产** | 生长计算未使用温度限制，现有冷害主要覆盖出苗前。复现中，R5 大豆在日均 −20°C 下持续 60 天，生物量从 **810 增至 1379.36 g/m²**。 | [canopy_biomass_engine.py:488](../fairy/physics/canopy_biomass_engine.py)；[physics_orchestrator.py:642](../fairy/apps/farm_world/physics_orchestrator.py) | 增加温度对生长的限制及严重冻害造成的不可逆死亡状态，并让物候、冠层和产量引擎统一遵守。检查将零存活率当作默认值恢复为 1 的路径；死亡后不能恢复生长，但已形成籽粒的可回收性应另行处理。 |
| **2. 全量重播继承旧作物的生物量、产量和品种参数** | 全量重播主要重置物候，旧冠层和产量状态仍保留。新品种幼苗可继承 **600 g/m² 生物量、LAI 4、260 g/m² 生物产量**，冠层还使用旧品种参数。 | [tractor_app.py:1294](../fairy/apps/farm_world/tractor_app.py)；[physics_orchestrator.py:522](../fairy/apps/farm_world/physics_orchestrator.py) | 建立统一的“新作物生命周期初始化”，同时重置物候、冠层、生物量、当前作物产量和收获标志，并绑定新品种。保留土壤等连续环境状态及历史库存；全量重播与局部补苗分别处理。 |
| **3. 成熟后喷药能恢复已经扣除的虫害产量损失** | 当前虫压被直接映射为籽粒损伤，每日重新计算损失。R8 喷药后，生物产量不变，可收获产量却从 **285.26 回升到 292.84 g/m²**。 | [physics_orchestrator.py:620](../fairy/apps/farm_world/physics_orchestrator.py)；[yield_recovery_engine.py:434](../fairy/physics/yield_recovery_engine.py) | 将“当前病虫压力／未来损伤风险”与“已经发生的不可逆籽粒损伤”分开记录。喷药降低后续损伤速度，不能撤销已发生损失。不要简单对所有损失项取历史最大值，因为含水率等可变因素应单独计算。 |
| **4. 同日操作重复推进全田的每日病虫变化和药效衰减** | 日内喷药调用完整日更新。逐垄喷药 10 次、仅经过 **58 分 20 秒**，未操作垄的残效也从 **10 天降为 0 天**，病虫压力被重复演化。管理引擎也存在同类残效递减。 | [physics_orchestrator.py:1109](../fairy/apps/farm_world/physics_orchestrator.py)；[biotic_pressure_engine.py:401](../fairy/physics/biotic_pressure_engine.py)；[management_effect_engine.py:343](../fairy/physics/management_effect_engine.py) | 分离“即时施药效果”和“随时间发生的自然变化”。日增长、残效衰减按实际时间或每日一次处理；同日新增动作仍须逐次生效。**不能直接让整个 `update_day()` 在同日提前返回，否则会吞掉后续合法操作。** |
| **5. 灌溉水无记录地消失，拆分调用可绕过每日入渗上限** | 日内灌溉直接截断超过容量的水，没有完整计入径流或排水；每日入渗上限按每次调用重新使用。相同初态下，同日总灌水 70 mm，一次施用与七次施用的储水增量分别为 **23 和 58.87 mm**，径流／排水记录均为零。 | [physics_orchestrator.py:1148](../fairy/apps/farm_world/physics_orchestrator.py)；[soil_engine.py:310](../fairy/physics/soil_engine.py) | 统一日内与每日路径的水量核算，明确记录有效输入、储水变化、径流、排水及其他损失。按垄累计当天已使用的入渗额度，日内操作和日更新共享额度；避免重复注水或重复执行排水过程。 |
| **6. 撒施干肥凭空产生灌溉水，并绕过用水配额** | 干肥被注册为 `FERTIGATION`，未指定载水量，默认把肥料归一化用量当成水量。施用 **30 kg 干肥会附带 1 mm 灌溉输入**，用水配额却不增加。 | [tractor_app.py:1934](../fairy/apps/farm_world/tractor_app.py)；[management_effect_engine.py:303](../fairy/physics/management_effect_engine.py) | 干肥动作显式设置 `water_mm=0`，或使用独立的干施肥动作类型。水肥一体化操作的养分量与载水量应分别传递；所有真实载水统一进行水量和配额核算。 |
| **7. 装种失败仍可改变已有种子的品种** | `seed_type` 在数量、容量和库存检查前就被修改。种仓已有 **10,000 粒 STANDARD** 时，装入库存不足的 HEIHE50 虽然失败，已有种子仍会被标记为 HEIHE50。 | [tractor_app.py:321](../fairy/apps/farm_world/tractor_app.py) | 完成所有校验、确认库存可扣减后，再统一提交品种和数量变化；失败时保持原状态。同时明确非空种仓换品种的规则：禁止混装、先卸种，或按品种分别记账，避免成功装种时也将旧种子重新标记。 |
| **8. 同日收获重复执行完整一天的自然失水** | 收获为了结算产量，直接调用包含每日失水的 `update_day()`。当天已完成日更新后，收获仅经过 **271 秒**，含水率仍从 **13.8032% 降到 11.6064%**；批次记录和产量结算还使用了不同水分状态。 | [tractor_app.py:1532](../fairy/apps/farm_world/tractor_app.py)；[tractor_app.py:1837](../fairy/apps/farm_world/tractor_app.py)；[yield_recovery_engine.py:329](../fairy/physics/yield_recovery_engine.py) | 分离“按时间推进自然变化”和“按当前状态结算收获”。收获时先同步尚未处理的时间，再独立计算收获量、设置已收获状态；批次水分与产量结算使用同一份收获状态，避免重新执行整日失水。 |

此前讨论的**回放成功／失败一致性校验缺口**属于回放可靠性问题，不属于直接违反生长规律的缺陷，因此未列入此表；目前也没有证据证明正常同初态回放必然产生差异。
