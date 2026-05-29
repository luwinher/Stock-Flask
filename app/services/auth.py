from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar

from flask import jsonify, redirect, request, session, url_for

F = TypeVar("F", bound=Callable[..., Any])


def current_user_id() -> int | None:
    user_id = session.get("user_id")
    return int(user_id) if isinstance(user_id, int) or str(user_id).isdigit() else None


def login_required(func: F) -> F:
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if current_user_id() is None:
            if request.path.startswith("/api/") or request.path.startswith("/scheduler/"):
                return jsonify({"success": False, "message": "请先登录", "data": None}), 401
            return redirect(url_for("auth.login", next=request.full_path))
        return func(*args, **kwargs)

    return wrapper  # type: ignore[return-value]
