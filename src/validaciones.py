"""Validaciones de datos de la cita."""
import re
from datetime import date, datetime

from . import ajustes, db


def validar_dni(dni) -> bool:
    return bool(re.fullmatch(r"\d{8}", str(dni).strip()))


def validar_celular(celular) -> bool:
    """Celular peruano: 9 dígitos que empiezan con 9."""
    return bool(re.fullmatch(r"9\d{8}", re.sub(r"\D", "", str(celular))))


def validar_correo(correo) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", str(correo).strip()))


def validar_fecha(fecha: date, hoy: date = None):
    """Devuelve (ok, mensaje)."""
    hoy = hoy or date.today()
    if fecha < hoy:
        return False, "Esa fecha ya pasó."
    if fecha.weekday() not in ajustes.DIAS_ATENCION:
        return False, "Solo atendemos de lunes a sábado."
    return True, ""


def validar_hora(hora: str):
    """Devuelve (ok, mensaje, hora_normalizada)."""
    try:
        h = datetime.strptime(str(hora), "%H:%M").strftime("%H:%M")
    except ValueError:
        return False, "No entendí la hora.", hora
    slots = ajustes.horas_atencion()
    if h not in slots:
        return False, f"Atendemos citas cada hora, de {slots[0]} a {slots[-1]}.", h
    return True, "", h


def horas_libres(especialidad: str, fecha_iso: str, ahora: datetime = None) -> list:
    ahora = ahora or datetime.now()
    ocupadas = db.horas_ocupadas(especialidad, fecha_iso)
    libres = [h for h in ajustes.horas_atencion() if h not in ocupadas]
    if fecha_iso == ahora.date().isoformat():
        libres = [h for h in libres if h > ahora.strftime("%H:%M")]
    return libres
