
# I. Scenario set: L3-mini

## 1. Deepseek-flash

### **"thinking": "disabled"**
1. [B](validation_runs/l3_deepseek_B_thor_BG_QaasC1/deepseek_b)
2. [B+P](validation_runs/deepseek_flash_BP_true_rjvv0K/l3)
3. [B+G(structured-knowledge/v1)](validation_runs/l3_mini20_deepseek_flash_BG_nothink_duHPzu)
4. [B+Original-l2_textsim_grouped_differ](validation_runs/l3_mini20_deepseek_structured_grouped_vs_true_pn49Hg/structured_grouped)
5. [detail=true](validation_runs/l3_mini20_deepseek_structured_grouped_vs_true_7HHLc4/detail_true)


## 2. Thor Qwen 35B 

### **"enable_thinking": false**
1. [B](validation_runs/l3_mini20_qwen36_35b_structured_b_on_nothink_DkOhBQ)
2. [B+P](validation_runs/l3_mini20_qwen36_35b_structured_p_on_nothink_E7vlwd)
3. [B+G(structured-knowledge/v1)](validation_runs/l3_deepseek_B_thor_BG_QaasC1/thor_qwen35b_bg)
4. [B+Original-l2_textsim_grouped_differ](validation_runs/l3_mini20_thor_qwen35b_structured_grouped_vs_true_KdAT6Z/structured_grouped)
5. [detail=true](validation_runs/l3_mini20_thor_qwen35b_structured_grouped_vs_true_KdAT6Z/detail_true)


# II. Scenario set: L3-full

## 1. Deepseek-flash

### **"thinking": "disabled"**
1. [B+P, 73/90](validation_runs/l3_formal90_deepseek_flash_BP_nothink_OL0lel)
2. [B+P, reruns](validation_runs/l3_formal90_deepseek_flash_BP_nothink_rerun_qn7CQM)
3. [B](validation_runs/l3_formal90_deepseek_flash_B_nothink_El08gq)

## 2. Thor Qwen 35B

### **"enable_thinking": false**
1. [B+P, 64/90](validation_runs/l3_formal90_thor_qwen35b_BP_nothink_lvxtsU)
2. [B+P, reruns](validation_runs/l3_formal90_thor_qwen35b_BP_nothink_rerun_BvciC0)
3. [B, 61/90](validation_runs/l3_formal90_thor_qwen35b_B_nothink_vrNWR4)
4. [B, reruns](validation_runs/l3_formal90_thor_qwen35b_B_nothink_rerun29_nqgiBs)

---
### 可参考的使用LLM的总结实验结果的方式：

#基于“实验结果目录”校验实验结果，并汇报给我。我最关注的指标是“llm_calls_with_usage、avg_total_tokens_per_agent_call、total_tokens_per_scenario、yield_loss(%)、agent_recovered_yield_kg、oracle_recovered_yield_kg、recovered_yield_loss(%)、bfcl_success(%)、core_path_correctness(%)、ktc_score(%)、ktc_adjusted、ktc(%)”

#按如下尺度分别对比：
1. Thor Qwen 35B 模型不同知识模式相同场景集合汇总
2. Deepseek-flash模型不同知识模式相同场景集合汇总
3. 相同知识模式，不同模型相同场景集合汇总
4. 相同知识模式，不同模型的逐个场景
