# Stock168 网站架构与股票统计逻辑整理

观测对象：`http://stock168.cpolar.cn/`  
观测日期：2026-05-29  
整理方式：基于线上页面、中心页接口、HTML 报表样例的只读反向梳理  

> 注意：本文件只整理系统结构与统计规则，不包含登录密码，不构成投资建议。由于没有站点后端源码，凡是无法从页面、接口、报表直接确认的实现细节均标注为“推断”。

## 1. 总体架构

本地 `e:\Project\HuTao` 项目是 Electron 桌宠应用，`package.json`、`README.md`、`src/main`、`src/renderer` 均与股票报表站点无关。因此 Stock168 的整理口径是“线上站点反向梳理”，不是源码审计。

已确认的线上特征：

- 后端服务响应头显示为 `Werkzeug/3.1.7 Python/3.12.10`，可判断为 Python Flask/Werkzeug 系应用。
- 访问 `/` 未登录会 `302` 跳转到 `/login`。
- 登录后通过 HTTP session cookie 保存会话，cookie 内容可见 `username`、`role` 等字段，服务端仍会签名校验。
- 首页是一个较大的单页后台 HTML，样式和脚本主要内联在页面中。
- 报表以静态 HTML 文件形式通过 `/view/<filename>` 查看。
- 部分分析中心是独立页面，前端通过 JSON API 拉取摘要、分页数据、日期列表、导出文件。
- 定时任务系统独立提供 `/scheduler/*` JSON 接口，可配置报表生成任务。

简化架构如下：

```mermaid
flowchart TD
    U[浏览器用户] --> Login[/login 登录页/]
    Login --> Home[/ 首页报表中心/]
    Home --> View[/view/<filename> 静态报表/]
    Home --> Trigger[/api/trigger/<type> 报表生成/]
    Home --> CenterTrigger[/api/center-trigger/<center> 中心批量生成/]
    Home --> Scheduler[/scheduler/* 定时任务/]
    Home --> Centers[分析中心页面]
    Centers --> CenterAPI[/api/<module>/* JSON 数据/]
    Trigger --> Jobs[Python 分析脚本, 推断]
    Scheduler --> Jobs
    Jobs --> DB[(股票/持仓/财务/新闻数据表, 推断)]
    Jobs --> Reports[HTML 报表文件]
    View --> Reports
    CenterAPI --> DB
```

## 2. 页面与路由

| 路由 | 类型 | 用途 | 备注 |
| --- | --- | --- | --- |
| `/login` | HTML + POST | 登录页 | 页面标题为“A股报表中心”；表单字段为 `username`、`password`。 |
| `/register` | HTML, 推断 | 注册入口 | 登录页有注册链接，未深入验证。 |
| `/` | HTML | 报表首页/单页后台 | 左侧菜单、统计卡片、报表列表、生成按钮、定时任务入口。 |
| `/view/<filename>` | HTML | 查看历史报表 | 报表文件名包含类型、日期、时间。 |
| `/industry_flow_center` | HTML | 行业资金流向分析中心 | 使用 `/api/industry_flow/*`。 |
| `/industry_ma_drop_center` | HTML | 行业均线跌破检测中心 | 使用 `/api/industry_ma_drop/*`。 |
| `/building_alert_center` | HTML | 建仓信号分析中心 | 使用 `/api/building_alert/*`。 |
| `/industry_top5_building_center` | HTML | 行业 TOP5 建仓中心 | 使用 `/api/industry_top5_building/*`。 |
| `/self_stock_five_dim_center` | HTML | 持仓/自选股五维中心 | 当前返回 500，报表文件本身可访问。 |
| `/uptrend_exit_center` | HTML | 上涨通道清仓中心 | 使用 `/api/uptrend_exit/*`。 |

首页菜单分为四个中心：

- 市场分析中心：涨幅榜、跌幅榜+横盘股、行业资金流向、行业均线跌破、龙虎榜、优质股票筛选。
- 建仓中心：六维度决策、自选股建仓 V3、关注行业 V4、全市场扫描 V5、行业 TOP5 建仓、自选股五维分析。
- 持仓中心：持仓股票五维分析、每日持仓分析、上涨通道清仓。
- 系统中心：数据采集与管理、定时任务。

## 3. API 清单

### 3.1 报表生成接口

首页的生成按钮调用以下接口。它们会触发后台生成逻辑，属于有副作用的 POST 接口，整理过程中未调用。

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/trigger/<type>` | POST | 生成单个报表。 |
| `/api/center-trigger/<center>` | POST | 按中心批量生成报表。 |

已识别的 `type`：

| 类型 | 报表 |
| --- | --- |
| `gain` | 涨幅榜 |
| `stock` | 跌幅榜+横盘股 |
| `industry_flow` | 全部行业资金流向 |
| `industry_flow_focus` | 关注行业资金流向 |
| `industry_ma_drop` | 行业均线跌破 |
| `dragon_tiger` | 龙虎榜分析 |
| `quality_stock` | 优质股票筛选 |
| `building_decision` | 六维度建仓决策 |
| `self_building_v3` | 自选股建仓 V3 |
| `industry_building_v4` | 关注行业建仓 V4 |
| `market_building_v5` | 全市场扫描 V5 |
| `industry_top5_building` | 行业 TOP5 建仓 |
| `focus_stock_five_dim` | 自选股五维分析 |
| `self_stock_five_dim` | 持仓股票五维分析 |
| `enhanced_analysis` | 重点关注五维分析 |
| `portfolio_analysis` | 每日持仓分析 |
| `uptrend_exit` | 上涨通道清仓 |
| `data_quality` | 数据质量核查 |
| `realtime_collect` | 实时行情采集，自选 |
| `realtime_all` | 实时行情采集，全市场 |
| `import_data` | 数据导入 |
| `fetch_financial` | 基本面数据 |

已识别的 `center`：

| 中心 | 批量范围 |
| --- | --- |
| `market` | 市场分析中心 |
| `building` | 建仓中心 |
| `portfolio` | 持仓中心 |
| `system` | 系统中心 |

### 3.2 行业资金流向 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/industry_flow/summary` | GET | 获取行业资金摘要。 |
| `/api/industry_flow/dates` | GET | 获取可选交易日期。 |
| `/api/industry_flow/data?...` | GET | 获取分页行业数据。 |
| `/api/industry_flow/export/<format>?...` | GET | 导出数据。 |

数据字段示例：

- `industry`：行业名称。
- `amount`：今日行业成交金额。
- `yesterday_amount`：昨日行业成交金额。
- `growth_rate`：今日增长率。
- `avg_growth_5d`：5 日平均增长率。
- `total_industries`、`total_amount`、`top5_ratio`、`top_industry`：摘要字段。

### 3.3 行业均线跌破 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/industry_ma_drop/summary` | GET | 获取均线跌破摘要。 |
| `/api/industry_ma_drop/data?...` | GET | 获取分页股票数据。 |
| `/api/industry_ma_drop/export/<format>?...` | GET | 导出数据。 |

数据字段示例：

- `stock_code`、`stock_name`、`industry`。
- `current_price`、`ma5`、`ma20`、`ma60`。
- `below_ma5`、`below_ma20`、`below_ma60`、`below_count`、`all_below`。
- `risk_level`、`downtrend_score`。
- `dif`、`dea`、`macd`、`macd_cross`、`macd_cross_label`。

### 3.4 建仓信号 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/building_alert/dates` | GET | 获取报表日期。 |
| `/api/building_alert/summary` | GET | 获取建仓信号摘要。 |
| `/api/building_alert/data?...` | GET | 获取分页建仓评分数据。 |
| `/api/building_alert/export/<format>?...` | GET | 导出数据。 |
| `/api/building_alert/generate` | POST | 立即运行建仓信号分析，未调用。 |

常见筛选参数来自前端页面：`date`、`level`、`score_min`、`keyword`、`sort_by`、`sort_order`、`page`、`page_size`。

数据字段示例：

- 基础字段：`stock_code`、`stock_name`、`current_price`、`change_pct`、`level`、`level_label`、`total_score`。
- 技术字段：`ma5`、`ma10`、`ma20`、`ma60`、`rsi`、`kdj_k`、`kdj_d`、`kdj_j`、`macd_dif`、`macd_dea`、`macd_hist`、`macd_cross`。
- 六维评分：`score_trend_reversal`、`score_volume_price`、`score_momentum_bottom`、`score_macd_signal`、`score_bollinger`、`score_volatility`。
- 解释字段：`reasons`、`trend_channel`、`channel_days`。

### 3.5 行业 TOP5 建仓 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/industry_top5_building/dates` | GET | 获取日期。 |
| `/api/industry_top5_building/industries?...` | GET | 获取 TOP5 行业列表。 |
| `/api/industry_top5_building/summary` | GET | 获取摘要。 |
| `/api/industry_top5_building/data?...` | GET | 获取分页数据。 |
| `/api/industry_top5_building/export/<format>?...` | GET | 导出数据。 |
| `/api/industry_top5_building/generate` | POST | 立即运行分析，未调用。 |

相较普通建仓信号，额外字段包括：

- `industry_rank`：行业成交额排名。
- `industry_amount`：行业成交额。
- `industry_growth_rate`：行业成交增长率。

### 3.6 上涨通道清仓 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/api/uptrend_exit/summary` | GET | 获取清仓/减仓摘要。 |
| `/api/uptrend_exit/data?...` | GET | 获取分页持仓风控数据。 |
| `/api/uptrend_exit/export/<format>?...` | GET | 导出数据。 |
| `/api/trigger/uptrend_exit` | POST | 生成上涨通道清仓报表，未调用。 |

数据字段示例：

- `stock_code`、`stock_name`、`close_price`。
- `ma5`、`ma10`、`ma20`、`above_ma5`、`above_ma10`、`above_ma20`。
- `channel`、`channel_detail`。
- `rsi_value`、`score`、`action`、`suggestion`。
- `deductions`、`bonuses`、`news_sentiment`。

### 3.7 定时任务 API

| 接口 | 方法 | 用途 |
| --- | --- | --- |
| `/scheduler/tasks` | GET | 获取任务列表和调度器状态。 |
| `/scheduler/tasks` | POST | 新增任务。 |
| `/scheduler/tasks/<id>` | PUT | 编辑任务。 |
| `/scheduler/tasks/<id>` | DELETE | 删除任务。 |
| `/scheduler/tasks/<id>/toggle` | POST | 启用/禁用任务。 |
| `/scheduler/tasks/<id>/run` | POST | 立即执行任务。 |
| `/scheduler/logs?limit=20` | GET | 获取执行日志，当前返回 500。 |

任务字段：

- 调度字段：`frequency_type` 支持 `minute`、`hour`、`daily`、`once`。
- 时间字段：`minute_interval`、`hour_at`、`minute_at`、`run_datetime`。
- 执行状态：`enabled`、`is_running`、`is_scheduled`、`next_run_time`。
- 统计状态：`total_runs`、`successful_runs`、`failed_runs`、`last_run_time`、`last_run_status`、`total_duration`。

首页任务类型选项包括：`self_stock`、`self_building_v3`、`building_decision`、`industry_building_v4`、`market_building_v5`、`uptrend_exit`、`gain`、`industry`、`stock`、`portfolio`、`quality`、`quality_stock`、`building_alert`、`self_stock_five_dim`。

## 4. 市场分析逻辑

### 4.1 涨幅榜

报表标题：A股全市场涨幅分析报告  
样例文件：`gain_report_20260529_2030.html`

核心统计逻辑：

```text
涨幅 = (当前价 - 近40天最低价) / 近40天最低价 * 100%
理论最大涨幅 = (近40天最高价 - 近40天最低价) / 近40天最低价 * 100%
技术涨幅 = 理论最大涨幅 - 实际涨幅
```

主要字段：

- `40天最高价`、`40天最低价`。
- `最低价日期`、`最高价日期`、`距今天数`。
- `当前价`、`涨幅%`、`技术涨幅`。
- `状态`、`信号`。

信号规则从报表页面可见：

- 强势启动：上涨通道 + 5 天内 + 涨幅 >= 20%。
- 上涨通道：当前价 >= 最高价 * 90% + 涨幅 >= 15%。
- 值得关注：涨幅 >= 10%。

数据来源标注为 `stock_history`。

### 4.2 跌幅榜+横盘股

报表标题：A股全市场跌幅分析报告  
样例文件：`drop_report_20260529_2114.html`

核心统计逻辑：

```text
实际跌幅 = (近40天最高价 - 当前价) / 近40天最高价 * 100%
最大跌幅 = (近40天最高价 - 近40天最低价) / 近40天最高价 * 100%
技术跌幅绝对值 = |最大跌幅| - |实际跌幅|
```

系统用“实际跌幅”和“技术跌幅绝对值”组合判断机会：

- 实际跌幅高 + 技术跌幅绝对值低：更接近区间低位，报表给出更积极买入建议。
- 实际跌幅低 + 技术跌幅绝对值高：下跌空间尚未充分释放，关注级别降低。

主要字段：

- `40天最高价`、`40天最低价`、`最低价日期`、`最高价日期`。
- `当前价`、`实际跌幅`、`理论最大跌幅`、`技术跌幅绝对值`。
- `价格来源`、`买卖建议`。

报表显示会剔除 ST/*ST、科创板，数据来源标注为新浪财经和历史收盘价。

### 4.3 行业资金流向

报表标题：全部行业资金流向分析报表  
样例文件：`industry_flow_report_全部_20260529_2030.html`

核心统计逻辑：

```text
成交金额 = 收盘价 * 成交量
增长率 = (当日行业成交金额 - 前一交易日行业成交金额) / 前一交易日行业成交金额 * 100%
5日平均增长率 = 最近5个交易日增长率的平均值
```

行业维度：

- 今日成交：当日该行业所有股票成交金额总和。
- 昨日成交：前一交易日该行业成交金额。
- 今日增长率：相比昨日的增长百分比。
- 5 日均增长：反映中期趋势。
- TOP5 占比：成交额 TOP5 行业占全部行业成交额比例。

中心页会展示行业总数、增长行业数、下跌行业数、TOP5 占比、成交额最高行业。

数据来源标注为 `stock_history`，成交金额为估算值。

### 4.4 行业均线跌破

报表标题：行业股票下跌检测报告  
样例文件：`industry_ma_drop_report_20260529_203025.html`

核心触发条件：

```text
当前价格同时低于 MA5、MA20、MA60 => 下跌警报
```

风险分析字段：

- `below_ma5`、`below_ma20`、`below_ma60`、`below_count`、`all_below`。
- `risk_level`：`CRITICAL`、`HIGH`、`MEDIUM`、`LOW`。
- `downtrend_score`：趋势分数 0 到 100。
- `macd_cross`：MACD 金叉、死叉、无信号。

风险等级说明来自报表：

- `CRITICAL`：严重风险，空头排列且大幅偏离。
- `HIGH`：高风险，空头排列。
- `MEDIUM`：中等风险，低于多条均线。
- `LOW`：低风险。

关注行业示例：PCB、农商行、城商行、国有大型银行、功率半导体、半导体制造、半导体封测、半导体材料、半导体设备、航天装备、合成树脂。

数据来源标注为 `stock_history`。

### 4.5 龙虎榜分析

样例文件：`dragon_tiger_report_202605292031.html`

这个模块并非传统交易所龙虎榜营业部席位分析，而是“近 20 日涨幅超 10% 个股”的强势股榜单和行业分层。

入榜逻辑：

- 统计近 20 日有超 10% 涨幅的个股。
- 行业层面统计：有超 10% 涨幅个股数、首次超 10% 个股数、涨幅超 20% 个股数、大涨超过 5% 个股数、上榜率。
- 个股层面展示综合评分、均线排列、量能、价格位置、通道、RSI、涨停次数、大涨次数、最高涨幅。

建仓推荐 TOP5 规则：

```text
满分30分 = 均线排列5 + 量能5 + 价格位置5 + 通道5 + 涨幅加成5 + RSI5
入选条件 = 底部反转/强势反弹/初步反弹 + RSI < 65 + 量能放大 + 反转评分 >= 门槛
默认参数 = lookback_days 5, rsi_max 65, vol_ratio_min 1.2, min_reversal_score 3
```

### 4.6 优质股票筛选

样例文件：`quality_stock_report_20260529_203131.html`

筛选分两步：

```text
第一步：当前价 <= MA5 * (1 - 6.0%)
等价于：距5日均线跌幅 >= 6.0%

第二步：MACD金叉 或 放量
MACD金叉 = DIF 上穿 DEA
放量 = 量比 >= 1.3x
```

结果分层：

- 同时满足两步：买入机会。
- 仅满足第一步：重点关注。

主要字段：

- `代码`、`名称`、`行业`。
- `现价`、`涨跌幅`、`MA5`、`距MA5`。
- `MACD` 或 `MACD状态`。
- `量比`、`信号`、`PE`、`换手率`。

数据来源标注为 `stock_data`。

## 5. 建仓中心逻辑

### 5.1 六维度建仓决策

样例文件：`building_alert_report_20260529_203015.html`  
对应中心页：`/building_alert_center`

评分体系满分 100 分：

| 维度 | 满分 | 加减分规则 |
| --- | --- | --- |
| 趋势反转 | 25 | 站上 MA5 +8、MA5 拐头 +5、站上 MA20 +7、MA5 上穿 MA20 金叉 +5。 |
| 量价关系 | 20 | 放量上涨 +10、缩量企稳 +6、缩量后放量 +4。 |
| 动能触底 | 20 | RSI 超卖 +8、RSI 超卖回升 +5、KDJ 金叉 +7、KDJ 超卖 +3。 |
| MACD 信号 | 15 | MACD 金叉 +8、绿柱缩短 +4、绿柱连续缩短 +3、MACD 底背离 +5、MACD 死叉 -3。 |
| 布林带 | 10 | 触及下轨后反弹 +5、布林带收口蓄势 +5、靠近下轨 +3。 |
| 波动率 | 10 | ATR 收窄 +5、振幅收窄 +5 或 +3。 |

等级阈值：

- 强烈建仓：`total_score >= 75`。
- 可以建仓：`55 <= total_score < 75`。
- 关注观察：`35 <= total_score < 55`。
- 暂不关注：`total_score < 35`。

通道分析：

- 上升通道：`MA5 > MA10 > MA20`，趋势向上。
- 下跌通道：`MA5 < MA10 < MA20`，趋势向下，不宜建仓。
- 震荡通道：均线交叉、粘合或盘整，方向未明。
- 通道天数是均线排列连续持续天数，不要求每日收盘都在 MA5 之上。

### 5.2 自选股建仓 V3

样例文件：`building_alert_v3_report_20260529_203007.html`

V3 是三阶段筛选体系：

1. 长期下跌判断：股价从近 60 天高点跌幅达到 30% 以上。
2. 止跌企稳判断：最近 5 天最低价不再创新低，即高于 20 日最低点，且有一定波动。
3. 反转启动评分，满分 100 分：
   - 趋势反转 60 分：站上 MA5 +30、MA5 拐头 +10、站上 MA10 +10、MA5 上穿 MA10 金叉 +10。
   - 量价关系 30 分：放量上涨 +10、缩量企稳 +6、缩量后放量 +4。
   - MACD 信号 10 分：MACD 金叉 +10、MACD 多头 +5、绿柱缩短 +3。

等级阈值：

- 强烈建仓：`>= 80`。
- 可以建仓：`60 到 79`。
- 关注观察：`40 到 59`。

### 5.3 关注行业 V4

样例文件：`building_alert_v4_report_20260529_203030.html`

V4 沿用 V3 三阶段评分，但扫描范围限定为关注行业，页面按行业展示强烈建仓、建仓、关注数量。

可见规则：

- 第一阶段：近 60 天高点跌幅 >= 30%。
- 第二阶段：最近 5 天不再创新低。
- 第三阶段：三维评分，趋势反转 60、量价关系 30、MACD 信号 10。

### 5.4 全市场扫描 V5

样例文件：`building_alert_v5_all_report_20260528_204146.html`

V5 是全 A 扫描，沿用 V3/V4 的三阶段评分，同时加入基本面和量能门槛。

新增门槛：

- 基本面门槛：最新财报归属母公司净利润 `n_income_attr_p > 0`。
- 量能门槛：成交量 > 5 日均量，且 5 日均量不含今日。
- 只有“盈利且放量”的股票进入建仓信号汇总候选池。
- 盈利但缩量、亏损股票即使技术分较高，也会单独列出，不纳入候选池。

额外字段：

- `近一周`涨跌。
- `量比`、`量能`。
- `盈亏`、`EPS`、`净利润`。

数据来源标注：

- 技术指标来自 `stock_history`。
- 盈利数据来自 `tushare_income` 的 `n_income_attr_p`。

### 5.5 行业 TOP5 建仓

样例文件：`industry_top5_building_report_20260529_203142.html`  
对应中心页：`/industry_top5_building_center`

流程：

1. 先从行业资金流向中取成交额 TOP5 行业。
2. 对 TOP5 行业内股票执行六维建仓评分。
3. 按行业排名和总分展示股票。

评分体系：

```text
满分100 = 趋势反转25 + 量价关系20 + 动能触底20 + MACD信号15 + 布林带10 + 波动率10
```

等级阈值：

- 强烈建仓：`>= 75`。
- 可以建仓：`>= 55`。
- 关注观察：`>= 35`。
- 暂不关注：`< 35`。

信号标签：

- MACD 金叉：买入信号。
- MACD 死叉：卖出信号。
- 布林信号：布林带建仓信号。

数据来源标注为 `stock_history`、`stock_realtime`、`stock_basic_info`，成交金额为估算值。

### 5.6 自选股五维分析

样例文件：`focus_stock_five_dim_20260529_2111.html`

这是针对 `focus_stock_config` 中配置股票的 AI 综合分析。页面标题显示：

- AI 综合决策。
- MACD 金叉/死叉检测。
- 建仓建议。

五维分析实际可见维度：

- 基本面：盈利、营收/净利增长、估值、负债等。
- 技术面：均线、趋势、RSI、MACD 等。
- 资金面：成交金额、换手率、资金活跃度。
- 消息面：新闻情绪。
- AI 综合决策：综合前面维度给出评分、推荐、操作建议、风险等级、理由。

输出字段：

- `AI评分`。
- `建议`：强烈买入、买入、持有观望、减持、卖出等。
- `置信度`。
- `核心理由`。
- 单股详情中的 `综合推荐`、`建议操作`、`风险等级`、`理由`。

数据来源标注为 Tushare 基本面、Sina 实时行情、豆包大模型 AI 决策、当日新闻报告。

## 6. 持仓中心逻辑

### 6.1 持仓股票五维分析

样例文件：`self_stock_five_dim_20260529_2033.html`

与自选股五维分析类似，但数据范围来自 `portfolio_holdings`。用于对当前持仓股票给出综合推荐和风险等级。

数据来源标注：

- Tushare 基本面。
- 新浪财经实时行情。
- 豆包大模型 AI 决策。
- 当日新闻报告。
- 持仓范围来自 `portfolio_holdings`。

### 6.2 每日持仓分析

样例文件：`portfolio_analysis_20260528.html`

该模块基于最新持仓、实时价格和技术指标输出加减仓动作。

核心操作规则优先级最高：

| 条件 | 操作 |
| --- | --- |
| 持仓盈亏 >= 10% | 第二次加仓 20000 元 |
| 5% < 持仓盈亏 < 10% | 加仓 15000 元 |
| -5% < 持仓盈亏 < 0% | 减仓 50% |
| -10% < 持仓盈亏 < -5% | 清仓 |
| 持仓盈亏 <= -10% | 止损清仓 |

主要字段：

- 持仓数量、成本价、现价、最新买入价。
- 买盈亏%、持仓市值、盈亏金额、盈亏比例。
- 量能、通道、MACD、BOLL、KDJ。
- 操作建议。

数据来源：

- `portfolio_holdings`：持仓数据。
- `portfolio_capital_flow`：资金流水。
- `stock_realtime`：实时价格。
- `stock_history`：历史 K 线。

### 6.3 上涨通道清仓

样例文件：`uptrend_exit_report_20260529.html`  
对应中心页：`/uptrend_exit_center`

通道判定：

| 通道 | 条件 |
| --- | --- |
| 上升通道 | `MA5 > MA10 > MA20` |
| 下跌通道 | `MA5 < MA10 < MA20` |
| 震荡筑底 | `MA5 > MA10` 且 `MA10 < MA20` |
| 高位震荡 | `MA5 < MA10` 且 `MA10 > MA20` |

评分规则只对上升通道执行，初始 100 分：

| 事件 | 分数调整 |
| --- | --- |
| 跌破 MA5 | -20 |
| 跌破 MA10 | -30 |
| 跌破 MA20 | -10 |
| 向上突破 MA5 | +5 |
| 向上突破 MA10 | +5 |
| 价在 MA5/10/20 之上，多头排列强化 | +10 |
| MACD 死叉 | -10 |
| MACD 金叉 | +5 |
| RSI > 75 | -10 |
| RSI < 25 | +5 |
| RSI 50 到 75 | +3 |
| 重大利好消息 | +5 到 +10 |
| 重大利空消息 | -10 到 -15 |
| 中性/无消息 | 0 |

信号规则：

- 得分 < 80：减仓 20%。
- 得分 < 70：减仓 50%。
- 得分 < 60：清仓提醒。

系统强调得分越低风险越大，仍需结合个人持仓成本判断。

数据来源：

- `portfolio_holdings`。
- `stock_history`。
- `stock_realtime`。
- `akshare` 和东方财富新闻。

## 7. 系统中心与数据采集

系统中心提供以下操作入口：

- 数据质量核查：`data_quality`。
- 实时行情，自选：`realtime_collect`。
- 实时行情，全市场：`realtime_all`。
- 数据导入：`import_data`。
- 基本面数据：`fetch_financial`。

这些入口均通过 `/api/trigger/<type>` 触发，属于有副作用的 POST 操作，整理过程中未调用。

定时任务可把报表类型绑定到按分钟、按小时、每日、单次执行。当前观测到调度器处于运行状态，但样例任务均为禁用状态，任务历史显示已有多次成功执行。

## 8. 已识别的数据来源与表

以下来源来自报表页脚、接口字段、页面文案。没有后端源码，因此表结构为字段级推断。

| 来源/表 | 用途 |
| --- | --- |
| `stock_history` | 历史价格、成交量、MA、MACD、RSI、BOLL、ATR、KDJ 等技术指标。 |
| `stock_realtime` | 实时价格、实时行情、持仓市值重算。 |
| `stock_basic_info` | 股票基础信息、行业归属。 |
| `stock_data` | 优质股票筛选的数据源标注。 |
| `portfolio_holdings` | 持仓范围、持仓数量、成本价。 |
| `portfolio_capital_flow` | 资金流水、最新买入价等持仓扩展信息。 |
| `tushare_income` | V5 盈利门槛，字段 `n_income_attr_p`。 |
| `focus_stock_config` | 自选/重点关注股票配置。 |
| Tushare 基本面 | 五维分析的基本面数据。 |
| 新浪财经实时行情 | 报表中的实时价格和部分行情数据。 |
| AkShare/东方财富新闻 | 上涨通道清仓的消息面分析。 |
| 豆包大模型 | 五维分析中的 AI 综合决策。 |

## 9. 已发现问题

| 问题 | 现象 | 影响 |
| --- | --- | --- |
| `/self_stock_five_dim_center` 返回 500 | 中心页访问失败 | 五维中心页不可用，但对应静态报表仍可查看。 |
| `/scheduler/logs?limit=20` 返回 500 | 首页加载执行日志时会失败 | 定时任务列表仍可获取，日志面板可能显示异常。 |
| 行业均线跌破接口存在空价格/空均线 | 部分记录 `current_price`、`ma5`、`ma20`、`ma60` 为 `null` | 排序、筛选、风险判断可能需跳过或标记未知。 |
| `curl -L -X POST /login` 跳转后出现 405 | POST 方法被带到 `/` | 登录本身成功；客户端应在 302 后用 GET 访问首页。 |
| 生成接口无二次确认 | 前端按钮直接 POST | 误点可能触发耗时任务或改写报表文件。 |

## 10. 验证样例

整理时交叉查看了以下线上内容：

- 登录页 `/login`。
- 首页 `/`。
- 行业资金中心 `/industry_flow_center` 及 `/api/industry_flow/summary`、`/api/industry_flow/data`。
- 行业均线跌破中心 `/industry_ma_drop_center` 及 `/api/industry_ma_drop/summary`、`/api/industry_ma_drop/data`。
- 建仓信号中心 `/building_alert_center` 及 `/api/building_alert/summary`、`/api/building_alert/data`。
- 行业 TOP5 建仓中心 `/industry_top5_building_center` 及 `/api/industry_top5_building/summary`、`/api/industry_top5_building/data`。
- 上涨通道清仓中心 `/uptrend_exit_center` 及 `/api/uptrend_exit/summary`、`/api/uptrend_exit/data`。
- 定时任务 `/scheduler/tasks`。
- 多个 `/view/<filename>` 静态报表样例，包括涨幅、跌幅、行业资金、均线跌破、龙虎榜、优质股票、建仓 V3/V4/V5、行业 TOP5 建仓、五维分析、持仓分析、上涨通道清仓。

没有调用的接口：

- 所有 `/api/trigger/*` 生成接口。
- 所有 `/api/center-trigger/*` 批量生成接口。
- 所有 `/api/*/generate` 分析生成接口。
- 所有定时任务新增、编辑、删除、切换、立即执行接口。

## 11. 后续建议

如果后续能拿到后端源码，建议重点核对：

- 每个分析脚本与 `/api/trigger/<type>` 的精确映射。
- 数据库表结构、索引和增量更新策略。
- 报表文件存储路径、文件清理策略。
- 任务调度器的进程模型和失败重试策略。
- `/self_stock_five_dim_center` 与 `/scheduler/logs` 的 500 错误堆栈。
- 登录 session 的签名密钥、权限模型、账号管理和 CSRF 防护。
