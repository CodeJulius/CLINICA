from datetime import date, datetime

from src import db, validaciones as v

HOY = date(2030, 1, 1)  # martes


def test_dni_y_correo():
    assert v.validar_dni("12345678") and not v.validar_dni("1234")
    assert v.validar_correo("a@b.com") and not v.validar_correo("a@b")


def test_celular():
    assert v.validar_celular("987654321") and v.validar_celular("987 654 321")
    assert not v.validar_celular("12345678") and not v.validar_celular("887654321")


def test_fecha_valida_domingo_y_pasada():
    assert v.validar_fecha(date(2030, 1, 3), HOY)[0]
    assert not v.validar_fecha(date(2030, 1, 6), HOY)[0]   # domingo
    assert not v.validar_fecha(date(2029, 12, 31), HOY)[0]


def test_hora():
    assert v.validar_hora("9:00") == (True, "", "09:00")
    assert not v.validar_hora("20:00")[0]


def test_horas_libres_excluye_ocupadas_y_pasadas():
    db.crear_cita("Ana", "12345678", "a@b.com", "Cardiología", "2030-01-02", "09:00")
    libres = v.horas_libres("Cardiología", "2030-01-02", datetime(2030, 1, 1, 9, 0))
    assert "09:00" not in libres and "10:00" in libres
    hoy = v.horas_libres("Cardiología", "2030-01-01", datetime(2030, 1, 1, 12, 30))
    assert hoy[0] == "13:00"
