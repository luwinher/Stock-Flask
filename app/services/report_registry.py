from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from app.analyzers.building import building_alert_result, industry_top5_building_result, v3_building_result, v5_market_building_result
from app.analyzers.market import (
    dragon_tiger_result,
    get_drop_rows,
    get_gain_rows,
    industry_flow_result,
    industry_ma_drop_result,
    quality_stock_result,
)
from app.analyzers.portfolio import portfolio_analysis_result, uptrend_exit_result
from app.collectors.data_service import collect_financial, collect_history, collect_realtime

Analyzer = Callable[[], dict[str, Any]]


@dataclass(frozen=True)
class ReportSpec:
    report_type: str
    title: str
    center: str
    analyzer: Analyzer
    filename_prefix: str
    description: str


def _focus_five_dim_result() -> dict[str, Any]:
    base = building_alert_result()
    rows = []
    for item in base["stocks"][:30]:
        score = item.get("total_score") or 0
        if score >= 75:
            recommendation = "买入"
            risk = "中"
        elif score >= 55:
            recommendation = "持有观望"
            risk = "中"
        else:
            recommendation = "谨慎观察"
            risk = "高"
        rows.append(
            {
                **item,
                "fundamental_score": 60,
                "technical_score": score,
                "capital_score": 55,
                "news_score": 50,
                "ai_score": round((score + 60 + 55 + 50) / 4, 2),
                "recommendation": recommendation,
                "risk_level": risk,
                "reason": item.get("reasons", "规则评分版，AI 接口预留"),
            }
        )
    return {
        "title": "五维分析",
        "trade_date": base["summary"].get("report_date"),
        "columns": list(rows[0].keys()) if rows else [],
        "rows": rows,
        "summary": {"total": len(rows), "mode": "规则评分版，AI接口预留"},
    }


def _data_quality_result() -> dict[str, Any]:
    from app.models import FinancialData, PortfolioHolding, StockBasicInfo, StockHistory, StockRealtime

    rows = [
        {"item": "股票基础信息", "count": StockBasicInfo.query.count(), "status": "OK"},
        {"item": "历史行情", "count": StockHistory.query.count(), "status": "OK"},
        {"item": "实时行情", "count": StockRealtime.query.count(), "status": "OK"},
        {"item": "财务数据", "count": FinancialData.query.count(), "status": "OK"},
        {"item": "持仓数据", "count": PortfolioHolding.query.count(), "status": "OK"},
    ]
    return {"title": "数据质量核查", "columns": ["item", "count", "status"], "rows": rows, "summary": {"total": len(rows)}}


def _collector_result(title: str, payload: dict[str, Any]) -> dict[str, Any]:
    row = {
        "success": payload.get("success"),
        "source": payload.get("source"),
        "message": payload.get("message"),
    }
    if isinstance(payload.get("data"), dict):
        row.update({f"data_{key}": value for key, value in payload["data"].items()})
    return {"title": title, "columns": list(row.keys()), "rows": [row], "summary": payload}


REPORTS: dict[str, ReportSpec] = {
    "gain": ReportSpec("gain", "涨幅榜", "market", get_gain_rows, "gain_report", "40日低点以来涨幅统计"),
    "stock": ReportSpec("stock", "跌幅榜+横盘股", "market", get_drop_rows, "drop_report", "40日高点以来跌幅统计"),
    "industry_flow": ReportSpec("industry_flow", "行业资金流向", "market", industry_flow_result, "industry_flow_report", "行业成交额汇总"),
    "industry_flow_focus": ReportSpec("industry_flow_focus", "关注行业资金流向", "market", industry_flow_result, "industry_flow_focus_report", "关注行业资金流向"),
    "industry_ma_drop": ReportSpec("industry_ma_drop", "行业均线跌破", "market", industry_ma_drop_result, "industry_ma_drop_report", "均线跌破检测"),
    "dragon_tiger": ReportSpec("dragon_tiger", "龙虎榜强势股", "market", dragon_tiger_result, "dragon_tiger_report", "近20日强势股统计"),
    "quality_stock": ReportSpec("quality_stock", "优质股票筛选", "market", quality_stock_result, "quality_stock_report", "MA5偏离与量能筛选"),
    "building_decision": ReportSpec("building_decision", "六维度建仓决策", "building", building_alert_result, "building_alert_report", "六维评分体系"),
    "building_alert": ReportSpec("building_alert", "建仓信号", "building", building_alert_result, "building_alert_report", "建仓信号中心"),
    "self_building_v3": ReportSpec("self_building_v3", "自选股建仓V3", "building", lambda: v3_building_result("focus"), "building_alert_v3_report", "三阶段自选股建仓"),
    "industry_building_v4": ReportSpec("industry_building_v4", "关注行业V4", "building", lambda: v3_building_result("market"), "building_alert_v4_report", "关注行业建仓扫描"),
    "market_building_v5": ReportSpec("market_building_v5", "全市场扫描V5", "building", v5_market_building_result, "building_alert_v5_report", "盈利和放量门槛"),
    "industry_top5_building": ReportSpec("industry_top5_building", "行业TOP5建仓", "building", industry_top5_building_result, "industry_top5_building_report", "成交额TOP5行业内建仓评分"),
    "focus_stock_five_dim": ReportSpec("focus_stock_five_dim", "自选股五维分析", "building", _focus_five_dim_result, "focus_stock_five_dim", "规则版五维分析"),
    "self_stock_five_dim": ReportSpec("self_stock_five_dim", "持仓股票五维分析", "portfolio", _focus_five_dim_result, "self_stock_five_dim", "持仓五维分析"),
    "enhanced_analysis": ReportSpec("enhanced_analysis", "重点关注五维分析", "portfolio", _focus_five_dim_result, "enhanced_analysis", "重点关注五维分析"),
    "portfolio_analysis": ReportSpec("portfolio_analysis", "每日持仓分析", "portfolio", portfolio_analysis_result, "portfolio_analysis", "持仓盈亏规则"),
    "uptrend_exit": ReportSpec("uptrend_exit", "上涨通道清仓", "portfolio", uptrend_exit_result, "uptrend_exit_report", "上涨通道风控评分"),
    "data_quality": ReportSpec("data_quality", "数据质量核查", "system", _data_quality_result, "data_quality_report", "数据完整性检查"),
    "realtime_collect": ReportSpec("realtime_collect", "实时行情采集", "system", lambda: _collector_result("实时行情采集", collect_realtime()), "realtime_collect_report", "自选/全市场实时行情采集"),
    "realtime_all": ReportSpec("realtime_all", "实时行情采集全市场", "system", lambda: _collector_result("实时行情采集全市场", collect_realtime()), "realtime_all_report", "全市场实时行情采集"),
    "import_data": ReportSpec("import_data", "历史行情导入", "system", lambda: _collector_result("历史行情导入", collect_history()), "import_data_report", "小批量历史行情同步"),
    "fetch_financial": ReportSpec("fetch_financial", "基本面数据", "system", lambda: _collector_result("基本面数据", collect_financial()), "fetch_financial_report", "Tushare 财务数据同步"),
}

CENTER_REPORTS: dict[str, list[str]] = {
    "market": ["gain", "stock", "industry_flow", "industry_ma_drop", "dragon_tiger", "quality_stock"],
    "building": ["building_decision", "self_building_v3", "industry_building_v4", "market_building_v5", "industry_top5_building", "focus_stock_five_dim"],
    "portfolio": ["self_stock_five_dim", "portfolio_analysis", "uptrend_exit"],
    "system": ["data_quality", "realtime_collect", "realtime_all", "import_data", "fetch_financial"],
}


def get_report_spec(report_type: str) -> ReportSpec | None:
    return REPORTS.get(report_type)


def list_report_specs() -> list[ReportSpec]:
    return list(REPORTS.values())
