from __future__ import annotations

from datetime import datetime

from flask import current_app

from app.extensions import db
from app.models import User


def ensure_admin_user() -> User:
    username = current_app.config["ADMIN_USERNAME"]
    password = current_app.config["ADMIN_PASSWORD"]
    user = User.query.filter_by(username=username).first()
    if user:
        return user

    user = User(username=username, role="admin", is_active=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def authenticate_user(username: str, password: str) -> User | None:
    user = User.query.filter_by(username=username.strip()).first()
    if not user or not user.is_active or not user.check_password(password):
        return None
    user.last_login_at = datetime.utcnow()
    db.session.commit()
    return user
