# Asistente virtual inteligente para clínica

Chat con IA (API local `http://localhost:5001/`) + reserva de citas + correos automáticos + panel de gestión.

## Las 3 vistas
| Vista | Para quién | Qué hace |
|---|---|---|
| 💬 Asistente virtual | Paciente | Chat con IA (cualquier consulta va a tu API), urgencias y reserva guiada: pide datos, confirma y recién ahí guarda y envía el correo |
| 📊 Panel de la clínica | Personal | Atenciones con datos del paciente y botones Correo / WhatsApp (próximamente), reportes con gráficos, resumen con IA |
| ⚙️ Configuración | Personal | URL de la API, correo de origen (SMTP), datos de la clínica, especialidades, contraseña |

## Ejecutar en Windows (PowerShell)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```
1. Abre http://localhost:8501
2. Entra a **Configuración** (contraseña inicial: `admin123`) y revisa la URL de la API y el correo de origen.
3. Tu API debe estar corriendo en `http://localhost:5001/` (POST con `{"Q": "...", "IdUser": "...", "Files": []}`).

Si no configuras correo, los correos se **simulan** y se ven en Panel › Resumen IA y correos.
Si la API no responde, el asistente usa información local de la clínica (no se cae).

## Pruebas
```powershell
pytest -v
```

## Docker
```powershell
docker compose up --build
```
- `web`: la aplicación en http://localhost:8501
- `recordatorios`: bot que envía recordatorios cada hora y el resumen diario
- Desde Docker la API se alcanza en `http://host.docker.internal:5001/` (ya configurado en el compose).

## CI/CD
`.github/workflows/ci.yml`: en cada push ejecuta pruebas, construye la imagen, hace una prueba de humo y la publica en GitHub Container Registry.

## Estructura
```
app.py                     navegación superior (3 vistas)
views/chat.py              Vista 1: asistente virtual
views/panel.py             Vista 2: panel de la clínica
views/configuracion.py     Vista 3: configuración
src/asistente.py           lógica del chat (urgencias, reserva, prompt)
src/ia.py                  cliente de la API local + limpieza de respuesta
src/db.py                  SQLite
src/correo.py              correos SMTP / simulados
src/recordatorios.py       bot de automatización
src/ajustes.py             configuración guardada en data/ajustes.json
tests/                     pruebas automáticas
```
