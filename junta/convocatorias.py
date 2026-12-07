"""Gestión de convocatorias: creación, publicación, confirmación y firma."""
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

bp = Blueprint("convocatorias", __name__, url_prefix="/convocatorias")


@bp.route("/")
@login_requerido
def lista():
    convocatorias = db.query(
        "SELECT c.*, u.nombre AS creador FROM convocatorias c "
        "JOIN usuarios u ON u.id = c.creada_por ORDER BY c.fecha DESC, c.id DESC"
    )
    firmadas = {
        f["convocatoria_id"]
        for f in db.query(
            "SELECT convocatoria_id FROM firmas_convocatoria WHERE usuario_id = ?",
            (g.usuario["id"],),
        )
    }
    return render_template(
        "convocatorias/lista.html", convocatorias=convocatorias, firmadas=firmadas
    )


@bp.route("/nueva", methods=("GET", "POST"))
@admin_requerido
def nueva():
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        tipo = request.form.get("tipo", "ordinaria")
        fecha = request.form.get("fecha", "").strip()
        hora = request.form.get("hora", "").strip()
        lugar = request.form.get("lugar", "").strip()
        orden_dia = request.form.get("orden_dia", "").strip()
        publicar = request.form.get("accion") == "publicar"
        if not titulo or not fecha:
            flash("El título y la fecha son obligatorios.", "error")
        else:
            estado = "publicada" if publicar else "borrador"
            cid = db.execute(
                "INSERT INTO convocatorias (titulo, tipo, fecha, hora, lugar, orden_dia, estado, creada_por) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (titulo, tipo, fecha, hora, lugar, orden_dia, estado, g.usuario["id"]),
            )
            db.registrar_evento(
                g.usuario["id"],
                "convocatoria_creada",
                f"{titulo} ({estado})",
            )
            if publicar:
                convocatoria = db.query(
                    "SELECT * FROM convocatorias WHERE id = ?", (cid,), one=True
                )
                email_utils.avisar_nueva_convocatoria(convocatoria)
            flash("Convocatoria creada.", "ok")
            return redirect(url_for("convocatorias.detalle", convocatoria_id=cid))
    return render_template("convocatorias/formulario.html", convocatoria=None)


@bp.route("/<int:convocatoria_id>")
@login_requerido
def detalle(convocatoria_id):
    convocatoria = db.query(
        "SELECT c.*, u.nombre AS creador FROM convocatorias c "
        "JOIN usuarios u ON u.id = c.creada_por WHERE c.id = ?",
        (convocatoria_id,),
        one=True,
    )
    if convocatoria is None:
        return render_template("error.html", mensaje="Convocatoria no encontrada."), 404
    firmas = db.query(
        "SELECT fc.*, u.nombre FROM firmas_convocatoria fc "
        "JOIN usuarios u ON u.id = fc.usuario_id WHERE fc.convocatoria_id = ? "
        "ORDER BY fc.fecha_firma",
        (convocatoria_id,),
    )
    mi_firma = next((f for f in firmas if f["usuario_id"] == g.usuario["id"]), None)
    return render_template(
        "convocatorias/detalle.html",
        convocatoria=convocatoria,
        firmas=firmas,
        mi_firma=mi_firma,
    )


@bp.route("/<int:convocatoria_id>/firmar", methods=("POST",))
@login_requerido
def firmar(convocatoria_id):
    convocatoria = db.query(
        "SELECT * FROM convocatorias WHERE id = ?", (convocatoria_id,), one=True
    )
    if convocatoria is None or convocatoria["estado"] == "borrador":
        flash("No se puede firmar esta convocatoria.", "error")
        return redirect(url_for("convocatorias.lista"))
    existente = db.query(
        "SELECT id FROM firmas_convocatoria WHERE convocatoria_id = ? AND usuario_id = ?",
        (convocatoria_id, g.usuario["id"]),
        one=True,
    )
    if existente:
        flash("Ya habías firmado esta convocatoria.", "info")
    else:
        contenido = (
            f"{convocatoria['id']}|{convocatoria['titulo']}|{convocatoria['fecha']}|"
            f"{g.usuario['id']}|{g.usuario['username']}"
        )
        hash_firma = db.firma_hash(contenido)
        db.execute(
            "INSERT INTO firmas_convocatoria (convocatoria_id, usuario_id, firma_hash) "
            "VALUES (?, ?, ?)",
            (convocatoria_id, g.usuario["id"], hash_firma),
        )
        db.registrar_evento(
            g.usuario["id"],
            "firma_convocatoria",
            f"Convocatoria #{convocatoria_id} - {convocatoria['titulo']} - SHA256:{hash_firma[:16]}",
        )
        flash("Firma registrada. Gracias.", "ok")
    return redirect(url_for("convocatorias.detalle", convocatoria_id=convocatoria_id))


@bp.route("/<int:convocatoria_id>/estado", methods=("POST",))
@admin_requerido
def cambiar_estado(convocatoria_id):
    convocatoria = db.query(
        "SELECT * FROM convocatorias WHERE id = ?", (convocatoria_id,), one=True
    )
    if convocatoria is None:
        flash("Convocatoria no encontrada.", "error")
        return redirect(url_for("convocatorias.lista"))
    nuevo = request.form.get("estado", "")
    if nuevo in ("publicada", "celebrada"):
        db.execute(
            "UPDATE convocatorias SET estado = ? WHERE id = ?", (nuevo, convocatoria_id)
        )
        if nuevo == "publicada" and convocatoria["estado"] == "borrador":
            email_utils.avisar_nueva_convocatoria(convocatoria)
        db.registrar_evento(
            g.usuario["id"], "convocatoria_estado", f"#{convocatoria_id} -> {nuevo}"
        )
        flash("Estado actualizado.", "ok")
    return redirect(url_for("convocatorias.detalle", convocatoria_id=convocatoria_id))


@bp.route("/<int:convocatoria_id>/pdf")
@login_requerido
def descargar_pdf(convocatoria_id):
    convocatoria = db.query(
        "SELECT * FROM convocatorias WHERE id = ?", (convocatoria_id,), one=True
    )
    if convocatoria is None:
        return render_template("error.html", mensaje="Convocatoria no encontrada."), 404
    firmas = db.query(
        "SELECT fc.*, u.nombre FROM firmas_convocatoria fc "
        "JOIN usuarios u ON u.id = fc.usuario_id WHERE fc.convocatoria_id = ? "
        "ORDER BY fc.fecha_firma",
        (convocatoria_id,),
    )
    return pdf.convocatoria_pdf(convocatoria, firmas)
