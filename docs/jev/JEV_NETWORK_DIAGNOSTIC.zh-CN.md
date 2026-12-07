# Jev API 网络诊断

**后续更正：带密钥且添加 `X-Region: CN` 的 POST 已成功，返回 jev-1.14.0。此前 GET 仍返回 451，不能据此判断真实推理请求也不可用。客户端已接入该请求头。以下为修复前的诊断记录。**

日期：2026-12-07。目标：`https://api.typesafe.ai/v1/systemone`。

结论：允许联网的执行环境可以连接 Jev 官方 API，但服务返回区域不可用的 HTTP 451。目前没有证据表明问题来自 Jev agent 参数、密钥格式或本机 DNS；区域拦截之前是否校验密钥未知，因此不能宣称密钥已验证有效。

| 检查 | 实际结果 |
|---|---|
| DNS | 正常解析到 Cloudflare IPv4 / IPv6 地址 |
| TCP 443 | 成功，连接约 0.094 秒 |
| TLS | TLS 1.3，证书验证成功，签发方 Google Trust Services WE1 |
| 代理环境变量 | HTTP_PROXY、HTTPS_PROXY、ALL_PROXY、NO_PROXY 均未设置 |
| 无密钥 HTTP GET，trust_env=True | HTTP 451，区域不可用 |
| 无密钥 HTTP GET，trust_env=False | 同样返回 HTTP 451 |
| SDK 带密钥 POST | 六个 Jev 相关冒烟运行均返回 HTTP 451 |

响应正文：

```json
{"title":"Typesafe is not available in your region.","status":451}
```

最初在受限沙箱内出现的 WinError 10013 / DNS 失败，是执行环境网络权限问题；改用允许联网的执行方式后，获得上述 TCP、TLS、HTTP 证据。不要将这两个阶段混为同一故障。

`trust_env=False` 仅排除了 HTTP 客户端读取环境代理变量的影响，不排除系统层 VPN 或上游网络改变出口地址。本次没有修改 VPN、代理、DNS 或系统网络设置。

下一步应由 Typesafe 确认当前出口的可用性及官方支持的部署区域／endpoint，或者在其支持的运行环境重新执行。修改 prompt、增加模型重试或更换本地变量名不能解决服务端区域拒绝。不反复提交相同请求，避免产生无效实验。

本轮 Jev-only、REFLEX selective、Jev+LLM Hybrid 均标记为基础设施阻塞，产量和 token 统计为空值，不计作模型失败产量零。DeepSeek-only 已通过两个真实 API 冒烟场景，其完整 L3-mini 评测独立运行。

原始无密钥诊断记录位于工作区 `validation_runs/jev_network_diagnostic.json`；冒烟日志位于 `validation_runs/deepseek_jev_smoke_network_v1`。日志中不需要包含密钥。

后续完整批次记录：带 CN 请求头的 POST 可以成功，但首轮中途再次出现 30 项 HTTP 451（均为零工具执行）。恢复后的最小请求验证成功，仅对这 30 项做基础设施重试，原失败日志完整保留；其余 30 项未重跑。最终新增三组各 20 个场景的有效执行结果已齐全。
