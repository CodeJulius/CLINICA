"""Pruebas de humo: cada vista carga sin errores."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent


def _abrir(vista, admin=False):
    at = AppTest.from_file(str(RAIZ / vista), default_timeout=30)
    if admin:
        at.session_state["admin"] = True
    return at.run()


def test_chat_carga_y_responde_a_urgencia():
    at = _abrir("views/chat.py")
    assert not at.exception
    at.chat_input[0].set_value("Tengo dolor de pecho").run()
    assert not at.exception
    assert any("SAMU" in m.markdown[0].value for m in at.chat_message if m.markdown)


def test_panel_pide_clave_y_luego_carga():
    assert not _abrir("views/panel.py").exception
    at = _abrir("views/panel.py", admin=True)
    assert not at.exception and len(at.tabs) == 4


def test_configuracion_carga():
    at = _abrir("views/configuracion.py", admin=True)
    assert not at.exception and len(at.tabs) == 4


def test_chat_no_muestra_datos_de_cita_y_ofrece_botones():
    at = _abrir("views/chat.py")
    assert not any("Tu cita" in m.value for m in at.markdown)
    at.chat_input[0].set_value("Quiero una cita").run()
    assert not at.exception
    assert any("especialidad" in m.markdown[0].value.lower() for m in at.chat_message if m.markdown)
    assert len(at.button) >= 7  # botones de especialidades


def test_panel_muestra_datos_del_paciente_con_botones_de_envio():
    from src import db
    db.crear_cita("Ana Pérez", "12345678", "ana@mail.com", "Cardiología", "2030-01-07", "10:00", celular="987654321")
    at = _abrir("views/panel.py", admin=True)
    assert not at.exception
    textos = " ".join(m.value for m in at.markdown)
    assert "Ana Pérez" in textos and "987654321" in textos and "ana@mail.com" in textos
    etiquetas = [b.label for b in at.button]
    assert any("Correo" in e for e in etiquetas)
    assert any("WhatsApp" in e for e in etiquetas)
    assert all(not b.disabled for b in at.button if "WhatsApp" in b.label)


def test_panel_con_citas_sin_atender_no_falla_en_ingresos():
    from src import db
    db.crear_cita("Julio Cesar", "74895131", "j@pj.gob.pe", "Cardiología", "2030-12-12", "13:00", celular="900223099")
    at = _abrir("views/panel.py", admin=True)
    assert not at.exception
    assert any(m.label.startswith("Ingresos") and m.value == "S/ 0" for m in at.metric)


def test_boton_whatsapp_envia_y_avisa(monkeypatch):
    from src import db, whatsapp
    enviados = []
    monkeypatch.setattr(whatsapp, "enviar_confirmacion", lambda cita: (enviados.append(cita["celular"]) or True, "ok"))
    db.crear_cita("Ana Pérez", "12345678", "ana@mail.com", "Cardiología", "2030-01-07", "10:00", celular="987654321")
    at = _abrir("views/panel.py", admin=True)
    [b for b in at.button if "WhatsApp" in b.label][0].click().run()
    assert not at.exception and enviados == ["987654321"]
