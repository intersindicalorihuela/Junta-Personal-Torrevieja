"""Panel de administración de miembros y perfil de usuario."""
import re
import secrets

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.security import generate_password_hash

from . import db
from .auth import admin_requerido, login_requerido

bp = Blueprint("miembros", __name__)


@bp.route("/miembros")
@admin_requerido
def lista():
    miembros = db.query(
        "SELECT u.*, "
        "(SELECT COUNT(*) FROM firmas_convocatoria fc WHERE fc.usuario_id = u.id) AS firmas_conv, "
        "(SELECT COUNT(*) FROM firmas_acta fa WHERE fa.usuario_id = u.id) AS firmas_actas "
        "FROM usuarios u ORDER BY u.rol DESC, u.nombre"
    )
    return render_template("miembros/lista.html", miembros=miembros)


@bp.route("/miembros/nuevo", methods=("GET", "POST"))
@admin_requerido
def nuevo():
    if request.method == "POST":
        datos = _datos_formulario()
        errores = _validar(datos, obligatorio_password=True)
        if errores:
            flash(errores, "error")
        else:
            db.execute(
                "INSERT INTO usuarios (nombre, email, username, password_hash, rol, cargo) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    datos["nombre"],
                    datos["email"],
                    datos["username"],
                    generate_password_hash(datos["password"]),
                    datos["rol"],
                    datos["cargo"],
                ),
            )
            db.registrar_evento(
                g.usuario["id"], "miembro_creado", f"{datos['nombre']} ({datos['username']})"
            )
            flash("Miembro creado.", "ok")
            return redirect(url_for("miembros.lista"))
    return render_template("miembros/formulario.html", miembro=None)


@bp.route("/miembros/<int:miembro_id>/editar", methods=("GET", "POST"))
@admin_requerido
def editar(miembro_id):
    miembro = db.query("SELECT * FROM usuarios WHERE id = ?", (miembro_id,), one=True)
    if miembro is None:
        flash("Miembro no encontrado.", "error")
        return redirect(url_for("miembros.lista"))
    if request.method == "POST":
        datos = _datos_formulario()
        errores = _validar(datos, miembro_id=miembro_id, obligatorio_password=False)
        if errores:
            flash(errores, "error")
        else:
            db.execute(
                "UPDATE usuarios SET nombre = ?, email = ?, username = ?, rol = ?, cargo = ?, "
                "activo = ? WHERE id = ?",
                (
                    datos["nombre"],
                    datos["email"],
                    datos["username"],
                    datos["rol"],
                    datos["cargo"],
                    1 if request.form.get("activo") else 0,
                    miembro_id,
                ),
            )
            nueva_clave = request.form.get("password", "")
            if nueva_clave:
                db.execute(
                    "UPDATE usuarios SET password_hash = ? WHERE id = ?",
                    (generate_password_hash(nueva_clave), miembro_id),
                )
            db.registrar_evento(
                g.usuario["id"], "miembro_editado", f"{datos['nombre']} ({datos['username']})"
            )
            flash("Miembro actualizado.", "ok")
            return redirect(url_for("miembros.lista"))
    return render_template("miembros/formulario.html", miembro=miembro)


def _datos_formulario():
    return {
        "nombre": request.form.get("nombre", "").strip(),
        "email": request.form.get("email", "").strip().lower(),
        "username": request.form.get("username", "").strip().lower(),
        "password": request.form.get("password", ""),
        "rol": request.form.get("rol", "miembro"),
        "cargo": request.form.get("cargo", "").strip(),
    }


def _validar(datos, miembro_id=None, obligatorio_password=False):
    if not datos["nombre"]:
        return "El nombre es obligatorio."
    if not re.fullmatch(r"[a-z0-9._-]{3,40}", datos["username"]):
        return "El usuario debe tener 3-40 caracteres (letras minúsculas, números, punto, guion o guion bajo)."
    if obligatorio_password and len(datos["password"]) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if datos["password"] and len(datos["password"]) < 8:
        return "La contraseña nueva debe tener al menos 8 caracteres."
    existente = db.query(
        "SELECT id FROM usuarios WHERE username = ?", (datos["username"],), one=True
    )
    if existente and (miembro_id is None or existente["id"] != miembro_id):
        return "Ese nombre de usuario ya está en uso."
    return None


@bp.route("/miembros/<int:miembro_id>/reset", methods=("POST",))
@admin_requerido
def reset_password(miembro_id):
    nueva = secrets.token_urlsafe(8)
    db.execute(
        "UPDATE usuarios SET password_hash = ? WHERE id = ?",
        (generate_password_hash(nueva), miembro_id),
    )
    miembro = db.query("SELECT nombre FROM usuarios WHERE id = ?", (miembro_id,), one=True)
    db.registrar_evento(
        g.usuario["id"], "password_reset", f"Miembro #{miembro_id} ({miembro['nombre']})"
    )
    flash(f"Contraseña temporal para {miembro['nombre']}: {nueva}", "ok")
    return redirect(url_for("miembros.lista"))


@bp.route("/perfil", methods=("GET", "POST"))
@login_requerido
def perfil():
    if request.method == "POST":
        actual = request.form.get("password_actual", "")
        nueva = request.form.get("password_nueva", "")
        from werkzeug.security import check_password_hash

        if not check_password_hash(g.usuario["password_hash"], actual):
            flash("La contraseña actual no es correcta.", "error")
        elif len(nueva) < 8:
            flash("La nueva contraseña debe tener al menos 8 caracteres.", "error")
        else:
            db.execute(
                "UPDATE usuarios SET password_hash = ? WHERE id = ?",
                (generate_password_hash(nueva), g.usuario["id"]),
            )
            db.registrar_evento(g.usuario["id"], "password_cambiado", g.usuario["username"])
            flash("Contraseña actualizada.", "ok")
            return redirect(url_for("miembros.perfil"))
    return render_template("perfil.html")
