from __future__ import annotations

from pathlib import Path

from flask import Blueprint, abort, current_app, render_template, send_file
from werkzeug.utils import safe_join

from app.models import ReportFile, ScheduledTask, StockBasicInfo, StockHistory, StockRealtime
from app.services.auth import login_required
from app.services.report_registry import CENTER_REPORTS, REPORTS

bp = Blueprint("pages", __name__)


@bp.route("/")
@login_required
def index():
    latest_reports = ReportFile.query.order_by(ReportFile.generated_at.desc()).limit(80).all()
    tasks = ScheduledTask.query.order_by(ScheduledTask.updated_at.desc()).limit(20).all()
    stats = {
        "stock_basic": StockBasicInfo.query.count(),
        "stock_history": StockHistory.query.count(),
        "stock_realtime": StockRealtime.query.count(),
        "reports": ReportFile.query.count(),
    }
    return render_template("index.html", reports=latest_reports, tasks=tasks, stats=stats, report_defs=REPORTS, center_reports=CENTER_REPORTS)


@bp.route("/view/<path:filename>")
@login_required
def view_report(filename: str):
    reports_dir = current_app.config["REPORTS_DIR"]
    safe_path = safe_join(reports_dir, filename)
    if not safe_path or not Path(safe_path).resolve().is_file() or Path(safe_path).suffix.lower() != ".html":
        abort(404)
    return send_file(safe_path)


@bp.route("/industry_flow_center")
@login_required
def industry_flow_center():
    return render_template("center.html", module="industry_flow", title="行业资金流向分析中心", primary_table="industries")


@bp.route("/industry_ma_drop_center")
@login_required
def industry_ma_drop_center():
    return render_template("center.html", module="industry_ma_drop", title="行业均线跌破检测中心", primary_table="stocks")


@bp.route("/building_alert_center")
@login_required
def building_alert_center():
    return render_template("center.html", module="building_alert", title="建仓信号分析中心", primary_table="stocks")


@bp.route("/industry_top5_building_center")
@login_required
def industry_top5_building_center():
    return render_template("center.html", module="industry_top5_building", title="行业 TOP5 建仓中心", primary_table="stocks")


@bp.route("/self_stock_five_dim_center")
@login_required
def self_stock_five_dim_center():
    return render_template("placeholder_center.html", title="持仓/自选股五维中心", message="第一版提供规则评分报表，AI 综合决策接口已预留。")


@bp.route("/uptrend_exit_center")
@login_required
def uptrend_exit_center():
    return render_template("center.html", module="uptrend_exit", title="上涨通道清仓中心", primary_table="stocks")


@bp.route("/admin")
@login_required
def admin():
    return render_template("admin.html", report_defs=REPORTS)
