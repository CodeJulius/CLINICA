"""Estilos y componentes visuales compartidos por las tres vistas."""
import html

import streamlit as st

from . import ajustes

CSS = """
<style>
.stApp { background: #F4F8FA; }
header[data-testid="stHeader"] { background: #FFFFFF; border-bottom: 1px solid #E3EDF1; }
.block-container { padding-top: 1.4rem; max-width: 1180px; }
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E3EDF1; }

.hero { background: linear-gradient(135deg, #0B3C49 0%, #0E7C86 60%, #2BB3A3 100%);
        color: #fff; padding: 22px 28px; border-radius: 18px; margin-bottom: 18px;
        box-shadow: 0 6px 20px rgba(14,124,134,.18); }
.hero .marca { font-size: .8rem; letter-spacing: .08em; text-transform: uppercase; opacity: .85; }
.hero h1 { margin: 4px 0 4px 0; font-size: 1.6rem; color: #fff; padding: 0; }
.hero p { margin: 0 0 12px 0; opacity: .92; }
.hero .chip { display: inline-block; background: rgba(255,255,255,.16); border-radius: 999px;
              padding: 4px 12px; margin: 0 8px 4px 0; font-size: .82rem; }

.tarjeta { background: #fff; border: 1px solid #E3EDF1; border-radius: 14px; padding: 14px 16px;
           margin-bottom: 12px; box-shadow: 0 2px 8px rgba(11,60,73,.05); }
.tarjeta h4 { margin: 0 0 8px 0; color: #0B3C49; font-size: .95rem; }
.tarjeta .fila { font-size: .88rem; padding: 2px 0; color: #0B2A33; }
.tarjeta .ok { color: #0E7C86; font-weight: 600; }
.tarjeta .pend { color: #8AA0AA; }

[data-testid="stMetric"] { background: #fff; border: 1px solid #E3EDF1; border-radius: 14px;
                           padding: 12px 16px; box-shadow: 0 2px 8px rgba(11,60,73,.05); }
[data-testid="stMetricLabel"] p { color: #5B7480; font-size: .82rem; }
[data-testid="stMetricValue"] { color: #0B3C49; }

[data-testid="stChatMessage"] { background: #fff; border: 1px solid #E3EDF1; border-radius: 14px;
                                padding: .8rem 1rem; margin-bottom: .6rem; }
div[data-testid="stBottomBlockContainer"] { max-width: 1180px; }

div[data-testid="stVerticalBlockBorderWrapper"] { background: #fff; border-radius: 14px; border-color: #E3EDF1;
                                                   box-shadow: 0 2px 8px rgba(11,60,73,.04); }
.stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 600; }
.stTabs [data-baseweb="tab"] { font-weight: 600; }
</style>
"""


def aplicar_estilos():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(titulo: str, subtitulo: str, chips=None):
    cfg = ajustes.cargar()
    chips_html = "".join(f'<span class="chip">{html.escape(c)}</span>' for c in (chips or []))
    st.markdown(
        f'<div class="hero"><div class="marca">🩺 {html.escape(cfg["clinica_nombre"])}</div>'
        f"<h1>{html.escape(titulo)}</h1><p>{html.escape(subtitulo)}</p>{chips_html}</div>",
        unsafe_allow_html=True,
    )


def tarjeta(titulo: str, filas: list):
    """filas: lista de (texto, resaltado: bool|None)."""
    cuerpo = ""
    for texto, estado in filas:
        clase = "ok" if estado else ("pend" if estado is False else "")
        cuerpo += f'<div class="fila {clase}">{texto}</div>'
    st.markdown(f'<div class="tarjeta"><h4>{html.escape(titulo)}</h4>{cuerpo}</div>', unsafe_allow_html=True)


def requerir_admin():
    """Bloquea la vista hasta ingresar la contraseña de la clínica."""
    if st.session_state.get("admin"):
        return
    hero("Acceso del personal", "Ingresa la contraseña de la clínica para continuar", ["🔐 Zona restringida"])
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        with st.form("login"):
            clave = st.text_input("Contraseña", type="password")
            enviar = st.form_submit_button("Ingresar", type="primary")
        if enviar:
            if clave == ajustes.cargar()["admin_password"]:
                st.session_state.admin = True
                st.rerun()
            else:
                st.error("Contraseña incorrecta")
        st.caption("Contraseña inicial: admin123 (cámbiala en Configuración › Seguridad).")
    st.stop()


def boton_salir():
    with st.sidebar:
        if st.button("🚪 Cerrar sesión"):
            st.session_state.admin = False
            st.rerun()
