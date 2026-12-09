"""Descarga texto del sitio del plantel (páginas y PDFs) y lo guarda en conocimiento/web_*.txt
Uso:  python actualizar_conocimiento.py            (o:  python actualizar_conocimiento.py https://otra-pagina)
Explica en pantalla por qué se salta cada página, para poder corregir.
"""
import glob, io, os, re, sys, time
from urllib.parse import urljoin, urldefrag, urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

INICIO = sys.argv[1] if len(sys.argv) > 1 else "https://www.cecyt8.ipn.mx/"
MAX_PAGINAS = 40      # páginas HTML
MAX_PDFS = 15         # PDFs
PAUSA = 1.0
CARPETA = "conocimiento"
UA = {"User-Agent": "Mozilla/5.0 (compatible; BurritoBassols-Estudiantil/1.0; proyecto escolar)"}
host = urlparse(INICIO).netloc.replace("www.", "")

def mismo_sitio(u):
    return urlparse(u).netloc.replace("www.", "") == host

# --- robots.txt: lo leemos nosotros con un User-Agent normal (urllib recibe 403 en muchos sitios) ---
robots = None
try:
    rr = requests.get(urljoin(INICIO, "/robots.txt"), headers=UA, timeout=15)
    if rr.status_code == 200 and "<html" not in rr.text[:200].lower():
        robots = RobotFileParser(); robots.parse(rr.text.splitlines())
        print("robots.txt leído.")
    else:
        print(f"robots.txt no disponible (código {rr.status_code}); se continúa sin él.")
except requests.RequestException as e:
    print("No pude leer robots.txt:", e)

def permitido(u):
    return robots is None or robots.can_fetch(UA["User-Agent"], u)

def limpiar(soup):
    for t in soup(["script", "style", "nav", "footer", "header", "noscript", "form", "svg"]):
        t.decompose()
    lineas = [re.sub(r"\s+", " ", l).strip() for l in soup.get_text("\n").split("\n")]
    return "\n".join(l for l in lineas if len(l) > 2)

def guardar(n, url, cuerpo):
    with open(os.path.join(CARPETA, f"web_{n:02d}.txt"), "w", encoding="utf-8") as f:
        f.write(f"FUENTE: {url}\nDESCARGADO: {time.strftime('%d/%m/%Y')}\n\n{cuerpo[:15000]}\n")

os.makedirs(CARPETA, exist_ok=True)
for f in glob.glob(os.path.join(CARPETA, "web_*.txt")):
    os.remove(f)                         # solo borra lo descargado antes

cola, vistas, pdfs, n = [INICIO], set(), [], 0
while cola and n < MAX_PAGINAS:
    url = urldefrag(cola.pop(0))[0]
    if url in vistas or not mismo_sitio(url): continue
    vistas.add(url)
    if re.search(r"\.pdf($|\?)", url, re.I):
        pdfs.append(url); continue
    if re.search(r"\.(docx?|xlsx?|pptx?|jpe?g|png|gif|zip|mp4|svg)($|\?)", url, re.I): continue
    if not permitido(url):
        print("Bloqueada por robots.txt:", url); continue
    try:
        r = requests.get(url, headers=UA, timeout=20)
    except requests.RequestException as e:
        print("Falló", url, "->", type(e).__name__); continue
    if r.status_code != 200:
        print(f"Código {r.status_code}:", url); continue
    if "text/html" not in r.headers.get("Content-Type", ""):
        continue
    soup = BeautifulSoup(r.text, "html.parser")
    for a in soup.find_all("a", href=True):
        l = urldefrag(urljoin(url, a["href"]))[0]
        (pdfs if re.search(r"\.pdf($|\?)", l, re.I) else cola).append(l)
    cuerpo = limpiar(soup)
    if len(cuerpo) < 200:
        print("Casi sin texto (posible página con JavaScript):", url); continue
    n += 1; guardar(n, url, cuerpo); print(f"[{n}] {url}")
    time.sleep(PAUSA)

# --- PDFs enlazados (convocatorias, calendarios, horarios...) ---
if PdfReader is None:
    print("Aviso: instala pypdf para leer PDFs:  pip install pypdf")
else:
    hechos = 0
    for u in dict.fromkeys(pdfs):
        if hechos >= MAX_PDFS: break
        if not mismo_sitio(u) and "ipn.mx" not in urlparse(u).netloc: continue
        try:
            r = requests.get(u, headers=UA, timeout=30)
            if r.status_code != 200: continue
            lector = PdfReader(io.BytesIO(r.content))
            cuerpo = "\n".join((p.extract_text() or "") for p in lector.pages[:20])
            cuerpo = "\n".join(re.sub(r"\s+", " ", l).strip() for l in cuerpo.split("\n") if len(l.strip()) > 2)
        except Exception as e:
            print("PDF falló", u, "->", type(e).__name__); continue
        if len(cuerpo) < 200: continue
        n += 1; hechos += 1; guardar(n, u, cuerpo); print(f"[{n}] PDF {u}")
        time.sleep(PAUSA)

print(f"\nListo: {n} archivos guardados en '{CARPETA}/'. Revísalos y borra lo que sea basura.")
if n == 0:
    print("0 archivos: copia los mensajes de arriba y mándalos para ver la causa.")
