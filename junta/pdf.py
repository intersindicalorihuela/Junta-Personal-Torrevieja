"""Exportación de convocatorias y actas a PDF."""
import os

from flask import send_file

from fpdf import FPDF

ORGANO = os.environ.get(
    "JUNTA_NOMBRE", "Junta de Personal"
)


class _PDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 8, ORGANO, align="C")
        self.ln(4)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 6, "Documento generado por la plataforma de la Junta de Personal", align="C")
        self.ln(8)
        self.set_draw_color(120, 120, 120)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Página {self.page_no()}", align="C")


def _limpiar(texto):
    return (
        str(texto or "")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u20ac", "EUR")
        .replace("\u00b7", "-")
    )


def _parrafo(pdf, texto, alto=5):
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, alto, _limpiar(texto) or " ", new_x="LMARGIN", new_y="NEXT")


def convocatoria_pdf(convocatoria, firmas):
    pdf = _PDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _limpiar(convocatoria["titulo"]), align="L")
    pdf.ln(10)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Tipo: {convocatoria['tipo'].capitalize()}", align="L")
    pdf.ln(6)
    pdf.cell(0, 6, f"Fecha: {convocatoria['fecha']}   Hora: {convocatoria['hora']}", align="L")
    pdf.ln(6)
    pdf.cell(0, 6, f"Lugar: {_limpiar(convocatoria['lugar'])}", align="L")
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Orden del día", align="L")
    pdf.ln(8)
    _parrafo(pdf, convocatoria["orden_dia"])
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Firmas de recepción / asistencia", align="L")
    pdf.ln(8)
    _tabla_firmas(pdf, firmas)
    return _respuesta(pdf, f"convocatoria_{convocatoria['id']}.pdf")


def acta_pdf(acta, convocatoria, asistentes, firmas):
    pdf = _PDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, _limpiar(acta["titulo"]), align="L")
    pdf.ln(10)
    pdf.set_font("Helvetica", "", 10)
    if convocatoria:
        pdf.cell(0, 6, f"Convocatoria: {_limpiar(convocatoria['titulo'])}", align="L")
        pdf.ln(6)
    pdf.cell(0, 6, f"Fecha de la sesión: {acta['fecha_sesion']}", align="L")
    pdf.ln(6)
    pdf.cell(0, 6, f"Estado: {acta['estado'].replace('_', ' ')}", align="L")
    pdf.ln(8)
    if asistentes:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 6, "Asistencia a la sesión", align="L")
        pdf.ln(8)
        presentes = [a for a in asistentes if a["presente"]]
        ausentes = [a for a in asistentes if not a["presente"]]
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5, "Presentes: " + _limpiar(", ".join(a["nombre"] for a in presentes)), new_x="LMARGIN", new_y="NEXT")
        if ausentes:
            pdf.multi_cell(0, 5, "Ausentes: " + _limpiar(", ".join(a["nombre"] for a in ausentes)), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Texto del acta", align="L")
    pdf.ln(8)
    _parrafo(pdf, acta["cuerpo"])
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Firmas del acta", align="L")
    pdf.ln(8)
    _tabla_firmas(pdf, firmas, con_observaciones=True)
    return _respuesta(pdf, f"acta_{acta['id']}.pdf")


def _tabla_firmas(pdf, firmas, con_observaciones=False):
    pdf.set_font("Helvetica", "", 9)
    pdf.set_fill_color(230, 230, 230)
    anchos = [60, 40]
    cabeceras = ["Nombre", "Fecha de firma"]
    if con_observaciones:
        anchos.append(45)
        cabeceras.append("Observaciones")
    anchos.append(40)
    cabeceras.append("Huella (SHA-256)")
    pdf.set_draw_color(120, 120, 120)
    for ancho, cab in zip(anchos, cabeceras):
        pdf.cell(ancho, 7, cab, border=1, fill=True)
    pdf.ln()
    for f in firmas:
        valores = [
            _limpiar(f["nombre"])[:38],
            f["fecha_firma"],
        ]
        if con_observaciones:
            obs = _limpiar(f["observaciones"])[:45]
            if not f["conforme"]:
                obs = ("NO CONFORME. " + obs).strip()
            valores.append(obs or "-")
        valores.append(f["firma_hash"][:16] + "...")
        for ancho, valor in zip(anchos, valores):
            pdf.cell(ancho, 7, valor, border=1)
        pdf.ln()
    if not firmas:
        pdf.cell(0, 7, "Sin firmas registradas.", border=1)
        pdf.ln()


def _respuesta(pdf, nombre_archivo):
    ruta = os.path.join("/tmp", nombre_archivo)
    pdf.output(ruta)
    return send_file(ruta, as_attachment=True, download_name=nombre_archivo)
