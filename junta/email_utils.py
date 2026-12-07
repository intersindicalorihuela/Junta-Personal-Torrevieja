"""Notificaciones por email (opcional, configurable con variables de entorno)."""
import os
import smtplib
from email.message import EmailMessage

from . import db


def configurado():
    return bool(os.environ.get("SMTP_HOST"))


def enviar(destinatario, asunto, cuerpo):
    """Envía un email de forma silenciosa: si no hay SMTP configurado o falla, no interrumpe."""
    host = os.environ.get("SMTP_HOST")
    if not host or not destinatario:
        return False
    msg = EmailMessage()
    msg["From"] = os.environ.get("EMAIL_FROM", os.environ.get("SMTP_USER", host))
    msg["To"] = destinatario
    msg["Subject"] = asunto
    msg.set_content(cuerpo)
    port = int(os.environ.get("SMTP_PORT", "587"))
    try:
        if os.environ.get("SMTP_SSL") == "1":
            servidor = smtplib.SMTP_SSL(host, port)
        else:
            servidor = smtplib.SMTP(host, port)
            servidor.starttls()
        with servidor:
            usuario = os.environ.get("SMTP_USER")
            clave = os.environ.get("SMTP_PASS")
            if usuario and clave:
                servidor.login(usuario, clave)
            servidor.send_message(msg)
        return True
    except Exception:
        return False


def avisar_nueva_convocatoria(convocatoria):
    if not configurado():
        return
    base_url = os.environ.get("APP_URL", "").rstrip("/")
    asunto = f"Nueva convocatoria: {convocatoria['titulo']}"
    cuerpo = (
        f"Se ha publicado una nueva convocatoria de la Junta de Personal.\n\n"
        f"Título: {convocatoria['titulo']}\n"
        f"Tipo: {convocatoria['tipo'].capitalize()}\n"
        f"Fecha: {convocatoria['fecha']} a las {convocatoria['hora']}\n"
        f"Lugar: {convocatoria['lugar']}\n\n"
        f"Accede a la plataforma para confirmar tu asistencia y firmar:\n"
        f"{base_url}/convocatorias/{convocatoria['id']}\n"
    )
    for u in _miembros_con_email():
        enviar(u["email"], asunto, cuerpo)


def avisar_acta_en_firma(acta):
    if not configurado():
        return
    base_url = os.environ.get("APP_URL", "").rstrip("/")
    asunto = f"Acta pendiente de firma: {acta['titulo']}"
    cuerpo = (
        f"El acta '{acta['titulo']}' está pendiente de tu firma.\n\n"
        f"Fecha de la sesión: {acta['fecha_sesion']}\n\n"
        f"Revísala y fírmala aquí:\n{base_url}/actas/{acta['id']}\n"
    )
    for u in _miembros_con_email():
        enviar(u["email"], asunto, cuerpo)


def _miembros_con_email():
    return db.query(
        "SELECT email FROM usuarios WHERE activo = 1 AND email != ''"
    )
