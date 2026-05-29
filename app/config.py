from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def extract_tushare_token_from_mcp_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    values = parse_qs(parsed.query).get("token", [])
    return values[0].strip() if values else ""


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'stock168.sqlite3'}")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "change-me")
    TUSHARE_MCP_URL = os.getenv("TUSHARE_MCP_URL", "")
    TUSHARE_TOKEN = os.getenv("TUSHARE_TOKEN", "") or extract_tushare_token_from_mcp_url(TUSHARE_MCP_URL)
    DATA_PROVIDER_PRIMARY = os.getenv("DATA_PROVIDER_PRIMARY", "tushare")
    RATE_LIMIT_MIN_INTERVAL_MS = int(os.getenv("RATE_LIMIT_MIN_INTERVAL_MS", "1000"))
    COLLECT_BATCH_LIMIT = int(os.getenv("COLLECT_BATCH_LIMIT", "50"))

    REPORTS_DIR = os.getenv("REPORTS_DIR", str(BASE_DIR / "reports"))
    APP_TITLE = "A股报表中心"
    DISCLAIMER = "仅供统计分析，不构成投资建议。"
