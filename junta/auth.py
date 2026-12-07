"""Autenticación: login, sesión, permisos y CSRF."""
from functools import wraps

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

bp = Blueprint("auth", __name__)


@bp.before_app_request
def cargar_usuario():
    uid = session.get("uid")
    g.usuario = None
    if uid is not None:
        g.usuario = db.query(
            "SELECT * FROM usuarios WHERE id = ? AND activo = 1", (uid,), one=True
        )
        if g.usuario is None:
            session.clear()
    if "_csrf" not in session:
        import secrets

        session["_csrf"] = secrets.token_hex(16)
    g.csrf_token = session["_csrf"]


@bp.before_app_request
def validar_csrf():
    if request.method == "POST":
        token = request.form.get("_csrf", "")
        if not token or token != session.get("_csrf"):
            return render_template(
                "error.html", mensaje="Sesión caducada. Vuelve a intentarlo."
            ), 400
    return None


def csrf_token():
    return g.get("csrf_token", "")


def login_requerido(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_requerido(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login", next=request.path))
        if g.usuario["rol"] != "admin":
            return render_template(
                "error.html", mensaje="Necesitas permisos de administración."
            ), 403
        return view(*args, **kwargs)

    return wrapped


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.usuario is not None:
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        usuario = db.query(
            "SELECT * FROM usuarios WHERE username = ? AND activo = 1",
            (username,),
            one=True,
        )
        if usuario is None or not check_password_hash(
            usuario["password_hash"], password
        ):
            error = "Usuario o contraseña incorrectos."
        else:
            session.clear()
            session["uid"] = usuario["id"]
            db.registrar_evento(usuario["id"], "login", usuario["username"])
            destino = request.args.get("next") or url_for("index")
            if not destino.startswith("/"):
                destino = url_for("index")
            return redirect(destino)
    return render_template("login.html", error=error)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
