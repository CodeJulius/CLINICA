"""Cliente de la API local de IA (POST {Q, IdUser, Files} -> {status, respuesta})."""
import json
import re
from collections import Counter

import requests

from . import ajustes


def limpiar_respuesta(texto) -> str:
    """Quita escapes y etiquetas raras (<Image/>, <Expansion>) que devuelve la API."""
    t = str(texto or "")
    if "\\u" in t or "\\n" in t or '\\"' in t:
        t = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), t)
        t = t.replace("\\n", "\n").replace("\\t", " ").replace('\\"', '"')
    t = re.sub(r"<\s*Image\b[^>]*>", "", t, flags=re.I)
    t = re.sub(
        r"<\s*Expansion\b[^>]*?term\s*=\s*\"([^\"]*)\"[^>]*>(.*?)<\s*/\s*Expansion\s*>",
        lambda m: f"{m.group(1)} ({m.group(2).strip()})",
        t, flags=re.I | re.S,
    )
    t = re.sub(r"<[^>]+>", "", t)
    t = _sacar_json(t)
    t = re.sub(r"[*_`#]+", "", t)  # restos de markdown
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _sacar_json(t: str) -> str:
    """Si la IA contestó en JSON ({"respuesta": ...}), devuelve solo el texto de 'respuesta'."""
    t = t.strip()
    t = re.sub(r"^```(?:json)?|```$", "", t).strip()
    if not t.startswith("{"):
        return t
    try:
        data = json.loads(t)
        if isinstance(data, dict) and data.get("respuesta"):
            return str(data["respuesta"])
    except json.JSONDecodeError:
        pass
    m = re.search(r'"respuesta"\s*:\s*"(.*?)"\s*(?:,\s*"|\})', t, re.S)
    return m.group(1).replace('\\"', '"') if m else t


def preguntar(pregunta: str, archivos=None, usuario=None) -> str:
    """Envía SOLO la consulta a la API local (ella maneja el historial) y devuelve el texto limpio."""
    cfg = ajustes.cargar()
    r = requests.post(
        cfg["api_url"],
        json={"Q": pregunta, "IdUser": usuario or cfg["api_user"], "Files": archivos or []},
        timeout=float(cfg["api_timeout"]),
    )
    r.raise_for_status()
    data = r.json()
    if str(data.get("status", "")).lower() != "success":
        raise RuntimeError(f"La API respondió: {data}")
    texto = limpiar_respuesta(data.get("respuesta", ""))
    if not texto:
        raise RuntimeError("La API devolvió una respuesta vacía.")
    return texto


def generar_resumen(consultas: list, citas: list) -> str:
    """Resumen ejecutivo del día para la clínica (prompt engineering)."""
    if not consultas and not citas:
        return "Hoy no hubo consultas ni citas registradas."
    temas = Counter(c["categoria"] for c in consultas)
    urgentes = [c["pregunta"] for c in consultas if c["urgencia"] == "urgente"]
    prompt = f"""MODO RESUMEN:
Con los datos de hoy escribe el resumen del día.

DATOS:
- Total de consultas: {len(consultas)}
- Consultas por tema: {dict(temas)}
- Consultas urgentes: {urgentes if urgentes else 'ninguna'}
- Citas del día: {[(c['hora'], c['especialidad'], c['estado']) for c in citas]}
"""
    try:
        return preguntar(prompt)
    except Exception as e:
        return (f"(Resumen básico: la IA no respondió - {e})\n"
                f"Consultas: {len(consultas)} | Urgentes: {len(urgentes)} | Citas: {len(citas)}\n"
                f"Temas: {dict(temas)}")
