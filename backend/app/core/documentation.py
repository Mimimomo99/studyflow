"""Chinese presentation metadata; HTTP paths, payload keys and values stay stable."""

from fastapi.openapi.utils import get_openapi

TAGS = {
    "system": ("系统状态", "检查本地服务和数据库是否正常运行。"),
    "settings": ("个人设置", "修改默认专注时长、休息时长、主题和个人偏好。"),
    "planning": ("目标与计划", "创建目标、拆解阶段和任务，并安排每日计划。"),
    "focus": ("专注计时", "将专注时间关联到具体任务，支持暂停、恢复、完成与中断。"),
    "memory": ("词汇记忆", "添加单词、查询到期队列、提交复习评分和查看错题。"),
    "reports": ("学习报表", "查看计划完成率、有效专注时长和词汇复习统计。"),
    "migration": ("旧数据迁移", "导入旧计划工具和番茄钟的 JSON 备份。"),
    "ai": ("智能学习助手", "配置模型后生成错题记忆例句、双语微故事和每日／每周中文复盘。"),
}

OPERATIONS = {
    ("get", "/api/v1/ai/status"): (
        "查看模型配置状态",
        "显示服务地址、模型和是否已填写密钥，密钥内容不会返回。修改本地 .env 后下次请求会重新读取模型配置。",
    ),
    ("post", "/api/v1/ai/test"): (
        "测试模型连接",
        "向已配置的模型发送一个简短请求，不包含个人学习数据。会使用少量 API 额度；成功与失败均保留生成记录。",
    ),
    ("post", "/api/v1/ai/memory-context"): (
        "生成错题例句与双语微故事",
        "读取真实错题，生成英文例句、中文释义和微故事。默认取最近仍答错的 5 个词；也可填写 card_ids 指定错题。最多 8 张卡片，结果校验后保存。",
    ),
    ("post", "/api/v1/ai/learning-review"): (
        "生成每日或每周中文复盘",
        "period 选 daily（每日）或 weekly（每周）。复盘依据后端真实统计，保留输入快照、结果和建议。不会自动修改任务。",
    ),
    ("get", "/api/v1/ai/runs"): (
        "查看智能生成历史",
        "查询生成状态、输入依据、结果及用量，失败时显示中文原因。",
    ),
    ("get", "/api/v1/ai/runs/{run_id}"): (
        "查看一次生成的详情",
        "使用生成成功时返回的 id 或错误详情中的 run_id。相同请求编号重试会复用原记录；重新生成请换新编号。",
    ),
    ("get", "/health"): ("检查服务状态", "返回本地服务与数据库的运行状态。"),
    ("get", "/api/v1/settings"): ("查看个人设置", "读取已保存的时区、默认专注与休息时长。"),
    ("patch", "/api/v1/settings"): (
        "修改个人设置",
        "只填写需要修改的字段。时长单位为秒，主题可选 light（浅色）或 dark（深色）。",
    ),
    ("post", "/api/v1/tasks"): (
        "创建目标、阶段或任务",
        "填写标题 title。kind 可选 goal（目标）、phase（阶段）、task（任务）；阶段需要所属目标编号，阶段内任务需要所属阶段编号。",
    ),
    ("get", "/api/v1/tasks"): (
        "查看目标与任务列表",
        "可以按类型、父级编号和完成状态筛选。默认隐藏已归档目标及其下级。",
    ),
    ("get", "/api/v1/tasks/{task_id}"): (
        "查看任务详情与进度",
        "填写任务编号。目标和阶段同时返回下级任务数量与完成进度。",
    ),
    ("patch", "/api/v1/tasks/{task_id}"): (
        "编辑任务、确认完成或归档",
        "只填写需要修改的字段。status 为 todo（待办）、in_progress（进行中）、done（已完成）；archived 为是否归档。",
    ),
    ("post", "/api/v1/plans"): (
        "安排每日计划",
        "填写具体任务编号和计划日期。日期使用 年-月-日，例如 2026-12-01；请选择今天或未来日期。",
    ),
    ("get", "/api/v1/plans"): (
        "查看某天的计划",
        "日期留空时查看今天。改期和取消的原记录会保留，方便统计历史执行情况。",
    ),
    ("post", "/api/v1/plans/{plan_id}/reschedule"): (
        "调整计划日期",
        "填写计划编号和新的执行日期。原日期记录保留，新日期创建一条计划。",
    ),
    ("post", "/api/v1/plans/{plan_id}/cancel"): (
        "取消计划",
        "取消尚未完成的计划，保留历史承诺记录。",
    ),
    ("post", "/api/v1/focus-sessions"): (
        "开始一次任务专注",
        "填写任务编号，可选关联计划编号。目标时长为 60～10800 秒；省略时使用个人设置。完成专注后还需自行确认任务完成。",
    ),
    ("get", "/api/v1/focus-sessions/active"): (
        "恢复当前专注状态",
        "读取当前运行或暂停的专注及服务端剩余时间。没有活动会话时返回空值。",
    ),
    ("get", "/api/v1/focus-sessions"): (
        "查看专注历史",
        "查看每轮专注的任务关联、有效时长和状态，可按任务编号筛选。",
    ),
    ("get", "/api/v1/focus-sessions/{session_id}"): (
        "查看一轮专注的详情",
        "包含有效专注区间、已投入时长和剩余时长。毫秒字段名以 _ms 结尾。",
    ),
    ("post", "/api/v1/focus-sessions/{session_id}/{action}"): (
        "暂停、继续或结束专注",
        "action 可选 pause（暂停）、resume（继续）、complete（完成）、interrupt（中断）。达到目标时长才能完成；提前结束请选择中断，已投入时间会保留。",
    ),
    ("post", "/api/v1/vocabulary"): (
        "添加单词卡片",
        "填写单词 word 和中文释义 meaning，可补充例句 example。新卡片会立即进入学习队列。",
    ),
    ("get", "/api/v1/vocabulary"): (
        "搜索和查看单词",
        "搜索词留空时查看全部卡片；也可输入部分单词进行搜索。",
    ),
    ("patch", "/api/v1/vocabulary/{card_id}"): (
        "修改单词释义与例句",
        "填写卡片编号，只提交需要修改的释义或例句。",
    ),
    ("get", "/api/v1/reviews/due"): (
        "获取今天待复习的单词",
        "按到期时间返回复习队列。记下卡片编号 id 和版本号 version，提交评分时使用。",
    ),
    ("post", "/api/v1/reviews"): (
        "提交复习评分",
        "填写卡片编号、当前版本和 0～5 分回忆评分。0～2 表示未记住，3～5 表示记住。系统更新下次复习时间；同日补练不会连续拉长长期间隔。",
    ),
    ("get", "/api/v1/reviews/mistakes"): (
        "查看错题单词",
        "默认显示最近一次复习仍答错的卡片。将 ever_failed 设为 true 可查看曾经答错的卡片。",
    ),
    ("get", "/api/v1/reports/daily"): (
        "查看每日学习报表",
        "日期留空时查看今天，包含计划完成率、专注时长、复习正确率和任务时间分布。比例为空表示暂无数据或旧完成时间未知。",
    ),
    ("get", "/api/v1/reports/weekly"): (
        "查看每周学习报表",
        "填写一周的起始日期，返回连续七天及汇总；留空时从本周一开始。",
    ),
    ("post", "/api/v1/imports/shiguang"): (
        "导入旧计划工具备份",
        "在原计划工具“导入 / 导出”中导出 JSON，将整个对象填入请求内容。按旧编号合并，已存在的节点不会被覆盖。",
    ),
    ("post", "/api/v1/imports/pomodoro"): (
        "导入旧番茄钟设置与统计",
        "填写原 settings.json 的完整内容，包含 settings 和 stats。重复日期按绝对汇总更新，不重复累加。",
    ),
}

FIELDS = {
    "card_ids": ("指定错题卡片编号", "可选，填写最多 8 个错题编号；留空时按数量自动选择。"),
    "period": ("复盘周期", "daily：每日；weekly：每周。"),
    "run_id": ("智能生成记录编号", "查看成功结果或失败原因时使用该编号。"),
    "title": ("标题", "填写便于执行的中文名称，例如“复习 30 个单词”。"),
    "kind": ("内容类型", "goal：目标；phase：阶段；task：具体任务。"),
    "parent_id": ("所属目标或阶段编号", "阶段填目标编号；阶段内任务填阶段编号；独立任务可留空。"),
    "description": ("详细说明", "补充目标或任务的说明，可留空。"),
    "notes": ("备注", "记录需要提醒自己的内容，可留空。"),
    "priority": ("优先级", "none：不设置；low：低；medium：中；high：高。"),
    "sort_order": ("显示顺序", "非负整数，数字越小越靠前。"),
    "estimated_seconds": ("预计用时（秒）", "例如 1500 表示 25 分钟。"),
    "status": ("任务状态", "todo：待办；in_progress：进行中；done：已完成。"),
    "archived": ("是否归档", "true 表示归档；false 表示恢复。"),
    "task_id": ("任务编号", "使用任务列表返回的 id，填写具体任务的编号。"),
    "plan_id": ("计划编号", "使用每日计划返回的 id；开始专注时可以留空。"),
    "plan_date": ("执行日期", "格式为 年-月-日，安排到今天或未来日期。"),
    "session_id": ("专注会话编号", "使用开始专注时返回的 id。"),
    "target_seconds": ("本轮专注时长（秒）", "60～10800 秒，省略时使用已保存的默认专注时长。"),
    "word": ("单词", "填写需要记忆的单词。"),
    "meaning": ("中文释义", "填写单词含义，可包含多个词义。"),
    "example": ("语境例句", "填写辅助记忆的例句，可留空。"),
    "card_id": ("单词卡片编号", "使用待复习队列中卡片的 id。"),
    "version": ("当前版本号", "提交复习时填写卡片返回的 version，避免重复更新。"),
    "grade": (
        "回忆评分（0～5）",
        "0：完全忘记；1～2：未记住；3：困难但记住；4：基本记住；5：熟练。",
    ),
    "answer_text": ("本次作答", "可选，用于保留拼写或回忆内容。当前由你提供回忆评分。"),
    "elapsed_ms": ("作答用时（毫秒）", "例如 3000 表示 3 秒，可省略。"),
    "focus_session_id": ("关联专注编号", "可选，只能关联当前正在运行的专注。"),
    "display_name": ("显示名称", "填写你希望使用的名称。"),
    "timezone": ("统计时区", "默认 Asia/Shanghai，已有学习记录后调整时区需要专门迁移。"),
    "focus_seconds": ("默认专注时长（秒）", "60～10800 秒，例如 1500 表示 25 分钟。"),
    "rest_seconds": ("默认休息时长（秒）", "60～10800 秒，例如 300 表示 5 分钟。"),
    "theme": ("界面主题", "light：浅色；dark：深色。"),
    "auto_cycle": ("自动循环偏好", "true 表示开启，false 表示关闭；实际循环界面在前端阶段实现。"),
    "date": ("查询日期", "格式为 年-月-日，留空时查询今天。"),
    "week_start": ("周起始日期", "返回从此日期开始的七天；留空时使用本周一。"),
    "q": ("单词搜索词", "输入单词或部分拼写，留空查看全部。"),
    "include_archived": ("包含已归档内容", "true 包含已归档目标和任务；false 只显示有效内容。"),
    "ever_failed": ("包含历史错题", "true 查看曾经答错的单词；false 查看最近仍答错的单词。"),
    "limit": ("每页数量", "1～200 条，按需调整。"),
    "offset": ("跳过条数", "从 0 开始，例如跳过 20 条后读取下一页。"),
    "action": ("专注操作", "pause：暂停；resume：继续；complete：完成；interrupt：中断。"),
    "Idempotency-Key": (
        "操作去重编号（可选）",
        "同一次操作重试时复用此编号，新操作使用新编号，避免重复记账。",
    ),
}

MODEL_NAMES = {
    "MemoryRequest": "智能记忆请求",
    "LearningReviewRequest": "智能复盘请求",
    "TaskCreate": "新建目标或任务",
    "TaskPatch": "修改任务",
    "PlanCreate": "安排每日计划",
    "Reschedule": "调整计划日期",
    "FocusCreate": "开始专注",
    "CardCreate": "新建单词卡片",
    "CardPatch": "修改单词卡片",
    "ReviewCreate": "提交复习评分",
    "SettingsPatch": "修改个人设置",
    "ShiguangBackup": "旧计划备份",
    "LegacyGoal": "旧目标",
    "LegacyPhase": "旧阶段",
    "LegacyTask": "旧任务",
    "PomodoroBackup": "旧番茄钟备份",
    "PomodoroSettings": "旧番茄钟设置",
    "PomodoroStat": "旧每日专注统计",
    "HTTPValidationError": "参数校验错误",
    "ValidationError": "字段校验详情",
}

EXAMPLES = {
    "MemoryRequest": {"limit": 5, "ever_failed": False},
    "LearningReviewRequest": {"period": "daily"},
    "TaskCreate": {"title": "复习 30 个单词", "kind": "task", "estimated_seconds": 1500},
    "TaskPatch": {"status": "done"},
    "FocusCreate": {"task_id": 1, "target_seconds": 1500},
    "CardCreate": {
        "word": "resilient",
        "meaning": "有韧性的；能迅速恢复的",
        "example": "She stayed resilient after a setback.",
    },
    "CardPatch": {"meaning": "有韧性的；适应力强的"},
    "ReviewCreate": {"card_id": 1, "version": 1, "grade": 4},
    "SettingsPatch": {"focus_seconds": 1500, "rest_seconds": 300, "theme": "light"},
}


def install_chinese_openapi(application):
    def chinese_openapi():
        if application.openapi_schema is not None:
            return application.openapi_schema
        schema = get_openapi(
            title=application.title,
            version=application.version,
            description=application.description,
            routes=application.routes,
        )
        schema["tags"] = [
            {"name": name, "description": description} for name, description in TAGS.values()
        ]
        for path, methods in schema["paths"].items():
            for method, operation in methods.items():
                if not isinstance(operation, dict):
                    continue
                metadata = OPERATIONS.get((method, path))
                if metadata:
                    operation["summary"], operation["description"] = metadata
                operation["tags"] = [
                    TAGS.get(tag, (tag, ""))[0] for tag in operation.get("tags", [])
                ]
                for parameter in operation.get("parameters", []):
                    if parameter["name"] in FIELDS:
                        title, explanation = FIELDS[parameter["name"]]
                        parameter["description"] = f"{title}。{explanation}"
                        parameter.get("schema", {})["title"] = title
                body = operation.get("requestBody")
                if body:
                    body["description"] = (
                        "点击“试填参数”，按下方中文说明填写；点击“执行请求”后才会提交。"
                    )
                for code, response in operation.get("responses", {}).items():
                    response["description"] = (
                        "操作成功"
                        if code.startswith("2")
                        else "参数格式或内容不正确，请检查填写内容。"
                        if code == "422"
                        else response.get("description", "操作失败")
                    )
        for name, definition in schema.get("components", {}).get("schemas", {}).items():
            definition["title"] = MODEL_NAMES.get(name, definition.get("title", name))
            if name in EXAMPLES:
                definition["example"] = EXAMPLES[name]
            for field, value in definition.get("properties", {}).items():
                if field in FIELDS:
                    value["title"], value["description"] = FIELDS[field]
            if name == "MemoryRequest":
                definition["properties"]["limit"]["description"] = (
                    "自动选择的错题数，1～8 个，默认 5 个。"
                )
            if name == "LearningReviewRequest":
                definition["properties"]["date"]["description"] = "每日复盘的日期，留空使用今天。"
        application.openapi_schema = schema
        return schema

    application.openapi = chinese_openapi
