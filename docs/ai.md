# 第三阶段：智能记忆与学习复盘

本阶段使用官方 `openai` Python SDK，通过 Chat Completions 格式接入模型。服务地址、模型和部分兼容参数可配置。两个功能采用固定边界的 Agent 工作流：读取本地事实 → 固定快照 → 调用模型 → 校验结果 → 保存过程与结果。

## 本地配置

项目根目录已准备 `.env`，在本地填写：

```dotenv
LLM_API_KEY=在这里填写自己的API密钥
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-6-luna
LLM_RESPONSE_FORMAT=json_schema
LLM_REASONING_EFFORT=none
LLM_MAX_OUTPUT_TOKENS=2400
LLM_REQUEST_TIMEOUT_SECONDS=20
LLM_TOTAL_TIMEOUT_SECONDS=50
LLM_MAX_RETRIES=1
```

密钥只在后端使用，不会返回到页面、生成记录或模型提示词中。`.env` 已被 Git 忽略；`.env.example` 只包含空密钥模板。模型配置会在每次智能请求时重新读取，保存配置后可直接重新测试连接，无需重启后端。

如果还没有 Key，在 [OpenAI API Key 页面](https://platform.openai.com/api-keys)自行创建，然后填写到本地文件。接入步骤参考 [OpenAI 官方快速入门](https://developers.openai.com/api/docs/quickstart)。

默认模型为 `gpt-6-luna`，采用不启用推理的设置，适合当前的短文本生成与结构化输出任务。支持情况见 [模型文档](https://developers.openai.com/api/docs/models/gpt-6-luna)。是否能调用取决于账户的模型权限和 API 额度，可以在本地改成自己可用的模型。

## 如何使用

中文页面中，在「偏好设置」查看模型状态并测试连接；在「词汇记忆 → 错题本」选择单词生成双语助记；在「学习报表」选择日期与周期生成复盘。保存 `.env` 后点击「刷新状态」即可重新检测配置。

打开 `/docs` 的“智能学习助手”模块：

1. 调用“查看模型配置状态”，确认 `configured` 为 `true`。
2. 调用“测试模型连接”，发送一个不含个人学习记录的短请求，验证真实生成能力。该请求会使用少量 API 额度。
3. 添加单词并完成复习，有错题后调用“生成错题例句与双语微故事”。
4. 完成任务、计划或专注记录后，调用“生成每日或每周中文复盘”。
5. 从“查看智能生成历史”或“查看一次生成的详情”读取依据、结果与错误信息。

测试和生成均由用户显式调用，不会在后台自行消耗额度。接口接入、错误处理及数据联动通过模拟服务验证。

2026-11-22 本机已使用配置的 OpenAI 模型通过四项真实验证：连接、双语记忆内容、每日复盘和每周复盘。验证只使用临时数据库中的合成记录，四项均通过本地格式、语言和数据校验；同键重放没有重复调用模型。

从项目根目录执行 `python scripts/verify-live-ai.py` 可重新进行真实验证。该脚本最多执行四个生成请求，遇到首项失败立即停止，不自动重试；完整结果写入已忽略的 `data/live-checks/`。请使用项目虚拟环境中的 Python。更换 Key、模型或服务商后仍应重新测试对应配置。

## 智能记忆辅助

`POST /api/v1/ai/memory-context`

```json
{"limit": 5, "ever_failed": false}
```

也可以提供 `card_ids` 选择最多 8 张错题卡片。指定卡片时忽略自动选择数量；卡片必须具有符合条件的错题记录。`ever_failed: true` 表示曾经答错过即可，默认只选择最近一次仍答错的卡片。

模型接收所选单词、截取后的释义、最近一次相关错题的评分与作答。输出包括每个词的英文例句、中文译文、中文记忆提示，以及覆盖这些词的双语微故事。后端检查卡片编号、原始单词拼写、例句与故事覆盖情况及中文字段。

没有错题时返回 422，不调用模型。模型输出不会直接修改单词卡片或复习进度。

## 智能学习复盘

`POST /api/v1/ai/learning-review`

```json
{"period": "daily"}
```

每周复盘使用 `{"period":"weekly"}`，可选 `week_start`；每日复盘可选 `date`。日期留空采用当前日期或本周一。

系统先从已有日周统计生成快照，再生成中文总结、事实观察、明确标注的可能原因与 1～3 条行动建议。模型接收聚合统计，不发送任务名称、备注或完整个人设置。

输出的结构化指标必须与输入事实相符。完成率未知时使用 `null`，旧汇总和未结束周期会在提示中明确说明。数值字段可以自动核对；文字说明仍属于模型生成的建议。

没有计划、专注或复习记录时返回 422，不调用模型。复盘不会自动新建或修改任务。

## 生成记录与重复请求

成功响应包含 `id`、`kind`、`status`、`input_snapshot`、`output`、`usage`、`provider_request_id`、`attempts`、提示词版本及起止时间。

- 每轮调用先提交 `running` 记录并释放数据库事务，再等待外部服务。
- 生成结束后提交 `succeeded` 或 `failed`。失败结果不作为有效学习内容保存。
- 支持 `Idempotency-Key`。相同操作、请求键和参数复用同一记录；相同键不同参数返回 409。
- 正在生成的重复请求返回 409 和原 `run_id`，不会再次调用模型。
- 已失败请求的同键重放返回原失败原因；要重新生成，请使用新请求键。
- 本地单用户首版同时只允许一次智能生成，基础任务和计时接口仍可运行。
- 超过 150 秒仍处于运行状态的遗留记录，在查询或下一次生成时标记为中断，不会偷偷恢复并再次调用模型。

记录表使用已有 `agent_runs`，结果 JSON 同时保存内容和用量元数据，本阶段不需要修改数据库表结构。

## 中文异常处理

| 错误码 | 含义 | HTTP 状态 |
|---|---|---|
| LLM_NOT_CONFIGURED / LLM_CONFIG_INVALID | 密钥未填写或配置不合法 | 503 |
| LLM_AUTH_FAILED | Key 无效或无权访问 | 502 |
| LLM_MODEL_UNAVAILABLE | 模型名称或账户权限不匹配 | 502 |
| LLM_QUOTA_EXCEEDED | API 额度或用量上限不足 | 502 |
| LLM_RATE_LIMITED | 暂时限流 | 503 |
| LLM_TIMEOUT | 单次请求或总体等待超时 | 504 |
| LLM_CONNECTION_FAILED | 网络或服务地址不可达 | 502 |
| LLM_PROVIDER_ERROR | 上游临时故障 | 502 |
| LLM_REQUEST_REJECTED | 不支持当前参数 | 502 |
| LLM_REFUSED / LLM_OUTPUT_TRUNCATED | 模型拒绝或内容不完整 | 502 |
| LLM_INVALID_OUTPUT | 格式、语言或事实字段校验失败 | 502 |
| AGENT_BUSY / AGENT_RUNNING | 已有内容正在生成 | 409 |

SDK 内置重试关闭，由适配层统一控制。连接故障、超时、暂时限流和服务端错误最多按配置重试；鉴权、额度不足、参数不兼容、拒绝和结果校验失败不自动重试。整个模型调用受总体等待时限约束。

公开错误只包含固定中文说明、错误码和本地运行编号，不回显上游错误正文或 Key。错误含义参考 [OpenAI 官方错误说明](https://developers.openai.com/api/docs/guides/error-codes)。

## 其他兼容服务

设置相应 `LLM_BASE_URL` 和 `LLM_MODEL`。若服务不支持 JSON Schema，可设 `LLM_RESPONSE_FORMAT=json_object`，本地结构校验仍会执行。如果不支持推理参数，设置 `LLM_REASONING_EFFORT=`；如果只接受旧 token 参数，可设 `LLM_TOKEN_LIMIT_FIELD=max_tokens`。

项目不会自动切换服务商、模型或格式再次收费调用；配置应以对应服务的能力为准。结构化输出说明见 [官方指南](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)。
