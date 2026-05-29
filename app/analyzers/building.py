from __future__ import annotations

from datetime import date
from statistics import mean
from typing import Any

from app.analyzers.indicators import history_window, latest_history_by_stock, pct_change, safe_div
from app.analyzers.market import industry_flow_result, latest_financial_lookup, latest_trade_date, stock_lookup
from app.models import FocusStock, StockHistory
from app.services.serialization import round_float


def trend_channel(row: StockHistory) -> str:
    if row.ma5 and row.ma10 and row.ma20:
        if row.ma5 > row.ma10 > row.ma20:
            return "上升通道"
        if row.ma5 < row.ma10 < row.ma20:
            return "下跌通道"
    return "震荡通道"


def macd_cross(code: str, row: StockHistory) -> str:
    previous = (
        StockHistory.query.filter(StockHistory.stock_code == code, StockHistory.trade_date < row.trade_date)
        .order_by(StockHistory.trade_date.desc())
        .first()
    )
    if not previous or row.macd_dif is None or row.macd_dea is None or previous.macd_dif is None or previous.macd_dea is None:
        return "none"
    if previous.macd_dif <= previous.macd_dea and row.macd_dif > row.macd_dea:
        return "golden"
    if previous.macd_dif >= previous.macd_dea and row.macd_dif < row.macd_dea:
        return "death"
    return "none"


def six_dimension_score(code: str, row: StockHistory) -> dict[str, Any]:
    histories = history_window(30).get(code, [])
    previous = histories[-2] if len(histories) >= 2 else None
    close = row.close_price
    reasons: list[str] = []

    trend = 0
    if close and row.ma5 and close > row.ma5:
        trend += 8
        reasons.append("站上MA5")
    if previous and row.ma5 and previous.ma5 and row.ma5 > previous.ma5:
        trend += 5
        reasons.append("MA5拐头")
    if close and row.ma20 and close > row.ma20:
        trend += 7
        reasons.append("站上MA20")
    if previous and previous.ma5 and previous.ma20 and row.ma5 and row.ma20 and previous.ma5 <= previous.ma20 and row.ma5 > row.ma20:
        trend += 5
        reasons.append("MA5上穿MA20")

    volume_score = 0
    if len(histories) >= 6:
        avg_volume = mean([item.volume or 0 for item in histories[-6:-1]])
        if avg_volume and row.volume:
            ratio = row.volume / avg_volume
            if row.change_pct and row.change_pct > 0 and ratio >= 1.3:
                volume_score += 10
                reasons.append("放量上涨")
            elif abs(row.change_pct or 0) < 1 and ratio < 0.9:
                volume_score += 6
                reasons.append("缩量企稳")
            elif ratio >= 1.1:
                volume_score += 4
                reasons.append("缩量后放量")

    momentum = 0
    if row.rsi is not None and row.rsi < 30:
        momentum += 8
        reasons.append("RSI超卖")
    if previous and row.rsi is not None and previous.rsi is not None and previous.rsi < 35 and row.rsi > previous.rsi:
        momentum += 5
        reasons.append("RSI超卖回升")
    if previous and previous.kdj_k and previous.kdj_d and row.kdj_k and row.kdj_d and previous.kdj_k <= previous.kdj_d and row.kdj_k > row.kdj_d:
        momentum += 7
        reasons.append("KDJ金叉")
    if row.kdj_k is not None and row.kdj_k < 25:
        momentum += 3
        reasons.append("KDJ超卖")

    macd = 0
    cross = macd_cross(code, row)
    if cross == "golden":
        macd += 8
        reasons.append("MACD金叉")
    if previous and row.macd_hist is not None and previous.macd_hist is not None and row.macd_hist > previous.macd_hist:
        macd += 4
        reasons.append("绿柱缩短")
    if len(histories) >= 4:
        recent = [item.macd_hist for item in histories[-4:] if item.macd_hist is not None]
        if len(recent) == 4 and recent[-1] > recent[-2] > recent[-3]:
            macd += 3
            reasons.append("绿柱连续缩短")
    if cross == "death":
        macd -= 3
        reasons.append("MACD死叉")

    bollinger = 0
    if close and row.bollinger_lower and close >= row.bollinger_lower and safe_div(close - row.bollinger_lower, row.bollinger_lower) is not None:
        distance = (close - row.bollinger_lower) / row.bollinger_lower * 100
        if distance < 3:
            bollinger += 3
            reasons.append("靠近布林下轨")
    if row.bollinger_width is not None and row.bollinger_width < 12:
        bollinger += 5
        reasons.append("布林带收口")

    volatility = 0
    if previous and row.atr is not None and previous.atr is not None and row.atr < previous.atr:
        volatility += 5
        reasons.append("ATR收窄")
    if len(histories) >= 5:
        amplitudes = [safe_div((item.high_price or 0) - (item.low_price or 0), item.close_price) for item in histories[-5:]]
        clean = [value for value in amplitudes if value is not None]
        if clean and mean(clean) < 0.04:
            volatility += 5
            reasons.append("振幅收窄")

    score = max(0, min(100, trend + volume_score + momentum + macd + bollinger + volatility))
    if score >= 75:
        level, label = "strong_buy", "强烈建仓"
    elif score >= 55:
        level, label = "buy", "可以建仓"
    elif score >= 35:
        level, label = "watch", "关注观察"
    else:
        level, label = "ignore", "暂不关注"

    return {
        "total_score": score,
        "level": level,
        "level_label": label,
        "score_trend_reversal": min(trend, 25),
        "score_volume_price": min(volume_score, 20),
        "score_momentum_bottom": min(momentum, 20),
        "score_macd_signal": max(-3, min(macd, 15)),
        "score_bollinger": min(bollinger, 10),
        "score_volatility": min(volatility, 10),
        "reasons": "、".join(reasons) or "信号不足",
        "trend_channel": trend_channel(row),
        "macd_cross": cross,
    }


def building_alert_result(trade_date: date | None = None) -> dict[str, Any]:
    latest = latest_history_by_stock(trade_date)
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, row in latest.items():
        stock = stocks.get(code)
        score = six_dimension_score(code, row)
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "current_price": round_float(row.close_price),
                "change_pct": round_float(row.change_pct),
                "ma5": round_float(row.ma5),
                "ma10": round_float(row.ma10),
                "ma20": round_float(row.ma20),
                "ma60": round_float(row.ma60),
                "rsi": round_float(row.rsi),
                "kdj_k": round_float(row.kdj_k),
                "kdj_d": round_float(row.kdj_d),
                "kdj_j": round_float(row.kdj_j),
                "macd_dif": round_float(row.macd_dif),
                "macd_dea": round_float(row.macd_dea),
                "macd_hist": round_float(row.macd_hist),
                "atr": round_float(row.atr),
                **score,
                "report_date": row.trade_date,
            }
        )
    rows.sort(key=lambda item: item["total_score"], reverse=True)
    summary = _building_summary(rows, trade_date or latest_trade_date())
    return {"summary": summary, "stocks": rows}


def _building_summary(rows: list[dict[str, Any]], report_date: date | None) -> dict[str, Any]:
    return {
        "report_date": report_date,
        "total_stocks": len(rows),
        "strong_buy_count": sum(1 for item in rows if item["level"] == "strong_buy"),
        "buy_count": sum(1 for item in rows if item["level"] == "buy"),
        "watch_count": sum(1 for item in rows if item["level"] == "watch"),
        "ignore_count": sum(1 for item in rows if item["level"] == "ignore"),
        "avg_score": round_float(mean([item["total_score"] for item in rows]) if rows else None),
    }


def v3_building_result(scope: str = "focus") -> dict[str, Any]:
    focus_codes = {row.stock_code for row in FocusStock.query.filter_by(enabled=True).all()} if scope == "focus" else None
    stocks = stock_lookup()
    rows: list[dict[str, Any]] = []
    for code, histories in history_window(60).items():
        if focus_codes is not None and code not in focus_codes:
            continue
        if len(histories) < 30:
            continue
        high_60 = max([row.high_price or row.close_price or 0 for row in histories])
        latest = histories[-1]
        drop = safe_div(high_60 - (latest.close_price or 0), high_60)
        if drop is None or drop < 0.3:
            continue
        low_20 = min([row.low_price or row.close_price or 0 for row in histories[-20:]])
        low_5 = min([row.low_price or row.close_price or 0 for row in histories[-5:]])
        if low_5 <= low_20:
            continue
        score = _v3_score(code, latest)
        stock = stocks.get(code)
        rows.append(
            {
                "stock_code": code,
                "stock_name": stock.stock_name if stock else code,
                "industry": stock.industry if stock else "未分类",
                "current_price": round_float(latest.close_price),
                "drop_from_60d_high_pct": round_float(drop * 100),
                **score,
                "report_date": latest.trade_date,
            }
        )
    rows.sort(key=lambda item: item["total_score"], reverse=True)
    return {"title": "自选股建仓V3" if scope == "focus" else "建仓扫描", "trade_date": latest_trade_date(), "columns": list(rows[0].keys()) if rows else [], "rows": rows, "summary": _building_summary(rows, latest_trade_date())}


def v5_market_building_result() -> dict[str, Any]:
    base = v3_building_result(scope="market")
    financials = latest_financial_lookup()
    rows: list[dict[str, Any]] = []
    for item in base["rows"]:
        code = item["stock_code"]
        histories = history_window(6).get(code, [])
        avg_volume = mean([row.volume or 0 for row in histories[:-1]]) if len(histories) > 1 else 0
        current_volume = histories[-1].volume if histories else None
        financial = financials.get(code)
        profitable = bool(financial and financial.n_income_attr_p is not None and financial.n_income_attr_p > 0)
        volume_ok = bool(avg_volume and current_volume and current_volume > avg_volume)
        next_item = {
            **item,
            "profit_status": "盈利" if profitable else "亏损/未知",
            "volume_status": "放量" if volume_ok else "缩量/未知",
            "volume_ratio": round_float(safe_div(current_volume, avg_volume)),
            "eps": round_float(financial.eps if financial else None),
            "net_profit": round_float(financial.n_income_attr_p if financial else None, 0),
            "candidate": profitable and volume_ok,
        }
        if next_item["candidate"]:
            rows.append(next_item)
    rows.sort(key=lambda item: item["total_score"], reverse=True)
    return {"title": "全市场扫描V5", "trade_date": latest_trade_date(), "columns": list(rows[0].keys()) if rows else [], "rows": rows, "summary": _building_summary(rows, latest_trade_date())}


def _v3_score(code: str, row: StockHistory) -> dict[str, Any]:
    histories = history_window(10).get(code, [])
    previous = histories[-2] if len(histories) >= 2 else None
    trend = 0
    reasons: list[str] = []
    if row.close_price and row.ma5 and row.close_price > row.ma5:
        trend += 30
        reasons.append("站上MA5")
    if previous and row.ma5 and previous.ma5 and row.ma5 > previous.ma5:
        trend += 10
        reasons.append("MA5拐头")
    if row.close_price and row.ma10 and row.close_price > row.ma10:
        trend += 10
        reasons.append("站上MA10")
    if previous and previous.ma5 and previous.ma10 and row.ma5 and row.ma10 and previous.ma5 <= previous.ma10 and row.ma5 > row.ma10:
        trend += 10
        reasons.append("MA5上穿MA10")
    volume = 0
    if len(histories) >= 6:
        avg_volume = mean([item.volume or 0 for item in histories[-6:-1]])
        ratio = safe_div(row.volume, avg_volume)
        if row.change_pct and row.change_pct > 0 and ratio and ratio >= 1.3:
            volume += 10
            reasons.append("放量上涨")
        elif ratio and ratio < 0.9:
            volume += 6
            reasons.append("缩量企稳")
        elif ratio and ratio >= 1.1:
            volume += 4
            reasons.append("缩量后放量")
    macd = 0
    cross = macd_cross(code, row)
    if cross == "golden":
        macd += 10
        reasons.append("MACD金叉")
    elif row.macd_dif and row.macd_dea and row.macd_dif > row.macd_dea:
        macd += 5
        reasons.append("MACD多头")
    if previous and row.macd_hist is not None and previous.macd_hist is not None and row.macd_hist > previous.macd_hist:
        macd += 3
        reasons.append("绿柱缩短")
    total = min(100, trend + volume + macd)
    if total >= 80:
        level, label = "strong_buy", "强烈建仓"
    elif total >= 60:
        level, label = "buy", "可以建仓"
    elif total >= 40:
        level, label = "watch", "关注观察"
    else:
        level, label = "ignore", "暂不关注"
    return {"total_score": total, "level": level, "level_label": label, "reasons": "、".join(reasons) or "信号不足"}


def industry_top5_building_result(trade_date: date | None = None) -> dict[str, Any]:
    flow = industry_flow_result(trade_date)
    top_industries = flow["industries"][:5]
    industry_rank = {item["industry"]: index + 1 for index, item in enumerate(top_industries)}
    industry_meta = {item["industry"]: item for item in top_industries}
    base = building_alert_result(trade_date)
    rows = []
    for item in base["stocks"]:
        rank = industry_rank.get(item["industry"])
        if rank is None:
            continue
        meta = industry_meta[item["industry"]]
        rows.append(
            {
                **item,
                "industry_rank": rank,
                "industry_amount": meta["amount"],
                "industry_growth_rate": meta["growth_rate"],
            }
        )
    rows.sort(key=lambda item: (item["industry_rank"], -item["total_score"]))
    summary = _building_summary(rows, trade_date or latest_trade_date())
    summary["top5_industries"] = top_industries
    summary["top5_total_amount"] = round_float(sum(item["amount"] or 0 for item in top_industries))
    return {"summary": summary, "stocks": rows, "industries": top_industries}
