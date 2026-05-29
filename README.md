# Stock168 本地复现版

这是基于 `docs/` 中反向梳理文档复现的 Stock168 类 A 股统计报表系统。当前仓库原 Electron 桌宠项目已归档到 `legacy_hutao/`，根目录切换为 Flask Web 项目。

> 系统只做数据统计、规则评分和辅助分析，不构成投资建议。请不要把真实密码、Tushare token 或 cookie 提交到仓库。

## 快速启动

建议使用 Python 3.11：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python manage.py init-db
.\.venv\Scripts\python manage.py seed-demo
.\.venv\Scripts\python manage.py run
```

默认访问：`http://127.0.0.1:5000/`

初始管理员账号来自 `.env`：

- `ADMIN_USERNAME`
- `ADMIN_PASSWORD`

## 常用命令

```powershell
# 初始化数据库并创建管理员
.\.venv\Scripts\python manage.py init-db

# 写入演示数据，便于无 token 时跑通页面和报表
.\.venv\Scripts\python manage.py seed-demo

# 小批量采集真实数据，默认受限流保护
.\.venv\Scripts\python manage.py collect-basic
.\.venv\Scripts\python manage.py collect-history --limit 20 --days 90
.\.venv\Scripts\python manage.py collect-realtime
.\.venv\Scripts\python manage.py collect-financial --limit 20

# 运行开发服务器
.\.venv\Scripts\python manage.py run
```

## 数据源

- 优先：Tushare。需要在 `.env` 中填写 `TUSHARE_TOKEN`，或填写 `TUSHARE_MCP_URL`，系统会从 MCP URL 的 `token` 参数自动解析。
- 备用：AkShare/新浪/东方财富公开接口。
- 无 token 或外部接口失败时，系统会保留页面可用性，并提示降级状态。

为降低频率风险，采集层默认每个外部源请求间隔不少于 1 秒，并带失败退避和小批量采集参数。

## 已实现模块

- 登录、退出、session 认证、管理员初始化。
- 首页、历史报表、静态报表查看。
- 行业资金流向、行业均线跌破、建仓信号、行业 TOP5 建仓、上涨通道清仓中心页。
- 报表生成接口、中心批量生成接口、CSV 导出。
- 调度任务 CRUD、启用/禁用、立即执行、执行日志。
- 核心分析逻辑：涨幅、跌幅、行业资金、均线跌破、强势股、优质股票、六维建仓、V3/V4/V5、行业 TOP5、持仓、上涨通道清仓。

## 文档

- `docs/stock168_architecture.md`：线上站点反向架构和统计逻辑整理。
- `docs/stock168_development_guide.md`：复刻开发技术文档。
- `docs/stock168_user_manual.md`：用户手册。
