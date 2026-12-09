# Changelog

## Rediseño visual y fotos

- Encabezado más sobrio: enlaces con indicador de la sección activa (JS con `IntersectionObserver`).
- Hero en dos columnas con ilustración SVG propia; la etiqueta "CECyT 8 · Narciso Bassols · IPN" conserva su escritura.
- Indicadores (KPIs), tarjetas, sombras y pie de página con mejor jerarquía y espaciado; respeta `prefers-reduced-motion`.
- Nueva sección **"El plantel"**: galería que solo aparece si existen `static/img/foto-1.webp` ... `foto-6.webp`.
- `tools/optimizar_fotos.py`: redimensiona, comprime y elimina metadatos GPS de las fotos antes de publicarlas. Ver `static/img/LEEME.md`.
- Vista previa al compartir el enlace: `static/img/og.png` (1200x630) con `og:image` y `twitter:card=summary_large_image`.
- Sin cambios en `app.py`, la API ni la base de datos.

## Fase 1 — Estabilidad y seguridad (backend)

**Archivos:** `app.py` (modificado), `tests/` (nuevo), `requirements-dev.txt` (nuevo), `README.md` (nuevo).
`templates/index.html`, `actualizar_conocimiento.py` y `requirements.txt` no cambian.

### Cambios
- **SECRET_KEY estable.** En producción la app no arranca sin ella (error claro, sin imprimir el valor).
  En local se usa una clave de desarrollo fija solo con `APP_ENV=development`.
- **Producción = por defecto.** Si `APP_ENV` no dice `development`, se trata como producción (falla hacia lo seguro).
- **Base de datos.** En producción se exige `DATABASE_URL`; SQLite solo con `PERMITIR_SQLITE_EN_PRODUCCION=1`
  (disco persistente). Timeout de conexión de 10 s. Si la base falla al arrancar, el chat sigue funcionando y se
  reintenta en cada uso. Nueva ruta `GET /healthz` para el Health Check de Render. Las tablas nunca se borran.
- **Validación.** Calificaciones: se rechazan texto, `NaN`, infinitos, booleanos y valores fuera de 0–10
  (antes se recortaban a 0–10 en silencio). Listas, tipos, fechas (`AAAA-MM-DD`), contadores y límites de
  registros (300) validados con mensajes claros. Credenciales deben ser texto.
- **Errores JSON consistentes** (`{"error": ..., "codigo": ...}`) para 400, 401, 403, 404, 405, 409, 413, 415, 429,
  500 y 503. Los 500 no muestran detalles internos y los logs no incluyen contraseñas ni correos.
- **Historial del chat.** Ignora elementos mal formados y roles inválidos, une turnos repetidos del mismo rol.
- **Fechas.** Las fechas "de hoy" (límite diario y Asesor IA) usan hora de México; antes usaban UTC y desde
  las 18:00 se enviaba "mañana" a Gemini.
- **Sesión y CSRF.** Cookies `HttpOnly`, `SameSite=Lax`, `Secure` en producción, 30 días; sesión nueva al
  registrarse/entrar. Nueva verificación de `Origin` en POST/PUT/DELETE, `Cache-Control: no-store` en `/api/*`
  y cabeceras `nosniff`, `X-Frame-Options`, `Referrer-Policy`. Login con tiempo de respuesta igualado.
- Registro simultáneo con el mismo correo responde 409 en vez de 500.

### Contratos que cambian (sin romper el frontend actual)
| Caso | Antes | Ahora |
|---|---|---|
| Falta la cabecera `X-Requested-With` | 400 | 403 |
| Cuerpo que no es JSON | 400 (mensaje de validación) | 415 |
| Calificación fuera de 0–10 | se guardaba recortada | 400 |
| `/api/chat` con historial no-lista | respondía 500 | 400 |

El frontend solo lee `error`, que se conserva. Rutas y respuestas de éxito no cambian.

### Pruebas
77 pruebas (`unittest`, ejecutables con `pytest`): `tests/test_validation.py`, `tests/test_auth.py`, `tests/test_api.py`.
Incluyen compatibilidad: una base y datos creados por la versión anterior se leen y se reenvían sin cambios.
**No probado:** PostgreSQL real (solo SQLite), despliegue en Render, navegador/frontend.

### Antes de desplegar (obligatorio)
1. Respaldo: `git tag respaldo-pre-fase1 && git push --tags` y `pg_dump "$DATABASE_URL" -F c -f respaldo.dump`.
2. En Render → Environment confirma que existen `SECRET_KEY` (32+ caracteres) y `DATABASE_URL`.
   Si falta alguna, el nuevo despliegue fallará a propósito (el sitio anterior sigue activo hasta que arranque el nuevo).
3. Si usas dominio propio, agrega ese host a `ORIGENES_PERMITIDOS`.
4. Opcional: Health Check Path = `/healthz`.

### Recuperar la versión anterior
`git checkout respaldo-pre-fase1 -- app.py` (o redeploy del commit anterior en Render). No hay migraciones de base de datos.

### Riesgos pendientes
- Las sesiones son cookies firmadas: cerrar sesión borra la cookie del navegador, pero una cookie robada seguiría
  válida hasta expirar (30 días). Se resuelve con versión de sesión en BD (Fase 6).
- `MAX_CONTENT_LENGTH` (100 KB) puede quedar justo con 300 registros por lista; se revisa en la Fase 2.
- Límites de uso siguen en memoria por IP (Fase 3). `/api/chat` sigue sin cabecera propia (no modifica datos).
- El frontend aún oculta errores de guardado con `.catch(()=>{})`: ahora un rechazo 400 pasaría inadvertido (Fase 2).

## Mejoras de presentación y estructura (v1.1)

**Objetivo:** dejar el proyecto listo para mostrarlo a directivos o compañeros con mejor claridad, mantenibilidad y profesionalismo.

### Cambios
- **Frontend separado:** CSS en `static/css/main.css` y JS en `static/js/app.js` (ya no todo inline en un solo HTML).
- **Banner visible** de “proyecto estudiantil independiente” al inicio de la página.
- **Open Graph / meta tags** para que el enlace se vea bien al compartirlo.
- **Footer y disclaimer** más claros.
- **Feedback de errores** en StudyHub: si falla el guardado en la nube, se muestra un aviso (antes se ignoraba en silencio).
- **README profesional**, licencia MIT y `.gitignore`.
- Se eliminó el `index.html` duplicado de la raíz (Flask usa `templates/index.html`).

### Sin cambios de contrato
- Rutas de la API, formato de respuestas y base de datos no cambian.
- Las pruebas existentes deben seguir pasando.
