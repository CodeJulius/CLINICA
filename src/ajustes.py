"""Ajustes editables desde la vista Configuración (se guardan en data/ajustes.json)."""
import copy
import json
import os

from dotenv import load_dotenv

load_dotenv()

DIAS_ATENCION = [0, 1, 2, 3, 4, 5]  # lunes a sábado

DEFECTO = {
    "api_url": "http://localhost:5001/",
    "api_user": "Juliood",
    "api_timeout": 60,
    "usar_ia": True,
    "wa_url": "http://localhost:3008/v1/messages",
    "api_user_por_sesion": False,
    "asistente_nombre": "Sofía",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 465,
    "smtp_user": "",
    "smtp_password": "",
    "correo_clinica": "",
    "clinica_nombre": "Clínica Salud Total",
    "clinica_direccion": "Av. Arequipa 1234, Lima",
    "clinica_telefono": "(01) 555-1234",
    "clinica_horario": "Lunes a sábado, de 8:00 a.m. a 6:00 p.m.",
    "hora_inicio": 8,
    "hora_fin": 18,
    "admin_password": "admin123",
    "especialidades": [
        {"nombre": "Medicina General", "precio": 50},
        {"nombre": "Pediatría", "precio": 70},
        {"nombre": "Cardiología", "precio": 120},
        {"nombre": "Dermatología", "precio": 100},
        {"nombre": "Ginecología", "precio": 110},
        {"nombre": "Traumatología", "precio": 110},
        {"nombre": "Odontología", "precio": 60},
    ],
}

ENV = {
    "api_url": "API_URL",
    "api_user": "API_USER",
    "smtp_user": "SMTP_USER",
    "smtp_password": "SMTP_PASSWORD",
    "correo_clinica": "CLINICA_EMAIL",
    "admin_password": "ADMIN_PASSWORD",
}


def data_dir() -> str:
    return os.getenv("DATA_DIR", "data")


def ruta(nombre: str) -> str:
    return os.path.join(data_dir(), nombre)


def _archivo() -> str:
    return ruta(os.getenv("AJUSTES_FILE", "ajustes.json"))


def cargar() -> dict:
    """Prioridad: archivo guardado > variables de entorno > valores por defecto."""
    cfg = copy.deepcopy(DEFECTO)
    for clave, var in ENV.items():
        if os.getenv(var):
            cfg[clave] = os.getenv(var)
    try:
        with open(_archivo(), encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return cfg


def guardar(nuevos: dict) -> dict:
    cfg = cargar()
    cfg.update(nuevos)
    os.makedirs(data_dir(), exist_ok=True)
    with open(_archivo(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return cfg


def especialidades() -> dict:
    return {e["nombre"]: e["precio"] for e in cargar()["especialidades"]}


def horas_atencion() -> list:
    cfg = cargar()
    return [f"{h:02d}:00" for h in range(int(cfg["hora_inicio"]), int(cfg["hora_fin"]))]
