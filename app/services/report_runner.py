from __future__ import annotations

import traceback
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

from flask import current_app, render_template

from app.extensions import db
from app.models import ReportFile, SchedulerLog
from app.services.report_registry import CENTER_REPORTS, get_report_spec
from app.services.serialization import row_to_json

_running: set[str] = set()
_lock = Lock()


def normalize_result(result: dict[str, Any]) -> dict[str, Any]:
    if "rows" not in result:
        if "stocks" in result:
            result["rows"] = result["stocks"]
        elif "industries" in result:
            result["rows"] = result["industries"]
        else:
            result["rows"] = []
    if "columns" not in result:
        rows = result.get("rows") or []
        result["columns"] = list(rows[0].keys()) if rows else []
    if "summary" not in result:
        result["summary"] = {"total": len(result.get("rows") or [])}
    return result


def run_report(report_type: str, task_id: int | None = None) -> dict[str, Any]:
    spec = get_report_spec(report_type)
    if not spec:
        return {"success": False, "message": f"未知报表类型：{report_type}", "data": None}

    with _lock:
        if report_type in _running:
            return {"success": False, "message": f"{spec.title} 正在生成中，请稍后再试", "data": None}
        _running.add(report_type)

    started_at = datetime.utcnow()
    log = SchedulerLog(task_id=task_id, report_type=report_type, status="running", started_at=started_at, message="开始生成")
    db.session.add(log)
    db.session.commit()

    try:
        result = normalize_result(spec.analyzer())
        generated_at = datetime.utcnow()
        filename = f"{spec.filename_prefix}_{generated_at.strftime('%Y%m%d_%H%M%S')}.html"
        reports_dir = Path(current_app.config["REPORTS_DIR"])
        reports_dir.mkdir(parents=True, exist_ok=True)
        file_path = reports_dir / filename
        html = render_template("reports/generic.html", spec=spec, result=result, generated_at=generated_at)
        file_path.write_text(html, encoding="utf-8")

        trade_date = result.get("trade_date") or result.get("summary", {}).get("trade_date") or result.get("summary", {}).get("report_date")
        summary_json = result.get("summary") or {}
        if isinstance(summary_json, dict):
            summary_json = row_to_json(summary_json)
        report = ReportFile(
            report_type=report_type,
            center=spec.center,
            title=spec.title,
            filename=filename,
            file_path=str(file_path),
            trade_date=trade_date if hasattr(trade_date, "year") else None,
            generated_at=generated_at,
            status="success",
            summary_json=summary_json,
        )
        db.session.add(report)
        log.status = "success"
        log.finished_at = generated_at
        log.duration = (generated_at - started_at).total_seconds()
        log.message = f"生成成功：{filename}"
        db.session.commit()
        return {"success": True, "message": "报表生成成功", "data": {"filename": filename, "url": f"/view/{filename}", "report_id": report.id}}
    except Exception as exc:  # noqa: BLE001
        finished_at = datetime.utcnow()
        db.session.rollback()
        log.status = "failed"
        log.finished_at = finished_at
        log.duration = (finished_at - started_at).total_seconds()
        log.message = str(exc)
        log.error_stack = traceback.format_exc()
        db.session.add(log)
        db.session.commit()
        return {"success": False, "message": f"报表生成失败：{exc}", "data": {"log_id": log.id}}
    finally:
        with _lock:
            _running.discard(report_type)


def run_center(center: str) -> dict[str, Any]:
    report_types = CENTER_REPORTS.get(center)
    if not report_types:
        return {"success": False, "message": f"未知中心：{center}", "data": None}
    results = [run_report(report_type) for report_type in report_types]
    ok = all(item["success"] for item in results)
    return {"success": ok, "message": "中心报表生成完成" if ok else "部分报表生成失败", "data": results}
