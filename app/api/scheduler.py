from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import ScheduledTask, SchedulerLog
from app.services.auth import login_required
from app.services.scheduler_service import execute_task, remove_task_job, schedule_task, scheduler_status
from app.services.serialization import row_to_json

bp = Blueprint("scheduler_api", __name__, url_prefix="/scheduler")


@bp.get("/tasks")
@login_required
def list_tasks():
    tasks = ScheduledTask.query.order_by(ScheduledTask.updated_at.desc()).all()
    data = {**scheduler_status(), "tasks": [_task_json(task) for task in tasks]}
    return jsonify({"success": True, "data": data})


@bp.post("/tasks")
@login_required
def create_task():
    payload = request.get_json(silent=True) or request.form.to_dict()
    task = ScheduledTask()
    _apply_task_payload(task, payload)
    db.session.add(task)
    db.session.commit()
    if task.enabled:
        schedule_task(task)
    return jsonify({"success": True, "data": _task_json(task)})


@bp.put("/tasks/<int:task_id>")
@login_required
def update_task(task_id: int):
    task = db.session.get(ScheduledTask, task_id)
    if not task:
        return jsonify({"success": False, "message": "任务不存在", "data": None}), 404
    payload = request.get_json(silent=True) or request.form.to_dict()
    _apply_task_payload(task, payload)
    db.session.commit()
    remove_task_job(task.id)
    if task.enabled:
        schedule_task(task)
    return jsonify({"success": True, "data": _task_json(task)})


@bp.delete("/tasks/<int:task_id>")
@login_required
def delete_task(task_id: int):
    task = db.session.get(ScheduledTask, task_id)
    if not task:
        return jsonify({"success": False, "message": "任务不存在", "data": None}), 404
    remove_task_job(task.id)
    db.session.delete(task)
    db.session.commit()
    return jsonify({"success": True, "data": None})


@bp.post("/tasks/<int:task_id>/toggle")
@login_required
def toggle_task(task_id: int):
    task = db.session.get(ScheduledTask, task_id)
    if not task:
        return jsonify({"success": False, "message": "任务不存在", "data": None}), 404
    task.enabled = not task.enabled
    remove_task_job(task.id)
    if task.enabled:
        schedule_task(task)
    else:
        task.is_scheduled = False
        task.next_run_time = None
        db.session.commit()
    return jsonify({"success": True, "data": _task_json(task)})


@bp.post("/tasks/<int:task_id>/run")
@login_required
def run_task_now(task_id: int):
    task = db.session.get(ScheduledTask, task_id)
    if not task:
        return jsonify({"success": False, "message": "任务不存在", "data": None}), 404
    execute_task(task.id)
    db.session.refresh(task)
    return jsonify({"success": True, "data": _task_json(task)})


@bp.get("/logs")
@login_required
def logs():
    limit = min(200, max(1, int(request.args.get("limit", "20"))))
    rows = SchedulerLog.query.order_by(SchedulerLog.started_at.desc()).limit(limit).all()
    return jsonify({"success": True, "data": [_log_json(row) for row in rows]})


def _apply_task_payload(task: ScheduledTask, payload: dict[str, Any]) -> None:
    task.name = str(payload.get("name") or task.name or "未命名任务")
    task.description = payload.get("description") or task.description
    task.report_type = str(payload.get("report_type") or task.report_type or "industry_flow")
    task.frequency_type = str(payload.get("frequency_type") or task.frequency_type or "daily")
    task.minute_interval = _int_or_none(payload.get("minute_interval"))
    task.hour_at = _int_or_none(payload.get("hour_at"))
    task.minute_at = _int_or_none(payload.get("minute_at"))
    task.run_datetime = _datetime_or_none(payload.get("run_datetime"))
    if "enabled" in payload:
        task.enabled = str(payload.get("enabled")).lower() in {"1", "true", "yes", "on"}


def _task_json(task: ScheduledTask) -> dict[str, Any]:
    return row_to_json(
        {
            "id": task.id,
            "name": task.name,
            "description": task.description,
            "report_type": task.report_type,
            "frequency_type": task.frequency_type,
            "minute_interval": task.minute_interval,
            "hour_at": task.hour_at,
            "minute_at": task.minute_at,
            "run_datetime": task.run_datetime,
            "enabled": task.enabled,
            "is_running": task.is_running,
            "is_scheduled": task.is_scheduled,
            "next_run_time": task.next_run_time,
            "last_run_time": task.last_run_time,
            "last_run_status": task.last_run_status,
            "total_runs": task.total_runs,
            "successful_runs": task.successful_runs,
            "failed_runs": task.failed_runs,
            "total_duration": task.total_duration,
            "updated_time": task.updated_at,
            "status": "运行中" if task.is_running else ("已启用" if task.enabled else "已禁用"),
        }
    )


def _log_json(row: SchedulerLog) -> dict[str, Any]:
    return row_to_json(
        {
            "id": row.id,
            "task_id": row.task_id,
            "report_type": row.report_type,
            "status": row.status,
            "started_at": row.started_at,
            "finished_at": row.finished_at,
            "duration": row.duration,
            "message": row.message,
        }
    )


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _datetime_or_none(value: Any) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None
