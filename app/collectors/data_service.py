from __future__ import annotations

import time
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from flask import current_app

from app.analyzers.indicators import refresh_indicators
from app.extensions import db
from app.models import FinancialData, StockBasicInfo, StockHistory, StockRealtime
from app.services.seed import seed_demo_data, to_ts_code

_last_request_at: dict[str, float] = {}


def _wait(source: str) -> None:
    interval = current_app.config["RATE_LIMIT_MIN_INTERVAL_MS"] / 1000
    now = time.monotonic()
    previous = _last_request_at.get(source, 0)
    delay = interval - (now - previous)
    if delay > 0:
        time.sleep(delay)
    _last_request_at[source] = time.monotonic()


def _tushare():
    token = current_app.config.get("TUSHARE_TOKEN", "")
    if not token:
        return None
    import tushare as ts

    ts.set_token(token)
    return ts.pro_api()


def collect_basic() -> dict[str, Any]:
    pro = _tushare()
    if pro is None:
        return {"success": False, "message": "未配置 TUSHARE_TOKEN 或 TUSHARE_MCP_URL，已跳过真实基础信息采集。可先运行 seed-demo。"}
    try:
        _wait("tushare")
        df = pro.stock_basic(exchange="", list_status="L", fields="ts_code,symbol,name,area,industry,list_date")
        count = _upsert_basic_records(df.to_dict("records"), source="tushare")
        db.session.commit()
        return {"success": True, "message": f"基础信息采集完成：{count}", "count": count, "source": "tushare"}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        fallback = _collect_basic_akshare()
        fallback["message"] = f"Tushare 基础信息不可用，已尝试备用源。{fallback['message']} 原因：{exc}"
        return fallback


def collect_history(limit: int = 20, days: int = 90) -> dict[str, Any]:
    pro = _tushare()
    if pro is None:
        return {"success": False, "message": "未配置 TUSHARE_TOKEN 或 TUSHARE_MCP_URL，历史行情采集跳过。"}
    try:
        stocks = StockBasicInfo.query.order_by(StockBasicInfo.stock_code.asc()).limit(limit).all()
        if not stocks:
            collect_basic()
            stocks = StockBasicInfo.query.order_by(StockBasicInfo.stock_code.asc()).limit(limit).all()
        start_date = (date.today() - timedelta(days=days)).strftime("%Y%m%d")
        end_date = date.today().strftime("%Y%m%d")
        inserted = 0
        for stock in stocks:
            _wait("tushare")
            df = pro.daily(ts_code=stock.ts_code or to_ts_code(stock.stock_code), start_date=start_date, end_date=end_date)
            if df is None or df.empty:
                continue
            for row in df.to_dict("records"):
                trade_date = datetime.strptime(str(row["trade_date"]), "%Y%m%d").date()
                item = StockHistory.query.filter_by(stock_code=stock.stock_code, trade_date=trade_date).first() or StockHistory(
                    stock_code=stock.stock_code, trade_date=trade_date
                )
                item.open_price = _num(row.get("open"))
                item.high_price = _num(row.get("high"))
                item.low_price = _num(row.get("low"))
                item.close_price = _num(row.get("close"))
                item.pre_close = _num(row.get("pre_close"))
                item.change_pct = _num(row.get("pct_chg"))
                item.volume = _num(row.get("vol"))
                item.amount = _num(row.get("amount"))
                db.session.add(item)
                inserted += 1
            db.session.commit()
        refresh_indicators([stock.stock_code for stock in stocks])
        return {"success": True, "message": f"历史行情采集完成：{inserted}", "count": inserted, "source": "tushare"}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        ensure_demo_if_empty()
        return {"success": False, "message": f"Tushare 历史行情不可用，已保留现有/演示数据：{exc}", "source": "fallback"}


def collect_realtime() -> dict[str, Any]:
    try:
        import akshare as ak

        _wait("akshare")
        df = ak.stock_zh_a_spot_em()
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "message": f"备用实时行情采集失败：{exc}"}
    stocks = {row.stock_code: row for row in StockBasicInfo.query.all()}
    count = 0
    for row in df.to_dict("records"):
        code = str(row.get("代码") or "").zfill(6)
        if code not in stocks:
            continue
        quote = StockRealtime.query.filter_by(stock_code=code).first() or StockRealtime(stock_code=code)
        quote.stock_name = row.get("名称")
        quote.current_price = _num(row.get("最新价"))
        quote.change_pct = _num(row.get("涨跌幅"))
        quote.volume = _num(row.get("成交量"))
        quote.amount = _num(row.get("成交额"))
        quote.turnover_rate = _num(row.get("换手率"))
        quote.pe_ratio = _num(row.get("市盈率-动态"))
        quote.pb_ratio = _num(row.get("市净率"))
        quote.source = "akshare"
        quote.quote_time = datetime.utcnow()
        db.session.add(quote)
        count += 1
    db.session.commit()
    return {"success": True, "message": f"实时行情采集完成：{count}", "count": count}


def collect_financial(limit: int = 20) -> dict[str, Any]:
    pro = _tushare()
    if pro is None:
        return {"success": False, "message": "未配置 TUSHARE_TOKEN 或 TUSHARE_MCP_URL，财务数据采集跳过。"}
    try:
        stocks = StockBasicInfo.query.order_by(StockBasicInfo.stock_code.asc()).limit(limit).all()
        count = 0
        for stock in stocks:
            _wait("tushare")
            df = pro.income(ts_code=stock.ts_code or to_ts_code(stock.stock_code), fields="ts_code,end_date,n_income_attr_p,basic_eps,revenue")
            if df is None or df.empty:
                continue
            for row in df.head(4).to_dict("records"):
                end_date = datetime.strptime(str(row["end_date"]), "%Y%m%d").date()
                item = FinancialData.query.filter_by(stock_code=stock.stock_code, end_date=end_date).first() or FinancialData(
                    stock_code=stock.stock_code, end_date=end_date
                )
                item.n_income_attr_p = _num(row.get("n_income_attr_p"))
                item.eps = _num(row.get("basic_eps"))
                item.revenue = _num(row.get("revenue"))
                item.source = "tushare"
                db.session.add(item)
                count += 1
            db.session.commit()
        return {"success": True, "message": f"财务数据采集完成：{count}", "count": count, "source": "tushare"}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        return {"success": False, "message": f"Tushare 财务数据不可用，已保留现有数据：{exc}", "source": "fallback"}


def ensure_demo_if_empty() -> None:
    if StockHistory.query.count() == 0:
        seed_demo_data()


def _collect_basic_akshare() -> dict[str, Any]:
    try:
        import akshare as ak

        _wait("akshare")
        df = ak.stock_info_a_code_name()
        count = _upsert_basic_records(df.to_dict("records"), source="akshare")
        db.session.commit()
        return {"success": True, "message": f"AkShare 基础信息采集完成：{count}", "count": count, "source": "akshare"}
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        if StockBasicInfo.query.count() == 0:
            seed_demo_data()
        return {"success": False, "message": f"AkShare 备用基础信息也不可用，已保留现有/演示数据：{exc}", "source": "fallback"}


def _upsert_basic_records(records: list[dict[str, Any]], source: str) -> int:
    count = 0
    for row in records:
        code = str(row.get("symbol") or row.get("code") or row.get("代码") or "").zfill(6)
        if not code or code == "000000":
            continue
        stock = StockBasicInfo.query.filter_by(stock_code=code).first() or StockBasicInfo(stock_code=code)
        stock.ts_code = row.get("ts_code") or to_ts_code(code)
        stock.stock_name = row.get("name") or row.get("名称") or code
        stock.industry = row.get("industry") or row.get("行业") or stock.industry or "未分类"
        stock.exchange = "SZ" if code.startswith(("0", "3")) else "SH"
        stock.is_st = "ST" in stock.stock_name.upper()
        stock.is_active = True
        db.session.add(stock)
        count += 1
    return count


def _num(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
