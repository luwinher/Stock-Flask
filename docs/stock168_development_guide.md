# Stock168 开发技术文档

观测对象：`http://stock168.cpolar.cn/`  
编写日期：2026-05-30  
依据文档：[Stock168 网站架构与股票统计逻辑整理](stock168_architecture.md)  
用途：帮助开发者复刻或重新开发一个类似 Stock168 的 A 股报表与分析系统。

> 重要说明：本文档基于线上站点、只读 GET 接口、页面 HTML 和历史报表样例反向整理。由于没有后端源码，文中凡涉及数据库结构、任务实现、项目目录、服务拆分的内容均为“建议实现”，不是源码事实。本文档不包含登录密码，不构成投资建议。

## 1. 开发目标

Stock168 是一个面向 A 股数据统计、报表生成和持仓辅助分析的后台系统。复刻开发时，目标不是直接照搬页面样式，而是实现同类核心能力：

- 用户登录后进入报表首页。
- 首页按中心展示报表生成入口、历史报表列表、定时任务入口。
- 报表生成后保存为静态 HTML，通过 `/view/<filename>` 查看。
- 重点分析模块提供独立中心页，中心页通过 JSON API 支持筛选、分页、摘要和导出。
- 调度器可按分钟、小时、每日、单次执行报表生成任务。
- 系统整合历史行情、实时行情、行业分类、持仓、自选股、财务、新闻等数据，产出统计结果和风险提示。

推荐把系统拆成四层：

```mermaid
flowchart TD
    UI[Web 页面层] --> API[Flask 路由/API 层]
    API --> Service[业务服务层]
    Service --> Analyzer[分析引擎层]
    Analyzer --> DB[(数据库)]
    Analyzer --> Report[HTML 报表文件]
    Scheduler[定时任务] --> Service
    Collector[数据采集] --> DB
    API --> Report
```

## 2. 已验证线上事实

以下事实来自 2026-05-30 的只读核对：

| 项目 | 结论 |
| --- | --- |
| 后端类型 | 响应头显示 `Werkzeug/3.1.7 Python/3.12.10`，可判断为 Flask/Werkzeug 系服务。 |
| 登录行为 | 未登录访问 `/` 会跳转到 `/login`；登录成功后使用 session cookie。 |
| 首页 | `/` 返回大体量后台 HTML，包含菜单、生成按钮、报表列表、定时任务入口。 |
| 静态报表 | 历史报表通过 `/view/<filename>` 查看。 |
| 中心页 | `/industry_flow_center`、`/industry_ma_drop_center`、`/building_alert_center`、`/industry_top5_building_center`、`/uptrend_exit_center` 可访问。 |
| 已知异常 | `/self_stock_five_dim_center` 当前返回 500；`/scheduler/logs?limit=20` 当前返回 500。 |
| 生成接口 | `/api/trigger/*`、`/api/center-trigger/*`、`/api/*/generate` 是有副作用的 POST 接口，本次没有调用。 |

线上页面分为四个业务中心：

| 中心 | 功能 |
| --- | --- |
| 市场分析中心 | 涨幅榜、跌幅榜+横盘股、行业资金流向、行业均线跌破、龙虎榜、优质股票筛选。 |
| 建仓中心 | 六维建仓、自选股建仓 V3、关注行业 V4、全市场扫描 V5、行业 TOP5 建仓、自选股五维分析。 |
| 持仓中心 | 持仓股票五维分析、每日持仓分析、上涨通道清仓。 |
| 系统中心 | 数据质量核查、实时行情采集、数据导入、基本面数据、定时任务。 |

## 3. 推荐技术栈

复刻开发时建议优先选择简单、可维护的 Python Web 架构。

| 层级 | 推荐方案 | 说明 |
| --- | --- | --- |
| Web 框架 | Flask | 与线上站点技术形态一致，适合后台报表系统。 |
| 模板 | Jinja2 | 生成首页、中心页和静态 HTML 报表。 |
| ORM | SQLAlchemy | 统一管理数据库模型和查询。 |
| 数据处理 | pandas、numpy | 计算涨跌幅、均线、行业汇总、评分。 |
| 技术指标 | pandas_ta 或自实现 | MA、MACD、RSI、KDJ、BOLL、ATR 可先自实现。 |
| 调度器 | APScheduler | 适合 Flask 内部定时任务；任务量大时再升级 Celery。 |
| 队列 | Redis Queue/Celery，建议二期 | 报表生成较耗时时使用，避免阻塞 Web 请求。 |
| 数据库 | PostgreSQL 或 MySQL | 推荐 PostgreSQL；个人部署可先用 SQLite 验证。 |
| 数据源 | Tushare、AkShare、新浪实时行情 | 需要处理限流、失败重试和字段缺失。 |
| 前端 | 服务端模板 + 少量 JS | 线上站点也是这种形态；后续可替换为 Vue/React。 |

最小可运行版本可以只使用 Flask、SQLAlchemy、pandas、APScheduler、Jinja2。先把一个分析模块跑通，再逐步扩展。

## 4. 推荐项目结构

建议目录如下：

```text
stock168/
  app.py
  config.py
  requirements.txt
  stock168/
    __init__.py
    extensions.py
    auth/
      routes.py
      forms.py
    pages/
      routes.py
    api/
      industry_flow.py
      industry_ma_drop.py
      building_alert.py
      industry_top5_building.py
      uptrend_exit.py
      scheduler.py
      trigger.py
    analyzers/
      gain.py
      drop.py
      industry_flow.py
      industry_ma_drop.py
      dragon_tiger.py
      quality_stock.py
      building_score.py
      building_v3_v4_v5.py
      five_dim.py
      portfolio.py
      uptrend_exit.py
    collectors/
      historical.py
      realtime.py
      financial.py
      news.py
      import_data.py
    models/
      user.py
      stock.py
      portfolio.py
      report.py
      scheduler.py
    services/
      report_registry.py
      report_runner.py
      export_service.py
      indicator_service.py
      scheduler_service.py
    templates/
      login.html
      index.html
      centers/
      reports/
    static/
    reports/
    migrations/
    tests/
```

核心原则：

- `routes.py` 只处理 HTTP 参数、权限、响应格式，不直接写复杂计算。
- `analyzers/` 负责纯计算，尽量做到输入数据表、输出 DataFrame 或 dict。
- `services/` 负责任务编排、报表保存、导出、日志。
- `models/` 只放数据库结构。
- `templates/reports/` 放报表模板，生成结果保存到 `reports/`。

## 5. 核心模块设计

### 5.1 认证模块

线上事实：

- `/login` 是登录页。
- 表单字段为 `username`、`password`。
- 未登录访问首页会跳转到 `/login`。
- 登录后使用 session cookie。

建议实现：

- 使用 `werkzeug.security.generate_password_hash` 保存密码哈希。
- 使用 `check_password_hash` 校验密码。
- session 只保存 `user_id`、`username`、`role` 等非敏感信息。
- 所有后台页面和 API 增加 `login_required`。
- 管理类接口增加 `role == "admin"` 检查。
- POST 接口建议加 CSRF token，至少对危险操作加二次确认。

推荐表：`users`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 主键。 |
| `username` | varchar | 用户名，唯一。 |
| `password_hash` | varchar | 密码哈希，不保存明文。 |
| `role` | varchar | `admin`、`user` 等。 |
| `is_active` | boolean | 是否启用。 |
| `created_at` | datetime | 创建时间。 |
| `last_login_at` | datetime | 最近登录时间。 |

### 5.2 报表注册表

线上首页通过 `type` 触发不同报表，例如 `gain`、`stock`、`industry_flow`、`building_alert`。复刻时不要把这些类型硬编码在多个地方，建议集中维护一个注册表。

推荐结构：

```python
REPORTS = {
    "gain": {
        "title": "涨幅榜",
        "center": "market",
        "generator": "stock168.analyzers.gain.generate",
        "filename_prefix": "gain_report",
        "template": "reports/gain.html",
        "side_effect": True,
    },
    "industry_flow": {
        "title": "行业资金流向",
        "center": "market",
        "generator": "stock168.analyzers.industry_flow.generate",
        "filename_prefix": "industry_flow_report",
        "template": "reports/industry_flow.html",
        "side_effect": True,
    },
}
```

注册表至少包含：

| 字段 | 作用 |
| --- | --- |
| `type` | 前端和 API 使用的唯一标识。 |
| `title` | 页面展示名称。 |
| `center` | 所属中心：`market`、`building`、`portfolio`、`system`。 |
| `generator` | 生成函数。 |
| `filename_prefix` | 报表文件名前缀。 |
| `template` | HTML 模板。 |
| `requires` | 所需数据源，例如历史行情、实时行情、持仓。 |
| `side_effect` | 是否会生成文件或写入数据库。 |

### 5.3 报表运行服务

`ReportRunner` 建议统一处理所有生成任务：

1. 根据 `report_type` 查注册表。
2. 创建运行日志，状态为 `running`。
3. 调用对应 analyzer。
4. 保存结构化结果到数据库，必要时保存快照。
5. 使用 Jinja2 渲染 HTML。
6. 写入 `reports/` 目录。
7. 写入 `report_files` 表。
8. 更新运行日志为成功或失败。

注意事项：

- 报表生成可能耗时，Web 请求里应返回“任务已启动”或“生成完成”。
- 如果生成时间超过 5 到 10 秒，建议改为后台队列。
- 同一报表类型不要并发生成，避免覆盖文件或写入冲突。
- 文件名建议包含日期和时间，例如 `gain_report_20260530_2030.html`。

### 5.4 静态报表查看

线上使用 `/view/<filename>` 查看报表。

建议实现：

- 只允许访问 `reports/` 目录下的 `.html` 文件。
- 使用安全文件名检查，禁止 `../` 路径穿越。
- 文件不存在时返回 404。
- 报表列表从 `report_files` 表读取，不直接遍历目录作为唯一来源。

推荐表：`report_files`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 主键。 |
| `report_type` | varchar | 报表类型。 |
| `center` | varchar | 所属中心。 |
| `title` | varchar | 报表标题。 |
| `filename` | varchar | HTML 文件名。 |
| `file_path` | varchar | 服务端路径。 |
| `trade_date` | date | 数据交易日，可为空。 |
| `generated_at` | datetime | 生成时间。 |
| `status` | varchar | `success`、`failed`。 |
| `summary_json` | json | 摘要信息。 |

### 5.5 分析中心 API

中心页 API 的职责是读取结构化数据，不负责重新计算。

通用响应：

```json
{
  "success": true,
  "data": {},
  "message": ""
}
```

分页响应建议：

```json
{
  "success": true,
  "data": {
    "summary": {},
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total": 100,
      "pages": 5
    },
    "stocks": [],
    "industries": []
  }
}
```

错误响应建议：

```json
{
  "success": false,
  "message": "错误说明",
  "data": null
}
```

常见查询参数：

| 参数 | 说明 |
| --- | --- |
| `date` | 报表日期或交易日。 |
| `page` | 页码，从 1 开始。 |
| `page_size` 或 `per_page` | 每页数量。 |
| `keyword` | 股票代码、名称、行业模糊搜索。 |
| `sort_by` | 排序字段。 |
| `sort_order` | `asc` 或 `desc`。 |
| `industry` | 行业筛选。 |
| `level` | 建仓等级或风险等级。 |
| `score_min` | 最低分数。 |

### 5.6 导出服务

线上中心页存在 `/export/<format>` 类型接口。建议支持：

- `csv`：给 Excel 或其他系统二次处理。
- `xlsx`：给业务用户下载。
- `json`：给调试和第三方集成。

导出逻辑应复用中心页查询条件，避免“页面看到的数据”和“导出的数据”不一致。

### 5.7 定时任务

线上 `/scheduler/tasks` 可获取任务列表，任务字段包含 `frequency_type`、`enabled`、`next_run_time`、`total_runs` 等。

推荐表：`scheduled_tasks`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 主键。 |
| `name` | varchar | 任务名称。 |
| `description` | text | 说明。 |
| `report_type` | varchar | 关联报表类型。 |
| `frequency_type` | varchar | `minute`、`hour`、`daily`、`once`。 |
| `minute_interval` | integer | 每 N 分钟执行。 |
| `hour_at` | integer | 每日/每小时的小时字段。 |
| `minute_at` | integer | 每日/每小时的分钟字段。 |
| `run_datetime` | datetime | 单次执行时间。 |
| `enabled` | boolean | 是否启用。 |
| `is_running` | boolean | 是否正在执行。 |
| `last_run_time` | datetime | 最近运行时间。 |
| `last_run_status` | varchar | 最近运行状态。 |
| `next_run_time` | datetime | 下次运行时间。 |
| `total_runs` | integer | 总运行次数。 |
| `successful_runs` | integer | 成功次数。 |
| `failed_runs` | integer | 失败次数。 |
| `total_duration` | float | 总耗时秒数。 |

推荐表：`scheduler_logs`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer | 主键。 |
| `task_id` | integer | 任务 ID。 |
| `report_type` | varchar | 报表类型。 |
| `status` | varchar | `running`、`success`、`failed`。 |
| `started_at` | datetime | 开始时间。 |
| `finished_at` | datetime | 结束时间。 |
| `duration` | float | 耗时秒数。 |
| `message` | text | 执行信息。 |
| `error_stack` | text | 失败堆栈。 |

调度器实现要点：

- 应用启动时读取 `enabled=true` 的任务，注册到 APScheduler。
- 修改、启用、禁用任务时同步更新 APScheduler 内部 job。
- 避免同一任务重复注册。
- 任务执行前设置 `is_running=true`，结束后恢复。
- 每次执行都写日志，失败也要写入错误信息。
- `/scheduler/logs` 不应因为某条日志字段为空而整体 500。

## 6. 推荐数据模型

### 6.1 股票基础表

`stock_basic_info`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码，建议统一为 6 位代码或带交易所后缀。 |
| `stock_name` | 股票名称。 |
| `exchange` | 交易所。 |
| `industry` | 行业名称。 |
| `list_date` | 上市日期。 |
| `is_st` | 是否 ST。 |
| `is_active` | 是否仍在交易。 |
| `updated_at` | 更新时间。 |

### 6.2 历史行情表

`stock_history`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `trade_date` | 交易日期。 |
| `open_price`、`high_price`、`low_price`、`close_price` | OHLC 价格。 |
| `pre_close` | 前收盘。 |
| `change_pct` | 涨跌幅。 |
| `volume` | 成交量。 |
| `amount` | 成交额；如果无原始成交额，可用收盘价乘成交量估算。 |
| `ma5`、`ma10`、`ma20`、`ma60` | 均线。 |
| `macd_dif`、`macd_dea`、`macd_hist` | MACD。 |
| `rsi` | RSI。 |
| `kdj_k`、`kdj_d`、`kdj_j` | KDJ。 |
| `bollinger_upper`、`bollinger_mid`、`bollinger_lower`、`bollinger_width` | BOLL。 |
| `atr` | ATR 波动指标。 |

索引建议：

- 唯一索引：`stock_code + trade_date`。
- 查询索引：`trade_date`、`industry + trade_date`。

### 6.3 实时行情表

`stock_realtime`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `stock_name` | 股票名称。 |
| `current_price` | 当前价。 |
| `change_pct` | 当前涨跌幅。 |
| `volume` | 成交量。 |
| `amount` | 成交额。 |
| `turnover_rate` | 换手率。 |
| `pe_ratio`、`pb_ratio` | 估值字段。 |
| `updated_at` | 采集时间。 |

### 6.4 自选股与关注配置

`focus_stock_config`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `stock_name` | 股票名称。 |
| `group_name` | 分组，例如重点关注、自选、行业观察。 |
| `industry` | 行业。 |
| `enabled` | 是否启用。 |
| `note` | 备注。 |

### 6.5 持仓表

`portfolio_holdings`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `stock_name` | 股票名称。 |
| `quantity` | 持仓数量。 |
| `cost_price` | 成本价。 |
| `latest_buy_price` | 最新买入价，可来自资金流水。 |
| `position_date` | 持仓日期。 |
| `enabled` | 是否纳入分析。 |

`portfolio_capital_flow`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `action` | 买入、卖出、分红等。 |
| `quantity` | 数量。 |
| `price` | 成交价格。 |
| `amount` | 金额。 |
| `trade_time` | 交易时间。 |

### 6.6 财务与新闻表

`tushare_income`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `end_date` | 报告期。 |
| `n_income_attr_p` | 归属母公司净利润，V5 盈利门槛使用。 |
| `eps` | 每股收益。 |
| `revenue` | 营收。 |
| `updated_at` | 更新时间。 |

`stock_news`

| 字段 | 说明 |
| --- | --- |
| `stock_code` | 股票代码。 |
| `title` | 新闻标题。 |
| `source` | 来源。 |
| `publish_time` | 发布时间。 |
| `sentiment` | `positive`、`neutral`、`negative`。 |
| `sentiment_score` | 情绪分。 |
| `summary` | 摘要。 |

## 7. API 设计

### 7.1 页面路由

| 路由 | 方法 | 说明 |
| --- | --- | --- |
| `/login` | GET/POST | 登录页和登录提交。 |
| `/logout` | GET/POST | 退出登录。 |
| `/` | GET | 报表首页。 |
| `/view/<filename>` | GET | 查看静态 HTML 报表。 |
| `/industry_flow_center` | GET | 行业资金流向中心。 |
| `/industry_ma_drop_center` | GET | 行业均线跌破中心。 |
| `/building_alert_center` | GET | 建仓信号中心。 |
| `/industry_top5_building_center` | GET | 行业 TOP5 建仓中心。 |
| `/self_stock_five_dim_center` | GET | 持仓/自选五维分析中心，复刻时应修复线上 500 问题。 |
| `/uptrend_exit_center` | GET | 上涨通道清仓中心。 |
| `/admin` | GET | 管理页。 |

### 7.2 报表生成接口

这些接口有副作用，必须登录后调用。

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/api/trigger/<type>` | POST | 生成单个报表。 |
| `/api/center-trigger/<center>` | POST | 按中心批量生成报表。 |

推荐返回：

```json
{
  "success": true,
  "message": "任务已启动",
  "data": {
    "task_id": 123,
    "report_type": "gain"
  }
}
```

如果同步生成完成，可返回：

```json
{
  "success": true,
  "message": "报表生成成功",
  "data": {
    "filename": "gain_report_20260530_2030.html",
    "url": "/view/gain_report_20260530_2030.html"
  }
}
```

### 7.3 行业资金流向接口

| 接口 | 方法 | 参数 | 说明 |
| --- | --- | --- | --- |
| `/api/industry_flow/summary` | GET | `date` 可选 | 摘要。 |
| `/api/industry_flow/dates` | GET | 无 | 可选日期列表。 |
| `/api/industry_flow/data` | GET | `date`、`industry`、`keyword`、`page`、`page_size`、`sort_by`、`sort_order` | 分页数据。 |
| `/api/industry_flow/export/<format>` | GET | 同 data | 导出。 |

数据字段：

- 摘要：`total_industries`、`total_amount`、`total_yesterday_amount`、`up_count`、`down_count`、`top5_ratio`、`top_industry`、`top_amount`、`avg_growth_rate`。
- 行业：`industry`、`amount`、`yesterday_amount`、`growth_rate`、`avg_growth_5d`。
- 股票：`stock_code`、`stock_name`、`industry`、`close_price`、`volume`、`amount`。

### 7.4 行业均线跌破接口

| 接口 | 方法 | 参数 | 说明 |
| --- | --- | --- | --- |
| `/api/industry_ma_drop/summary` | GET | `date` 可选 | 风险摘要。 |
| `/api/industry_ma_drop/data` | GET | `date`、`industry`、`risk_level`、`keyword`、`page`、`page_size` | 分页数据。 |
| `/api/industry_ma_drop/export/<format>` | GET | 同 data | 导出。 |

字段：

- `stock_code`、`stock_name`、`industry`。
- `current_price`、`ma5`、`ma20`、`ma60`。
- `below_ma5`、`below_ma20`、`below_ma60`、`below_count`、`all_below`。
- `risk_level`、`downtrend_score`。
- `dif`、`dea`、`macd`、`macd_cross`、`macd_cross_label`。

实现时必须允许价格和均线为空。遇到空值时，前端显示为 `--`，后端排序时放到最后。

### 7.5 建仓信号接口

| 接口 | 方法 | 参数 | 说明 |
| --- | --- | --- | --- |
| `/api/building_alert/dates` | GET | 无 | 日期列表。 |
| `/api/building_alert/summary` | GET | `date` 可选 | 摘要。 |
| `/api/building_alert/data` | GET | `date`、`level`、`score_min`、`keyword`、`sort_by`、`sort_order`、`page`、`page_size` | 分页建仓评分。 |
| `/api/building_alert/export/<format>` | GET | 同 data | 导出。 |
| `/api/building_alert/generate` | POST | 可选日期 | 立即生成，有副作用。 |

字段：

- 基础：`stock_code`、`stock_name`、`current_price`、`change_pct`、`level`、`level_label`、`total_score`。
- 技术：`ma5`、`ma10`、`ma20`、`ma60`、`rsi`、`kdj_k`、`kdj_d`、`kdj_j`、`macd_dif`、`macd_dea`、`macd_hist`、`macd_cross`。
- 评分：`score_trend_reversal`、`score_volume_price`、`score_momentum_bottom`、`score_macd_signal`、`score_bollinger`、`score_volatility`。
- 解释：`reasons`、`trend_channel`、`channel_days`。

### 7.6 行业 TOP5 建仓接口

| 接口 | 方法 | 参数 | 说明 |
| --- | --- | --- | --- |
| `/api/industry_top5_building/dates` | GET | 无 | 日期列表。 |
| `/api/industry_top5_building/industries` | GET | `date` 可选 | TOP5 行业列表。 |
| `/api/industry_top5_building/summary` | GET | `date` 可选 | 摘要。 |
| `/api/industry_top5_building/data` | GET | `date`、`industry`、`level`、`score_min`、`keyword`、`page`、`page_size` | 分页数据。 |
| `/api/industry_top5_building/export/<format>` | GET | 同 data | 导出。 |
| `/api/industry_top5_building/generate` | POST | 可选日期 | 立即生成，有副作用。 |

额外字段：

- `industry_rank`：行业成交额排名。
- `industry_amount`：行业成交额。
- `industry_growth_rate`：行业成交增长率。

### 7.7 上涨通道清仓接口

| 接口 | 方法 | 参数 | 说明 |
| --- | --- | --- | --- |
| `/api/uptrend_exit/summary` | GET | `date` 可选 | 摘要。 |
| `/api/uptrend_exit/data` | GET | `date`、`action`、`keyword`、`page`、`page_size` | 分页持仓风控数据。 |
| `/api/uptrend_exit/export/<format>` | GET | 同 data | 导出。 |

字段：

- `stock_code`、`stock_name`、`close_price`。
- `ma5`、`ma10`、`ma20`、`above_ma5`、`above_ma10`、`above_ma20`。
- `channel`、`channel_detail`。
- `rsi_value`、`score`、`action`、`suggestion`。
- `deductions`、`bonuses`、`news_sentiment`。

### 7.8 定时任务接口

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/scheduler/tasks` | GET | 获取任务列表和调度器状态。 |
| `/scheduler/tasks` | POST | 新增任务。 |
| `/scheduler/tasks/<id>` | PUT | 编辑任务。 |
| `/scheduler/tasks/<id>` | DELETE | 删除任务。 |
| `/scheduler/tasks/<id>/toggle` | POST | 启用/禁用任务。 |
| `/scheduler/tasks/<id>/run` | POST | 立即执行任务。 |
| `/scheduler/logs?limit=20` | GET | 获取执行日志。 |

复刻时应保证 `/scheduler/logs` 即使没有日志也返回空数组，不返回 500。

## 8. 股票统计逻辑

本节是开发时最重要的业务规则。实现时建议每个模块都写成纯函数，并配套单元测试。

### 8.1 涨幅榜

输入：

- 最近至少 40 个交易日历史行情。
- 当前价，优先取实时价；没有实时价时用最近收盘价。

计算：

```text
近40天最高价 = max(high_price 或 close_price)
近40天最低价 = min(low_price 或 close_price)
涨幅 = (当前价 - 近40天最低价) / 近40天最低价 * 100%
理论最大涨幅 = (近40天最高价 - 近40天最低价) / 近40天最低价 * 100%
技术涨幅 = 理论最大涨幅 - 涨幅
```

标签：

| 标签 | 规则 |
| --- | --- |
| 强势启动 | 上涨通道 + 距最高价日期 5 天内 + 涨幅 >= 20%。 |
| 上涨通道 | 当前价 >= 近 40 天最高价 * 90%，且涨幅 >= 15%。 |
| 值得关注 | 涨幅 >= 10%。 |

输出字段：

- 股票代码、股票名称、行业。
- 40 天最高价、最低价、最高价日期、最低价日期。
- 当前价、涨幅、理论最大涨幅、技术涨幅。
- 状态、信号、价格来源。

边界处理：

- 近 40 日数据不足时可跳过，或标注 `data_insufficient`。
- 最低价为 0 或空时不能计算涨幅。
- ST、停牌、退市股票是否剔除要做成配置。

### 8.2 跌幅榜和横盘股

输入：

- 最近 40 个交易日历史行情。
- 当前价。

计算：

```text
实际跌幅 = (近40天最高价 - 当前价) / 近40天最高价 * 100%
最大跌幅 = (近40天最高价 - 近40天最低价) / 近40天最高价 * 100%
技术跌幅绝对值 = abs(最大跌幅) - abs(实际跌幅)
```

建议标签：

| 场景 | 解释 |
| --- | --- |
| 实际跌幅高、技术跌幅绝对值低 | 接近区间低位，可列为积极关注。 |
| 实际跌幅中等、技术跌幅绝对值中等 | 下跌已释放一部分，继续观察。 |
| 实际跌幅低、技术跌幅绝对值高 | 距区间低点较远，不急于判断。 |
| 波动率很低 | 可归入横盘观察。 |

线上报表显示会剔除 ST、`*ST` 和科创板，复刻时建议将剔除规则配置化。

### 8.3 行业资金流向

输入：

- 股票基础行业分类。
- 当日和前一交易日成交量、收盘价。
- 最近 5 个交易日行业成交数据。

计算：

```text
股票成交金额 = 收盘价 * 成交量
行业成交金额 = sum(行业内股票成交金额)
增长率 = (今日行业成交金额 - 昨日行业成交金额) / 昨日行业成交金额 * 100%
5日平均增长率 = 最近5个交易日增长率平均值
TOP5占比 = 成交额前5行业成交金额之和 / 全部行业成交金额
```

输出：

- 行业总数、增长行业数、下跌行业数。
- 全市场总成交额、昨日总成交额。
- TOP5 行业列表、TOP5 占比。
- 每个行业的今日成交、昨日成交、增长率、5 日均增长。

边界处理：

- 昨日成交金额为 0 时，增长率显示为空或 `--`。
- 行业为空的股票归入“未分类”或剔除，要保持一致。
- 成交金额如果是估算值，报表页脚应注明。

### 8.4 行业均线跌破

输入：

- 当前价。
- MA5、MA20、MA60。
- MACD 指标。

基础判断：

```text
below_ma5 = 当前价 < MA5
below_ma20 = 当前价 < MA20
below_ma60 = 当前价 < MA60
below_count = 三个 below 条件为 true 的数量
all_below = below_count == 3
```

风险等级建议：

| 等级 | 参考规则 |
| --- | --- |
| `CRITICAL` | 同时跌破 MA5/20/60，且均线空头排列或偏离较大。 |
| `HIGH` | 同时跌破多条均线，趋势明显走弱。 |
| `MEDIUM` | 跌破一到两条关键均线。 |
| `LOW` | 未触发明显跌破。 |

MACD：

- DIF 上穿 DEA：金叉。
- DIF 下穿 DEA：死叉。
- 其他：无明显信号。

边界处理：

- 线上接口存在 `current_price`、`ma5`、`ma20`、`ma60` 为空的记录。复刻时必须在计算前检查空值。
- 空值不参与风险等级计算，前端显示 `--`。

### 8.5 龙虎榜分析

线上模块不是传统交易所营业部席位龙虎榜，而是“近 20 日涨幅超 10% 个股”强势榜。

入榜：

- 统计近 20 日涨幅。
- 涨幅超过 10% 的股票进入强势股池。
- 行业层面统计上榜股票数、首次超 10% 股票数、超 20% 股票数、大涨超 5% 股票数、上榜率。

建仓推荐评分：

```text
满分30分 = 均线排列5 + 量能5 + 价格位置5 + 通道5 + 涨幅加成5 + RSI5
```

默认条件：

- 形态属于底部反转、强势反弹或初步反弹。
- RSI < 65。
- 量能放大，量比 >= 1.2。
- 反转评分达到门槛。

### 8.6 优质股票筛选

两步筛选：

```text
第一步：当前价 <= MA5 * (1 - 6.0%)
第二步：MACD金叉 或 量比 >= 1.3
```

输出分层：

- 同时满足两步：买入机会。
- 仅满足第一步：重点关注。
- 不满足第一步：不进入报表。

字段：

- 股票代码、名称、行业、现价、涨跌幅。
- MA5、距 MA5 跌幅。
- MACD 状态、量比、PE、换手率、信号。

### 8.7 六维度建仓决策

满分 100 分：

| 维度 | 满分 | 规则 |
| --- | --- | --- |
| 趋势反转 | 25 | 站上 MA5 +8、MA5 拐头 +5、站上 MA20 +7、MA5 上穿 MA20 +5。 |
| 量价关系 | 20 | 放量上涨 +10、缩量企稳 +6、缩量后放量 +4。 |
| 动能触底 | 20 | RSI 超卖 +8、RSI 超卖回升 +5、KDJ 金叉 +7、KDJ 超卖 +3。 |
| MACD 信号 | 15 | MACD 金叉 +8、绿柱缩短 +4、绿柱连续缩短 +3、底背离 +5、死叉 -3。 |
| 布林带 | 10 | 触及下轨反弹 +5、布林带收口 +5、靠近下轨 +3。 |
| 波动率 | 10 | ATR 收窄 +5、振幅收窄 +5 或 +3。 |

等级：

| 等级 | 分数 |
| --- | --- |
| 强烈建仓 | `total_score >= 75` |
| 可以建仓 | `55 <= total_score < 75` |
| 关注观察 | `35 <= total_score < 55` |
| 暂不关注 | `< 35` |

通道：

- 上升通道：`MA5 > MA10 > MA20`。
- 下跌通道：`MA5 < MA10 < MA20`。
- 震荡通道：其他均线排列。

### 8.8 自选股建仓 V3

V3 是三阶段筛选：

1. 长期下跌：从近 60 天高点跌幅 >= 30%。
2. 止跌企稳：最近 5 天最低价不再创新低，即高于 20 日最低点，并存在一定波动。
3. 反转启动评分，满分 100。

评分：

| 维度 | 满分 | 规则 |
| --- | --- | --- |
| 趋势反转 | 60 | 站上 MA5 +30、MA5 拐头 +10、站上 MA10 +10、MA5 上穿 MA10 +10。 |
| 量价关系 | 30 | 放量上涨 +10、缩量企稳 +6、缩量后放量 +4。 |
| MACD 信号 | 10 | MACD 金叉 +10、MACD 多头 +5、绿柱缩短 +3。 |

等级：

- 强烈建仓：`>= 80`。
- 可以建仓：`60 到 79`。
- 关注观察：`40 到 59`。

### 8.9 关注行业 V4

V4 与 V3 的三阶段评分一致，但扫描范围限定为关注行业。

开发实现：

- 从关注行业配置读取行业列表。
- 查询这些行业下的股票。
- 套用 V3 三阶段筛选。
- 页面按行业汇总强烈建仓、可以建仓、关注观察数量。

### 8.10 全市场扫描 V5

V5 在 V3/V4 基础上增加基本面和量能门槛：

```text
盈利门槛：n_income_attr_p > 0
放量门槛：今日成交量 > 最近5日平均成交量
最近5日平均成交量不包含今日
```

候选池规则：

- 盈利且放量，才进入建仓信号汇总。
- 盈利但缩量、亏损股票可单独展示，但不进入候选池。
- 技术评分仍沿用 V3/V4 三阶段。

输出字段：

- 技术分数、建仓等级。
- 近一周涨跌。
- 量比、量能状态。
- 盈亏状态、EPS、净利润。

### 8.11 行业 TOP5 建仓

流程：

1. 根据行业资金流向计算成交额 TOP5 行业。
2. 获取 TOP5 行业内股票。
3. 对这些股票执行六维建仓评分。
4. 按行业排名、建仓等级、总分排序。

使用场景：

- 先找市场资金最活跃行业，再在行业内部找可能的建仓标的。

字段：

- `industry_rank`、`industry_amount`、`industry_growth_rate`。
- 六维评分字段。
- 建仓等级、理由、技术指标。

### 8.12 五维分析

五维包括：

| 维度 | 数据 |
| --- | --- |
| 基本面 | Tushare 财务、盈利、估值、成长。 |
| 技术面 | 均线、趋势、RSI、MACD、KDJ、BOLL。 |
| 资金面 | 成交金额、换手率、量比、资金活跃度。 |
| 消息面 | AkShare/东方财富/新闻情绪。 |
| AI 综合决策 | 大模型根据前四类信息输出评分、建议和理由。 |

输出：

- AI 评分。
- 推荐：强烈买入、买入、持有观望、减持、卖出等。
- 置信度。
- 风险等级。
- 核心理由和操作建议。

实现建议：

- 先做规则版五维评分，确保无大模型也可运行。
- 大模型作为增强项，失败时返回规则评分。
- AI 输出必须结构化，建议要求返回 JSON，再做字段校验。
- 所有建议都要展示“仅供参考，不构成投资建议”。

### 8.13 每日持仓分析

输入：

- `portfolio_holdings` 持仓数量、成本价。
- `portfolio_capital_flow` 最新买入价。
- `stock_realtime` 当前价。
- `stock_history` 技术指标。

优先级最高的操作规则：

| 条件 | 操作 |
| --- | --- |
| 持仓盈亏 >= 10% | 第二次加仓 20000 元。 |
| 5% < 持仓盈亏 < 10% | 加仓 15000 元。 |
| -5% < 持仓盈亏 < 0% | 减仓 50%。 |
| -10% < 持仓盈亏 < -5% | 清仓。 |
| 持仓盈亏 <= -10% | 止损清仓。 |

计算：

```text
持仓市值 = 当前价 * 持仓数量
盈亏金额 = (当前价 - 成本价) * 持仓数量
盈亏比例 = (当前价 - 成本价) / 成本价 * 100%
买入盈亏 = (当前价 - 最新买入价) / 最新买入价 * 100%
```

### 8.14 上涨通道清仓

通道：

| 通道 | 条件 |
| --- | --- |
| 上升通道 | `MA5 > MA10 > MA20` |
| 下跌通道 | `MA5 < MA10 < MA20` |
| 震荡筑底 | `MA5 > MA10` 且 `MA10 < MA20` |
| 高位震荡 | `MA5 < MA10` 且 `MA10 > MA20` |

评分只对上升通道执行，初始 100 分：

| 事件 | 分数 |
| --- | --- |
| 跌破 MA5 | -20 |
| 跌破 MA10 | -30 |
| 跌破 MA20 | -10 |
| 向上突破 MA5 | +5 |
| 向上突破 MA10 | +5 |
| 价在 MA5/10/20 之上且多头排列强化 | +10 |
| MACD 死叉 | -10 |
| MACD 金叉 | +5 |
| RSI > 75 | -10 |
| RSI < 25 | +5 |
| RSI 50 到 75 | +3 |
| 重大利好 | +5 到 +10 |
| 重大利空 | -10 到 -15 |

动作：

- 得分 < 80：减仓 20%。
- 得分 < 70：减仓 50%。
- 得分 < 60：清仓提醒。

注意：这只是系统的风控提示，不应自动下单。

## 9. 页面开发说明

### 9.1 首页

首页需要展示：

- 顶部标题和登录用户信息。
- 左侧四个中心菜单。
- 报表生成按钮。
- 历史报表列表。
- 最新报表时间、状态、查看入口。
- 定时任务入口。

建议首页数据来自：

- `report_files`：历史报表。
- `scheduled_tasks`：任务状态。
- `REPORTS` 注册表：按钮和菜单。

生成按钮行为：

1. 用户点击按钮。
2. 前端弹出确认，提示该操作会生成报表。
3. POST `/api/trigger/<type>`。
4. 按钮进入 loading 状态。
5. 成功后刷新报表列表。
6. 失败时展示错误信息和日志 ID。

### 9.2 中心页

中心页推荐统一布局：

- 摘要卡片。
- 筛选区。
- 数据表格。
- 分页。
- 排序。
- 导出按钮。
- 最新更新时间。

中心页不直接生成报表，除非提供明确的“立即分析”按钮。立即分析属于有副作用操作，应二次确认。

### 9.3 报表页

静态 HTML 报表应包含：

- 标题、生成时间、交易日。
- 统计摘要。
- 主表格。
- 规则说明。
- 数据来源说明。
- 风险提示。

静态报表适合长期留存和分享，但不适合承载过多交互。复杂筛选应放在中心页。

## 10. 数据采集与指标计算

### 10.1 历史行情

采集流程：

1. 获取股票列表。
2. 按股票拉取历史 K 线。
3. 标准化字段名和日期格式。
4. 写入 `stock_history`。
5. 计算 MA、MACD、RSI、KDJ、BOLL、ATR。
6. 更新增量日期。

注意：

- A 股非交易日不应生成空行情。
- 复权方式要统一，建议配置为前复权或不复权。
- 数据源返回失败时要重试，并记录失败股票。

### 10.2 实时行情

实时行情用于当前价、涨跌幅和持仓市值重算。

建议：

- 自选股实时采集频率可以高一些。
- 全市场实时采集耗时较长，应放后台任务。
- 实时价格缺失时回退到最近收盘价，并标记价格来源。

### 10.3 财务数据

V5 依赖 `n_income_attr_p > 0` 判断盈利。五维分析也需要财务数据。

建议：

- 每日或每周同步一次即可。
- 对财报期做最新有效值选择。
- 缺失财务数据时不要默认为盈利，应标记为未知。

### 10.4 新闻和消息面

上涨通道清仓和五维分析使用消息面。

建议：

- 新闻采集与情绪分析异步执行。
- 情绪结果可缓存，避免重复调用外部服务。
- 情绪只作为加减分因素，不作为唯一决策依据。

## 11. 初学者开发路径

如果技术基础不强，建议按下面顺序做，不要一开始就做所有模块。

### 第一步：搭项目

目标：

- Flask 应用能启动。
- `/login`、`/logout`、`/` 可访问。
- 数据库能创建表。

完成标准：

- 可以创建一个管理员账号。
- 登录后能看到空首页。
- 未登录访问首页会跳转登录页。

### 第二步：做报表列表

目标：

- 建 `report_files` 表。
- 首页能展示报表列表。
- `/view/<filename>` 能查看 `reports/` 下 HTML。

完成标准：

- 手工放一个 HTML 文件到 `reports/`。
- 数据库插入一条记录。
- 首页点击能打开报表。

### 第三步：做行业资金流向

这是最适合先做的分析模块，因为逻辑相对清晰。

目标：

- 建 `stock_basic_info` 和 `stock_history`。
- 导入少量测试股票数据。
- 实现行业成交额汇总、增长率、TOP5 占比。
- 做 `/industry_flow_center` 和 `/api/industry_flow/*`。

完成标准：

- 中心页能看到摘要和表格。
- 支持日期、行业、关键词筛选。
- 能导出 CSV。

### 第四步：接报表生成

目标：

- 做 `REPORTS` 注册表。
- 做 `/api/trigger/industry_flow`。
- 生成行业资金 HTML 报表。

完成标准：

- 点击按钮生成文件。
- 首页出现新报表。
- `/view/<filename>` 可查看。

### 第五步：扩展技术指标

目标：

- 计算 MA、MACD、RSI、KDJ、BOLL、ATR。
- 实现涨幅榜、跌幅榜、行业均线跌破、六维建仓。

完成标准：

- 每个指标有单元测试。
- 空数据不会导致接口 500。

### 第六步：做持仓和风控

目标：

- 建持仓和资金流水表。
- 实现每日持仓分析。
- 实现上涨通道清仓。

完成标准：

- 能按持仓盈亏给出加减仓提示。
- 能按上涨通道评分给出减仓/清仓提示。

### 第七步：做调度器

目标：

- 做 `/scheduler/tasks`。
- 支持启用、禁用、立即运行。
- 写执行日志。

完成标准：

- 重启应用后启用任务仍能恢复。
- 日志接口正常返回。
- 任务失败时页面能看到错误信息。

### 第八步：做五维和 AI

目标：

- 先做规则版五维评分。
- 再接外部大模型。
- 大模型失败时回退规则评分。

完成标准：

- AI 输出结构化。
- 报表能展示评分、建议、风险等级和理由。

## 12. 测试方案

### 12.1 单元测试

每个统计模块至少覆盖：

- 正常数据。
- 数据不足。
- 空价格、空均线。
- 分母为 0。
- 边界阈值，例如 75 分、55 分、35 分。
- 金叉/死叉前后两天判断。

重点测试：

- 涨幅榜公式。
- 跌幅榜公式。
- 行业资金增长率和 TOP5 占比。
- 六维建仓评分。
- V5 盈利和放量门槛。
- 上涨通道清仓分数阈值。

### 12.2 API 测试

覆盖：

- 未登录访问 API 返回 401 或跳转。
- 登录后 GET 接口返回 `success=true`。
- 分页参数有效。
- 排序字段非法时返回明确错误或使用默认排序。
- 导出接口内容类型正确。
- POST 生成接口会校验报表类型。

### 12.3 页面测试

覆盖：

- 登录和退出。
- 首页报表列表。
- 查看静态报表。
- 中心页筛选、分页、导出。
- 生成按钮 loading 和错误提示。
- 定时任务列表。

### 12.4 回归测试数据

建议准备一套小型固定数据：

- 10 只股票。
- 3 个行业。
- 70 个交易日。
- 2 只持仓股票。
- 1 只盈利、1 只亏损。
- 1 只触发 MA 跌破。
- 1 只触发六维建仓。

用这套数据让所有统计模块输出稳定结果，方便后续改代码时对比。

## 13. 安全与运维

必须做：

- 密码哈希，不保存明文密码。
- `SECRET_KEY` 从环境变量读取。
- 生产环境关闭 debug。
- POST 接口加 CSRF 或二次确认。
- 文件查看接口禁止路径穿越。
- 日志不要输出密码、token、完整 cookie。
- 外部 API token 从环境变量读取。
- 数据库定期备份。

建议做：

- 报表生成任务异步化。
- 长任务超时控制。
- 失败重试。
- 每个任务写执行日志。
- 后台健康检查。
- 数据采集失败告警。
- 报表文件定期归档。

## 14. 已知问题复刻时应修复

| 问题 | 线上现象 | 复刻建议 |
| --- | --- | --- |
| 持仓/自选五维中心 500 | `/self_stock_five_dim_center` 返回 500。 | 页面渲染前检查模板变量和数据为空情况，异常写日志并显示空状态。 |
| 调度日志 500 | `/scheduler/logs?limit=20` 返回 500。 | 日志接口返回空数组或部分可用日志，不能整体失败。 |
| 均线字段为空 | 行业均线跌破接口存在价格/均线空值。 | 计算前校验空值，前端显示 `--`。 |
| 生成按钮无二次确认 | 首页按钮直接 POST。 | 增加确认弹窗、loading、防重复点击。 |
| 登录跳转方法问题 | 某些客户端 `POST /login` 后沿用 POST 跳转到 `/` 会 405。 | 登录成功返回 303 See Other，要求客户端用 GET 访问首页。 |

## 15. 验收清单

开发到可用版本时，至少满足：

- 可以登录、退出。
- 首页能展示四个中心和报表列表。
- 可以查看静态 HTML 报表。
- 行业资金流向中心完整可用。
- 至少一个 POST 生成接口能生成报表并登记到列表。
- 定时任务能新增、启用、禁用、立即执行、查看日志。
- 涨幅、跌幅、行业资金、均线跌破、建仓、持仓、清仓等核心公式有测试。
- 空数据、缺失价格、缺失均线不会导致 500。
- 文案明确说明系统不构成投资建议。
