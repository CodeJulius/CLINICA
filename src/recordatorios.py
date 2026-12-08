"""Automatización (RPA): recordatorios y resumen diario.

    python -m src.recordatorios            # ejecuta una vez
    python -m src.recordatorios --loop     # se repite cada hora (modo Docker)
"""
import argparse
import time
from datetime import date, datetime

from . import ajustes, correo, db, ia


def enviar_recordatorios() -> int:
    enviados = 0
    for cita in db.citas_para_recordatorio():
        ok, _ = correo.correo_recordatorio(cita)
        if ok:
            db.marcar_recordatorio(cita["id"])
            enviados += 1
    return enviados


def enviar_resumen_diario():
    hoy = date.today().isoformat()
    citas = db.listar_citas(hoy)
    resumen = ia.generar_resumen(db.listar_consultas(hoy), citas)
    destino = ajustes.cargar()["correo_clinica"] or "clinica@ejemplo.com"
    ok, detalle = correo.correo_resumen_clinica(destino, hoy, resumen, len(citas))
    return ok, detalle, resumen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true", help="repetir cada hora")
    args = parser.parse_args()

    db.init_db()
    ultimo_resumen = None
    while True:
        n = enviar_recordatorios()
        print(f"[{datetime.now():%H:%M}] Recordatorios enviados: {n}", flush=True)
        if datetime.now().hour >= 19 and ultimo_resumen != date.today():
            _, detalle, _ = enviar_resumen_diario()
            ultimo_resumen = date.today()
            print(f"Resumen diario: {detalle}", flush=True)
        if not args.loop:
            break
        time.sleep(3600)


if __name__ == "__main__":
    main()
