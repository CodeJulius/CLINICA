from src import ia

CRUDO = (r'La **fotosíntesis** es un proceso.\n\n\u003cImage alt\u003d\"Diagrama\" caption\u003d\"Esquema\" '
         r'src\u003d\"image_agent_tag_1\"/\u003e\n\nPoros llamados \u003cExpansion term\u003d\"estomas\"\u003e'
         r'Poros microscópicos\u003c/Expansion\u003e en las hojas.')


def test_limpiar_respuesta_quita_etiquetas_y_escapes():
    limpio = ia.limpiar_respuesta(CRUDO)
    assert "<" not in limpio and "\\u" not in limpio and "\\n" not in limpio
    assert "image_agent_tag" not in limpio
    assert "estomas (Poros microscópicos)" in limpio
    assert "\n" in limpio


def test_preguntar_usa_formato_de_la_api(monkeypatch):
    enviado = {}

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"status": "success", "respuesta": "Hola"}

    def falso_post(url, json, timeout):
        enviado.update(url=url, json=json)
        return Resp()

    monkeypatch.setattr(ia.requests, "post", falso_post)
    assert ia.preguntar("¿Qué tal?") == "Hola"
    assert enviado["url"] == "http://localhost:5001/"
    assert enviado["json"] == {"Q": "¿Qué tal?", "IdUser": "Juliood", "Files": []}


def test_si_la_ia_responde_json_se_extrae_solo_el_texto():
    crudo = ('{"respuesta": "Hola, soy Claudia. ¿En qué te ayudo?", "urgencia": "normal", "categoria": "otro", '
             '"datos_cita": {"nombre": null}, "confirmado": false}')
    assert ia.limpiar_respuesta(crudo) == "Hola, soy Claudia. ¿En qué te ayudo?"
    assert "{" not in ia.limpiar_respuesta("```json\n" + crudo + "\n```")
