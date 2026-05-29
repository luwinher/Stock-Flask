from __future__ import annotations

from datetime import date, datetime, timedelta
from math import sin

from app.analyzers.indicators import refresh_indicators
from app.extensions import db
from app.models import (
    FinancialData,
    FocusStock,
    PortfolioCapitalFlow,
    PortfolioHolding,
    StockBasicInfo,
    StockHistory,
    StockRealtime,
)

DEMO_STOCKS = [
    ("000001", "平安银行", "银行", 11.2, 0.04),
    ("000002", "万科A", "房地产开发", 8.1, -0.02),
    ("000063", "中兴通讯", "通信设备", 30.5, 0.08),
    ("000333", "美的集团", "家电", 64.0, 0.03),
    ("002371", "北方华创", "半导体设备", 330.0, 0.12),
    ("300750", "宁德时代", "电池", 205.0, 0.05),
    ("600519", "贵州茅台", "白酒", 1520.0, -0.01),
    ("601318", "中国平安", "保险", 47.0, 0.02),
    ("601899", "紫金矿业", "贵金属", 18.0, 0.09),
    ("603986", "兆易创新", "半导体设计", 92.0, -0.04),
]


def upsert_stock_basic(code: str, name: str, industry: str) -> StockBasicInfo:
    stock = StockBasicInfo.query.filter_by(stock_code=code).first()
    if not stock:
        stock = StockBasicInfo(stock_code=code, ts_code=to_ts_code(code), stock_name=name)
        db.session.add(stock)
    stock.stock_name = name
    stock.industry = industry
    stock.exchange = "SZ" if code.startswith(("0", "3")) else "SH"
    stock.is_st = "ST" in name.upper()
    stock.is_active = True
    return stock


def to_ts_code(code: str) -> str:
    suffix = "SZ" if code.startswith(("0", "3")) else "SH"
    return f"{code}.{suffix}"


def seed_demo_data() -> None:
    StockBasicInfo.query.delete()
    StockHistory.query.delete()
    StockRealtime.query.delete()
    FinancialData.query.delete()
    FocusStock.query.delete()
    PortfolioHolding.query.delete()
    PortfolioCapitalFlow.query.delete()
    db.session.commit()

    today = date.today()
    start = today - timedelta(days=120)
    trade_days = [start + timedelta(days=i) for i in range(120) if (start + timedelta(days=i)).weekday() < 5][-90:]

    for stock_index, (code, name, industry, base_price, trend) in enumerate(DEMO_STOCKS):
        upsert_stock_basic(code, name, industry)
        last_close = base_price
        for day_index, trade_day in enumerate(trade_days):
            wave = sin(day_index / 5 + stock_index) * 0.018
            drift = trend / 90
            if code in {"000002", "603986"}:
                drift -= 0.002
            if code in {"002371", "601899"} and day_index > 45:
                drift += 0.003
            close = max(1.0, last_close * (1 + drift + wave))
            high = close * (1 + 0.012 + abs(sin(day_index)) * 0.01)
            low = close * (1 - 0.012 - abs(sin(day_index / 2)) * 0.008)
            open_price = (last_close + close) / 2
            volume = 8_000_000 + stock_index * 900_000 + day_index * 18_000
            if day_index > 75 and code in {"002371", "601899", "000063"}:
                volume *= 1.7
            amount = close * volume
            db.session.add(
                StockHistory(
                    stock_code=code,
                    trade_date=trade_day,
                    open_price=round(open_price, 2),
                    high_price=round(high, 2),
                    low_price=round(low, 2),
                    close_price=round(close, 2),
                    pre_close=round(last_close, 2),
                    change_pct=round((close - last_close) / last_close * 100, 2),
                    volume=round(volume, 2),
                    amount=round(amount, 2),
                )
            )
            last_close = close

        db.session.add(
            StockRealtime(
                stock_code=code,
                stock_name=name,
                current_price=round(last_close * (1 + trend / 20), 2),
                change_pct=round(trend * 100 / 5, 2),
                volume=round(volume, 2),
                amount=round(last_close * volume, 2),
                turnover_rate=round(1.5 + stock_index * 0.2, 2),
                pe_ratio=round(10 + stock_index * 4.2, 2),
                pb_ratio=round(0.8 + stock_index * 0.25, 2),
                source="demo",
                quote_time=datetime.utcnow(),
            )
        )
        db.session.add(
            FinancialData(
                stock_code=code,
                end_date=today.replace(month=3, day=31),
                n_income_attr_p=1_000_000_000 * (stock_index + 1) * (1 if code != "000002" else -0.3),
                eps=round(0.2 + stock_index * 0.13, 2),
                revenue=5_000_000_000 * (stock_index + 1),
                source="demo",
            )
        )

    for code, name, industry, *_rest in DEMO_STOCKS[:6]:
        db.session.add(FocusStock(stock_code=code, stock_name=name, industry=industry, group_name="重点关注", enabled=True))

    for code, quantity, cost in [("002371", 100, 285), ("601899", 2000, 15.2), ("000002", 1000, 9.4)]:
        stock = next(item for item in DEMO_STOCKS if item[0] == code)
        db.session.add(
            PortfolioHolding(
                stock_code=code,
                stock_name=stock[1],
                quantity=quantity,
                cost_price=cost,
                latest_buy_price=cost * 1.02,
                position_date=today,
                enabled=True,
            )
        )
        db.session.add(
            PortfolioCapitalFlow(
                stock_code=code,
                action="买入",
                quantity=quantity,
                price=cost,
                amount=quantity * cost,
                trade_time=datetime.utcnow() - timedelta(days=20),
            )
        )

    db.session.commit()
    refresh_indicators()
