"""Gestión de actas: creación con asistencias, firma por los miembros y cierre."""
from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from . import db, email_utils, pdf
from .auth import admin_requerido, login_requerido

bp = Blueprint("actas", __name__, url_prefix="/actas")


@bp.route("/")
@login_requerido
def lista():
    actas = db.query(
        "SELECT a.*, c.titulo AS convocatoria_titulo, u.nombre AS creador, "
        "(SELECT COUNT(*) FROM firmas_acta f WHERE f.acta_id = a.id) AS n_firmas, "
        "(SELECT COUNT(*) FROM asistencias s WHERE s.acta_id = a.id) AS n_asistentes "
        "FROM actas a "
        "LEFT JOIN convocatorias c ON c.id = a.convocatoria_id "
        "JOIN usuarios u ON u.id = a.creada_por "
        "ORDER BY a.fecha_sesion DESC, a.id DESC"
    )
    firmadas = {
        f["acta_id"]
        for f in db.query(
            "SELECT acta_id FROM firmas_acta WHERE usuario_id = ?",
            (g.usuario["id"],),
        )
    }
    return render_template("actas/lista.html", actas=actas, firmadas=firmadas)


@bp.route("/nueva", methods=("GET", "POST"))
@admin_requerido
def nueva():
    convocatoria_id = request.form.get("convocatoria_id") or request.args.get(
        "convocatoria_id", type=int
    )
    convocatoria = None
    if convocatoria_id:
        convocatoria = db.query(
            "SELECT * FROM convocatorias WHERE id = ?", (convocatoria_id,), one=True
        )
    miembros = db.query(
        "SELECT * FROM usuarios WHERE activo = 1 ORDER BY nombre"
    )
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        cuerpo = request.form.get("cuerpo", "").strip()
        fecha_sesion = request.form.get("fecha_sesion", "").strip() or (
            convocatoria["fecha"] if convocatoria else ""
        )
        presentes = {int(v) for v in request.form.getlist("presentes")}
        if not titulo or not cuerpo or not fecha_sesion:
            flash("El título, la fecha y el texto del acta son obligatorios.", "error")
        else:
            aid = db.execute(
                "INSERT INTO actas (convocatoria_id, titulo, cuerpo, estado, fecha_sesion, creada_por) "
                "VALUES (?, ?, ?, 'en_firma', ?, ?)",
                (convocatoria_id, titulo, cuerpo, fecha_sesion, g.usuario["id"]),
            )
            for m in miembros:
                db.execute(
                    "INSERT INTO asistencias (acta_id, usuario_id, presente) VALUES (?, ?, ?)",
                    (aid, m["id"], 1 if m["id"] in presentes else 0),
                )
            db.registrar_evento(
                g.usuario["id"], "acta_creada", f"#{aid} - {titulo} (en firma)"
            )
            email_utils.avisar_acta_en_firma(
                db.query("SELECT * FROM actas WHERE id = ?", (aid,), one=True)
            )
            flash("Acta creada y enviada a firma.", "ok")
            return redirect(url_for("actas.detalle", acta_id=aid))
    return render_template(
        "actas/formulario.html",
        convocatoria=convocatoria,
        convocatorias=db.query(
            "SELECT * FROM convocatorias WHERE estado != 'borrador' ORDER BY fecha DESC"
        ),
        miembros=miembros,
        acta=None,
    )


@bp.route("/<int:acta_id>")
@login_requerido
def detalle(acta_id):
    acta = db.query(
        "SELECT a.*, u.nombre AS creador FROM actas a JOIN usuarios u ON u.id = a.creada_por "
        "WHERE a.id = ?",
        (acta_id,),
        one=True,
    )
    if acta is None:
        return render_template("error.html", mensaje="Acta no encontrada."), 404
    convocatoria = None
    if acta["convocatoria_id"]:
        convocatoria = db.query(
            "SELECT * FROM convocatorias WHERE id = ?", (acta["convocatoria_id"],), one=True
        )
    asistentes = db.query(
        "SELECT s.*, u.nombre, u.cargo FROM asistencias s JOIN usuarios u ON u.id = s.usuario_id "
        "WHERE s.acta_id = ? ORDER BY u.nombre",
        (acta_id,),
    )
    firmas = db.query(
        "SELECT f.*, u.nombre FROM firmas_acta f JOIN usuarios u ON u.id = f.usuario_id "
        "WHERE f.acta_id = ? ORDER BY f.fecha_firma",
        (acta_id,),
    )
    mi_firma = next((f for f in firmas if f["usuario_id"] == g.usuario["id"]), None)
    mi_asistencia = next((a for a in asistentes if a["usuario_id"] == g.usuario["id"]), None)
    return render_template(
        "actas/detalle.html",
        acta=acta,
        convocatoria=convocatoria,
        asistentes=asistentes,
        firmas=firmas,
        mi_firma=mi_firma,
        mi_asistencia=mi_asistencia,
    )


@bp.route("/<int:acta_id>/firmar", methods=("POST",))
@login_requerido
def firmar(acta_id):
    acta = db.query("SELECT * FROM actas WHERE id = ?", (acta_id,), one=True)
    if acta is None or acta["estado"] != "en_firma":
        flash("Esta acta no admite firmas en este momento.", "error")
        return redirect(url_for("actas.detalle", acta_id=acta_id))
    conforme = 0 if request.form.get("conforme") == "0" else 1
    observaciones = request.form.get("observaciones", "").strip()
    if conforme == 0 and not observaciones:
        flash("Si firmas en desacuerdo, indica las observaciones.", "error")
        return redirect(url_for("actas.detalle", acta_id=acta_id))
    existente = db.query(
        "SELECT id FROM firmas_acta WHERE acta_id = ? AND usuario_id = ?",
        (acta_id, g.usuario["id"]),
        one=True,
    )
    if existente:
        flash("Ya habías firmado esta acta.", "info")
    else:
        contenido = (
            f"{acta['id']}|{acta['titulo']}|{acta['cuerpo']}|{acta['fecha_sesion']}|"
            f"{g.usuario['id']}|{g.usuario['username']}|{conforme}"
        )
        hash_firma = db.firma_hash(contenido)
        db.execute(
            "INSERT INTO firmas_acta (acta_id, usuario_id, conforme, observaciones, firma_hash) "
            "VALUES (?, ?, ?, ?, ?)",
            (acta_id, g.usuario["id"], conforme, observaciones, hash_firma),
        )
        db.registrar_evento(
            g.usuario["id"],
            "firma_acta",
            f"Acta #{acta_id} - {acta['titulo']} - "
            f"{'conforme' if conforme else 'no conforme'} - SHA256:{hash_firma[:16]}",
        )
        flash("Firma registrada en el acta.", "ok")
    return redirect(url_for("actas.detalle", acta_id=acta_id))


@bp.route("/<int:acta_id>/estado", methods=("POST",))
@admin_requerido
def cambiar_estado(acta_id):
    acta = db.query("SELECT * FROM actas WHERE id = ?", (acta_id,), one=True)
    if acta is None:
        flash("Acta no encontrada.", "error")
        return redirect(url_for("actas.lista"))
    nuevo = request.form.get("estado", "")
    if nuevo in ("en_firma", "cerrada", "borrador"):
        db.execute("UPDATE actas SET estado = ? WHERE id = ?", (nuevo, acta_id))
        db.registrar_evento(g.usuario["id"], "acta_estado", f"#{acta_id} -> {nuevo}")
        flash("Estado del acta actualizado.", "ok")
    return redirect(url_for("actas.detalle", acta_id=acta_id))


@bp.route("/<int:acta_id>/pdf")
@login_requerido
def descargar_pdf(acta_id):
    acta = db.query("SELECT * FROM actas WHERE id = ?", (acta_id,), one=True)
    if acta is None:
        return render_template("error.html", mensaje="Acta no encontrada."), 404
    convocatoria = None
    if acta["convocatoria_id"]:
        convocatoria = db.query(
            "SELECT * FROM convocatorias WHERE id = ?", (acta["convocatoria_id"],), one=True
        )
    asistentes = db.query(
        "SELECT s.*, u.nombre FROM asistencias s JOIN usuarios u ON u.id = s.usuario_id "
        "WHERE s.acta_id = ? ORDER BY u.nombre",
        (acta_id,),
    )
    firmas = db.query(
        "SELECT f.*, u.nombre FROM firmas_acta f JOIN usuarios u ON u.id = f.usuario_id "
        "WHERE f.acta_id = ? ORDER BY f.fecha_firma",
        (acta_id,),
    )
    return pdf.acta_pdf(acta, convocatoria, asistentes, firmas)
