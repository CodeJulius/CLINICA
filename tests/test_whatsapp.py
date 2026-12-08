import pytest

from src import whatsapp

CITA = dict(nombre="Ana Pérez", especialidad="Cardiología", fecha="2030-01-07", hora="10:00", celular="987654321")


def test_agrega_codigo_de_pais():
    assert whatsapp.normalizar_numero("987654321") == "51987654321"
    assert whatsapp.normalizar_numero("987 654 321") == "51987654321"
    assert whatsapp.normalizar_numero("+51 987654321") == "51987654321"


def test_celular_invalido():
    with pytest.raises(ValueError):
        whatsapp.normalizar_numero("12345")


def test_envia_con_el_formato_de_la_api(monkeypatch):
    enviado = {}

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"status": "success", "message": "Mensaje enviado correctamente", "number": "51987654321"}

    def falso_post(url, json, timeout):
        enviado.update(url=url, json=json)
        return Resp()

    monkeypatch.setattr(whatsapp.requests, "post", falso_post)
    ok, det = whatsapp.enviar_confirmacion(CITA)
    assert ok and det == "Mensaje enviado correctamente"
    assert enviado["url"] == "http://localhost:3008/v1/messages"
    assert enviado["json"]["number"] == "51987654321"
    assert "07/01/2030" in enviado["json"]["message"] and "10:00" in enviado["json"]["message"]


def test_error_de_la_api(monkeypatch):
    def falla(url, json, timeout):
        raise ConnectionError("API apagada")
    monkeypatch.setattr(whatsapp.requests, "post", falla)
    ok, det = whatsapp.enviar_confirmacion(CITA)
    assert not ok and det.startswith("error:")
