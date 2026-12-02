import hmac
import secrets
from functools import wraps

from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash

from db import get_db
from errors import error_response
from serializers import serialize_user

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def ensure_csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def get_current_user():
    if hasattr(g, "current_user"):
        return g.current_user

    user_id = session.get("user_id")
    if not user_id:
        return None

    with get_db().cursor() as cur:
        cur.execute(
            """
            SELECT id, email, full_name, role
            FROM users
            WHERE id = %s AND active = TRUE
            """,
            (user_id,),
        )
        user = cur.fetchone()

    g.current_user = user
    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return error_response(
                "unauthorized",
                "Debes iniciar sesión para realizar esta acción.",
                401,
            )
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                return error_response(
                    "unauthorized",
                    "Debes iniciar sesión para realizar esta acción.",
                    401,
                )
            if user["role"] not in roles:
                return error_response(
                    "forbidden",
                    "No tienes permiso para realizar esta acción.",
                    403,
                )
            return view(*args, **kwargs)

        return wrapped

    return decorator


def csrf_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        expected = session.get("csrf_token")
        provided = request.headers.get("X-CSRFToken", "")
        if (
            not expected
            or not provided
            or not hmac.compare_digest(expected, provided)
        ):
            return error_response(
                "csrf_failed",
                "Token CSRF ausente o inválido.",
                403,
            )
        return view(*args, **kwargs)

    return wrapped


@bp.get("/csrf")
def csrf():
    return jsonify(csrf_token=ensure_csrf_token())


@bp.post("/login")
@csrf_required
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "validation_error",
            "El cuerpo debe ser un objeto JSON.",
            400,
        )

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not email.strip():
        return error_response(
            "validation_error",
            "El correo es obligatorio.",
            400,
            {"fields": {"email": "Campo requerido."}},
        )
    if not isinstance(password, str) or not password:
        return error_response(
            "validation_error",
            "La contraseña es obligatoria.",
            400,
            {"fields": {"password": "Campo requerido."}},
        )

    email = email.strip().lower()
    with get_db().cursor() as cur:
        cur.execute(
            """
            SELECT id, email, full_name, role, password_hash
            FROM users
            WHERE lower(email) = lower(%s) AND active = TRUE
            """,
            (email,),
        )
        user = cur.fetchone()

    if user is None or not check_password_hash(user["password_hash"], password):
        return error_response(
            "invalid_credentials",
            "Correo o contraseña inválidos.",
            401,
        )

    session.clear()
    session["user_id"] = user["id"]
    token = ensure_csrf_token()

    return jsonify(user=serialize_user(user), csrf_token=token)


@bp.post("/logout")
@login_required
@csrf_required
def logout():
    session.clear()
    return "", 204


@bp.get("/me")
@login_required
def me():
    user = get_current_user()
    return jsonify(user=serialize_user(user), csrf_token=ensure_csrf_token())
