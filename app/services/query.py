from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import request

from app.analyzers.building import building_alert_result, industry_top5_building_result
from app.analyzers.market import available_dates, industry_flow_result, industry_ma_drop_result
from app.analyzers.portfolio import uptrend_exit_result
from app.services.serialization import row_to_json

CENTER_LOADERS = {
    "industry_flow": industry_flow_result,
    "industry_ma_drop": industry_ma_drop_result,
    "building_alert": building_alert_result,
    "industry_top5_building": industry_top5_building_result,
    "uptrend_exit": uptrend_exit_result,
}


def parse_date_arg() -> Any:
    value = request.args.get("date")
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def load_center_payload(module: str) -> dict[str, Any]:
    loader = CENTER_LOADERS[module]
    return loader(parse_date_arg())


def filter_sort_paginate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    keyword = (request.args.get("keyword") or "").strip().lower()
    industry = (request.args.get("industry") or "").strip()
    level = (request.args.get("level") or "").strip()
    action = (request.args.get("action") or "").strip()
    score_min = request.args.get("score_min", type=float)
    if keyword:
        rows = [
            row
            for row in rows
            if keyword in str(row.get("stock_code", "")).lower()
            or keyword in str(row.get("stock_name", "")).lower()
            or keyword in str(row.get("industry", "")).lower()
        ]
    if industry:
        rows = [row for row in rows if str(row.get("industry", "")) == industry]
    if level:
        rows = [row for row in rows if str(row.get("level", "")) == level or str(row.get("risk_level", "")) == level]
    if action:
        rows = [row for row in rows if str(row.get("action", "")) == action]
    if score_min is not None:
        rows = [row for row in rows if float(row.get("total_score") or row.get("score") or 0) >= score_min]

    sort_by = request.args.get("sort_by") or "total_score"
    sort_order = request.args.get("sort_order") or "desc"
    if rows and sort_by in rows[0]:
        rows.sort(key=lambda item: _sort_key(item.get(sort_by)), reverse=sort_order != "asc")
    page = max(1, request.args.get("page", default=1, type=int))
    page_size = max(1, min(200, request.args.get("page_size", request.args.get("per_page", 20), type=int)))
    total = len(rows)
    start = (page - 1) * page_size
    paged = rows[start : start + page_size]
    return {
        "rows": [row_to_json(row) for row in paged],
        "all_rows": [row_to_json(row) for row in rows],
        "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size},
    }


def center_dates() -> list[str]:
    return available_dates()


def _sort_key(value: Any) -> tuple[int, Any]:
    if value is None:
        return (1, "")
    return (0, value)
