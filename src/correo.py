"""Envío de correos con el SMTP configurado. Sin credenciales, se simulan en un log."""
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

from . import ajustes


def ruta_log() -> str:
    return ajustes.ruta("correos_simulados.log")


def enviar_correo(destino: str, asunto: str, html: str):
    """Devuelve (ok, detalle). detalle: 'enviado' | 'simulado' | 'error: ...'"""
    cfg = ajustes.cargar()
    if not (cfg["smtp_user"] and cfg["smtp_password"]):
        os.makedirs(ajustes.data_dir(), exist_ok=True)
        with open(ruta_log(), "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] PARA: {destino}\nASUNTO: {asunto}\n{html}\n{'-' * 60}\n")
        return True, "simulado"
    try:
        msg = EmailMessage()
        msg["From"] = f"{cfg['clinica_nombre']} <{cfg['smtp_user']}>"
        msg["To"] = destino
        msg["Subject"] = asunto
        msg.set_content("Tu cliente de correo no soporta HTML.")
        msg.add_alternative(html, subtype="html")
        puerto = int(cfg["smtp_port"])
        if puerto == 465:
            with smtplib.SMTP_SSL(cfg["smtp_host"], puerto, timeout=20) as s:
                s.login(cfg["smtp_user"], cfg["smtp_password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(cfg["smtp_host"], puerto, timeout=20) as s:
                s.starttls()
                s.login(cfg["smtp_user"], cfg["smtp_password"])
                s.send_message(msg)
        return True, "enviado"
    except Exception as e:
        return False, f"error: {e}"


def _plantilla(titulo: str, contenido: str) -> str:
    c = ajustes.cargar()
    return (
        "<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;border:1px solid #E3EDF1;border-radius:12px;overflow:hidden'>"
        f"<div style='background:#0E7C86;color:#fff;padding:16px 22px'><b>🩺 {c['clinica_nombre']}</b></div>"
        f"<div style='padding:22px;color:#0B2A33'><h2 style='margin-top:0'>{titulo}</h2>{contenido}</div>"
        f"<div style='background:#F4F8FA;padding:12px 22px;font-size:12px;color:#5B7480'>{c['clinica_direccion']} · {c['clinica_telefono']}</div>"
        "</div>"
    )


def _detalle_cita(c: dict) -> str:
    return (
        f"<ul><li><b>Paciente:</b> {c['nombre']}</li>"
        f"<li><b>Especialidad:</b> {c['especialidad']}</li>"
        f"<li><b>Fecha:</b> {c['fecha']}</li>"
        f"<li><b>Hora:</b> {c['hora']}</li>"
        f"<li><b>Lugar:</b> {ajustes.cargar()['clinica_direccion']}</li></ul>"
    )


def correo_confirmacion(c: dict):
    html = _plantilla("✅ Cita confirmada", f"<p>Hola {c['nombre']}, tu cita fue registrada:</p>{_detalle_cita(c)}"
                      f"<p>Para cambios llama al {ajustes.cargar()['clinica_telefono']}.</p>")
    return enviar_correo(c["correo"], f"Confirmación de cita - {ajustes.cargar()['clinica_nombre']}", html)


def correo_recordatorio(c: dict):
    html = _plantilla("⏰ Tu cita es mañana", f"<p>Hola {c['nombre']}, te esperamos:</p>{_detalle_cita(c)}"
                      "<p>Llega 10 minutos antes y trae tu DNI.</p>")
    return enviar_correo(c["correo"], f"Recordatorio de cita - {ajustes.cargar()['clinica_nombre']}", html)


def correo_resumen_clinica(destino: str, fecha: str, resumen: str, n_citas: int):
    cuerpo = resumen.replace("\n", "<br>")
    html = _plantilla(f"📊 Resumen del día {fecha}", f"<p><b>Citas del día:</b> {n_citas}</p><p>{cuerpo}</p>")
    return enviar_correo(destino, f"Resumen diario {fecha} - {ajustes.cargar()['clinica_nombre']}", html)
