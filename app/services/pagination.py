from __future__ import annotations

from math import ceil
from typing import Any


def paginate_rows(rows: list[dict[str, Any]], page: int = 1, page_size: int = 20) -> tuple[list[dict[str, Any]], dict[str, int]]:
    page = max(1, int(page or 1))
    page_size = min(200, max(1, int(page_size or 20)))
    total = len(rows)
    pages = max(1, ceil(total / page_size)) if total else 1
    start = (page - 1) * page_size
    return rows[start : start + page_size], {"page": page, "page_size": page_size, "total": total, "pages": pages}
