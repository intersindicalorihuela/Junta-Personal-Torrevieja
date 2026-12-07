"""Base de datos SQLite: conexión, esquema y utilidades."""
import hashlib
import sqlite3
from pathlib import Path

from flask import g

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "instance" / "junta.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL,
    email         TEXT NOT NULL DEFAULT '',
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol           TEXT NOT NULL DEFAULT 'miembro',
    cargo         TEXT NOT NULL DEFAULT '',
    activo        INTEGER NOT NULL DEFAULT 1,
    fecha_alta    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS convocatorias (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo         TEXT NOT NULL,
    tipo           TEXT NOT NULL DEFAULT 'ordinaria',
    fecha          TEXT NOT NULL,
    hora           TEXT NOT NULL DEFAULT '',
    lugar          TEXT NOT NULL DEFAULT '',
    orden_dia      TEXT NOT NULL DEFAULT '',
    estado         TEXT NOT NULL DEFAULT 'borrador',
    creada_por     INTEGER NOT NULL REFERENCES usuarios (id),
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS firmas_convocatoria (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    convocatoria_id INTEGER NOT NULL REFERENCES convocatorias (id),
    usuario_id      INTEGER NOT NULL REFERENCES usuarios (id),
    firma_hash      TEXT NOT NULL,
    fecha_firma     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (convocatoria_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS actas (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    convocatoria_id INTEGER REFERENCES convocatorias (id),
    titulo         TEXT NOT NULL,
    cuerpo         TEXT NOT NULL,
    estado         TEXT NOT NULL DEFAULT 'borrador',
    fecha_sesion   TEXT NOT NULL,
    creada_por     INTEGER NOT NULL REFERENCES usuarios (id),
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS asistencias (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    acta_id    INTEGER NOT NULL REFERENCES actas (id),
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    presente   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (acta_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS firmas_acta (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    acta_id       INTEGER NOT NULL REFERENCES actas (id),
    usuario_id    INTEGER NOT NULL REFERENCES usuarios (id),
    conforme      INTEGER NOT NULL DEFAULT 1,
    observaciones TEXT NOT NULL DEFAULT '',
    firma_hash    TEXT NOT NULL,
    fecha_firma   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (acta_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS eventos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER REFERENCES usuarios (id),
    accion     TEXT NOT NULL,
    detalle    TEXT NOT NULL DEFAULT '',
    fecha      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_firmas_conv_usuario ON firmas_convocatoria (usuario_id);
CREATE INDEX IF NOT EXISTS idx_firmas_acta_usuario ON firmas_acta (usuario_id);
"""


def get_db():
    """Devuelve la conexión SQLite asociada a la petición actual."""
    if "db" not in g:
        g.db = sqlite3.connect(DEFAULT_DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path=None):
    """Crea el esquema de la base de datos si no existe."""
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()
    return path


def query(sql, params=(), one=False):
    db = get_db()
    cur = db.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=()):
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id


def registrar_evento(usuario_id, accion, detalle=""):
    execute(
        "INSERT INTO eventos (usuario_id, accion, detalle) VALUES (?, ?, ?)",
        (usuario_id, accion, detalle),
    )


def firma_hash(texto):
    """Huella SHA-256 que vincula el contenido firmado con la firma."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()
