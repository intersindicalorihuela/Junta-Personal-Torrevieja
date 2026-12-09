# Despliegue en PythonAnywhere

PythonAnywhere ofrece un plan gratuito suficiente para los 23 miembros, con HTTPS
incluido y sin necesidad de administrar servidores. La URL quedará así:
`https://TUUSUARIO.pythonanywhere.com`

## Paso 1 — Crear la cuenta

1. Regístrate en [pythonanywhere.com](https://www.pythonanywhere.com) con el plan **Beginner** (gratis).
2. Elige un nombre de usuario que te guste: será parte de la URL pública (no se puede cambiar después).

## Paso 2 — Subir el código

Abre una consola **Bash** (pestaña *Consoles*) y clona el repositorio:

```bash
git clone https://github.com/intersindicalorihuela/Junta-Personal-Torrevieja.git
cd Junta-Personal-Torrevieja
```

## Paso 3 — Entorno virtual y dependencias

```bash
mkvirtualenv junta --python=/usr/bin/python3.11
pip install -r requirements.txt
```

(`mkvirtualenv` se queda activado para futuras sesiones; si no, ejecuta `workon junta`.)

## Paso 4 — Inicializar la base de datos

Edita primero `miembros_ejemplo.csv` con los 23 nombres y correos reales
(la primera línea `nombre,email,cargo` es la cabecera y no se carga).
Puedes editarlo desde la pestaña *Files* de PythonAnywhere.

En la consola:

```bash
export ADMIN_USERNAME=presidente
export ADMIN_PASSWORD="una-contraseña-larga-que-recuerdes"
python seed.py --csv miembros_ejemplo.csv
```

Esto crea `instance/junta.db` con el administrador y los 23 miembros
(contraseña inicial `cambiar1234`, cada uno debe cambiarla en «Mi perfil»).

## Paso 5 — Crear la aplicación web

1. Pestaña **Web** → *Add a new web app* → **Manual configuration** → **Python 3.11**.
2. En la sección *Code*:
   - **Source directory**: `/home/TUUSUARIO/Junta-Personal-Torrevieja`
   - **Working directory**: el mismo
   - **Virtualenv**: escribe `junta` (lo detecta del home de virtualenvs).
3. En **Static files** añade:
   - URL: `/static/` → Directory: `/home/TUUSUARIO/Junta-Personal-Torrevieja/junta/static`

## Paso 6 — Configurar el archivo WSGI

En la sección *Code* de la pestaña Web, pulsa sobre el enlace del
**WSGI configuration file** y déjalo así (sustituye TUUSUARIO):

```python
import os
import sys

path = '/home/TUUSUARIO/Junta-Personal-Torrevieja'
if path not in sys.path:
    sys.path.insert(0, path)

os.environ.setdefault('SECRET_KEY', 'pon-aqui-una-clave-larga-y-aleatoria')
# Para los avisos por email (opcional):
# os.environ.setdefault('SMTP_HOST', 'smtp.gmail.com')
# os.environ.setdefault('SMTP_PORT', '587')
# os.environ.setdefault('SMTP_USER', 'tucorreo@gmail.com')
# os.environ.setdefault('SMTP_PASS', 'clave-de-aplicacion')
# os.environ.setdefault('EMAIL_FROM', 'tucorreo@gmail.com')
# os.environ.setdefault('APP_URL', 'https://TUUSUARIO.pythonanywhere.com')

from app import app as application
```

Para generar la `SECRET_KEY`, en la consola:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Guarda el archivo y pulsa el botón verde **Reload** de la pestaña Web.

## Paso 7 — Comprobar

Abre `https://TUUSUARIO.pythonanywhere.com` → entra con el usuario de
administración → pestaña **Miembros** para verificar que están los 23.

## Mantenimiento

| Tarea | Cómo |
| --- | --- |
| Actualizar el código | `cd ~/Junta-Personal-Torrevieja && git pull` y luego **Reload** en la pestaña Web |
| Copia de seguridad | Descarga periódicamente `instance/junta.db` (pestaña *Files*), o copia a otro sitio |
| Avisos por email | Configura las variables SMTP en el WSGI (con Gmail usa una «contraseña de aplicación») |
| Dominio propio | Requiere plan de pago; el gratuito usa `TUUSUARIO.pythonanywhere.com` |

## Nota sobre el plan gratuito

- El HTTPS está incluido en `*.pythonanywhere.com`.
- Si no entras a la cuenta en 3 meses, PythonAnywhere puede desactivar la web
  (se reactiva desde el panel). Marca un recordatorio de iniciar sesión de vez en cuando.
