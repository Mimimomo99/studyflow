# 第三方组件

StudyFlow 自有代码使用根目录的 MIT License。第三方组件继续适用各自的许可证。

- 中文 API 文档随项目分发 Swagger UI 的本地脚本和样式。其版本、来源、Apache-2.0 许可证及 NOTICE 保存在 `backend/app/static/docs/vendor/`，发布时一并保留。
- React、Vite、TypeScript、Recharts、Lucide、FastAPI、SQLAlchemy、OpenAI SDK 等通过包管理器安装，其声明与锁定版本见前后端依赖文件；对应许可证位于各依赖包中。
- `docs/examples/` 是合成迁移数据，不含旧工具的个人记录。数据库、旧备份、密钥和虚拟环境不随源码发布。
