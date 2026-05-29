from __future__ import annotations

from statistics import mean
from typing import Any

from app.analyzers.building import trend_channel
from app.analyzers.indicators import latest_history_by_stock, safe_div
from app.analyzers.market import portfolio_holding_lookup, realtime_lookup, stock_lookup
from app.models import StockHistory
from app.services.serialization import round_float


def portfolio_analysis_result() -> dict[str, Any]:
    holdings = portfolio_holding_lookup()
    latest = latest_history_by_stock()
    realtime = realtime_lookup()
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, holding in holdings.items():
        row = latest.get(code)
        quote = realtime.get(code)
        price = quote.current_price if quote and quote.current_price is not None else (row.close_price if row else None)
        pnl_pct = safe_div((price or 0) - holding.cost_price, holding.cost_price)
        buy_pnl_pct = safe_div((price or 0) - (holding.latest_buy_price or holding.cost_price), holding.latest_buy_price or holding.cost_price)
        action = "持有"
        if pnl_pct is not None:
            pct = pnl_pct * 100
            if pct >= 10:
                action = "第二次加仓20000元"
            elif 5 < pct < 10:
                action = "加仓15000元"
            elif -5 < pct < 0:
                action = "减仓50%"
            elif -10 < pct <= -5:
                action = "清仓"
            elif pct <= -10:
                action = "止损清仓"
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": holding.stock_name or (stock.stock_name if stock else code),
                "industry": stock.industry if stock else "未分类",
                "quantity": holding.quantity,
                "cost_price": round_float(holding.cost_price),
                "current_price": round_float(price),
                "latest_buy_price": round_float(holding.latest_buy_price),
                "market_value": round_float((price or 0) * (holding.quantity or 0)),
                "pnl_amount": round_float(((price or 0) - holding.cost_price) * (holding.quantity or 0)),
                "pnl_pct": round_float(pnl_pct * 100 if pnl_pct is not None else None),
                "buy_pnl_pct": round_float(buy_pnl_pct * 100 if buy_pnl_pct is not None else None),
                "channel": trend_channel(row) if row else "未知",
                "action": action,
                "trade_date": row.trade_date if row else None,
            }
        )
    return {"title": "每日持仓分析", "trade_date": rows[0]["trade_date"] if rows else None, "columns": list(rows[0].keys()) if rows else [], "rows": rows, "summary": {"total": len(rows)}}


def uptrend_exit_result() -> dict[str, Any]:
    holdings = portfolio_holding_lookup()
    latest = latest_history_by_stock()
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, holding in holdings.items():
        row = latest.get(code)
        if not row:
            continue
        channel = _channel(row)
        score = 100 if channel == "上升通道" else 0
        deductions: list[str] = []
        bonuses: list[str] = []
        close = row.close_price
        if channel == "上升通道" and close is not None:
            if row.ma5 and close < row.ma5:
                score -= 20
                deductions.append("跌破MA5 -20")
            elif row.ma5 and close > row.ma5:
                score += 5
                bonuses.append("站上MA5 +5")
            if row.ma10 and close < row.ma10:
                score -= 30
                deductions.append("跌破MA10 -30")
            elif row.ma10 and close > row.ma10:
                score += 5
                bonuses.append("站上MA10 +5")
            if row.ma20 and close < row.ma20:
                score -= 10
                deductions.append("跌破MA20 -10")
            if row.ma5 and row.ma10 and row.ma20 and close > row.ma5 > row.ma10 > row.ma20:
                score += 10
                bonuses.append("多头强化 +10")
            if row.macd_dif is not None and row.macd_dea is not None:
                if row.macd_dif < row.macd_dea:
                    score -= 10
                    deductions.append("MACD死叉/弱势 -10")
                else:
                    score += 5
                    bonuses.append("MACD多头 +5")
            if row.rsi is not None:
                if row.rsi > 75:
                    score -= 10
                    deductions.append("RSI过热 -10")
                elif row.rsi < 25:
                    score += 5
                    bonuses.append("RSI超卖 +5")
                elif 50 <= row.rsi <= 75:
                    score += 3
                    bonuses.append("RSI强势 +3")
        score = max(0, min(120, score))
        if channel != "上升通道":
            action = "非上升通道观察"
        elif score < 60:
            action = "清仓提醒"
        elif score < 70:
            action = "减仓50%"
        elif score < 80:
            action = "减仓20%"
        else:
            action = "持有"
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": holding.stock_name or (stock.stock_name if stock else code),
                "close_price": round_float(row.close_price),
                "ma5": round_float(row.ma5),
                "ma10": round_float(row.ma10),
                "ma20": round_float(row.ma20),
                "above_ma5": bool(row.close_price and row.ma5 and row.close_price > row.ma5),
                "above_ma10": bool(row.close_price and row.ma10 and row.close_price > row.ma10),
                "above_ma20": bool(row.close_price and row.ma20 and row.close_price > row.ma20),
                "pct_from_ma5": round_float(_pct_from_ma(row, row.ma5)),
                "pct_from_ma10": round_float(_pct_from_ma(row, row.ma10)),
                "pct_from_ma20": round_float(_pct_from_ma(row, row.ma20)),
                "channel": channel,
                "channel_detail": f"MA5={round_float(row.ma5)}, MA10={round_float(row.ma10)}, MA20={round_float(row.ma20)}",
                "rsi_value": round_float(row.rsi),
                "score": score,
                "action": action,
                "suggestion": action,
                "deductions": "；".join(deductions) or "无",
                "bonuses": "；".join(bonuses) or "无",
                "news_sentiment": "未接入",
                "trade_date": row.trade_date,
            }
        )
    summary = {
        "total": len(rows),
        "uptrend_count": sum(1 for item in rows if item["channel"] == "上升通道"),
        "hold_count": sum(1 for item in rows if item["action"] == "持有"),
        "reduce_20_count": sum(1 for item in rows if item["action"] == "减仓20%"),
        "reduce_50_count": sum(1 for item in rows if item["action"] == "减仓50%"),
        "clear_count": sum(1 for item in rows if item["action"] == "清仓提醒"),
        "avg_score": round_float(mean([item["score"] for item in rows]) if rows else None),
        "max_score": max([item["score"] for item in rows], default=None),
        "min_score": min([item["score"] for item in rows], default=None),
        "trade_date": rows[0]["trade_date"] if rows else None,
    }
    return {"summary": summary, "stocks": rows}


def _channel(row: StockHistory) -> str:
    if row.ma5 and row.ma10 and row.ma20:
        if row.ma5 > row.ma10 > row.ma20:
            return "上升通道"
        if row.ma5 < row.ma10 < row.ma20:
            return "下跌通道"
        if row.ma5 > row.ma10 and row.ma10 < row.ma20:
            return "震荡筑底"
        if row.ma5 < row.ma10 and row.ma10 > row.ma20:
            return "高位震荡"
    return "震荡"


def _pct_from_ma(row: StockHistory, ma: float | None) -> float | None:
    if row.close_price is None or ma in (None, 0):
        return None
    return (row.close_price - ma) / ma * 100
