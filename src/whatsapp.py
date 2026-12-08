"""Envío de mensajes por WhatsApp mediante tu API local.

POST {wa_url}  con  {"number": "51923105956", "message": "texto"}
Respuesta correcta: {"status": "success", "message": "Mensaje enviado correctamente", "number": "..."}
"""
import re
from datetime import date

import requests

from . import ajustes


def normalizar_numero(celular) -> str:
    """Toma el celular de 9 dígitos y le antepone el código de Perú: 987654321 -> 51987654321."""
    digitos = re.sub(r"\D", "", str(celular or ""))[-9:]
    if len(digitos) != 9 or not digitos.startswith("9"):
        raise ValueError("El celular debe tener 9 dígitos y empezar con 9.")
    return "51" + digitos


def mensaje_cita(cita: dict) -> str:
    c = ajustes.cargar()
    d = date.fromisoformat(cita["fecha"])
    return (
        f"Hola {cita['nombre']}, tu cita en {c['clinica_nombre']} está confirmada.\n\n"
        f"Especialidad: {cita['especialidad']}\n"
        f"Fecha: {d:%d/%m/%Y}\n"
        f"Hora: {cita['hora']}\n"
        f"Lugar: {c['clinica_direccion']}\n\n"
        f"Llega 10 minutos antes y trae tu DNI. Para cambios llama al {c['clinica_telefono']}."
    )


def enviar_confirmacion(cita: dict):
    """Devuelve (ok, detalle). detalle: mensaje de la API o 'error: ...'"""
    try:
        numero = normalizar_numero(cita.get("celular"))
        r = requests.post(
            ajustes.cargar()["wa_url"],
            json={"number": numero, "message": mensaje_cita(cita)},
            timeout=20,
        )
        r.raise_for_status()
        data = r.json()
        if str(data.get("status", "")).lower() == "success":
            return True, data.get("message", "Mensaje enviado correctamente")
        return False, f"error: {data}"
    except Exception as e:
        return False, f"error: {e}"
