from __future__ import annotations

from datetime import datetime
from time import perf_counter

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from flask import Flask
from sqlalchemy.exc import OperationalError

from app.extensions import db
from app.models import ScheduledTask
from app.services.report_runner import run_report

scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
_app: Flask | None = None


def init_scheduler(app: Flask) -> None:
    global _app
    _app = app
    if not scheduler.running:
        scheduler.start(paused=False)
    with app.app_context():
        try:
            sync_enabled_tasks()
        except OperationalError:
            db.session.rollback()


def sync_enabled_tasks() -> None:
    for job in scheduler.get_jobs():
        if job.id.startswith("task-"):
            scheduler.remove_job(job.id)
    try:
        tasks = ScheduledTask.query.filter_by(enabled=True).all()
    except OperationalError:
        db.session.rollback()
        return
    for task in tasks:
        schedule_task(task)


def schedule_task(task: ScheduledTask) -> None:
    trigger = build_trigger(task)
    if not trigger:
        task.is_scheduled = False
        task.next_run_time = None
        db.session.commit()
        return
    scheduler.add_job(execute_task, trigger=trigger, args=[task.id], id=f"task-{task.id}", replace_existing=True, max_instances=1)
    job = scheduler.get_job(f"task-{task.id}")
    task.is_scheduled = True
    task.next_run_time = job.next_run_time.replace(tzinfo=None) if job and job.next_run_time else None
    db.session.commit()


def build_trigger(task: ScheduledTask):
    if task.frequency_type == "minute":
        return IntervalTrigger(minutes=max(1, task.minute_interval or 1))
    if task.frequency_type == "hour":
        return CronTrigger(minute=task.minute_at if task.minute_at is not None else 0)
    if task.frequency_type == "daily":
        return CronTrigger(hour=task.hour_at if task.hour_at is not None else 18, minute=task.minute_at if task.minute_at is not None else 0)
    if task.frequency_type == "once" and task.run_datetime:
        return DateTrigger(run_date=task.run_datetime)
    return None


def execute_task(task_id: int) -> None:
    if _app is None:
        return
    with _app.app_context():
        task = db.session.get(ScheduledTask, task_id)
        if not task:
            return
        task.is_running = True
        task.total_runs += 1
        task.last_run_time = datetime.utcnow()
        db.session.commit()
        started = perf_counter()
        result = run_report(task.report_type, task_id=task.id)
        duration = perf_counter() - started
        task.is_running = False
        task.total_duration += duration
        task.last_run_status = "success" if result["success"] else "failed"
        if result["success"]:
            task.successful_runs += 1
        else:
            task.failed_runs += 1
        job = scheduler.get_job(f"task-{task.id}")
        task.next_run_time = job.next_run_time.replace(tzinfo=None) if job and job.next_run_time else None
        db.session.commit()


def remove_task_job(task_id: int) -> None:
    job_id = f"task-{task_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)


def scheduler_status() -> dict[str, object]:
    return {"scheduler_running": scheduler.running, "running_count": len([job for job in scheduler.get_jobs()])}
