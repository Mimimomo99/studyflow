# API 约定与示例

基础路径 `/api/v1`。交互请求模型见运行时 `/docs`，机器定义见 `/openapi.json`。本阶段响应为 JSON；事件时间使用 UTC Unix 毫秒，日期使用 `YYYY-MM-DD`，时长使用秒或明确命名的毫秒字段。

## 通用约定

列表响应：

```json
{"items": [], "total": 0, "limit": 50, "offset": 0}
```

分页参数 `limit` 为 1～200，`offset` 非负。创建返回 201，读取和状态操作返回 200。

支持去重的 POST 可带 `Idempotency-Key`（非空、最多 200 字符）。同一操作范围内相同键与相同内容返回首次成功响应；相同键不同内容返回 409。复习接口同时校验卡片版本；请求重放先命中已保存响应，再判断版本。客户端应对同一次操作复用键，对新操作生成新键。

## 任务、计划与专注

| 方法 | 路径 | 请求 / 查询 |
|---|---|---|
| GET / PATCH | `/settings` | 显示名、时区、`focus_seconds`、`rest_seconds`、主题、自动循环偏好 |
| POST | `/tasks` | `title`，可选 kind、parent_id、description、notes、priority、sort_order、estimated_seconds、plan_date |
| GET | `/tasks` | kind、parent_id、status、include_archived、分页 |
| GET / PATCH | `/tasks/{id}` | 更新内容、父级、排序、status、archived 或 plan_date |
| POST | `/plans` | task_id、plan_date |
| GET | `/plans` | date（默认今天）、分页 |
| POST | `/plans/{id}/reschedule` | 新的 plan_date |
| POST | `/plans/{id}/cancel` | 无请求体 |
| POST | `/focus-sessions` | task_id，可选 plan_id、target_seconds；省略时长时采用个人设置 |
| GET | `/focus-sessions/active` | 当前会话及服务端时间；无活动会话时 session 为 null |
| GET | `/focus-sessions` | 可选 task_id、分页 |
| GET | `/focus-sessions/{id}` | 会话状态、区间、剩余时间 |
| POST | `/focus-sessions/{id}/{action}` | action 为 pause、resume、complete、interrupt |

任务 kind：`goal`、`phase`、`task`。priority：`none`、`low`、`medium`、`high`。任务 status：`todo`、`in_progress`、`done`，容器状态和进度根据子任务派生。归档通过 `archived` 布尔字段操作。

任务创建或更新可同时传 `plan_date`，内容和计划在同一事务保存；显式传 `null` 取消当前未完成安排，不传保持原计划。只有具体任务可以安排日期。任务响应的 `scheduled_plan` 返回最近一条非取消计划，完整历史仍从 `/plans` 查询。

启动专注示例：

```json
{"task_id": 3, "plan_id": 1, "target_seconds": 1500}
```

关键响应字段示例：

```json
{
  "id": 1,
  "task_id": 3,
  "plan_id": 1,
  "target_seconds": 1500,
  "status": "running",
  "started_at": 1795222800000,
  "ended_at": null,
  "elapsed_ms": 0,
  "remaining_ms": 1500000,
  "server_time": 1795222800000,
  "intervals": []
}
```

上例只展示关键字段；实际开始响应的 intervals 含一个未关闭区间。终端状态无法继续暂停或恢复。暂停、恢复及中断的重复同状态请求是安全的；需要完全相同响应的重试应携带请求键。

## 词汇和复习

| 方法 | 路径 | 请求 / 查询 |
|---|---|---|
| POST | `/vocabulary` | word、meaning，可选 example |
| GET | `/vocabulary` | q（单词字面搜索）、分页 |
| PATCH | `/vocabulary/{id}` | meaning、example；修改会推进卡片版本 |
| GET | `/reviews/due` | 到期卡片，按到期时间排序、分页 |
| POST | `/reviews` | card_id、version、grade；可选 answer_text、elapsed_ms、focus_session_id |
| GET | `/reviews/mistakes` | ever_failed、分页 |

```json
{"card_id": 1, "version": 1, "grade": 2, "answer_text": "resilant", "elapsed_ms": 3200}
```

提交返回 `review`（评分、调度前后状态、算法版本、是否补练）和 `card`（更新后的到期时间与版本）。`grade` 为 0～5；低于 3 为本次失败。评分由用户提供，作答文本用于记录，不自动判为正确或错误。

## 报表

- `GET /reports/daily?date=2026-11-21`
- `GET /reports/weekly?week_start=2026-11-16`；不传日期时采用当前周一开始的七天。

日报字段：

| 字段 | 含义 |
|---|---|
| planned_count | 当日承诺的计划数，含取消和改期的原记录 |
| completed_on_time_count | 已知完成时间且在当日结束前完成的数量 |
| completion_time_unknown_count | 导入完成记录中时间未知的数量 |
| completion_rate | 按时完成比例，0～1；无计划或完成时间未知时为 null |
| cancelled_count | 截至周期边界的取消数 |
| tracked_focus_ms / legacy_focus_ms / focus_ms | 新区间时长、旧汇总时长、两者总和 |
| completed_pomodoros / legacy_pomodoros / total_pomodoros | 新完成会话数、旧完成数、总数 |
| review_count / correct_review_count / review_accuracy | 所有复习次数、正确次数与比例；无复习时比例为 null |
| practice_review_count | 同日重复或提前补练次数 |
| focus_by_task | 有任务关联的新时长分布 |
| legacy_attribution | 有旧汇总时为 completion_day_only |

周报返回七个 `days` 及按数量加权的 `totals`。所有报表包含 `as_of` 和 `timezone`，便于后续作为智能复盘输入快照。

## 迁移和系统

- `POST /imports/shiguang`：请求体为旧 version 1 完整备份。
- `POST /imports/pomodoro`：请求体为旧 settings、stats 对象。
- `GET /health`：基础路径外，返回服务与数据库状态。

## 智能学习助手

| 方法 | 路径 | 请求 / 用途 |
|---|---|---|
| GET | `/ai/status` | 读取配置状态，返回模型与服务地址，不返回密钥 |
| POST | `/ai/test` | 发送一个不含个人数据的简短连接测试，会使用少量 API 额度 |
| POST | `/ai/memory-context` | 可选 card_ids、limit（1～8）、ever_failed，读取错题生成例句和微故事 |
| POST | `/ai/learning-review` | period 为 daily 或 weekly，可选 date 或 week_start |
| GET | `/ai/runs` | 按时间查看生成记录，支持分页 |
| GET | `/ai/runs/{run_id}` | 查看状态、输入快照、结果、用量及失败原因 |

生成返回 201；模型失败返回相应错误状态，错误详情的 `run_id` 可用于查询已保存的失败记录。POST 支持请求去重，重复运行中的请求返回 409；失败后重新生成使用新的请求键。

生成状态为 running（生成中）、succeeded（成功）或 failed（失败）。密钥未配置返回 503，没有错题或统计数据返回 422。其他错误与配置方法见 [智能辅助说明](ai.md)。

## 错误

```json
{
  "error": {
    "code": "CARD_VERSION_CONFLICT",
    "message": "该单词已在另一页面更新，请刷新复习队列。",
    "request_id": "example",
    "details": {}
  }
}
```

每个响应带 `X-Request-ID`。422 表示参数校验失败；404 表示记录或路由不存在；409 表示重复记录、版本或业务状态冲突；503 表示数据库暂时繁忙；500 表示未预期故障。校验错误只返回字段位置、类型和消息，不回显原始输入或数据库错误。
