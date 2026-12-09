#!/usr/bin/env python3
"""Prepara las fotos del plantel para la web.

Uso:
    python tools/optimizar_fotos.py CARPETA_CON_FOTOS

- Toma hasta 7 imágenes (jpg, jpeg, png, webp) en orden alfabético.
- La 1.ª se guarda como static/img/hero.jpg (fondo del encabezado, 1920 px).
- Las 6 siguientes (o las primeras 6 si prefieres otro orden: ver --sin-hero)
  se guardan como static/img/foto-1.webp ... foto-6.webp (1200x800, recorte centrado).
- Corrige la rotación de celulares (EXIF) y borra los metadatos (ubicación GPS).
Requiere: pip install pillow
"""
import argparse, sys
from pathlib import Path
from PIL import Image, ImageOps

DEST = Path(__file__).resolve().parent.parent / "static" / "img"
EXT = {".jpg", ".jpeg", ".png", ".webp"}

def cargar(p):
    im = ImageOps.exif_transpose(Image.open(p))   # respeta orientación y descarta EXIF al guardar
    return im.convert("RGB")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("carpeta")
    ap.add_argument("--sin-hero", action="store_true", help="no generar hero.jpg; usar todas para la galería")
    a = ap.parse_args()
    fotos = sorted(p for p in Path(a.carpeta).iterdir() if p.suffix.lower() in EXT)
    if not fotos:
        sys.exit("No encontré imágenes en esa carpeta.")
    DEST.mkdir(parents=True, exist_ok=True)
    if not a.sin_hero:
        hero = cargar(fotos.pop(0))
        hero.thumbnail((1920, 1080))
        hero.save(DEST / "hero.jpg", quality=78, optimize=True, progressive=True)
        print("hero.jpg listo")
    for i, p in enumerate(fotos[:6], 1):
        im = ImageOps.fit(cargar(p), (1200, 800), method=Image.LANCZOS)
        im.save(DEST / f"foto-{i}.webp", quality=80, method=6)
        print(f"foto-{i}.webp listo  ({p.name})")

if __name__ == "__main__":
    main()
