"""Vista 2: panel de la clínica (atenciones, reportes con gráficos, resumen IA y correos)."""
import os
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from src import ajustes, correo, db, ia, recordatorios, ui, validaciones, whatsapp

ui.requerir_admin()
ui.boton_salir()

HOY = date.today()
HOY_ISO = HOY.isoformat()
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
ICONO = {"Confirmada": "🟢", "Atendida": "🔵", "Cancelada": "🔴", "No asistió": "🟠"}
COLS_CITAS = ["id", "nombre", "dni", "celular", "correo", "especialidad", "fecha", "hora", "estado",
              "recordatorio_enviado", "origen", "creado_en"]
COLS_CONS = ["id", "fecha", "hora", "pregunta", "urgencia", "categoria"]
EXPORTAR = ["id", "fecha", "hora", "especialidad", "nombre", "dni", "celular", "correo", "estado", "origen"]
COLOR = "#0E7C86"


# ---------- Callbacks de las filas ----------
def _cambiar_estado(cid, key):
    nuevo = st.session_state[key]
    db.actualizar_estado(int(cid), nuevo)
    for pref in ("aten", "rep"):  # mantiene sincronizadas las dos listas
        st.session_state[f"{pref}_est_{cid}"] = nuevo
    st.toast(f"Estado actualizado: {nuevo}", icon="✅")


def _reenviar_correo(cita):
    _, det = correo.correo_confirmacion(cita)
    if det == "enviado":
        st.toast(f"Correo enviado a {cita['correo']}", icon="📧")
    elif det == "simulado":
        st.toast("Correo simulado: configura el SMTP en Configuración", icon="ℹ️")
    else:
        st.toast(f"No se pudo enviar: {det}", icon="⚠️")


def _enviar_whatsapp(cita):
    ok, det = whatsapp.enviar_confirmacion(cita)
    if ok:
        st.toast(f"WhatsApp enviado correctamente a {cita['nombre']}", icon="✅")
    else:
        st.toast(f"No se pudo enviar el WhatsApp: {det}", icon="⚠️")


def _ver_mas(clave):
    st.session_state[clave] = st.session_state.get(clave, 8) + 8


def lista_citas(vista: pd.DataFrame, pref: str):
    """Una tarjeta por cita, con los datos del paciente y los botones de reenvío."""
    if vista.empty:
        st.info("No hay atenciones para mostrar.")
        return
    clave_n = f"{pref}_n"
    n = st.session_state.get(clave_n, 8)
    for r in vista.head(n).to_dict("records"):
        with st.container(border=True):
            c = st.columns([1.0, 2.3, 2.6, 1.7, 1.2, 1.35], vertical_alignment="center")
            d = date.fromisoformat(r["fecha"])
            c[0].markdown(f"**{DIAS[d.weekday()]} {d:%d/%m}**  \n🕒 {r['hora']}")
            c[1].markdown(f"**{r['nombre']}**  \n🪪 {r['dni']} · 📱 {r['celular'] or '—'}")
            c[2].markdown(f"🩺 {r['especialidad']}  \n✉️ {r['correo']}")
            key = f"{pref}_est_{r['id']}"
            c[3].selectbox("Estado", db.ESTADOS, index=db.ESTADOS.index(r["estado"]), key=key,
                           format_func=lambda e: f"{ICONO[e]} {e}", label_visibility="collapsed",
                           on_change=_cambiar_estado, args=(r["id"], key))
            c[4].button("📧 Correo", key=f"{pref}_mail_{r['id']}", use_container_width=True,
                        help="Reenviar la confirmación por correo", on_click=_reenviar_correo, args=(r,))
            c[5].button("💬 WhatsApp", key=f"{pref}_wa_{r['id']}", use_container_width=True,
                        disabled=not r["celular"], help="Enviar la confirmación por WhatsApp",
                        on_click=_enviar_whatsapp, args=(r,))
    if len(vista) > n:
        st.button(f"Ver más ({len(vista) - n} restantes)", key=f"{pref}_mas", on_click=_ver_mas, args=(clave_n,))


# ---------- Datos ----------
ui.hero("Panel de la clínica", "Gestiona las atenciones, revisa reportes y automatiza los correos",
        ["📅 Atenciones", "📈 Reportes", "🤖 Resumen con IA", "📧 Correos automáticos"])

top = st.columns([6, 1])
top[1].button("🔄 Actualizar", use_container_width=True)

df = pd.DataFrame(db.listar_citas(), columns=COLS_CITAS)
cons = pd.DataFrame(db.listar_consultas(), columns=COLS_CONS)

k = st.columns(5)
k[0].metric("Citas hoy", int(((df.fecha == HOY_ISO) & (df.estado == "Confirmada")).sum()))
k[1].metric("Pendientes", int(((df.fecha >= HOY_ISO) & (df.estado == "Confirmada")).sum()))
k[2].metric("Atendidas", int((df.estado == "Atendida").sum()))
k[3].metric("Consultas al asistente", len(cons))
k[4].metric("Urgencias detectadas", int((cons.urgencia == "urgente").sum()))
st.write("")

tab_aten, tab_nueva, tab_rep, tab_ia = st.tabs(
    ["📅 Atenciones", "➕ Nueva atención", "📈 Reportes", "🤖 Resumen IA y correos"])

# ================= Atenciones =================
with tab_aten:
    f1, f2, f3, f4 = st.columns([1.2, 1.6, 1.6, 1.6])
    periodo = f1.selectbox("Periodo", ["Todas", "Hoy", "Próximos 7 días", "Últimos 30 días"])
    estados = f2.multiselect("Estado", db.ESTADOS, default=db.ESTADOS)
    esps = f3.multiselect("Especialidad", list(ajustes.especialidades()))
    q = f4.text_input("Buscar", placeholder="Nombre, DNI o celular").strip().lower()

    vista = df[df.estado.isin(estados)]
    if esps:
        vista = vista[vista.especialidad.isin(esps)]
    if q:
        vista = vista[vista.nombre.str.lower().str.contains(q, regex=False)
                      | vista.dni.str.contains(q, regex=False) | vista.celular.str.contains(q, regex=False)]
    if periodo == "Hoy":
        vista = vista[vista.fecha == HOY_ISO]
    elif periodo == "Próximos 7 días":
        vista = vista[(vista.fecha >= HOY_ISO) & (vista.fecha <= (HOY + timedelta(days=7)).isoformat())]
    elif periodo == "Últimos 30 días":
        vista = vista[vista.fecha >= (HOY - timedelta(days=30)).isoformat()]
    vista = vista.sort_values(["fecha", "hora"])

    st.caption(f"{len(vista)} atención(es)")
    lista_citas(vista, "aten")
    if not vista.empty:
        st.download_button("⬇️ Descargar CSV", vista[EXPORTAR].to_csv(index=False).encode("utf-8-sig"),
                           "atenciones.csv", "text/csv")

# ================= Nueva atención =================
with tab_nueva:
    st.write("Registra una atención de forma manual (por ejemplo, un paciente que llamó por teléfono).")
    a, b = st.columns(2)
    nombre = a.text_input("Nombre completo")
    dni = a.text_input("DNI", max_chars=8)
    cel = a.text_input("Celular (WhatsApp)", max_chars=12, placeholder="9XXXXXXXX")
    mail = a.text_input("Correo del paciente")
    esp = b.selectbox("Especialidad", list(ajustes.especialidades()))
    fecha = b.date_input("Fecha", value=HOY, min_value=HOY)
    libres = validaciones.horas_libres(esp, fecha.isoformat())
    hora = b.selectbox("Hora (solo horarios libres)", libres) if libres else None
    if not libres:
        b.warning("No hay horarios libres para esa fecha.")
    enviar = st.checkbox("Enviar correo de confirmación al paciente", value=True)

    if st.button("Registrar atención", type="primary", disabled=hora is None):
        ok_f, msg_f = validaciones.validar_fecha(fecha)
        if len(nombre.strip()) < 3:
            st.error("Escribe el nombre completo.")
        elif not validaciones.validar_dni(dni):
            st.error("El DNI debe tener 8 dígitos.")
        elif not validaciones.validar_celular(cel):
            st.error("El celular debe tener 9 dígitos y empezar con 9.")
        elif not validaciones.validar_correo(mail):
            st.error("El correo no es válido.")
        elif not ok_f:
            st.error(msg_f)
        else:
            celular = "".join(ch for ch in cel if ch.isdigit())[-9:]
            try:
                cid = db.crear_cita(nombre.strip().title(), dni, mail.strip(), esp, fecha.isoformat(), hora,
                                    origen="panel", celular=celular)
                st.success(f"Atención registrada (N.° {cid}). Ya aparece en Atenciones y Reportes.")
                if enviar:
                    _, det = correo.correo_confirmacion(dict(
                        nombre=nombre.strip().title(), correo=mail.strip(), especialidad=esp,
                        fecha=fecha.isoformat(), hora=hora))
                    st.info(f"Correo de confirmación: {det}")
            except ValueError:
                st.error("Ese horario ya fue ocupado. Elige otro.")


# ================= Reportes =================
def barras(datos, col, titulo):
    g = datos.groupby(col).size().reset_index(name="total")
    return (alt.Chart(g).mark_bar(color=COLOR, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(x=alt.X(f"{col}:N", sort="-y", title=None, axis=alt.Axis(labelAngle=-30)),
                    y=alt.Y("total:Q", title=None), tooltip=[col, "total"])
            .properties(height=260, width="container", title=titulo))


with tab_rep:
    per = st.radio("Periodo del reporte", ["Últimos 7 días", "Últimos 30 días", "Todo"], horizontal=True, index=1)
    dias = {"Últimos 7 días": 7, "Últimos 30 días": 30}.get(per)
    desde = (HOY - timedelta(days=dias)).isoformat() if dias else "0000-00-00"
    rep = df[df.fecha >= desde]
    rc = cons[cons.fecha >= desde]

    precios = ajustes.especialidades()
    atend = rep[rep.estado == "Atendida"]
    ausentes = int((rep.estado == "No asistió").sum())
    base = len(atend) + ausentes

    def _precio(esp):
        try:
            return float(precios.get(esp, 0))
        except (TypeError, ValueError):
            return 0.0

    ingresos = sum(_precio(e) for e in atend["especialidad"])
    r = st.columns(4)
    r[0].metric("Atenciones registradas", len(rep))
    r[1].metric("Ingresos estimados (atendidas)", f"S/ {ingresos:,.0f}")
    r[2].metric("Ausentismo", f"{(ausentes / base * 100):.0f}%" if base else "—")
    r[3].metric("Consultas respondidas", len(rc))
    st.write("")

    g1, g2 = st.columns(2)
    with g1:
        if rep.empty:
            st.info("Aún no hay citas en este periodo.")
        else:
            st.altair_chart(barras(rep, "especialidad", "Citas por especialidad"))
    with g2:
        if rep.empty:
            st.info("Sin datos de tendencia.")
        else:
            serie = rep.groupby("fecha").size().reset_index(name="citas")
            st.altair_chart(alt.Chart(serie).mark_line(point=True, color=COLOR)
                            .encode(x=alt.X("fecha:T", title=None), y=alt.Y("citas:Q", title=None),
                                    tooltip=["fecha:T", "citas"])
                            .properties(height=260, width="container", title="Citas por día"))
    g3, g4 = st.columns(2)
    with g3:
        if rep.empty:
            st.info("Sin datos de estado.")
        else:
            est = rep.groupby("estado").size().reset_index(name="total")
            st.altair_chart(alt.Chart(est).mark_arc(innerRadius=55)
                            .encode(theta="total:Q",
                                    color=alt.Color("estado:N", title=None, scale=alt.Scale(
                                        domain=db.ESTADOS, range=[COLOR, "#2BB3A3", "#E4572E", "#F2A541"])),
                                    tooltip=["estado", "total"])
                            .properties(height=260, title="Citas por estado"))
    with g4:
        if rc.empty:
            st.info("Aún no hay consultas al asistente.")
        else:
            st.altair_chart(barras(rc, "categoria", "Consultas por tema"))

    urg = rc[rc.urgencia == "urgente"]
    if not urg.empty:
        st.subheader("🚨 Consultas urgentes detectadas")
        st.dataframe(urg[["fecha", "hora", "pregunta"]], hide_index=True)

    st.subheader("👥 Detalle de pacientes y citas")
    lista_citas(rep.sort_values(["fecha", "hora"], ascending=False), "rep")
    if not rep.empty:
        st.download_button("⬇️ Descargar reporte (CSV)", rep[EXPORTAR].to_csv(index=False).encode("utf-8-sig"),
                           "reporte_atenciones.csv", "text/csv")

# ================= Resumen IA y correos =================
with tab_ia:
    cfg = ajustes.cargar()
    izq, der = st.columns(2)
    with izq:
        st.subheader("🤖 Resumen del día con IA")
        if st.button("✨ Generar resumen de hoy"):
            with st.spinner("La IA está analizando el día (puede tardar unos segundos)..."):
                st.session_state.resumen = ia.generar_resumen(db.listar_consultas(HOY_ISO), db.listar_citas(HOY_ISO))
        if st.session_state.get("resumen"):
            st.markdown(st.session_state.resumen)
            destino = st.text_input("Enviar resumen a", value=cfg["correo_clinica"])
            if st.button("📧 Enviar resumen por correo") and destino:
                ok, det = correo.correo_resumen_clinica(destino, HOY_ISO, st.session_state.resumen,
                                                        len(db.listar_citas(HOY_ISO)))
                (st.success if ok else st.error)(f"Resumen: {det}")
    with der:
        st.subheader("⏰ Recordatorios automáticos")
        st.write("Se envían un día antes de la cita. El contenedor `recordatorios` lo hace cada hora; "
                 "aquí puedes ejecutarlo manualmente.")
        if st.button("Enviar recordatorios de mañana ahora"):
            st.success(f"Recordatorios enviados: {recordatorios.enviar_recordatorios()}")
        st.subheader("📨 Bandeja de correos simulados")
        if os.path.exists(correo.ruta_log()):
            with open(correo.ruta_log(), encoding="utf-8") as f:
                st.code(f.read()[-2500:], language="html")
        else:
            st.caption("Sin correos simulados. Si configuraste el SMTP, se envían de verdad.")
