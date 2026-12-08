"""Lógica conversacional del asistente (sin Streamlit, fácil de probar).

- Consultas (cualquier tema): se envían SOLO como texto a la API de IA, que maneja el historial.
- Reserva de citas: flujo guiado con reglas locales. La cita se guarda y se envía el correo
  únicamente cuando el paciente confirma.
- Urgencias: detección local inmediata.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta

from . import ajustes, correo, db, ia, validaciones

ORDEN = ["especialidad", "fecha", "hora", "nombre", "dni", "celular", "correo"]
ETIQUETAS = {"especialidad": "Especialidad", "fecha": "Fecha", "hora": "Hora", "nombre": "Nombre",
             "dni": "DNI", "celular": "Celular", "correo": "Correo"}
ALIAS_CAMPO = {"especialidad": "especialidad", "fecha": "fecha", "dia": "fecha", "hora": "hora",
               "nombre": "nombre", "dni": "dni", "celular": "celular", "telefono": "celular",
               "numero": "celular", "whatsapp": "celular", "correo": "correo", "email": "correo"}
DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
DIAS_SEM = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}

SINONIMOS = {
    "Medicina General": ["general", "chequeo"],
    "Pediatría": ["pediatr", "nino", "hijo", "bebe"],
    "Cardiología": ["cardio", "corazon"],
    "Dermatología": ["dermat", "piel"],
    "Ginecología": ["ginec", "obstetri"],
    "Traumatología": ["traumat", "hueso", "fractura"],
    "Odontología": ["odont", "dental", "dentista", "muela"],
    "Gastroenterología": ["gastro", "estomago"],
    "Endocrinología": ["endocrin", "tiroides"],
    "Neurología": ["neuro"],
    "Urología": ["urolog"],
    "Otorrinolaringología": ["otorrino", "oido", "garganta"],
    "Neumología": ["neumo", "pulmon"],
    "Psiquiatría": ["psiquiat"],
    "Psicología": ["psicolog"],
    "Nutrición": ["nutri", "dieta"],
}

URGENCIAS = [
    "dolor de pecho", "dolor en el pecho", "dolor fuerte en el pecho", "dolor toracico", "falta de aire",
    "me falta el aire", "no puedo respirar", "dificultad para respirar", "sangrado abundante",
    "hemorragia", "desmayo", "me desmaye", "perdi el conocimiento", "perdida de conocimiento",
    "convulsion", "convulsiona", "infarto", "derrame cerebral", "no puedo hablar", "paralisis",
    "cara torcida", "suicid", "quiero morir", "quitarme la vida", "envenen", "sobredosis",
    "accidente grave", "atragant",
]

RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
RE_CEL = re.compile(r"(?<!\d)(?:\+?51[\s-]?)?(9\d{2}[\s-]?\d{3}[\s-]?\d{3})(?!\d)")
RE_DNI = re.compile(r"(?<!\d)\d{8}(?!\d)")
RE_RESERVA = re.compile(
    r"\b(reserv\w*|agend\w*|program\w+ (una |mi )?cita|sacar (una |mi )?cita|pedir (una |mi )?cita|"
    r"separar (una |mi )?cita|(quiero|quisiera|necesito|deseo|me gustaria|busco) (una |mi |un )?"
    r"(cita|turno|atencion|consulta)|atenderme)\b")
RE_SI = re.compile(r"\b(si|claro|confirmo|confirmar|confirmado|ok|okey|dale|correcto|de acuerdo|listo|perfecto|exacto)\b")
RE_NO = re.compile(r"\b(no|corregir|cambiar|modificar|incorrecto|error)\b")
RE_CANCELAR = re.compile(r"\b(cancelar|cancela|olvidalo|olvida|ya no quiero|dejalo)\b")
RE_CORREGIR = re.compile(r"\b(?:cambiar|corregir|modificar|editar)\s+(?:la |el |mi |mis |los |de )?("
                         + "|".join(ALIAS_CAMPO) + r")\b")
RE_INFO_GENERAL = re.compile(r"\b(que es|que significa|significado de|definicion de|explica\w*|en que consiste|"
                             r"a que se debe|para que sirve)\b")
STOP_NOMBRE = {"hola", "buenas", "gracias", "si", "no", "ok", "okey", "listo", "vale", "claro", "cancelar"}

CATEGORIAS = [
    ("horarios", ["horario", "hora de atencion", "a que hora", "abren", "cierran", "atienden", "abierto"]),
    ("precios", ["cuanto", "precio", "costo", "cuesta", "tarifa", "pagar"]),
    ("especialidades", ["especialidad", "especialista", "doctor", "medico", "servicios"]),
    ("ubicacion", ["donde", "direccion", "ubicacion", "ubicad", "llegar", "telefono", "contacto"]),
    ("requisitos", ["requisito", "llevar", "documento", "ayuno", "examen", "seguro", "traer"]),
]


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def es_urgente(t_norm: str) -> bool:
    return any(u in t_norm for u in URGENCIAS) and not RE_INFO_GENERAL.search(t_norm)


def clasificar(t_norm: str) -> str:
    for cat, claves in CATEGORIAS:
        if any(c in t_norm for c in claves):
            return cat
    return "otro"


def es_pregunta_estricta(t_norm: str, texto: str) -> bool:
    return "?" in texto or bool(
        re.match(r"^(como|cuanto|cuanta|cual|cuales|donde|que|cuando|puedo|hay|tienen|atienden|por que|explica)\b", t_norm))


# ---------------- Extracción de datos ----------------
def detectar_especialidad(t_norm: str):
    for nombre in ajustes.especialidades():
        n = normalizar(nombre)
        claves = [n, n[:6]] + SINONIMOS.get(nombre, [])
        if any(c in t_norm for c in claves):
            return nombre
    return None


def _fecha(d, m, y=None, hoy=None):
    try:
        if y is None:
            f = date(hoy.year, m, d)
            return f if f >= hoy else date(hoy.year + 1, m, d)
        return date(y + 2000 if y < 100 else y, m, d)
    except ValueError:
        return None


def parsear_fecha(t: str, hoy: date, bare_ok=False):
    if re.search(r"pasado manana", t):
        return hoy + timedelta(days=2)
    if re.search(r"(?<!de la )\bmanana\b", t):
        return hoy + timedelta(days=1)
    if re.search(r"\bhoy\b", t):
        return hoy
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        return _fecha(int(m[3]), int(m[2]), int(m[1]), hoy)
    m = re.search(r"\b(\d{1,2})\s+de\s+(" + "|".join(MESES) + r")(?:\s+(?:de|del)\s+(\d{4}))?\b", t)
    if m:
        return _fecha(int(m[1]), MESES[m[2]], int(m[3]) if m[3] else None, hoy)
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", t)
    if m:
        return _fecha(int(m[1]), int(m[2]), int(m[3]) if m[3] else None, hoy)
    m = re.search(r"\b(" + "|".join(DIAS_SEM) + r")\b", t)
    if m:
        return hoy + timedelta(days=(DIAS_SEM[m[1]] - hoy.weekday()) % 7 or 7)
    m = re.search(r"\bel\s+(\d{1,2})\b(?![:/-])", t) or (re.fullmatch(r"\s*(\d{1,2})\s*", t) if bare_ok else None)
    if m:
        dia = int(m[1])
        for add in (0, 1):
            mes = hoy.month + add
            anio = hoy.year + (1 if mes > 12 else 0)
            mes = mes - 12 if mes > 12 else mes
            f = _fecha(dia, mes, anio, hoy)
            if f and f >= hoy:
                return f
    return None


def parsear_hora(t: str, bare_ok=False):
    t = t.replace("a.m.", "am").replace("p.m.", "pm")
    m = (re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", t)
         or re.search(r"\b(?:a\s+las?|las?)\s+(\d{1,2})()(?![\d/-])\s*(am|pm|de la manana|de la tarde|de la noche)?\b", t)
         or re.search(r"\b(\d{1,2})()\s*(am|pm|de la manana|de la tarde|de la noche)\b", t)
         or (re.fullmatch(r"\s*(\d{1,2})()\s*(am|pm)?\s*(?:h|hrs|horas)?\s*", t) if bare_ok else None))
    if not m:
        return None
    h, mm, mer = int(m[1]), int(m[2] or 0), m[3]
    if mer in ("pm", "de la tarde", "de la noche") and h < 12:
        h += 12
    elif mer in ("am", "de la manana") and h == 12:
        h = 0
    elif mer is None and 1 <= h <= 7:
        h += 12
    if h > 23 or mm > 59:
        return None
    return f"{h:02d}:{mm:02d}"


def parsear_nombre(texto: str, esperado: bool):
    m = re.search(r"(?:me llamo|mi nombre es|soy)\s+([^\d,;.@\n]{3,60})", texto, re.I)
    if m:
        cand = m.group(1)
    elif esperado:
        cand = re.split(r"[\d,;@]", texto)[0]
    else:
        return None
    cand = re.split(r"\b(?:y|con|para|quiero|mi dni|dni|correo|email|mi correo|celular|cel)\b", cand, flags=re.I)[0]
    cand = " ".join(cand.split()).strip(" .")
    if len(cand) < 3 or normalizar(cand) in STOP_NOMBRE:
        return None
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' ]+", cand):
        return None
    return cand.title()


def extraer(texto: str, esperando=None, hoy: date = None) -> dict:
    hoy = hoy or date.today()
    out = {}
    trabajo = texto
    m = RE_EMAIL.search(trabajo)
    if m:
        out["correo"] = m.group(0).lower()
        trabajo = trabajo.replace(m.group(0), " ")
    m = RE_CEL.search(trabajo)
    if m:
        out["celular"] = re.sub(r"\D", "", m.group(1))
        trabajo = trabajo.replace(m.group(0), " ")
    m = RE_DNI.search(trabajo)
    if m:
        out["dni"] = m.group(0)
        trabajo = trabajo.replace(m.group(0), " ")
    tn = normalizar(trabajo)
    esp = detectar_especialidad(tn)
    if esp:
        out["especialidad"] = esp
    f = parsear_fecha(tn, hoy, bare_ok=(esperando == "fecha"))
    if f:
        out["fecha"] = f.isoformat()
    h = parsear_hora(tn, bare_ok=(esperando == "hora"))
    if h:
        out["hora"] = h
    nombre = parsear_nombre(trabajo, esperado=(esperando == "nombre" and not (set(out) - {"correo", "dni", "celular"})))
    if nombre:
        out["nombre"] = nombre
    return out


# ---------------- Respuestas ----------------
def _r(texto, urgencia="normal", fuente="local", cita_id=None, opciones=None):
    return {"respuesta": texto, "urgencia": urgencia, "fuente": fuente, "cita_id": cita_id,
            "opciones": opciones or []}


def fecha_legible(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{DIAS_ES[d.weekday()]} {d:%d/%m/%Y}"


def faq_local(cat: str) -> str:
    """Respaldo cuando la API de IA no responde."""
    c = ajustes.cargar()
    if cat == "horarios":
        return f"Atendemos {c['clinica_horario']}. Las citas son cada hora."
    if cat == "precios":
        return "Precios de consulta:\n" + "\n".join(f"- {n}: S/ {p}" for n, p in ajustes.especialidades().items())
    if cat == "especialidades":
        return "Contamos con: " + ", ".join(ajustes.especialidades()) + "."
    if cat == "ubicacion":
        return f"Estamos en {c['clinica_direccion']}. Teléfono: {c['clinica_telefono']}."
    if cat == "requisitos":
        return ("Trae tu DNI y llega 10 minutos antes. Algunos exámenes requieren ayuno; "
                f"confírmalo llamando al {c['clinica_telefono']}.")
    return (f"Puedo ayudarte con horarios, precios, especialidades, ubicación y reservar tu cita. "
            f"Para otras consultas llama al {c['clinica_telefono']}.")


def consultar_ia(texto: str, t: str, usuario=None):
    """Envía SOLO la consulta a la API. Devuelve (texto, fuente)."""
    if ajustes.cargar()["usar_ia"]:
        try:
            return ia.preguntar(texto, usuario=usuario), "ia"
        except Exception:
            return faq_local(clasificar(t)), "local-fallback"
    return faq_local(clasificar(t)), "local"


# ---------------- Reserva de citas ----------------
def _pregunta(campo, estado, ahora):
    datos = estado["datos"]
    if campo == "especialidad":
        return "¿Con qué especialidad deseas atenderte? Elige una opción o escríbela."
    if campo == "fecha":
        return ("¿Para qué fecha? Elige una opción o escribe, por ejemplo, *mañana*, *el viernes* o *15/12*. "
                "Atendemos de lunes a sábado.")
    if campo == "hora":
        libres = validaciones.horas_libres(datos["especialidad"], datos["fecha"], ahora)
        if not libres:
            datos.pop("fecha", None)
            estado["esperando"] = "fecha"
            return "Ese día ya no tiene horarios libres 😕. ¿Qué otra fecha prefieres?"
        return "¿A qué hora? Estos son los horarios libres 👇"
    if campo == "nombre":
        return "¿Cuál es tu nombre completo?"
    if campo == "dni":
        return "Indícame tu DNI (8 dígitos)."
    if campo == "celular":
        return "¿Cuál es tu número de celular? Lo usaremos para coordinar tu cita y, más adelante, enviarte avisos por WhatsApp."
    return "¿A qué correo te enviamos la confirmación y el recordatorio?"


def _siguiente(estado, ahora):
    for campo in ORDEN:
        if not estado["datos"].get(campo):
            estado["esperando"] = campo
            return _pregunta(campo, estado, ahora)
    return None


def _opciones(estado, ahora):
    """Botones de respuesta rápida: lista de (etiqueta, texto_que_se_envía)."""
    if estado["fase"] == "confirmar":
        return [("✅ Sí, confirmar", "sí"), ("✏️ Corregir un dato", "no"), ("❌ Cancelar", "cancelar")]
    if estado["fase"] != "reserva":
        return []
    d, e = estado["datos"], estado.get("esperando")
    if e == "especialidad":
        return [(n, n) for n in ajustes.especialidades()]
    if e == "fecha" and d.get("especialidad"):
        out = []
        for i in range(14):
            f = ahora.date() + timedelta(days=i)
            if f.weekday() not in ajustes.DIAS_ATENCION:
                continue
            if validaciones.horas_libres(d["especialidad"], f.isoformat(), ahora):
                etiqueta = "Hoy" if i == 0 else "Mañana" if i == 1 else f"{DIAS_ES[f.weekday()][:3]} {f:%d/%m}"
                out.append((etiqueta, f.isoformat()))
            if len(out) == 6:
                break
        return out + [("❌ Cancelar", "cancelar")]
    if e == "hora" and d.get("especialidad") and d.get("fecha"):
        return [(h, h) for h in validaciones.horas_libres(d["especialidad"], d["fecha"], ahora)]
    return [("❌ Cancelar reserva", "cancelar")]


OPCIONES_CORREGIR = [("📅 Fecha", "cambiar fecha"), ("🕒 Hora", "cambiar hora"), ("🩺 Especialidad", "cambiar especialidad"),
                     ("👤 Nombre", "cambiar nombre"), ("🪪 DNI", "cambiar dni"), ("📱 Celular", "cambiar celular"),
                     ("✉️ Correo", "cambiar correo")]


def _resumen(estado):
    d = estado["datos"]
    precio = ajustes.especialidades().get(d["especialidad"], "-")
    estado.update(fase="confirmar", esperando=None)
    return (
        "Revisa tus datos antes de confirmar:\n\n"
        f"- **Especialidad:** {d['especialidad']} (S/ {precio})\n"
        f"- **Fecha:** {fecha_legible(d['fecha'])}\n"
        f"- **Hora:** {d['hora']}\n"
        f"- **Paciente:** {d['nombre']}\n"
        f"- **DNI:** {d['dni']}\n"
        f"- **Celular:** {d['celular']}\n"
        f"- **Correo:** {d['correo']}\n\n"
        "¿Confirmas tu cita? Al confirmar la guardaremos y te enviaremos un correo."
    )


def _flujo_reserva(texto, t, estado, ahora, usuario=None, inicio=False):
    datos = estado["datos"]
    hoy = ahora.date()

    def _consulta_a_mitad():
        db.registrar_consulta(texto, "normal", clasificar(t))
        info, fuente = consultar_ia(texto, t, usuario)
        sig = _siguiente(estado, ahora)
        return _r(f"{info}\n\nContinuemos con tu cita 👇\n\n{sig}", fuente=fuente, opciones=_opciones(estado, ahora))

    if not inicio and estado.get("esperando") and es_pregunta_estricta(t, texto):
        return _consulta_a_mitad()

    ext = extraer(texto, estado.get("esperando"), hoy)
    avisos = []
    if "fecha" in ext:
        ok, msg = validaciones.validar_fecha(date.fromisoformat(ext["fecha"]), hoy)
        if not ok:
            avisos.append(msg)
            ext.pop("fecha")
    if "hora" in ext:
        ok, msg, h = validaciones.validar_hora(ext["hora"])
        if ok:
            ext["hora"] = h
        else:
            avisos.append(msg)
            ext.pop("hora")
    datos.update(ext)

    if all(datos.get(k) for k in ("especialidad", "fecha", "hora")):
        if datos["hora"] not in validaciones.horas_libres(datos["especialidad"], datos["fecha"], ahora):
            avisos.append(f"El horario de las {datos['hora']} no está disponible ese día.")
            datos.pop("hora")

    if not ext and not avisos and estado.get("esperando") and not inicio:
        if len(texto.split()) >= 5:
            return _consulta_a_mitad()
        pistas = {"dni": "El DNI debe tener 8 dígitos.", "celular": "El celular debe tener 9 dígitos y empezar con 9.",
                  "correo": "El correo no parece válido.", "fecha": "No entendí la fecha.",
                  "hora": "No entendí la hora.", "especialidad": "No reconozco esa especialidad.",
                  "nombre": "No entendí tu nombre."}
        avisos.append(pistas.get(estado["esperando"], "No logré entender."))

    partes = ["¡Claro! Te ayudo a reservar tu cita 📅"] if inicio else []
    partes += avisos
    sig = _siguiente(estado, ahora)
    partes.append(sig if sig else _resumen(estado))
    return _r("\n\n".join(partes), opciones=_opciones(estado, ahora))


def _confirmar(estado, ahora):
    d = estado["datos"]
    try:
        cita_id = db.crear_cita(d["nombre"], d["dni"], d["correo"], d["especialidad"], d["fecha"], d["hora"],
                                origen="chatbot", celular=d["celular"])
    except ValueError:
        d.pop("hora", None)
        estado["fase"] = "reserva"
        sig = _siguiente(estado, ahora)
        return _r("Ese horario acaba de ocuparse 😕.\n\n" + sig, opciones=_opciones(estado, ahora))
    cita = {**d, "id": cita_id}
    _, detalle = correo.correo_confirmacion(cita)
    estado.update(fase="libre", esperando=None, datos={})
    if detalle == "enviado":
        nota = f"Te enviamos la confirmación a {cita['correo']} y un recordatorio un día antes."
    elif detalle == "simulado":
        nota = "(Modo prueba: el correo se simuló. Configura el correo de envío en ⚙️ Configuración.)"
    else:
        nota = f"No pude enviar el correo ({detalle}), pero tu cita quedó registrada."
    return _r(f"✅ **¡Cita confirmada!** (N.° {cita_id})\n\n{cita['especialidad']} · "
              f"{fecha_legible(cita['fecha'])} a las {cita['hora']}.\n\n{nota}", cita_id=cita_id)


# ---------------- Punto de entrada ----------------
def procesar_mensaje(texto: str, estado: dict, ahora: datetime = None, usuario_api: str = None) -> dict:
    """estado: {'fase': libre|reserva|confirmar, 'esperando': campo|None, 'datos': {}}
    Devuelve {respuesta, urgencia, fuente, cita_id, opciones}."""
    ahora = ahora or datetime.now()
    t = normalizar(texto)
    estado.setdefault("fase", "libre")
    estado.setdefault("esperando", None)
    estado.setdefault("datos", {})
    datos = estado["datos"]

    if es_urgente(t):
        db.registrar_consulta(texto, "urgente", "urgencia")
        estado.update(fase="libre", esperando=None, datos={})
        tel = ajustes.cargar()["clinica_telefono"]
        msg = ("🚨 **Posible urgencia médica.** Por lo que describes, no esperes a una cita: acude de inmediato "
               f"a la emergencia más cercana o llama al SAMU (106). También puedes llamar a la clínica al {tel}.")
        if any(x in t for x in ("suicid", "quiero morir", "quitarme la vida")):
            msg += "\n\nSi piensas en hacerte daño, llama a la Línea 113 (opción 5), gratuita, o al 106. No estás solo/a."
        return _r(msg, urgencia="urgente")

    if estado["fase"] != "libre":
        if RE_CANCELAR.search(t):
            estado.update(fase="libre", esperando=None, datos={})
            return _r("Listo, cancelé el proceso de reserva. Si deseas retomarlo, escribe «quiero una cita».")
        m = RE_CORREGIR.search(t)
        if m:
            datos.pop(ALIAS_CAMPO[m.group(1)], None)
            estado["fase"] = "reserva"
            sig = _siguiente(estado, ahora)
            return _r("De acuerdo ✏️\n\n" + sig, opciones=_opciones(estado, ahora))

    if estado["fase"] == "confirmar":
        if RE_SI.search(t) and not RE_NO.search(t):
            return _confirmar(estado, ahora)
        if extraer(texto, None, ahora.date()):
            estado.update(fase="reserva", esperando=None)
            return _flujo_reserva(texto, t, estado, ahora, usuario_api)
        if RE_NO.search(t):
            estado.update(fase="reserva", esperando=None)
            return _r("Sin problema. ¿Qué dato quieres corregir?", opciones=OPCIONES_CORREGIR)
        if es_pregunta_estricta(t, texto) or len(texto.split()) >= 5:
            db.registrar_consulta(texto, "normal", clasificar(t))
            info, fuente = consultar_ia(texto, t, usuario_api)
            return _r(f"{info}\n\nCuando quieras, confirma tu cita o dime qué dato cambiar.",
                      fuente=fuente, opciones=_opciones(estado, ahora))
        return _r("Responde **sí** para confirmar tu cita o dime qué dato quieres cambiar.",
                  opciones=_opciones(estado, ahora))

    if estado["fase"] == "reserva":
        return _flujo_reserva(texto, t, estado, ahora, usuario_api)

    # fase libre
    if RE_RESERVA.search(t):
        db.registrar_consulta(texto, "normal", "reservar_cita")
        estado.update(fase="reserva", esperando=None)
        return _flujo_reserva(texto, t, estado, ahora, usuario_api, inicio=True)

    db.registrar_consulta(texto, "normal", clasificar(t))
    info, fuente = consultar_ia(texto, t, usuario_api)
    return _r(info, fuente=fuente)
