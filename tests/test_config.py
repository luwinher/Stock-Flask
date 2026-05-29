from __future__ import annotations

from app.config import extract_tushare_token_from_mcp_url


def test_extract_tushare_token_from_mcp_url():
    assert extract_tushare_token_from_mcp_url("https://api.tushare.pro/mcp/?token=abc123") == "abc123"
    assert extract_tushare_token_from_mcp_url("https://api.tushare.pro/mcp/") == ""
