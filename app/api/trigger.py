from __future__ import annotations

from flask import Blueprint, jsonify

from app.collectors.data_service import collect_basic, collect_financial, collect_history, collect_realtime
from app.services.auth import login_required
from app.services.report_runner import run_center, run_report

bp = Blueprint("trigger_api", __name__, url_prefix="/api")


@bp.post("/trigger/<report_type>")
@login_required
def trigger(report_type: str):
    return jsonify(run_report(report_type))


@bp.post("/center-trigger/<center>")
@login_required
def center_trigger(center: str):
    return jsonify(run_center(center))


@bp.post("/collect/basic")
@login_required
def collect_basic_api():
    return jsonify(collect_basic())


@bp.post("/collect/history")
@login_required
def collect_history_api():
    return jsonify(collect_history())


@bp.post("/collect/realtime")
@login_required
def collect_realtime_api():
    return jsonify(collect_realtime())


@bp.post("/collect/financial")
@login_required
def collect_financial_api():
    return jsonify(collect_financial())
