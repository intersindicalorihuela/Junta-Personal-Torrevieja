"""Junta de Personal: plataforma de convocatorias, asistencias y actas firmables."""
import datetime
import os

from flask import Flask, g, render_template

from . import db
from . import actas, auth, convocatorias, miembros

INSTANCE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "instance")


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY", "cambia-esta-clave-en-produccion"
    )
    db.init_db()
    app.teardown_appcontext(db.close_db)
    app.jinja_env.globals["csrf_token"] = auth.csrf_token

    app.register_blueprint(auth.bp)
    app.register_blueprint(convocatorias.bp)
    app.register_blueprint(actas.bp)
    app.register_blueprint(miembros.bp)

    @app.route("/")
    @auth.login_requerido
    def index():
        hoy = datetime.date.today().isoformat()
        proximas = db.query(
            "SELECT c.*, (SELECT COUNT(*) FROM firmas_convocatoria fc WHERE fc.convocatoria_id = c.id) AS n_firmas "
            "FROM convocatorias c WHERE c.estado = 'publicada' ORDER BY c.fecha LIMIT 5"
        )
        actas_pendientes = db.query(
            "SELECT a.* FROM actas a WHERE a.estado = 'en_firma' AND a.id NOT IN "
            "(SELECT acta_id FROM firmas_acta WHERE usuario_id = ?) ORDER BY a.fecha_sesion DESC",
            (g.usuario["id"],),
        )
        ultimas_actas = db.query(
            "SELECT a.*, (SELECT COUNT(*) FROM firmas_acta f WHERE f.acta_id = a.id) AS n_firmas "
            "FROM actas a ORDER BY a.fecha_sesion DESC, a.id DESC LIMIT 5"
        )
        contador = {
            "miembros": db.query(
                "SELECT COUNT(*) AS n FROM usuarios WHERE activo = 1", one=True
            )["n"],
            "convocatorias": db.query("SELECT COUNT(*) AS n FROM convocatorias", one=True)["n"],
            "actas": db.query("SELECT COUNT(*) AS n FROM actas", one=True)["n"],
        }
        return render_template(
            "dashboard.html",
            proximas=proximas,
            actas_pendientes=actas_pendientes,
            ultimas_actas=ultimas_actas,
            contador=contador,
            hoy=hoy,
        )

    @app.route("/historico")
    @auth.admin_requerido
    def historico():
        eventos = db.query(
            "SELECT e.*, u.nombre FROM eventos e LEFT JOIN usuarios u ON u.id = e.usuario_id "
            "ORDER BY e.id DESC LIMIT 300"
        )
        return render_template("historico.html", eventos=eventos)

    @app.errorhandler(404)
    def no_encontrado(e):
        return render_template("error.html", mensaje="Página no encontrada."), 404

    return app


__all__ = ["create_app"]
