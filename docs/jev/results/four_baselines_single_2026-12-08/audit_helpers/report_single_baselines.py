import json,csv,statistics,shutil
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1];p=root/'validation_runs/jev_cn_single_v1'
rows=json.loads((p/'combined/results.json').read_text(encoding='utf8'))
assert len(rows)==80 and all(x['execution']=='finished' for x in rows)
audit=json.loads((p/'replay_analysis/terminal_audit.json').read_text(encoding='utf8'))
old=json.loads((root/'validation_runs/deepseek_jev_four_baselines_v2/replay_analysis/terminal_audit.json').read_text(encoding='utf8'))
lookup={'/'.join(x['cell'].replace('\\','/').split('/')[:-1]):x for x in audit}
lookup.update({'llm_only/'+'/'.join(x['cell'].replace('\\','/').split('/')[:-1]):x for x in old if '/r1/' in x['cell'].replace('\\','/')})
dest=root/'docs/jev/results/four_baselines_single_2026-12-08';dest.mkdir(parents=True,exist_ok=True)
for f in ['results.json','results.csv','yield_tokens.png','yield_tokens.svg']:shutil.copyfile(p/'combined'/f,dest/f)
for f in ['manifest.json','llm_reuse_provenance.json']:shutil.copyfile(p/f,dest/f)
for f in ['summary_v2.csv','terminal_audit.json']:shutil.copyfile(p/'replay_analysis'/f,dest/f)
stats={}
for arm in ['llm_only','jev_only','reflex_selective','our_hybrid']:
 group=[r for r in rows if r['setting']==arm]
 terms=[lookup[f"{arm}/{r['scenario']}/r1"] for r in group]
 stats[arm]={'runs':len(group),'mean_recovered_kg':statistics.mean(r['recovered_yield_kg'] for r in group),'mean_tokens':statistics.mean(r['total_tokens'] for r in group),'mean_loss_pct':statistics.mean(r['recovered_yield_loss_pct'] for r in group),'all_harvested':sum(r['all_ridges_harvested'] for r in group),'complete_harvest_storage':sum(t['complete_harvest_and_storage'] for t in terms),'wet_storage_runs':sum(bool(t['wet_storage_events']) for t in terms),'stops':dict(Counter(r['stop_reason'] for r in group)),'jev_input_tokens':sum(r['jev_input_tokens'] or 0 for r in group),'llm_input_tokens':sum(r['llm_input_tokens'] or 0 for r in group),'llm_cached_tokens':sum(r['llm_cached_tokens'] or 0 for r in group),'llm_output_tokens':sum(r['llm_output_tokens'] or 0 for r in group)}
(dest/'statistics.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
lines=['# 四组基线：L3-mini 20 场景，每场景一次','','本次对比包含 80 个运行结果：LLM-only 使用已有批次全部场景的第 1 次结果；Jev-only、REFLEX selective、Hybrid 各新运行 20 次。未按表现挑选重复，未重跑模型执行失败案例；仅重试零工具执行、HTTP 451 的基础设施失败，保留全部尝试日志。','','共同输入模式为 detail=true，原始详细 briefing；不是 B，也没有使用 B+G(v1)。A2A=false。DeepSeek 请求名 deepseek-chat，thinking disabled；Jev 固定 jev-1.14.0，发送 X-Region: CN。300 次工具调用上限，环境 seed 0。','','| 方法 | 场景数 | 平均 recovered kg | 平均 total tokens | 平均 recovered loss % | 完整收获并入库 | 湿粮入库运行 |','|---|---:|---:|---:|---:|---:|---:|']
for arm,s in stats.items():lines.append(f"| {arm} | {s['runs']} | {s['mean_recovered_kg']:.2f} | {s['mean_tokens']:,.0f} | {s['mean_loss_pct']:.2f} | {s['complete_harvest_storage']}/20 | {s['wet_storage_runs']} |")
lines+=['','## 运行与核验','','新增三组的 60 条轨迹均离线重放，未产生额外模型调用。逐次终态一致性、实际库存及湿粮证据保存在 terminal_audit.json；FOS 回放指标见 summary_v2.csv。LLM-only 的 20 条第 1 次轨迹已在此前完整重放中验证。','']
for arm,s in stats.items():lines.append(f"- {arm}：结束原因 {s['stops']}。")
lines+=['','## 解读边界','','这是当前 FAIRY 适配实现的单次场景对比，不支持统计显著性或模型普遍能力结论。REFLEX selective 仅适配选择控制逻辑：需要生成参数时调用完整 LLM，不能称为论文全配置复现。Jev 参数独立选择可能产生越界组合，例如 64 垄田块中的 [45,108]，工具会拒绝；未在正式批次中途裁剪参数或改策略。当前中文详细任务和快照表示也会影响模型表现。','','Tokens 包含全部调用和重复上下文。缓存 tokens 是输入的子集，不能再加一次。Jev 与 DeepSeek 单价不同，token 总量不能直接当作美元成本。达到调用上限、零收获和不完整收获均保留；agent_finished 不代表农业任务全部成功。','','LLM-only 的代码来源和复用条件见 llm_reuse_provenance.json；新旧共同任务、预算、Oracle、seed 和知识配置已核对一致，改动仅涉及 Jev 请求头及 runner 默认重复次数。','','[逐场景结果 CSV](results.csv) · [完整配置](manifest.json) · [汇总统计](statistics.json)','','![Yield versus tokens](yield_tokens.png)']
(dest/'REPORT.zh-CN.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
print(json.dumps(stats,indent=2))
