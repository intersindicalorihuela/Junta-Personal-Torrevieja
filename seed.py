"""Inicializa la base de datos: crea el administrador y carga los miembros desde un CSV.

Uso:
    python seed.py                          # solo crea el usuario de administración
    python seed.py --csv miembros.csv       # crea el admin y carga los miembros del CSV
    python seed.py --reset                  # borra la base de datos y la vuelve a crear

Formato del CSV (con cabecera): nombre,email[,cargo]
    nombre,email,cargo
    "Ana García López",ana@example.com,Secretaria
    "Juan Pérez Ruiz",juan@example.com,
"""
import argparse
import csv
import getpass
import os
import re
import sqlite3
import sys
import unicodedata

from werkzeug.security import generate_password_hash

from junta.db import DEFAULT_DB_PATH, init_db

SCHEMA_ADMIN = "INSERT INTO usuarios (nombre, email, username, password_hash, rol, cargo) VALUES (?, ?, ?, ?, 'admin', ?)"


def slug_username(nombre, sufijo=0):
    texto = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", ".", texto).strip(".").lower()
    return f"{texto}{sufijo}" if sufijo else texto


def crear_admin(con, username, password, nombre="Administración", cargo="Secretario"):
    con.execute(
        SCHEMA_ADMIN,
        (nombre, "", username, generate_password_hash(password), cargo),
    )


def cargar_miembros(con, ruta_csv):
    nuevos = 0
    with open(ruta_csv, newline="", encoding="utf-8-sig") as f:
        lector = csv.reader(f)
        filas = list(lector)
    primera = filas[0] if filas else []
    if primera and "nombre" in primera[0].lower():
        filas = filas[1:]
    for fila in filas:
        if not fila or not fila[0].strip():
            continue
        nombre = fila[0].strip()
        email = fila[1].strip() if len(fila) > 1 else ""
        cargo = fila[2].strip() if len(fila) > 2 else ""
        base = slug_username(nombre)
        username, sufijo = base, 1
        while con.execute(
            "SELECT 1 FROM usuarios WHERE username = ?", (username,)
        ).fetchone():
            sufijo += 1
            username = slug_username(nombre, sufijo)
        password = os.environ.get("PASSWORD_INICIAL", "cambiar1234")
        con.execute(
            "INSERT INTO usuarios (nombre, email, username, password_hash, rol, cargo) "
            "VALUES (?, ?, ?, ?, 'miembro', ?)",
            (nombre, email, username, generate_password_hash(password), cargo),
        )
        print(f"  + {nombre} -> usuario: {username} / contraseña inicial: {password}")
        nuevos += 1
    return nuevos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", help="CSV con los miembros (nombre,email,cargo)")
    parser.add_argument("--reset", action="store_true", help="Reinicia la base de datos")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()

    if args.reset and os.path.exists(args.db):
        os.remove(args.db)
        print("Base de datos eliminada.")

    init_db(args.db)
    con = sqlite3.connect(args.db)
    try:
        hay_admin = con.execute(
            "SELECT 1 FROM usuarios WHERE rol = 'admin'"
        ).fetchone()
        if not hay_admin:
            print("Creando el usuario de administración.")
            username = os.environ.get("ADMIN_USERNAME", "").strip()
            password = os.environ.get("ADMIN_PASSWORD", "")
            if not username:
                username = input("Usuario administrador [presidente]: ").strip() or "presidente"
            if not password:
                password = getpass.getpass("Contraseña administrador (mín. 8): ")
            if len(password) < 8:
                sys.exit("La contraseña debe tener al menos 8 caracteres.")
            crear_admin(con, username, password)
            con.commit()
            print(f"Administrador creado: {username}")
        else:
            print("Ya existe un usuario de administración.")

        if args.csv:
            print(f"Cargando miembros desde {args.csv}:")
            n = cargar_miembros(con, args.csv)
            con.commit()
            print(f"{n} miembros cargados.")
    finally:
        con.close()
    print("Listo.")


if __name__ == "__main__":
    main()
