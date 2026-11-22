# GitHub 发布

## 发布前准备

代码使用 MIT License，第三方许可证继续保留。源码不包含个人数据库、旧备份、日志和 API Key；示例数据均为合成内容。

1. 完成 README 中的本地验证。
2. 执行 `python scripts/check_release.py`。检查脚本只报告文件名，不回显疑似密钥。
3. 查看 `git status`、`git diff --cached`，确认 `.env`、`data/`、`.venv`、`node_modules` 未被追踪。
4. 先备份本地数据库，保管 `.env`，再提交和发布。

自动检查仅覆盖常见密钥模式，不代替阅读提交内容。没有必要把真实数据或 Key 放到仓库中演示功能。

需要可分享的源码压缩包时，在项目根目录执行 `python scripts/package_release.py`。输出在被 Git 忽略的 `data/releases/`，包含待发布源码、文档和 SHA-256 清单；不包含个人数据、密钥、依赖目录或构建产物。接收者按 README 安装运行环境后即可启动。

## 第一次推送

在 GitHub 创建空仓库，建议名 `studyflow`，描述可用：

> 中文个人智能学习工作台：目标规划、专注追踪、自适应词汇记忆和基于真实记录的 LLM 学习复盘。

按开源用途选择 Public。不要再次初始化 README，避免与本地首次提交冲突。使用自己的真实 Git 作者信息，将下列用户名和地址换成实际内容：

```sh
git config user.name "你的 GitHub 显示名"
git config user.email "你的 GitHub 邮箱或 GitHub 提供的 noreply 邮箱"
git add .
git diff --cached --stat
python scripts/check_release.py
git commit -m "feat: release StudyFlow learning workspace"
git remote add origin https://github.com/YOUR_USERNAME/studyflow.git
git push -u origin HEAD
```

认证使用 GitHub 官方登录或系统 Git 凭据管理器，不要把访问令牌写入远程 URL、代码或聊天。若已有 `origin`，先确认 `git remote -v`，不要覆盖其他仓库地址。

## 发布后

- 检查 Actions 中 `Project checks` 是否通过；它会验证后端测试、前端构建、迁移、发布检查和 Ubuntu 启动流程。
- 为仓库设置主题：`learning`、`productivity`、`fastapi`、`react`、`sqlite`、`spaced-repetition`、`llm`。
- 在仓库 About 中填写描述，并可固定到个人主页。项目当前本地运行，不填写不存在的在线演示网址。
- 需要版本 Release 时，在首个提交和 CI 验证后创建 `v0.4.0` 标签，说明参考 `CHANGELOG.md`。

展示工程实践时，可重点解释任务数据如何进入专注与报表、SM-2 调度边界、模型事实校验与异常处理，并如实说明 AI 辅助开发和实际完成的验证。当前没有长期学习效果或生产多用户运行的实验结论。
