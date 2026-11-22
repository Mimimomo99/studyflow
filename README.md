# StudyFlow · 个人智能学习与效率平台

**把目标规划、专注执行与词汇复习，连接成一条可追溯的学习路径。**

[![Project checks](https://github.com/Mimimomo99/studyflow/actions/workflows/backend.yml/badge.svg)](https://github.com/Mimimomo99/studyflow/actions/workflows/backend.yml)

[GitHub 仓库](https://github.com/Mimimomo99/studyflow) · [提交问题](https://github.com/Mimimomo99/studyflow/issues) · [MIT License](LICENSE)

StudyFlow 是一个本地运行、默认中文的全栈学习工作台。它从独立的计划工具和番茄钟重构而来，并从零加入间隔重复词汇引擎，让每天的计划、实际投入与复习结果进入同一份 SQLite 数据库，再通过报表与 LLM 辅助复盘形成反馈。

![StudyFlow 中文学习总览](docs/images/dashboard.jpg)

*截图为无个人数据的初始状态。项目不会预置虚构的学习成果。*

[快速开始](#快速开始) · [系统架构](#系统架构) · [部署与备份](docs/deployment.md) · [API 约定](docs/api.md) · [智能功能配置](docs/ai.md)

## 为什么做这个项目

分散的待办、计时器和单词列表很难回答同一个问题：今天计划做什么，实际投入了多少，这些投入对应了什么结果？本项目将任务作为执行入口，将专注区间和复习日志作为事实记录，保留原始数据与统计口径，避免只展示无法追溯的汇总数字。

```mermaid
flowchart LR
    A[长期目标] --> B[阶段与每日任务]
    B --> C[任务关联专注]
    C --> D[专注区间与复习记录]
    D --> E[日周学习报表]
    E --> F[中文智能复盘]
    F --> B
    D --> G[词汇错题本]
    G --> H[双语例句与微故事]
    H --> I[间隔重复复习]
    I --> D
```

## 核心功能

| 模块 | 已实现的能力 |
|---|---|
| 目标与任务调度 | 目标—阶段—任务、独立任务、优先级、备注、执行日期、改期与归档恢复 |
| 时间追踪 | 任务关联番茄钟、暂停恢复、中断保留实际投入、刷新与服务重启后恢复、休息倒计时 |
| 自适应记忆引擎 | 词卡与词库搜索、SM-2 风格调度、0～5 分自评、版本控制、复习日志和错题查询 |
| 学习效率报表 | 日周完成率、有效专注时长、词汇正确率、任务时间分布、中文 CSV 导出 |
| 智能记忆与复盘 | OpenAI 兼容 API，基于错题的双语语境生成，基于真实统计的中文复盘 |
| 数据与偏好 | SQLite 持久化、旧工具 JSON 迁移、在线数据库备份、中文界面和浅深主题 |

完成一轮专注不会自动完成任务；由用户确认完成。暂停与休息不计入有效专注，跨日时长按统计时区拆分，旧记录缺失的信息明确标注为未知。规则详见 [架构与业务边界](docs/architecture.md)。

## 系统架构

```mermaid
flowchart TB
    subgraph UI[React + TypeScript 中文工作台]
        Dashboard[总览与报表]
        PlanUI[目标与计划]
        FocusUI[专注时刻]
        MemoryUI[词汇记忆]
        SettingsUI[偏好与数据导入]
    end
    UI --> API[FastAPI · /api/v1]
    API --> Planning[任务与每日计划服务]
    API --> Focus[专注状态与区间结算]
    API --> Memory[记忆调度与复习日志]
    API --> Reports[日周统计服务]
    API --> Imports[旧数据迁移]
    Planning --> DB[(SQLite · SQLAlchemy + Alembic)]
    Focus --> DB
    Memory --> DB
    Reports --> DB
    Imports --> DB
    API --> Agent[固定边界的智能工作流]
    Agent --> Snapshot[错题或报表事实快照]
    Snapshot --> LLM[OpenAI 兼容模型服务]
    LLM --> Validation[结构、语言与事实校验]
    Validation --> DB
```

- 前后端代码分离；构建后的静态资源由 FastAPI 提供，日常运行只需一个本地服务。开发时 Vite 代理 API。
- 数据层使用短事务、外键、WAL、版本校验和请求去重，保护活动会话与复习进度的一致性。
- LLM 调用期间不占用数据库事务；输入快照、提示词版本、用量和输出独立保存。网络调用有总体时限和有限重试，错误以固定中文信息返回。
- API Key 只从后端环境或本地 `.env` 读取，不进入前端、提示词或生成历史。

技术栈：**Python 3.12、FastAPI、Pydantic、SQLAlchemy 2、Alembic、SQLite；React、TypeScript、Vite、Recharts、Lucide；OpenAI Python SDK。** 精确版本见 `backend/requirements-lock.txt` 和 `frontend/pnpm-lock.yaml`。

## 快速开始

先安装 **Python 3.12+** 和 **Node.js 24+**。首次运行需要联网下载依赖，API Key 可以稍后配置。

```sh
git clone https://github.com/Mimimomo99/studyflow.git
cd studyflow
```

### Windows

下载或克隆源码后，双击根目录 **`start.bat`**。

脚本自动创建虚拟环境、安装锁定依赖、构建中文页面、初始化数据库并打开主页。已有 `.env` 和学习数据会保留；重复启动会复用服务，输入未变化时跳过依赖安装与构建。停止时双击 `stop.bat`。

### macOS / Linux

```sh
sh start.sh
# 停止：sh stop.sh
```

启动后访问 **[中文工作台](http://127.0.0.1:8000/)**。开发者文档位于 [API 文档](http://127.0.0.1:8000/docs)，健康检查位于 `/health`。

端口、手动部署、故障排查、数据库备份与恢复见 [部署指南](docs/deployment.md)。旧的 `start-backend.bat` 快捷方式继续可用。

## 体验一次完整流程

1. 在「目标与计划 → 长期目标」创建目标和阶段，添加一个具体任务并安排今天执行。
2. 在「专注时刻」选择任务与时长，启动专注；切换页面或刷新后可恢复当前会话。
3. 在「词汇记忆」添加单词，显示释义后根据实际回忆情况评分，复习可关联当前专注。
4. 从「错题本」选择最多 8 个易错词，生成双语例句、中文提示和微故事。
5. 专注结束后勾选任务，在「学习报表」查看日周统计、导出 CSV，并生成中文复盘。
6. 在「偏好设置」调整默认时长与主题，或导入原计划工具和番茄钟的 JSON 备份。

## 配置智能助手

首次启动自动从 `.env.example` 创建 `.env`，不会覆盖已有配置。在本机编辑：

```dotenv
LLM_API_KEY=填写自己的API密钥
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-6-luna
```

保存后，在「偏好设置」点击「刷新状态」和「测试模型连接」。支持兼容服务的地址与模型配置；是否可用取决于账户权限和额度，详见 [模型配置与错误处理](docs/ai.md)。

智能生成和连接测试均由用户显式触发，会消耗所配置服务的 API 额度。未配置 Key 时，基础功能仍可使用。生成时只发送相关错题或统计快照，不上传整个数据库。

## 工程目录

```text
StudyFlow/
├── frontend/                 # React 页面、类型、请求层与全局状态
│   ├── src/features/         # 计划、专注、记忆、报表与设置
│   ├── src/components/       # 表单、图表与智能结果组件
│   └── pnpm-lock.yaml
├── backend/
│   ├── app/api/              # 路由与接口验证
│   ├── app/services/         # 业务规则与统计
│   ├── app/agents/           # 快照、提示词、生成与校验
│   ├── app/integrations/     # 模型适配与异常处理
│   ├── app/models/           # 数据模型
│   ├── migrations/           # Alembic 数据库迁移
│   └── tests/                # 业务、并发、异常与启动器测试
├── scripts/                  # 跨平台安装、服务管理、发布检查
├── docs/                     # 架构、数据模型、API、部署与迁移说明
├── data/                     # 本机数据库、日志、备份；Git 忽略
├── .github/workflows/        # 前后端检查与 Windows/Ubuntu 启动验证
├── .env.example              # 无密钥配置模板
├── start.bat / start.sh      # 一键启动入口
└── LICENSE
```

## 验证与质量

在项目根目录执行，Windows 命令如下：

```powershell
& .\.venv\Scripts\python.exe -m ruff check backend scripts
& .\.venv\Scripts\python.exe -m ruff format --check backend scripts
& .\.venv\Scripts\python.exe scripts\check_release.py
Set-Location backend
& ..\.venv\Scripts\python.exe -m pytest -q
& ..\.venv\Scripts\python.exe -m alembic check
Set-Location ..\frontend
pnpm run build
pnpm run format:check
```

测试覆盖任务与计划的原子保存、跨日归属、计时恢复、并发冲突、请求去重、复习调度、旧数据迁移、模型异常、事实校验、静态资源隔离、在线备份和停止进程的归属检查。自动测试使用临时数据库与模拟模型。

2026-11-23 浏览器联调已验证目标拆解、任务排期、一分钟专注、暂停与刷新恢复、词卡评分、错题助记、日周复盘、CSV 下载、JSON 导入及 390px 窄屏布局。测试内容与个人数据库隔离。

2026-11-22 另以临时合成数据完成四项真实模型验证：连接、双语助记、每日与每周复盘。显式执行 `scripts/verify-live-ai.py` 可重新验证，会使用少量 API 额度；结果写入被 Git 忽略的 `data/live-checks/`。

CI 配置随项目提供；实际运行状态以 GitHub Actions 记录为准。

## 数据迁移与备份

- 原计划工具：在旧应用的「导入 / 导出」中导出 JSON，然后在新应用设置页导入。
- 原番茄钟：先备份旧 `settings.json`，再在新应用中选择原番茄钟来源导入复制件。
- 数据库备份：`python scripts/manage.py backup`，默认输出到 `data/backups/`，可在服务运行时获得一致快照。

旧已完成任务缺少时间时不伪造完成时间；旧番茄钟汇总不会被伪造成逐轮明细。合成示例见 `docs/examples/`，规则见 [迁移说明](docs/migration.md)。

## 当前边界与后续工作

这是面向本机单用户的工程项目，没有多用户认证和公网部署方案。SM-2 风格调度是可解释的启发式基线，不代表已经验证了长期记忆效果；智能助手是固定流程的生成工作流，建议仍需结合个人情况判断。

后续可以补充长期调度对比实验、词库批量导入、目标与阶段的更多排序交互，以及经过认证设计的多用户版本。

## 开源与文档

自有代码采用 [MIT License](LICENSE)，第三方声明见 [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md)。欢迎提出可复现的问题或改进，参与方法见 [CONTRIBUTING](CONTRIBUTING.md)。GitHub 首次发布步骤见 [发布指南](docs/release.md)。

更多文档：[系统架构](docs/architecture.md) · [数据库设计](docs/database.md) · [API](docs/api.md) · [部署与备份](docs/deployment.md) · [更新记录](CHANGELOG.md)
