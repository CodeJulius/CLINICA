"""Punto de entrada: navegación superior con 3 vistas."""
import streamlit as st

from src import ajustes, db, ui

cfg = ajustes.cargar()
st.set_page_config(page_title=f"{cfg['clinica_nombre']} · Asistente virtual", page_icon="🩺", layout="wide")
db.init_db()
ui.aplicar_estilos()

pagina = st.navigation(
    [
        st.Page("views/chat.py", title="Asistente virtual", icon="💬", default=True),
        st.Page("views/panel.py", title="Panel de la clínica", icon="📊"),
        st.Page("views/configuracion.py", title="Configuración", icon="⚙️"),
    ],
    position="top",
)
pagina.run()
