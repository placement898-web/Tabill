from functools import wraps
import bcrypt
from flask import jsonify, redirect, request, session, url_for
from db import get_default_teacher_user


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plain-text password against its stored bcrypt hash."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def current_user():
    """
    Return the authenticated Admin user when logged in as admin,
    or the open Teacher portal user when accessing without login.
    """
    if session.get("role") == "admin" and session.get("user_id"):
        return {
            "id": session["user_id"],
            "username": session.get("username"),
            "full_name": session.get("full_name"),
            "role": "admin",
            "email": session.get("email"),
            "is_authenticated_admin": True,
        }
    teacher = get_default_teacher_user()
    if teacher:
        return {
            "id": teacher["id"],
            "username": teacher["username"],
            "full_name": teacher["full_name"],
            "role": "teacher",
            "email": teacher["email"],
            "is_authenticated_admin": False,
        }
    return None


def login_required(role=None):
    """
    Decorator protecting Admin-only routes; Teacher portal routes remain directly accessible
    without requiring login.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            is_api = request.path.startswith("/api/")
            if role == "admin":
                if not user or not user.get("is_authenticated_admin"):
                    if is_api:
                        return jsonify({"error": "Admin authentication required"}), 401
                    return redirect(url_for("admin_login_page"))
            elif not user:
                if is_api:
                    return jsonify({"error": "Portal user unavailable"}), 500
                return redirect(url_for("dashboard_page"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator
