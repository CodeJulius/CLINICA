"""Vista 1: chat del paciente. Las consultas van a la API de IA; las citas se reservan con un flujo guiado."""
import re
import time
import uuid

import streamlit as st

from src import ajustes, asistente, ui

cfg = ajustes.cargar()

ui.hero(
    f"Asistente virtual de {cfg['clinica_nombre']}",
    "Pregunta lo que necesites o reserva tu cita en minutos, a cualquier hora.",
    ["🕒 Atención 24/7", "💬 Consultas con IA", "📅 Reserva de citas", "📧 Confirmación por correo", "🚨 Detección de urgencias"],
)


def _enviar(mostrar, texto=None):
    """Callback de botones: deja el mensaje pendiente para procesarlo en la siguiente ejecución."""
    st.session_state.pendiente = (mostrar, texto or mostrar)


def _nueva_conversacion():
    for k in ("mensajes", "estado", "sid", "pendiente"):
        st.session_state.pop(k, None)


def _palabras(texto):
    """Efecto de escritura progresiva."""
    for trozo in re.findall(r"\S+\s*", texto):
        yield trozo
        time.sleep(0.012)


if "mensajes" not in st.session_state:
    st.session_state.mensajes = [{
        "role": "assistant", "fuente": "local", "opciones": [],
        "content": f"¡Hola! Soy **{cfg['asistente_nombre']}**, la asistente virtual de {cfg['clinica_nombre']}. "
                   "Puedes preguntarme lo que necesites sobre la clínica o tu salud, y también puedo reservar tu cita. "
                   "¿En qué te ayudo?",
    }]
    st.session_state.estado = {"fase": "libre", "esperando": None, "datos": {}}
    st.session_state.sid = uuid.uuid4().hex[:8]

estado = st.session_state.estado
mensajes = st.session_state.mensajes

# ---------- Barra lateral: solo información de la clínica ----------
with st.sidebar:
    ui.tarjeta("Información", [
        (f"📍 {cfg['clinica_direccion']}", None),
        (f"📞 {cfg['clinica_telefono']}", None),
        (f"🕒 {cfg['clinica_horario']}", None),
    ])
    st.button("🔄 Nueva conversación", on_click=_nueva_conversacion, use_container_width=True)

# ---------- Entrada ----------
entrada = st.chat_input("Escribe tu consulta o pide tu cita...")
pendiente = (entrada, entrada) if entrada else st.session_state.pop("pendiente", None)

# ---------- Accesos rápidos (solo al inicio) ----------
if len(mensajes) == 1 and not pendiente:
    rapidos = [("📅 Reservar una cita", "Quiero reservar una cita"),
               ("🕒 Horarios de atención", "¿Cuál es el horario de atención?"),
               ("💲 Precios de consulta", "¿Cuánto cuestan las consultas?"),
               ("📍 ¿Dónde están?", "¿Dónde están ubicados?")]
    for col, (etiqueta, texto) in zip(st.columns(len(rapidos)), rapidos):
        col.button(etiqueta, on_click=_enviar, args=(etiqueta, texto), use_container_width=True, key=f"rap_{etiqueta}")

# ---------- Conversación ----------
for m in mensajes:
    with st.chat_message(m["role"], avatar="🩺" if m["role"] == "assistant" else "🧑"):
        st.markdown(m["content"])
        if m.get("fuente") == "local-fallback":
            st.caption("⚠️ La IA no respondió; usé la información local de la clínica.")

# Botones de respuesta rápida del último mensaje del asistente
ultimo = mensajes[-1]
if not pendiente and ultimo["role"] == "assistant" and ultimo.get("opciones"):
    ops = ultimo["opciones"]
    por_fila = 4
    for i in range(0, len(ops), por_fila):
        fila = ops[i:i + por_fila]
        for col, (j, (etiqueta, texto)) in zip(st.columns(por_fila), enumerate(fila, start=i)):
            col.button(etiqueta, key=f"op_{len(mensajes)}_{j}", on_click=_enviar,
                       args=(etiqueta, texto), use_container_width=True)

# ---------- Procesar mensaje ----------
if pendiente:
    mostrar, texto = pendiente
    mensajes.append({"role": "user", "content": mostrar})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(mostrar)
    usuario_api = f"{cfg['api_user']}-{st.session_state.sid}" if cfg.get("api_user_por_sesion") else None
    with st.chat_message("assistant", avatar="🩺"):
        with st.spinner(f"{cfg['asistente_nombre']} está escribiendo..."):
            r = asistente.procesar_mensaje(texto, estado, usuario_api=usuario_api)
        st.write_stream(_palabras(r["respuesta"]))
    mensajes.append({"role": "assistant", "content": r["respuesta"], "fuente": r["fuente"],
                     "opciones": r["opciones"]})
    st.rerun()
