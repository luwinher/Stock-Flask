from __future__ import annotations

from collections import defaultdict
from datetime import date
from statistics import mean
from typing import Any

from app.analyzers.indicators import history_window, latest_history_by_stock, pct_change, safe_div
from app.models import FinancialData, PortfolioHolding, StockBasicInfo, StockHistory, StockRealtime
from app.services.serialization import round_float


def latest_trade_date() -> date | None:
    row = StockHistory.query.order_by(StockHistory.trade_date.desc()).first()
    return row.trade_date if row else None


def available_dates(limit: int = 60) -> list[str]:
    rows = (
        StockHistory.query.with_entities(StockHistory.trade_date)
        .distinct()
        .order_by(StockHistory.trade_date.desc())
        .limit(limit)
        .all()
    )
    return [row[0].isoformat() for row in rows]


def stock_lookup() -> dict[str, StockBasicInfo]:
    return {row.stock_code: row for row in StockBasicInfo.query.all()}


def realtime_lookup() -> dict[str, StockRealtime]:
    return {row.stock_code: row for row in StockRealtime.query.all()}


def current_price(code: str, latest: StockHistory | None, realtime: dict[str, StockRealtime]) -> tuple[float | None, str]:
    quote = realtime.get(code)
    if quote and quote.current_price is not None:
        return quote.current_price, quote.source or "realtime"
    return (latest.close_price if latest else None), "history"


def get_gain_rows() -> dict[str, Any]:
    stocks = stock_lookup()
    realtime = realtime_lookup()
    rows: list[dict[str, Any]] = []
    for code, histories in history_window(40).items():
        if len(histories) < 20:
            continue
        lows = [row.low_price or row.close_price for row in histories if row.low_price or row.close_price]
        highs = [row.high_price or row.close_price for row in histories if row.high_price or row.close_price]
        if not lows or not highs:
            continue
        low = min(lows)
        high = max(highs)
        latest = histories[-1]
        price, source = current_price(code, latest, realtime)
        gain = pct_change(price, low)
        theoretical = pct_change(high, low)
        technical = theoretical - gain if gain is not None and theoretical is not None else None
        high_row = max(histories, key=lambda item: item.high_price or item.close_price or 0)
        low_row = min(histories, key=lambda item: item.low_price or item.close_price or 0)
        signal = "普通"
        if gain is not None and price is not None:
            days_from_high = (latest.trade_date - high_row.trade_date).days
            if price >= high * 0.9 and gain >= 20 and days_from_high <= 5:
                signal = "强势启动"
            elif price >= high * 0.9 and gain >= 15:
                signal = "上涨通道"
            elif gain >= 10:
                signal = "值得关注"
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "current_price": round_float(price),
                "low_40": round_float(low),
                "high_40": round_float(high),
                "low_date": low_row.trade_date,
                "high_date": high_row.trade_date,
                "gain_pct": round_float(gain),
                "theoretical_gain_pct": round_float(theoretical),
                "technical_gain_pct": round_float(technical),
                "signal": signal,
                "price_source": source,
                "trade_date": latest.trade_date,
            }
        )
    rows.sort(key=lambda item: item.get("gain_pct") or -999, reverse=True)
    return {
        "title": "A股全市场涨幅分析报告",
        "trade_date": latest_trade_date(),
        "columns": ["stock_code", "stock_name", "industry", "current_price", "gain_pct", "signal", "technical_gain_pct"],
        "rows": rows,
        "summary": {"total": len(rows), "strong_count": sum(1 for row in rows if row["signal"] == "强势启动")},
    }


def get_drop_rows() -> dict[str, Any]:
    stocks = stock_lookup()
    realtime = realtime_lookup()
    rows: list[dict[str, Any]] = []
    for code, histories in history_window(40).items():
        stock = stocks.get(code)
        if not stock or stock.is_st or code.startswith("688"):
            continue
        highs = [row.high_price or row.close_price for row in histories if row.high_price or row.close_price]
        lows = [row.low_price or row.close_price for row in histories if row.low_price or row.close_price]
        if not highs or not lows:
            continue
        latest = histories[-1]
        high = max(highs)
        low = min(lows)
        price, source = current_price(code, latest, realtime)
        actual_drop = safe_div(high - price, high) * 100 if price is not None and high else None
        max_drop = safe_div(high - low, high) * 100 if high else None
        technical_abs = abs(max_drop) - abs(actual_drop) if max_drop is not None and actual_drop is not None else None
        advice = "继续观察"
        if actual_drop is not None and technical_abs is not None:
            if actual_drop >= 25 and technical_abs <= 5:
                advice = "积极关注"
            elif actual_drop >= 15 and technical_abs <= 12:
                advice = "重点观察"
            elif abs(max(highs) - min(lows)) / high < 0.08:
                advice = "横盘观察"
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name,
                "industry": stock.industry,
                "current_price": round_float(price),
                "high_40": round_float(high),
                "low_40": round_float(low),
                "actual_drop_pct": round_float(actual_drop),
                "max_drop_pct": round_float(max_drop),
                "technical_drop_abs": round_float(technical_abs),
                "advice": advice,
                "price_source": source,
                "trade_date": latest.trade_date,
            }
        )
    rows.sort(key=lambda item: item.get("actual_drop_pct") or -999, reverse=True)
    return {
        "title": "A股全市场跌幅分析报告",
        "trade_date": latest_trade_date(),
        "columns": ["stock_code", "stock_name", "industry", "current_price", "actual_drop_pct", "technical_drop_abs", "advice"],
        "rows": rows,
        "summary": {"total": len(rows), "watch_count": sum(1 for row in rows if row["advice"] in {"积极关注", "重点观察"})},
    }


def industry_flow_result(trade_date: date | None = None) -> dict[str, Any]:
    latest_date = trade_date or latest_trade_date()
    if latest_date is None:
        return {"summary": {}, "industries": [], "stocks": []}
    dates = [row[0] for row in StockHistory.query.with_entities(StockHistory.trade_date).distinct().order_by(StockHistory.trade_date.desc()).limit(7)]
    yesterday = dates[1] if len(dates) > 1 else None
    stocks = stock_lookup()
    today_rows = StockHistory.query.filter_by(trade_date=latest_date).all()
    yesterday_rows = {row.stock_code: row for row in StockHistory.query.filter_by(trade_date=yesterday).all()} if yesterday else {}
    by_industry: dict[str, dict[str, Any]] = defaultdict(lambda: {"amount": 0.0, "yesterday_amount": 0.0, "stocks": []})
    stock_rows: list[dict[str, Any]] = []

    for row in today_rows:
        stock = stocks.get(row.stock_code)
        industry = stock.industry if stock and stock.industry else "未分类"
        amount = row.amount or ((row.close_price or 0) * (row.volume or 0))
        previous = yesterday_rows.get(row.stock_code)
        previous_amount = (previous.amount or ((previous.close_price or 0) * (previous.volume or 0))) if previous else 0
        by_industry[industry]["amount"] += amount
        by_industry[industry]["yesterday_amount"] += previous_amount
        item = {
            "stock_code": row.stock_code,
            "stock_name": stock.stock_name if stock else row.stock_code,
            "industry": industry,
            "close_price": round_float(row.close_price),
            "volume": round_float(row.volume, 0),
            "amount": round_float(amount),
            "trade_date": row.trade_date,
        }
        by_industry[industry]["stocks"].append(item)
        stock_rows.append(item)

    industry_rows: list[dict[str, Any]] = []
    for industry, values in by_industry.items():
        amount = values["amount"]
        previous = values["yesterday_amount"]
        growth = safe_div(amount - previous, previous)
        industry_rows.append(
            {
                "industry": industry,
                "amount": round_float(amount),
                "yesterday_amount": round_float(previous),
                "growth_rate": round_float(growth * 100 if growth is not None else None),
                "avg_growth_5d": round_float(_industry_avg_growth(industry, dates)),
                "stock_count": len(values["stocks"]),
            }
        )
    industry_rows.sort(key=lambda item: item["amount"] or 0, reverse=True)
    total_amount = sum(item["amount"] or 0 for item in industry_rows)
    top5_amount = sum(item["amount"] or 0 for item in industry_rows[:5])
    top_industry = industry_rows[0]["industry"] if industry_rows else None
    summary = {
        "trade_date": latest_date,
        "total_industries": len(industry_rows),
        "total_amount": round_float(total_amount),
        "total_yesterday_amount": round_float(sum(item["yesterday_amount"] or 0 for item in industry_rows)),
        "up_count": sum(1 for item in industry_rows if (item["growth_rate"] or 0) > 0),
        "down_count": sum(1 for item in industry_rows if (item["growth_rate"] or 0) < 0),
        "top5_ratio": round_float(safe_div(top5_amount, total_amount) * 100 if total_amount else None),
        "top_industry": top_industry,
        "top_amount": round_float(industry_rows[0]["amount"] if industry_rows else None),
        "avg_growth_rate": round_float(mean([item["growth_rate"] for item in industry_rows if item["growth_rate"] is not None]) if industry_rows else None),
        "top_industries": industry_rows[:5],
    }
    return {"summary": summary, "industries": industry_rows, "stocks": stock_rows}


def _industry_avg_growth(industry: str, dates: list[date]) -> float | None:
    if len(dates) < 3:
        return None
    stocks = stock_lookup()
    values: list[float] = []
    for current_date, previous_date in zip(dates[:5], dates[1:6]):
        current = 0.0
        previous = 0.0
        for row in StockHistory.query.filter_by(trade_date=current_date).all():
            stock = stocks.get(row.stock_code)
            if (stock.industry if stock else "未分类") == industry:
                current += row.amount or ((row.close_price or 0) * (row.volume or 0))
        for row in StockHistory.query.filter_by(trade_date=previous_date).all():
            stock = stocks.get(row.stock_code)
            if (stock.industry if stock else "未分类") == industry:
                previous += row.amount or ((row.close_price or 0) * (row.volume or 0))
        growth = safe_div(current - previous, previous)
        if growth is not None:
            values.append(growth * 100)
    return mean(values) if values else None


def industry_ma_drop_result(trade_date: date | None = None) -> dict[str, Any]:
    latest_date = trade_date or latest_trade_date()
    latest = latest_history_by_stock(latest_date)
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, row in latest.items():
        stock = stocks.get(code)
        price = row.close_price
        below_ma5 = price is not None and row.ma5 is not None and price < row.ma5
        below_ma20 = price is not None and row.ma20 is not None and price < row.ma20
        below_ma60 = price is not None and row.ma60 is not None and price < row.ma60
        below_count = sum([below_ma5, below_ma20, below_ma60])
        risk = "LOW"
        if below_count == 3 and row.ma5 and row.ma20 and row.ma60 and row.ma5 < row.ma20 < row.ma60:
            risk = "CRITICAL"
        elif below_count >= 2:
            risk = "HIGH"
        elif below_count == 1:
            risk = "MEDIUM"
        macd_cross = "none"
        previous = (
            StockHistory.query.filter(StockHistory.stock_code == code, StockHistory.trade_date < row.trade_date)
            .order_by(StockHistory.trade_date.desc())
            .first()
        )
        if previous and row.macd_dif is not None and row.macd_dea is not None and previous.macd_dif is not None and previous.macd_dea is not None:
            if previous.macd_dif <= previous.macd_dea and row.macd_dif > row.macd_dea:
                macd_cross = "golden"
            elif previous.macd_dif >= previous.macd_dea and row.macd_dif < row.macd_dea:
                macd_cross = "death"
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "current_price": round_float(price),
                "ma5": round_float(row.ma5),
                "ma20": round_float(row.ma20),
                "ma60": round_float(row.ma60),
                "below_ma5": below_ma5,
                "below_ma20": below_ma20,
                "below_ma60": below_ma60,
                "below_count": below_count,
                "all_below": below_count == 3,
                "risk_level": risk,
                "downtrend_score": max(0, 100 - below_count * 30),
                "dif": round_float(row.macd_dif),
                "dea": round_float(row.macd_dea),
                "macd": round_float(row.macd_hist),
                "macd_cross": macd_cross,
                "macd_cross_label": {"golden": "金叉", "death": "死叉", "none": "无信号"}[macd_cross],
                "trade_date": row.trade_date,
            }
        )
    rows.sort(key=lambda item: (item["below_count"], item["downtrend_score"]), reverse=True)
    summary = {
        "report_date": latest_date,
        "total_stocks": len(rows),
        "valid_stocks": sum(1 for item in rows if item["current_price"] is not None),
        "triggered_stocks": sum(1 for item in rows if item["below_count"] > 0),
        "high_risk_stocks": sum(1 for item in rows if item["risk_level"] in {"CRITICAL", "HIGH"}),
        "golden_count": sum(1 for item in rows if item["macd_cross"] == "golden"),
        "death_count": sum(1 for item in rows if item["macd_cross"] == "death"),
    }
    return {"summary": summary, "stocks": rows, "industries": []}


def dragon_tiger_result() -> dict[str, Any]:
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, histories in history_window(20).items():
        if len(histories) < 10:
            continue
        first = histories[0].close_price
        latest = histories[-1]
        gain = pct_change(latest.close_price, first)
        if gain is None or gain < 10:
            continue
        score = 0
        if latest.ma5 and latest.ma10 and latest.ma20 and latest.ma5 > latest.ma10 > latest.ma20:
            score += 5
        if latest.volume and histories[-6:-1]:
            avg_volume = mean([row.volume or 0 for row in histories[-6:-1]])
            if avg_volume and latest.volume / avg_volume >= 1.2:
                score += 5
        if latest.rsi is not None and latest.rsi < 65:
            score += 5
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "gain_20d": round_float(gain),
                "recommend_score": score,
                "rsi": round_float(latest.rsi),
                "trade_date": latest.trade_date,
            }
        )
    rows.sort(key=lambda item: (item["recommend_score"], item["gain_20d"] or 0), reverse=True)
    return {"title": "龙虎榜强势股分析", "trade_date": latest_trade_date(), "columns": list(rows[0].keys()) if rows else [], "rows": rows, "summary": {"total": len(rows)}}


def quality_stock_result() -> dict[str, Any]:
    latest = latest_history_by_stock()
    realtime = realtime_lookup()
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, row in latest.items():
        price, source = current_price(code, row, realtime)
        if price is None or row.ma5 is None:
            continue
        distance = (price - row.ma5) / row.ma5 * 100
        if distance > -6:
            continue
        previous = (
            StockHistory.query.filter(StockHistory.stock_code == code, StockHistory.trade_date < row.trade_date)
            .order_by(StockHistory.trade_date.desc())
            .first()
        )
        macd_golden = bool(
            previous
            and previous.macd_dif is not None
            and previous.macd_dea is not None
            and row.macd_dif is not None
            and row.macd_dea is not None
            and previous.macd_dif <= previous.macd_dea
            and row.macd_dif > row.macd_dea
        )
        avg_volume = mean([item.volume or 0 for item in history_window(6).get(code, [])[:-1]]) if len(history_window(6).get(code, [])) > 1 else 0
        volume_ratio = safe_div(row.volume, avg_volume)
        signal = "买入机会" if macd_golden or (volume_ratio is not None and volume_ratio >= 1.3) else "重点关注"
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "current_price": round_float(price),
                "ma5": round_float(row.ma5),
                "distance_ma5_pct": round_float(distance),
                "macd_status": "金叉" if macd_golden else "无",
                "volume_ratio": round_float(volume_ratio),
                "signal": signal,
                "price_source": source,
            }
        )
    rows.sort(key=lambda item: (item["signal"] == "买入机会", -(item["distance_ma5_pct"] or 0)), reverse=True)
    return {"title": "优质股票筛选", "trade_date": latest_trade_date(), "columns": list(rows[0].keys()) if rows else [], "rows": rows, "summary": {"total": len(rows)}}


def latest_financial_lookup() -> dict[str, FinancialData]:
    result: dict[str, FinancialData] = {}
    rows = FinancialData.query.order_by(FinancialData.stock_code.asc(), FinancialData.end_date.asc()).all()
    for row in rows:
        result[row.stock_code] = row
    return result


def portfolio_holding_lookup() -> dict[str, PortfolioHolding]:
    return {row.stock_code: row for row in PortfolioHolding.query.filter_by(enabled=True).all()}
