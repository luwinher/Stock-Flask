from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.config import Config
from app.extensions import db
from app.models import ReportFile, StockHistory
from app.services.seed import seed_demo_data
from app.services.users import ensure_admin_user


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "test-secret"
    ADMIN_USERNAME = "tester"
    ADMIN_PASSWORD = "test-pass"
    WTF_CSRF_ENABLED = False


@pytest.fixture()
def app(tmp_path: Path):
    class RuntimeConfig(TestConfig):
        REPORTS_DIR = str(tmp_path / "reports")

    flask_app = create_app(RuntimeConfig)
    with flask_app.app_context():
        db.create_all()
        ensure_admin_user()
        seed_demo_data()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client):
    return client.post("/login", data={"username": "tester", "password": "test-pass"}, follow_redirects=False)


def test_seed_demo_data_creates_history(app):
    with app.app_context():
        assert StockHistory.query.count() > 0
        latest = StockHistory.query.order_by(StockHistory.trade_date.desc()).first()
        assert latest.ma5 is not None


def test_login_and_center_pages(client):
    response = login(client)
    assert response.status_code in {302, 303}
    assert client.get("/").status_code == 200
    assert client.get("/industry_flow_center").status_code == 200
    assert client.get("/self_stock_five_dim_center").status_code == 200


def test_center_api_and_scheduler_logs(client):
    login(client)
    response = client.get("/api/industry_flow/summary")
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    logs = client.get("/scheduler/logs?limit=20")
    assert logs.status_code == 200
    assert logs.get_json()["success"] is True


def test_generate_report(client, app):
    login(client)
    response = client.post("/api/trigger/industry_flow")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    with app.app_context():
        report = ReportFile.query.filter_by(report_type="industry_flow").first()
        assert report is not None
        assert Path(report.file_path).exists()
