# Plataforma de la Junta de Personal (Torrevieja)

Aplicación web para gestionar **convocatorias, asistencias y actas** de una Junta de
Personal (23 componentes) con **firma electrónica** de cada documento por parte de los miembros.

## Funcionalidades

- **Acceso con usuario y contraseña** para los 23 miembros (contraseñas cifradas).
- **Convocatorias**: el equipo de administración crea la convocatoria (tipo, fecha, hora, lugar, orden del día), la publica y cada miembro la **firma** (recepción/asistencia) desde su cuenta.
- **Actas**: el secretario/administración redacta el acta, marca la **asistencia** de los presentes y la envía a firma. Cada miembro firma **conforme o en desacuerdo (con observaciones)**.
- **Firmas con evidencia**: cada firma guarda fecha/hora y una **huella SHA-256** que enlaza el contenido firmado con la persona (auditabilidad).
- **Exportación a PDF** de convocatorias y actas, con las tablas de firmas incluidas.
- **Panel de administración**: alta/edición de miembros, cambio de roles, reseteo de contraseñas, estados de convocatorias y actas.
- **Histórico de actividad** (auditoría) y **avisos por email** opcionales (SMTP configurable).
- Protección CSRF en todos los formularios.

## Puesta en marcha

Requisitos: Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1) Inicializar la base de datos y crear el administrador
python seed.py

# 2) Cargar los 23 miembros (editable: nombre,email,cargo)
python seed.py --csv miembros_ejemplo.csv

# 3) Arrancar en local
python app.py                    # http://127.0.0.1:8000
```

Consejo: edita `miembros_ejemplo.csv` con los nombres y correos reales de los 23
componentes antes del paso 2. Cada miembro recibirá un usuario automático y la
contraseña inicial `cambiar1234` (deberá cambiarla en «Mi perfil»).

### Producción (recomendado)

Para publicarla y que accedan los 23 miembros, la vía más sencilla es
[PythonAnywhere](DEPLOY_PYTHONANYWHERE.md) (plan gratuito, HTTPS incluido).
Alternativa con servidor propio:

```bash
pip install gunicorn
export SECRET_KEY="una-clave-larga-y-aleatoria"
gunicorn -w 2 -b 127.0.0.1:8000 app:app
```

Ponlo detrás de Nginx o Caddy con HTTPS. La base de datos se crea en `instance/junta.db`;
haz copia de seguridad periódica de ese archivo.

## Variables de entorno

| Variable | Descripción |
| --- | --- |
| `SECRET_KEY` | Clave de sesiones (obligatoria en producción) |
| `JUNTA_NOMBRE` | Nombre del órgano para los PDF (por defecto «Junta de Personal») |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_SSL`, `EMAIL_FROM` | Avisos por email (opcionales) |
| `APP_URL` | URL pública de la plataforma, para los enlaces de los emails |
| `PASSWORD_INICIAL` | Contraseña inicial de los miembros al cargar el CSV |

## Flujo de trabajo recomendado

1. **Convocatoria**: Administración → Convocatorias → «+ Nueva convocatoria» → Guardar y publicar (se avisa por email si hay SMTP configurado).
2. **Firma de la convocatoria**: cada miembro entra, abre la convocatoria y pulsa «✍️ Firmar convocatoria».
3. **Sesión**: se celebra la reunión.
4. **Acta**: Administración → Actas → «+ Nueva acta» (asociada a la convocatoria), se marca la asistencia y se envía a firma.
5. **Firma del acta**: cada miembro revisa el texto y firma conforme (o en desacuerdo con observaciones).
6. **Cierre**: cuando están todas las firmas, Administración cambia el estado del acta a «Cerrada» y descarga el PDF firmado.

## Notas sobre la firma electrónica

La firma registrada es una **firma de conformidad simple** (no es firma digital avanzada
tipo eIDAS con certificado). La huella SHA-256 y el histórico aportan trazabilidad y
evidencia de quién firmó qué y cuándo. Si se necesita valor probatorio reforzado,
se puede complementar con firma con certificado digital (Autofirma) sobre el PDF exportado.
