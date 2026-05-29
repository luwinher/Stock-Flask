from __future__ import annotations

from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), default="admin", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class StockBasicInfo(TimestampMixin, db.Model):
    __tablename__ = "stock_basic_info"

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    ts_code = db.Column(db.String(20), index=True)
    stock_name = db.Column(db.String(80), nullable=False)
    exchange = db.Column(db.String(20))
    industry = db.Column(db.String(80), index=True)
    list_date = db.Column(db.Date)
    is_st = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class StockHistory(TimestampMixin, db.Model):
    __tablename__ = "stock_history"
    __table_args__ = (db.UniqueConstraint("stock_code", "trade_date", name="uq_stock_history_code_date"),)

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), nullable=False, index=True)
    trade_date = db.Column(db.Date, nullable=False, index=True)
    open_price = db.Column(db.Float)
    high_price = db.Column(db.Float)
    low_price = db.Column(db.Float)
    close_price = db.Column(db.Float)
    pre_close = db.Column(db.Float)
    change_pct = db.Column(db.Float)
    volume = db.Column(db.Float)
    amount = db.Column(db.Float)
    ma5 = db.Column(db.Float)
    ma10 = db.Column(db.Float)
    ma20 = db.Column(db.Float)
    ma60 = db.Column(db.Float)
    macd_dif = db.Column(db.Float)
    macd_dea = db.Column(db.Float)
    macd_hist = db.Column(db.Float)
    rsi = db.Column(db.Float)
    kdj_k = db.Column(db.Float)
    kdj_d = db.Column(db.Float)
    kdj_j = db.Column(db.Float)
    bollinger_upper = db.Column(db.Float)
    bollinger_mid = db.Column(db.Float)
    bollinger_lower = db.Column(db.Float)
    bollinger_width = db.Column(db.Float)
    atr = db.Column(db.Float)


class StockRealtime(TimestampMixin, db.Model):
    __tablename__ = "stock_realtime"

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    stock_name = db.Column(db.String(80))
    current_price = db.Column(db.Float)
    change_pct = db.Column(db.Float)
    volume = db.Column(db.Float)
    amount = db.Column(db.Float)
    turnover_rate = db.Column(db.Float)
    pe_ratio = db.Column(db.Float)
    pb_ratio = db.Column(db.Float)
    source = db.Column(db.String(40))
    quote_time = db.Column(db.DateTime)


class FinancialData(TimestampMixin, db.Model):
    __tablename__ = "financial_data"
    __table_args__ = (db.UniqueConstraint("stock_code", "end_date", name="uq_financial_code_period"),)

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), nullable=False, index=True)
    end_date = db.Column(db.Date, nullable=False, index=True)
    n_income_attr_p = db.Column(db.Float)
    eps = db.Column(db.Float)
    revenue = db.Column(db.Float)
    source = db.Column(db.String(40))


class FocusStock(TimestampMixin, db.Model):
    __tablename__ = "focus_stock_config"

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    stock_name = db.Column(db.String(80))
    group_name = db.Column(db.String(80), default="自选")
    industry = db.Column(db.String(80))
    enabled = db.Column(db.Boolean, default=True, nullable=False)
    note = db.Column(db.Text)


class PortfolioHolding(TimestampMixin, db.Model):
    __tablename__ = "portfolio_holdings"

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    stock_name = db.Column(db.String(80))
    quantity = db.Column(db.Float, default=0)
    cost_price = db.Column(db.Float, default=0)
    latest_buy_price = db.Column(db.Float)
    position_date = db.Column(db.Date)
    enabled = db.Column(db.Boolean, default=True, nullable=False)


class PortfolioCapitalFlow(TimestampMixin, db.Model):
    __tablename__ = "portfolio_capital_flow"

    id = db.Column(db.Integer, primary_key=True)
    stock_code = db.Column(db.String(20), nullable=False, index=True)
    action = db.Column(db.String(40), nullable=False)
    quantity = db.Column(db.Float)
    price = db.Column(db.Float)
    amount = db.Column(db.Float)
    trade_time = db.Column(db.DateTime)


class ReportFile(TimestampMixin, db.Model):
    __tablename__ = "report_files"

    id = db.Column(db.Integer, primary_key=True)
    report_type = db.Column(db.String(80), nullable=False, index=True)
    center = db.Column(db.String(40), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    filename = db.Column(db.String(255), unique=True, nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    trade_date = db.Column(db.Date, index=True)
    generated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    status = db.Column(db.String(40), default="success", nullable=False)
    summary_json = db.Column(db.JSON)


class ScheduledTask(TimestampMixin, db.Model):
    __tablename__ = "scheduled_tasks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text)
    report_type = db.Column(db.String(80), nullable=False)
    frequency_type = db.Column(db.String(40), default="daily", nullable=False)
    minute_interval = db.Column(db.Integer)
    hour_at = db.Column(db.Integer)
    minute_at = db.Column(db.Integer)
    run_datetime = db.Column(db.DateTime)
    enabled = db.Column(db.Boolean, default=False, nullable=False)
    is_running = db.Column(db.Boolean, default=False, nullable=False)
    is_scheduled = db.Column(db.Boolean, default=False, nullable=False)
    last_run_time = db.Column(db.DateTime)
    last_run_status = db.Column(db.String(40))
    next_run_time = db.Column(db.DateTime)
    total_runs = db.Column(db.Integer, default=0, nullable=False)
    successful_runs = db.Column(db.Integer, default=0, nullable=False)
    failed_runs = db.Column(db.Integer, default=0, nullable=False)
    total_duration = db.Column(db.Float, default=0, nullable=False)


class SchedulerLog(TimestampMixin, db.Model):
    __tablename__ = "scheduler_logs"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("scheduled_tasks.id"), nullable=True)
    report_type = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(40), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    finished_at = db.Column(db.DateTime)
    duration = db.Column(db.Float)
    message = db.Column(db.Text)
    error_stack = db.Column(db.Text)
