# 旧工具迁移

## 已核对的来源

| 来源 | 原实现 | 本项目处理 |
|---|---|---|
| 拾光计划管理 | `index.html`、`styles.css`、`app.js`；浏览器键 `shiguang-goals-v1` | 重建持久化服务，保留目标、阶段、任务、排序、备注和优先级 |
| Pomodoro 桌面应用 | `src/main/timer.js`、`src/main/store.js`、主进程与主界面 | 复用截止时间、暂停和时间范围规则，改为后端持久化会话 |
| 词汇工具 | 无旧代码 | 从零实现词汇卡片、评分日志及调度 |

本阶段迁移业务逻辑和数据契约，统一 UI 在第四阶段开发。Electron 的托盘、全局快捷键、置顶与悬浮窗依赖桌面容器；相关旧设置保留在 `legacy_settings`，当前 Web 后端不会执行它们。

## 拾光 JSON

旧结构为 `version: 1` 和 `goals[]`，每个目标有 `phases[]`，每个阶段有 `tasks[]`。请通过原应用“导入 / 导出”导出实际记录，直接读取源码无法获得浏览器中的数据。

迁移映射：

- `name` → 标题，`notes`、`description` 原样保留。
- 目标、阶段、任务按数组顺序保存为 `sort_order`。
- `priority` 的“无/低/中/高”转换为对应枚举。
- `date` 为空的任务保留为待安排；有日期时创建每日计划。
- `startDate`、`timeType`、`deadline`、`duration` 等目标时间信息保存在 `legacy_metadata`，可供前端阶段继续展示。
- `done: true` 保留完成状态，完成时间为空；对应计划记录 `completion_time_known: false`。
- `archived` 保留在根目标，查询和执行时检查祖先归档状态。

旧数据没有任务完成时间，无法判断当时是否按时完成。相关日期和周报的完成率返回 `null`，并报告时间未知的完成数。

导入采用合并：按 `shiguang:类型:旧ID` 去重，已存在节点不覆盖。重复导入同一备份不会新增重复节点；新的旧 ID 可以补充导入。源文件全部验证成功后才开始写入，事务失败整体回滚。不同旧类型可使用相同 ID，同一类型中不能重复。

## Pomodoro settings.json

已确认文件包含 `settings` 和 `stats`：

- `focusMinutes`、`restMinutes` 转为秒，迁移主题与自动循环偏好。
- 其他偏好保存为原始信息，壁纸路径不会被读取或执行。
- `stats[日期].count`、`durationMs` 保存为独立的旧汇总。
- 同一来源、日期再次导入时更新绝对值；备份缺少的日期不会删除已有记录。

旧统计只在专注完成时更新，并按完成日期归属。它不包含中断专注、开始时间、暂停区间或任务 ID，不能补造成新会话。报表同时返回 `tracked_focus_ms`、`legacy_focus_ms` 和总时长，旧汇总标记 `completion_day_only`。

## 导入入口

- CLI：`python -m app.cli import-shiguang 文件.json` / `import-pomodoro 文件.json`。
- API：`POST /api/v1/imports/shiguang` / `/imports/pomodoro`，请求体为原 JSON 对象。

CLI 与 API 复用相同校验和服务。导入仅读取文件；个人备份建议存放于已忽略的 `data/backups/`。仓库里的 `docs/examples/` 全为虚构示例，不能代表真实学习成果。
