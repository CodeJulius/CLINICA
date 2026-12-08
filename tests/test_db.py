from datetime import date, timedelta

import pytest

from src import db


def _cita(fecha="2030-01-07", hora="10:00", esp="Cardiología"):
    return dict(nombre="Ana Pérez", dni="12345678", correo="ana@mail.com",
                especialidad=esp, fecha=fecha, hora=hora)


def test_crear_y_listar_cita():
    cita_id = db.crear_cita(**_cita())
    assert [c["id"] for c in db.listar_citas()] == [cita_id]


def test_horario_ocupado_lanza_error():
    db.crear_cita(**_cita())
    with pytest.raises(ValueError):
        db.crear_cita(**_cita())


def test_misma_hora_otra_especialidad_es_valido():
    db.crear_cita(**_cita())
    db.crear_cita(**_cita(esp="Pediatría"))
    assert len(db.listar_citas()) == 2


def test_cancelar_libera_horario():
    cita_id = db.crear_cita(**_cita())
    db.actualizar_estado(cita_id, "Cancelada")
    assert not db.horario_ocupado("Cardiología", "2030-01-07", "10:00")


def test_estado_invalido():
    cita_id = db.crear_cita(**_cita())
    with pytest.raises(ValueError):
        db.actualizar_estado(cita_id, "Inventado")


def test_recordatorio_de_manana():
    manana = (date.today() + timedelta(days=1)).isoformat()
    cita_id = db.crear_cita(**_cita(fecha=manana))
    assert [c["id"] for c in db.citas_para_recordatorio()] == [cita_id]
    db.marcar_recordatorio(cita_id)
    assert db.citas_para_recordatorio() == []


def test_registrar_consulta():
    db.registrar_consulta("¿Precio?", "normal", "precios")
    assert db.listar_consultas()[0]["categoria"] == "precios"


def test_guarda_celular():
    db.crear_cita(**_cita(), celular="987654321")
    assert db.listar_citas()[0]["celular"] == "987654321"


def test_migracion_agrega_columna_celular(tmp_path, monkeypatch):
    import sqlite3
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "vieja"))
    (tmp_path / "vieja").mkdir()
    con = sqlite3.connect(tmp_path / "vieja" / "clinica.db")
    con.execute("CREATE TABLE citas (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT, dni TEXT, correo TEXT, "
                "especialidad TEXT, fecha TEXT, hora TEXT, estado TEXT DEFAULT 'Confirmada', "
                "recordatorio_enviado INTEGER DEFAULT 0, origen TEXT DEFAULT 'chatbot', creado_en TEXT)")
    con.commit(); con.close()
    db.init_db()
    db.crear_cita(**_cita(), celular="987654321")
    assert db.listar_citas()[0]["celular"] == "987654321"
