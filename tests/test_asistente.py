import os
from datetime import datetime

from src import ajustes, asistente as a, correo, db, ia

AHORA = datetime(2030, 1, 1, 9, 0)  # martes


def chat(estado, texto):
    return a.procesar_mensaje(texto, estado, AHORA)


def api_falsa(monkeypatch, respuesta="Respuesta de la IA"):
    recibidos = []

    def falso(pregunta, archivos=None, usuario=None):
        recibidos.append((pregunta, usuario))
        return respuesta

    monkeypatch.setattr(ia, "preguntar", falso)
    return recibidos


def test_extraer_todo_en_un_mensaje():
    ext = a.extraer("Quiero cita de pediatría mañana a las 10 am, soy Luis Gómez, dni 87654321, "
                    "cel +51 987 654 321, luis@mail.com", None, AHORA.date())
    assert ext == {"correo": "luis@mail.com", "celular": "987654321", "dni": "87654321",
                   "especialidad": "Pediatría", "fecha": "2030-01-02", "hora": "10:00", "nombre": "Luis Gómez"}


def test_fechas_y_horas():
    hoy = AHORA.date()
    assert a.parsear_fecha("el viernes", hoy).isoformat() == "2030-01-04"
    assert a.parsear_fecha("15/01", hoy).isoformat() == "2030-01-15"
    assert a.parsear_fecha("10 de la manana", hoy) is None
    assert a.parsear_hora("a las 3") == "15:00"
    assert a.parsear_hora("10 de la manana") == "10:00"
    assert a.parsear_hora("15:30") == "15:30"


def test_urgencia_no_reserva():
    r = chat({}, "Tengo dolor fuerte en el pecho y me falta el aire")
    assert r["urgencia"] == "urgente" and "SAMU" in r["respuesta"]
    assert db.listar_consultas()[0]["urgencia"] == "urgente"


def test_definicion_de_enfermedad_va_a_la_api_y_no_es_urgencia(monkeypatch):
    recibidos = api_falsa(monkeypatch, "Un infarto es...")
    r = chat({}, "¿Qué es un infarto?")
    assert r["urgencia"] == "normal" and r["fuente"] == "ia"
    assert recibidos == [("¿Qué es un infarto?", None)]


def test_la_api_recibe_solo_la_consulta_sin_historial(monkeypatch):
    recibidos = api_falsa(monkeypatch)
    chat({}, "hola")
    chat({}, "¿Qué es la gastritis?")
    assert [p for p, _ in recibidos] == ["hola", "¿Qué es la gastritis?"]


def test_usuario_api_por_conversacion(monkeypatch):
    recibidos = api_falsa(monkeypatch)
    a.procesar_mensaje("hola", {}, AHORA, usuario_api="Juliood-abc")
    assert recibidos[0][1] == "Juliood-abc"


def test_reserva_completa_guarda_y_envia_correo_solo_al_confirmar():
    e = {}
    r = chat(e, "Quiero una cita")
    assert len(r["opciones"]) == len(ajustes.especialidades())
    assert "fecha" in chat(e, "cardiología")["respuesta"].lower()
    assert "libres" in chat(e, "el viernes")["respuesta"].lower()
    assert "nombre" in chat(e, "a las 10")["respuesta"].lower()
    assert "DNI" in chat(e, "Ana Pérez")["respuesta"]
    assert "celular" in chat(e, "12345678")["respuesta"].lower()
    assert "correo" in chat(e, "987654321")["respuesta"].lower()
    r = chat(e, "ana@mail.com")
    assert "Confirmas" in r["respuesta"] and "987654321" in r["respuesta"]
    assert [x[1] for x in r["opciones"]] == ["sí", "no", "cancelar"]
    # todavía NO se guarda ni se envía nada
    assert db.listar_citas() == [] and not os.path.exists(correo.ruta_log())

    r = chat(e, "sí")
    assert r["cita_id"] and "Cita confirmada" in r["respuesta"]
    cita = db.listar_citas()[0]
    assert (cita["especialidad"], cita["fecha"], cita["hora"], cita["celular"]) == (
        "Cardiología", "2030-01-04", "10:00", "987654321")
    assert os.path.exists(correo.ruta_log()) and e["fase"] == "libre"


def test_reserva_en_un_solo_mensaje_pide_confirmacion():
    e = {}
    r = chat(e, "Quiero una cita de pediatría mañana a las 10, soy Luis Gómez, 87654321, 987654321, luis@mail.com")
    assert e["fase"] == "confirmar" and db.listar_citas() == []
    assert chat(e, "ok")["cita_id"]


def test_horario_ocupado_ofrece_otra_hora():
    db.crear_cita("Otro", "11111111", "o@m.com", "Cardiología", "2030-01-04", "10:00")
    e = {}
    chat(e, "Quiero una cita")
    chat(e, "cardiología")
    r = chat(e, "el viernes a las 10")
    assert "no está disponible" in r["respuesta"]
    assert "10:00" not in [t for _, t in r["opciones"]]


def test_opciones_de_fecha_son_dias_validos():
    e = {}
    chat(e, "Quiero una cita")
    r = chat(e, "cardiología")
    fechas = [t for _, t in r["opciones"] if t != "cancelar"]
    assert fechas and all(datetime.fromisoformat(f).weekday() != 6 for f in fechas)


def test_domingo_rechazado():
    e = {}
    chat(e, "Quiero una cita de cardiología")
    assert "lunes a sábado" in chat(e, "el domingo")["respuesta"]


def test_cancelar_proceso():
    e = {}
    chat(e, "Quiero una cita")
    assert "cancelé" in chat(e, "mejor cancelar")["respuesta"]
    assert e["fase"] == "libre"


def test_corregir_un_dato_en_la_confirmacion():
    e = {}
    chat(e, "Quiero una cita de pediatría mañana a las 10, soy Luis Gómez, 87654321, 987654321, luis@mail.com")
    r = chat(e, "no")
    assert "corregir" in r["respuesta"].lower() and len(r["opciones"]) == 7
    r = chat(e, "cambiar hora")
    assert "hora" in r["respuesta"].lower() and e["fase"] == "reserva"
    r = chat(e, "11:00")
    assert e["fase"] == "confirmar" and "11:00" in r["respuesta"]


def test_pregunta_informativa_usa_ia(monkeypatch):
    api_falsa(monkeypatch)
    r = chat({}, "¿Cuánto cuesta cardiología?")
    assert r["respuesta"] == "Respuesta de la IA" and r["fuente"] == "ia"
    assert db.listar_consultas()[0]["categoria"] == "precios"


def test_si_la_api_falla_responde_local(monkeypatch):
    def falla(p, archivos=None, usuario=None):
        raise ConnectionError("sin api")
    monkeypatch.setattr(ia, "preguntar", falla)
    r = chat({}, "¿Cuánto cuesta cardiología?")
    assert r["fuente"] == "local-fallback" and "S/ 120" in r["respuesta"]


def test_pregunta_durante_reserva_y_retoma(monkeypatch):
    api_falsa(monkeypatch, "Cuesta S/ 120.")
    e = {}
    chat(e, "Quiero una cita")
    r = chat(e, "¿Cuánto cuesta cardiología?")
    assert "Cuesta S/ 120." in r["respuesta"] and "especialidad" in r["respuesta"].lower()
