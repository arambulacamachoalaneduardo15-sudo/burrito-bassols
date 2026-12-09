# Fotos del plantel

El sitio ya está preparado para mostrar fotos; mientras no existan, esa parte simplemente no aparece.

| Archivo | Dónde se usa | Tamaño |
|---|---|---|
| `hero.jpg` | Fondo tenue del encabezado | hasta 1920 px de ancho |
| `foto-1.webp` … `foto-6.webp` | Sección "El plantel" (se oculta si no hay ninguna) | 1200×800 |
| `logo.png` | Logotipo del encabezado (opcional) | alto ≈ 80 px, fondo transparente |
| `og.png` | Vista previa al compartir el enlace | 1200×630 (ya incluida) |

Forma fácil: pon tus fotos en una carpeta y ejecuta

    python tools/optimizar_fotos.py ~/mis_fotos

Redimensiona, comprime y quita datos de ubicación (GPS) de las fotos.
Edita el texto `alt` de cada `<img>` en `templates/index.html` para describir la foto.

Usa solo fotos propias o con permiso; evita publicar rostros de menores sin autorización.
