"""Vista 3: configuración (API de IA, correo de origen, datos de la clínica, seguridad)."""
import time

import pandas as pd
import streamlit as st

from src import ajustes, correo, ia, ui

ui.requerir_admin()
ui.boton_salir()
cfg = ajustes.cargar()

ui.hero("Configuración", "Conecta la IA, el correo de envío y los datos de tu clínica",
        ["🤖 API de IA", "📧 Correo de origen", "🏥 Clínica y horarios", "🔐 Seguridad"])

t_ia, t_correo, t_clinica, t_seg = st.tabs(
    ["🤖 Asistente de IA", "📧 Correo de envío", "🏥 Clínica y horarios", "🔐 Seguridad"])

# ---------- IA ----------
with t_ia:
    with st.form("f_ia"):
        url = st.text_input("URL de la API", cfg["api_url"], help="Endpoint local que recibe POST {Q, IdUser, Files}")
        user = st.text_input("IdUser", cfg["api_user"])
        wa_url = st.text_input("URL de la API de WhatsApp", cfg["wa_url"], help="POST {number, message}")
        timeout = st.number_input("Tiempo máximo de espera (segundos)", 5, 300, int(cfg["api_timeout"]))
        asistente = st.text_input("Nombre del asistente", cfg["asistente_nombre"])
        usar = st.checkbox("Usar la IA para responder las consultas", value=bool(cfg["usar_ia"]))
        por_sesion = st.checkbox("Usar un IdUser distinto por conversación (memoria separada por paciente)",
                                 value=bool(cfg["api_user_por_sesion"]),
                                 help="La API recordará cada conversación por separado. Déjalo apagado si tu API solo acepta el IdUser fijo.")
        if st.form_submit_button("💾 Guardar", type="primary"):
            ajustes.guardar({"api_url": url.strip(), "api_user": user.strip(), "wa_url": wa_url.strip(), "api_timeout": int(timeout),
                             "asistente_nombre": asistente.strip() or "Sofía", "usar_ia": usar,
                             "api_user_por_sesion": por_sesion})
            st.success("Configuración de IA guardada.")
    st.caption("Si estás en Docker, usa http://host.docker.internal:5001/ para llegar a la API de tu PC.")
    if st.button("🔌 Probar conexión con la API"):
        t0 = time.time()
        try:
            resp = ia.preguntar("Responde solo con la palabra OK.")
            st.success(f"Conectado en {time.time() - t0:.1f} s. Respuesta: {resp[:120]}")
        except Exception as e:
            st.error(f"No se pudo conectar: {e}")

# ---------- Correo ----------
with t_correo:
    st.info("Para Gmail activa la verificación en 2 pasos y crea una **contraseña de aplicación**. "
            "Si dejas usuario o contraseña vacíos, los correos se simulan.")
    with st.form("f_correo"):
        c1, c2 = st.columns([3, 1])
        host = c1.text_input("Servidor SMTP", cfg["smtp_host"])
        puerto = c2.number_input("Puerto", 1, 65535, int(cfg["smtp_port"]), help="465 = SSL, 587 = STARTTLS")
        origen = st.text_input("Correo de origen (remitente)", cfg["smtp_user"])
        clave = st.text_input("Contraseña de aplicación", cfg["smtp_password"], type="password")
        destino = st.text_input("Correo de la clínica (recibe el resumen diario)", cfg["correo_clinica"])
        if st.form_submit_button("💾 Guardar", type="primary"):
            ajustes.guardar({"smtp_host": host.strip(), "smtp_port": int(puerto), "smtp_user": origen.strip(),
                             "smtp_password": clave, "correo_clinica": destino.strip()})
            st.success("Configuración de correo guardada.")
    prueba = st.text_input("Enviar correo de prueba a", cfg["correo_clinica"] or cfg["smtp_user"])
    if st.button("📨 Enviar correo de prueba") and prueba:
        ok, det = correo.enviar_correo(
            prueba, "Prueba de correo - Asistente virtual",
            "<h3>¡Funciona! ✅</h3><p>Este es un correo de prueba del asistente virtual.</p>")
        (st.success if ok else st.error)(f"Resultado: {det}")

# ---------- Clínica ----------
with t_clinica:
    with st.form("f_clinica"):
        nombre = st.text_input("Nombre de la clínica", cfg["clinica_nombre"])
        c1, c2 = st.columns(2)
        direccion = c1.text_input("Dirección", cfg["clinica_direccion"])
        telefono = c2.text_input("Teléfono", cfg["clinica_telefono"])
        horario = st.text_input("Horario (texto que verá el paciente)", cfg["clinica_horario"])
        h1, h2 = st.columns(2)
        h_ini = h1.number_input("Primera cita del día (hora)", 0, 23, int(cfg["hora_inicio"]))
        h_fin = h2.number_input("Fin de atención (hora)", 1, 24, int(cfg["hora_fin"]),
                                help="La última cita empieza una hora antes.")
        st.write("**Especialidades y precios** (puedes agregar o borrar filas)")
        editado = st.data_editor(
            pd.DataFrame(cfg["especialidades"]), num_rows="dynamic", hide_index=True,
            column_config={"nombre": "Especialidad",
                           "precio": st.column_config.NumberColumn("Precio (S/)", min_value=0)})
        if st.form_submit_button("💾 Guardar", type="primary"):
            lista = [{"nombre": str(r.nombre).strip(), "precio": int(r.precio) if pd.notna(r.precio) else 0}
                     for r in editado.itertuples() if pd.notna(r.nombre) and str(r.nombre).strip()]
            if h_ini >= h_fin:
                st.error("La hora de inicio debe ser menor a la de fin.")
            elif not lista:
                st.error("Agrega al menos una especialidad.")
            else:
                ajustes.guardar({"clinica_nombre": nombre.strip(), "clinica_direccion": direccion.strip(),
                                 "clinica_telefono": telefono.strip(), "clinica_horario": horario.strip(),
                                 "hora_inicio": int(h_ini), "hora_fin": int(h_fin), "especialidades": lista})
                st.success("Datos de la clínica guardados.")

# ---------- Seguridad ----------
with t_seg:
    with st.form("f_seg"):
        actual = st.text_input("Contraseña actual", type="password")
        nueva = st.text_input("Nueva contraseña", type="password")
        repetir = st.text_input("Repite la nueva contraseña", type="password")
        if st.form_submit_button("🔐 Cambiar contraseña", type="primary"):
            if actual != cfg["admin_password"]:
                st.error("La contraseña actual no es correcta.")
            elif len(nueva) < 6 or nueva != repetir:
                st.error("La nueva contraseña debe tener 6 o más caracteres y coincidir en ambos campos.")
            else:
                ajustes.guardar({"admin_password": nueva})
                st.success("Contraseña actualizada.")
