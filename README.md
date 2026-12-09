# Burrito Bassols

Portal estudiantil del **CECyT 8 “Narciso Bassols” (IPN)** con:

- Avisos y enlaces útiles del plantel
- Oferta educativa (carreras, semestres, materias, guías y videos)
- **StudyHub**: organización de materias, tareas, exámenes y calificaciones
- **BurritoBot**: asistente con IA (Google Gemini) orientado al contexto del plantel

> **Proyecto estudiantil independiente.**  
> No es el sitio oficial del CECyT 8 ni del Instituto Politécnico Nacional.  
> Confirma siempre fechas y requisitos en [cecyt8.ipn.mx](https://www.cecyt8.ipn.mx/).

**Sitio en vivo:** [https://burrito-bassols.onrender.com/](https://burrito-bassols.onrender.com/)

---

## ¿Qué problema resuelve?

Un alumno del plantel suele tener que saltar entre el sitio oficial, SAES, correo, PDFs de academias y apuntes sueltos. Burrito Bassols concentra lo más consultado en un solo lugar y añade herramientas de estudio (StudyHub + análisis con IA).

---

## Características

| Módulo | Descripción |
|--------|-------------|
| Avisos | Convocatorias y comunicados del semestre en curso |
| Oferta educativa | 4 carreras técnicas + tronco común, materias por semestre, guías y videos |
| StudyHub | Materias, calificaciones, tareas, exámenes y sesiones de estudio (local + cuenta opcional) |
| BurritoBot | Chat con contexto del plantel (conocimiento cargado desde `conocimiento/`) |
| Asesor IA | Análisis de progreso a partir de calificaciones y pendientes (sin enviar nombre ni correo) |
| Cuentas opcionales | Registro, cifrado de contraseñas, borrado de cuenta |

---

## Stack

- **Backend:** Python 3 · Flask · SQLite (local) / PostgreSQL (producción)
- **Frontend:** HTML + CSS + JS (sin frameworks)
- **IA:** Google Gemini API
- **Despliegue:** Render (Gunicorn)

---

## Estructura del proyecto

```
burrito-bassols/
├── app.py                      # Aplicación Flask (API + páginas)
├── actualizar_conocimiento.py  # Scraper del sitio oficial → conocimiento/
├── conocimiento/               # Textos que alimentan a BurritoBot
├── static/
│   ├── css/main.css
│   └── js/app.js
├── templates/index.html
├── tests/                      # Pruebas (auth, validación, API)
├── requirements.txt
└── requirements-dev.txt
```

---

## Desarrollo local

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

export APP_ENV=development
export GEMINI_API_KEY=tu_clave_de_gemini

python app.py                      # http://localhost:5000
python -m pytest -q                # pruebas
```

Opcional: actualizar el conocimiento del bot a partir del sitio del plantel:

```bash
python actualizar_conocimiento.py
```

---

## Producción (Render)

| Variable | Valor |
|----------|--------|
| `SECRET_KEY` | Cadena aleatoria ≥ 32 caracteres (`python -c "import secrets; print(secrets.token_hex(32))"`) |
| `DATABASE_URL` | Internal Database URL de un PostgreSQL en Render |
| `GEMINI_API_KEY` | Clave de la API de Gemini |
| `ORIGENES_PERMITIDOS` | Solo si usas dominio propio (ej. `www.midominio.mx`) |

- **No** definas `APP_ENV` en producción.
- Sin `SECRET_KEY` o sin `DATABASE_URL` la app **no arranca** (comportamiento deliberado).
- Start command: `gunicorn app:app`
- Health Check Path: `/healthz`

---

## Privacidad

- Las cuentas son **opcionales**.
- Las contraseñas se guardan cifradas (Werkzeug).
- A la IA solo se envían calificaciones y pendientes (**sin nombre ni correo**).
- Cada persona puede borrar su cuenta y sus datos.
- StudyHub puede usarse solo en el dispositivo (localStorage) sin registrarse.

---

## Seguridad (resumen)

- Fail-closed en producción (`SECRET_KEY` y `DATABASE_URL` obligatorias)
- Cookies `HttpOnly`, `SameSite=Lax`, `Secure` en producción
- Verificación de `Origin` en métodos que modifican datos
- Rate limiting por IP y límite diario de consultas a la IA
- Validación estricta de entradas (calificaciones 0–10, fechas, tamaños)
- Errores JSON consistentes; los 500 no exponen detalles internos

Ver detalles en [CHANGELOG.md](CHANGELOG.md).

---

## Roadmap

- Horarios de atención registrados por docentes
- Lectura de boletas con foto
- Más videos verificados de academias
- Avisos que se actualicen de forma automática
- Rate limiting persistente y versiones de sesión en base de datos

---

## Contribuciones

Proyecto escolar en evolución. Si eres alumno o docente del plantel y quieres proponer mejoras, reportar un error o aportar material verificado, abre un issue en este repositorio.

---

## Licencia

MIT — ver [LICENSE](LICENSE).

La información institucional pertenece al IPN / CECyT 8. Este proyecto solo la reorganiza y enlaza con fines educativos.
