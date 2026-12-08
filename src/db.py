"""Base de datos SQLite: citas (atenciones) y consultas del asistente."""
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from . import ajustes

ESTADOS = ["Confirmada", "Atendida", "Cancelada", "No asistió"]


@contextmanager
def conexion():
    ruta = ajustes.ruta("clinica.db")
    import os
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    con = sqlite3.connect(ruta)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db():
    with conexion() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS citas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                dni TEXT NOT NULL,
                celular TEXT NOT NULL DEFAULT '',
                correo TEXT NOT NULL,
                especialidad TEXT NOT NULL,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'Confirmada',
                recordatorio_enviado INTEGER NOT NULL DEFAULT 0,
                origen TEXT NOT NULL DEFAULT 'chatbot',
                creado_en TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS consultas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                pregunta TEXT NOT NULL,
                urgencia TEXT NOT NULL,
                categoria TEXT NOT NULL
            );
            """
        )
        columnas = [f["name"] for f in con.execute("PRAGMA table_info(citas)")]
        if "celular" not in columnas:  # migración de bases anteriores
            con.execute("ALTER TABLE citas ADD COLUMN celular TEXT NOT NULL DEFAULT ''")


# ---------- Citas ----------
def horas_ocupadas(especialidad, fecha) -> set:
    with conexion() as con:
        filas = con.execute(
            "SELECT hora FROM citas WHERE especialidad=? AND fecha=? AND estado IN ('Confirmada','Atendida')",
            (especialidad, fecha),
        ).fetchall()
    return {f["hora"] for f in filas}


def horario_ocupado(especialidad, fecha, hora) -> bool:
    return hora in horas_ocupadas(especialidad, fecha)


def crear_cita(nombre, dni, correo, especialidad, fecha, hora, origen="chatbot", celular="") -> int:
    if horario_ocupado(especialidad, fecha, hora):
        raise ValueError("Ese horario ya está ocupado.")
    with conexion() as con:
        cur = con.execute(
            "INSERT INTO citas (nombre, dni, celular, correo, especialidad, fecha, hora, origen, creado_en) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (nombre, dni, celular, correo, especialidad, fecha, hora, origen,
             datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def listar_citas(fecha=None) -> list:
    with conexion() as con:
        if fecha:
            filas = con.execute("SELECT * FROM citas WHERE fecha=? ORDER BY hora", (fecha,)).fetchall()
        else:
            filas = con.execute("SELECT * FROM citas ORDER BY fecha, hora").fetchall()
    return [dict(f) for f in filas]


def actualizar_estado(cita_id: int, estado: str):
    if estado not in ESTADOS:
        raise ValueError("Estado no válido")
    with conexion() as con:
        con.execute("UPDATE citas SET estado=? WHERE id=?", (estado, cita_id))


def citas_para_recordatorio() -> list:
    """Citas confirmadas de mañana a las que aún no se les envió recordatorio."""
    manana = (date.today() + timedelta(days=1)).isoformat()
    with conexion() as con:
        filas = con.execute(
            "SELECT * FROM citas WHERE fecha=? AND estado='Confirmada' AND recordatorio_enviado=0",
            (manana,),
        ).fetchall()
    return [dict(f) for f in filas]


def marcar_recordatorio(cita_id: int):
    with conexion() as con:
        con.execute("UPDATE citas SET recordatorio_enviado=1 WHERE id=?", (cita_id,))


# ---------- Consultas ----------
def registrar_consulta(pregunta, urgencia, categoria):
    ahora = datetime.now()
    with conexion() as con:
        con.execute(
            "INSERT INTO consultas (fecha, hora, pregunta, urgencia, categoria) VALUES (?,?,?,?,?)",
            (ahora.date().isoformat(), ahora.strftime("%H:%M"), pregunta, urgencia, categoria),
        )


def listar_consultas(fecha=None) -> list:
    with conexion() as con:
        if fecha:
            filas = con.execute("SELECT * FROM consultas WHERE fecha=? ORDER BY id", (fecha,)).fetchall()
        else:
            filas = con.execute("SELECT * FROM consultas ORDER BY id").fetchall()
    return [dict(f) for f in filas]
