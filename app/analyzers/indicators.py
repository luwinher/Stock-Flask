from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from statistics import mean, pstdev

from app.extensions import db
from app.models import StockHistory


def safe_div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def pct_change(current: float | None, base: float | None) -> float | None:
    value = safe_div((current or 0) - (base or 0), base)
    return value * 100 if value is not None else None


def moving_average(values: list[float | None], window: int) -> float | None:
    clean = [value for value in values[-window:] if value is not None]
    return mean(clean) if len(clean) == window else None


def rolling_min(values: list[float | None], window: int) -> float | None:
    clean = [value for value in values[-window:] if value is not None]
    return min(clean) if clean else None


def rolling_max(values: list[float | None], window: int) -> float | None:
    clean = [value for value in values[-window:] if value is not None]
    return max(clean) if clean else None


def ema(previous: float | None, value: float, span: int) -> float:
    alpha = 2 / (span + 1)
    return value if previous is None else alpha * value + (1 - alpha) * previous


def compute_macd(closes: list[float | None]) -> tuple[list[float | None], list[float | None], list[float | None]]:
    dif_values: list[float | None] = []
    dea_values: list[float | None] = []
    hist_values: list[float | None] = []
    ema12: float | None = None
    ema26: float | None = None
    dea: float | None = None

    for close in closes:
        if close is None:
            dif_values.append(None)
            dea_values.append(None)
            hist_values.append(None)
            continue
        ema12 = ema(ema12, close, 12)
        ema26 = ema(ema26, close, 26)
        dif = ema12 - ema26
        dea = ema(dea, dif, 9)
        dif_values.append(dif)
        dea_values.append(dea)
        hist_values.append((dif - dea) * 2)

    return dif_values, dea_values, hist_values


def compute_rsi(closes: list[float | None], window: int = 14) -> list[float | None]:
    result: list[float | None] = [None]
    gains: list[float] = []
    losses: list[float] = []
    for index in range(1, len(closes)):
        current = closes[index]
        previous = closes[index - 1]
        if current is None or previous is None:
            result.append(None)
            continue
        change = current - previous
        gains.append(max(change, 0))
        losses.append(abs(min(change, 0)))
        if len(gains) > window:
            gains.pop(0)
            losses.pop(0)
        if len(gains) < window:
            result.append(None)
            continue
        avg_loss = mean(losses)
        if avg_loss == 0:
            result.append(100)
        else:
            rs = mean(gains) / avg_loss
            result.append(100 - 100 / (1 + rs))
    return result


def compute_kdj(
    highs: list[float | None], lows: list[float | None], closes: list[float | None], window: int = 9
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    k_values: list[float | None] = []
    d_values: list[float | None] = []
    j_values: list[float | None] = []
    k: float | None = 50
    d: float | None = 50
    for index, close in enumerate(closes):
        start = max(0, index - window + 1)
        high_window = [value for value in highs[start : index + 1] if value is not None]
        low_window = [value for value in lows[start : index + 1] if value is not None]
        if close is None or len(high_window) < window or len(low_window) < window:
            k_values.append(None)
            d_values.append(None)
            j_values.append(None)
            continue
        highest = max(high_window)
        lowest = min(low_window)
        rsv = 50 if highest == lowest else (close - lowest) / (highest - lowest) * 100
        k = (2 / 3) * (k or 50) + (1 / 3) * rsv
        d = (2 / 3) * (d or 50) + (1 / 3) * k
        j = 3 * k - 2 * d
        k_values.append(k)
        d_values.append(d)
        j_values.append(j)
    return k_values, d_values, j_values


def compute_atr(highs: list[float | None], lows: list[float | None], closes: list[float | None], window: int = 14) -> list[float | None]:
    true_ranges: list[float | None] = []
    result: list[float | None] = []
    for index, high in enumerate(highs):
        low = lows[index]
        previous_close = closes[index - 1] if index > 0 else None
        if high is None or low is None:
            true_ranges.append(None)
            result.append(None)
            continue
        candidates = [high - low]
        if previous_close is not None:
            candidates.extend([abs(high - previous_close), abs(low - previous_close)])
        true_ranges.append(max(candidates))
        clean = [value for value in true_ranges[-window:] if value is not None]
        result.append(mean(clean) if len(clean) == window else None)
    return result


@dataclass(frozen=True)
class LatestHistory:
    stock_code: str
    trade_date: date
    close_price: float | None
    high_price: float | None
    low_price: float | None
    volume: float | None
    amount: float | None
    ma5: float | None
    ma10: float | None
    ma20: float | None
    ma60: float | None
    macd_dif: float | None
    macd_dea: float | None
    macd_hist: float | None
    rsi: float | None
    kdj_k: float | None
    kdj_d: float | None
    kdj_j: float | None
    bollinger_lower: float | None
    bollinger_mid: float | None
    bollinger_upper: float | None
    bollinger_width: float | None
    atr: float | None


def refresh_indicators(stock_codes: list[str] | None = None) -> int:
    query = db.session.query(StockHistory.stock_code).distinct()
    if stock_codes:
        query = query.filter(StockHistory.stock_code.in_(stock_codes))
    codes = [row[0] for row in query.all()]
    updated = 0

    for code in codes:
        rows = StockHistory.query.filter_by(stock_code=code).order_by(StockHistory.trade_date.asc()).all()
        closes = [row.close_price for row in rows]
        highs = [row.high_price for row in rows]
        lows = [row.low_price for row in rows]
        volumes = [row.volume for row in rows]
        dif_values, dea_values, hist_values = compute_macd(closes)
        rsi_values = compute_rsi(closes)
        k_values, d_values, j_values = compute_kdj(highs, lows, closes)
        atr_values = compute_atr(highs, lows, closes)

        for index, row in enumerate(rows):
            close_slice = closes[: index + 1]
            row.ma5 = moving_average(close_slice, 5)
            row.ma10 = moving_average(close_slice, 10)
            row.ma20 = moving_average(close_slice, 20)
            row.ma60 = moving_average(close_slice, 60)
            row.macd_dif = dif_values[index]
            row.macd_dea = dea_values[index]
            row.macd_hist = hist_values[index]
            row.rsi = rsi_values[index]
            row.kdj_k = k_values[index]
            row.kdj_d = d_values[index]
            row.kdj_j = j_values[index]
            row.atr = atr_values[index]
            mid = moving_average(close_slice, 20)
            recent = [value for value in close_slice[-20:] if value is not None]
            if mid is not None and len(recent) == 20:
                deviation = pstdev(recent)
                row.bollinger_mid = mid
                row.bollinger_upper = mid + 2 * deviation
                row.bollinger_lower = mid - 2 * deviation
                row.bollinger_width = (row.bollinger_upper - row.bollinger_lower) / mid * 100 if mid else None
            if row.amount is None and row.close_price is not None and row.volume is not None:
                row.amount = row.close_price * row.volume
            if index > 0 and row.close_price is not None and closes[index - 1]:
                row.change_pct = pct_change(row.close_price, closes[index - 1])
            updated += 1

    db.session.commit()
    return updated


def latest_history_by_stock(trade_date: date | None = None) -> dict[str, StockHistory]:
    rows = StockHistory.query.order_by(StockHistory.stock_code.asc(), StockHistory.trade_date.asc()).all()
    result: dict[str, StockHistory] = {}
    for row in rows:
        if trade_date is not None and row.trade_date > trade_date:
            continue
        result[row.stock_code] = row
    return result


def history_window(days: int = 60) -> dict[str, list[StockHistory]]:
    rows = StockHistory.query.order_by(StockHistory.stock_code.asc(), StockHistory.trade_date.asc()).all()
    grouped: dict[str, list[StockHistory]] = defaultdict(list)
    for row in rows:
        grouped[row.stock_code].append(row)
    return {code: values[-days:] for code, values in grouped.items()}
