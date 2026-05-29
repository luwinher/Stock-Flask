from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from flask import Blueprint, Response, jsonify, request

from app.analyzers.building import building_alert_result, industry_top5_building_result
from app.analyzers.market import available_dates, industry_flow_result, industry_ma_drop_result
from app.analyzers.portfolio import uptrend_exit_result
from app.services.auth import login_required
from app.services.pagination import paginate_rows
from app.services.report_runner import run_report
from app.services.serialization import json_value, row_to_json

bp = Blueprint("centers_api", __name__, url_prefix="/api")


MODULES = {
    "industry_flow": {"result": industry_flow_result, "primary": "industries", "report_type": "industry_flow"},
    "industry_ma_drop": {"result": industry_ma_drop_result, "primary": "stocks", "report_type": "industry_ma_drop"},
    "building_alert": {"result": building_alert_result, "primary": "stocks", "report_type": "building_alert"},
    "industry_top5_building": {"result": industry_top5_building_result, "primary": "stocks", "report_type": "industry_top5_building"},
    "uptrend_exit": {"result": lambda _date=None: uptrend_exit_result(), "primary": "stocks", "report_type": "uptrend_exit"},
}


@bp.get("/<module>/summary")
@login_required
def summary(module: str):
    config = _module_config(module)
    result = config["result"](_parse_date(request.args.get("date")))
    return jsonify({"success": True, "data": _jsonify(result.get("summary", {}))})


@bp.get("/<module>/dates")
@login_required
def dates(module: str):
    _module_config(module)
    return jsonify({"success": True, "data": available_dates()})


@bp.get("/<module>/data")
@login_required
def data(module: str):
    config = _module_config(module)
    result = config["result"](_parse_date(request.args.get("date")))
    primary = str(config["primary"])
    rows = list(result.get(primary) or result.get("rows") or [])
    rows = _filter_rows(rows)
    rows = _sort_rows(rows)
    page_rows, pagination = paginate_rows(rows, int(request.args.get("page", "1")), int(request.args.get("page_size") or request.args.get("per_page") or 20))
    payload = {
        "summary": _jsonify(result.get("summary", {})),
        "pagination": pagination,
        primary: [_jsonify(row) for row in page_rows],
    }
    if primary != "stocks":
        payload["stocks"] = [_jsonify(row) for row in (result.get("stocks") or [])[:200]]
    if primary != "industries":
        payload["industries"] = [_jsonify(row) for row in (result.get("industries") or [])[:50]]
    return jsonify({"success": True, "data": payload})


@bp.get("/<module>/export/<fmt>")
@login_required
def export(module: str, fmt: str):
    if fmt != "csv":
        return jsonify({"success": False, "message": "第一版仅支持 csv 导出", "data": None}), 400
    config = _module_config(module)
    result = config["result"](_parse_date(request.args.get("date")))
    rows = _sort_rows(_filter_rows(list(result.get(str(config["primary"])) or result.get("rows") or [])))
    text = io.StringIO()
    if rows:
        writer = csv.DictWriter(text, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json_value(value) for key, value in row.items()})
    return Response(
        text.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={module}.csv"},
    )


@bp.post("/<module>/generate")
@login_required
def generate(module: str):
    config = _module_config(module)
    return jsonify(run_report(str(config["report_type"])))


def _module_config(module: str) -> dict[str, Any]:
    config = MODULES.get(module)
    if not config:
        raise ValueError(f"未知模块：{module}")
    return config


def _parse_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _filter_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keyword = (request.args.get("keyword") or "").strip().lower()
    industry = (request.args.get("industry") or "").strip()
    level = (request.args.get("level") or "").strip()
    action = (request.args.get("action") or "").strip()
    score_min = request.args.get("score_min")
    result = rows
    if keyword:
        result = [row for row in result if keyword in " ".join(str(value).lower() for value in row.values())]
    if industry:
        result = [row for row in result if str(row.get("industry", "")) == industry]
    if level:
        result = [row for row in result if str(row.get("level", "")) == level or str(row.get("risk_level", "")) == level]
    if action:
        result = [row for row in result if str(row.get("action", "")) == action]
    if score_min:
        try:
            threshold = float(score_min)
            result = [row for row in result if float(row.get("total_score") or row.get("score") or 0) >= threshold]
        except ValueError:
            pass
    return result


def _sort_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sort_by = request.args.get("sort_by")
    reverse = (request.args.get("sort_order") or "desc").lower() != "asc"
    if not sort_by:
        return rows
    return sorted(rows, key=lambda row: (row.get(sort_by) is None, row.get(sort_by)), reverse=reverse)


def _jsonify(value: Any) -> Any:
    if isinstance(value, dict):
        return row_to_json(value)
    if isinstance(value, list):
        return [_jsonify(item) for item in value]
    return json_value(value)
