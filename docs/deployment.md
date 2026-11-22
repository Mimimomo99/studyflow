# 安装、启动与数据备份

## 环境

- Python 3.12+，推荐使用已验证的 3.12；Windows 安装时勾选添加到 PATH。
- Node.js 24+。首次构建使用锁定的 pnpm 11.25.0；已有该版本时直接使用，否则通过 Node 自带的 npx 调用。
- 首次安装需要联网下载依赖。API Key 可留空，目标、专注、词汇和报表仍然可用。

下载代码并解压到一个固定目录。升级时保留 `.env` 与 `data/`，项目虚拟环境应在当前电脑重新创建，不要复制其他电脑的 `.venv`。

## Windows

双击根目录 **`start.bat`**。首次启动自动创建虚拟环境、安装锁定依赖、构建前端、初始化数据库，随后在后台启动服务并打开中文主页。以后双击同一文件即可。

停止服务双击 `stop.bat`。旧快捷方式 `start-backend.bat` 仍可用，已转到同一启动流程。

高级选项，在项目根目录的 PowerShell 中执行：

```powershell
# 只准备环境，不启动
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1 -Command setup

# 使用其他端口，不自动打开浏览器
.\start.bat -Port 8001 -NoBrowser

# 查看状态 / 停止指定端口
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1 -Command status -Port 8001
.\stop.bat -Port 8001

# 修复依赖或重新构建
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1 -Command setup -Force
```

## macOS / Linux

```sh
sh start.sh
# 可选：sh start.sh --port 8001 --no-browser
sh stop.sh
```

脚本使用相同的 Python 管理器。Windows 已在本机实测；macOS/Linux 提供 POSIX 入口，CI 已配置 Ubuntu 启动检查，实际结果待仓库运行后验证。

## 后台服务与日志

服务只监听 `127.0.0.1`。主页为 `http://127.0.0.1:8000/`，API 文档为 `/docs`。本项目没有用户认证，应保持当前本机运行方式。

启动器保存依赖与构建指纹，输入未变化时复用已有结果；启动前会检查数据库迁移。同一份代码重复启动会复用服务。停止命令同时核对项目实例和服务进程编号，无法确认归属时会拒绝关闭进程。

日志在 `data/logs/`，进程记录在 `data/run/`，都被 Git 忽略。旧版本后台服务需要先退出，再使用新启动器；其他程序占用端口时，选择其他端口，不会自动关闭它们。

## 备份与恢复

在项目根目录执行：

```powershell
& .\.venv\Scripts\python.exe scripts\manage.py backup
# 或指定一个尚不存在的目标文件
& .\.venv\Scripts\python.exe scripts\manage.py backup --output data\backups\before-upgrade.db
```

macOS/Linux 将 Python 路径换成 `.venv/bin/python`。默认输出 `data/backups/studyflow-时间戳.db`。备份读取当前配置的数据库，通过 SQLite backup API 获得一致快照，包含尚在 WAL 中的已提交数据，并检查完整性；可在应用运行时执行。目标文件存在时拒绝覆盖。

恢复时先停止服务，将当前数据库及同名 `-wal`、`-shm` 文件完整移动到另一个备份目录，再把选定备份复制到 `.env` 的 `STUDYFLOW_DATABASE_URL` 所指位置，最后重新启动。默认数据库是 `data/studyflow.db`。请保留原文件，验证恢复后的任务和报表后再继续学习。

`.env` 独立保管，数据库备份不包含 API Key。若设置了其他数据库路径，备份与恢复均应针对该路径。

## 常见问题

| 现象 | 处理 |
|---|---|
| 找不到 Python | 安装 Python 3.12+，启用 PATH，重新打开终端 |
| 找不到 Node 或 pnpm | 安装 Node.js 24；也可自行安装 `pnpm@11.25.0` |
| 下载依赖失败 | 检查网络后重新运行；已保存的学习数据会保留 |
| 端口已占用 | 使用 `-Port 8001` / `--port 8001`，或关闭原启动窗口 |
| 停止脚本拒绝关闭 | 检查是否是旧启动器或其他目录的实例，按原启动方式退出 |
| 页面仍是旧版 | 重新运行启动脚本，等待构建完成后刷新页面 |
| 更改后端后没有生效 | 先停止服务，再启动；前端资源改动只需构建并刷新 |
| 智能功能不可用 | 到「偏好设置」刷新状态、测试连接，参考 [模型配置](ai.md) |
| 只打开了 API 文档 | 前端尚未构建成功，查看启动输出并重新运行 setup |
