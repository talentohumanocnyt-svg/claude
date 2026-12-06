import json, os, re, subprocess, time, unicodedata, random
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
FUENTES = RAIZ / "assets" / "fonts"
HORIZONTAL = os.environ.get("FORMATO") == "16x9"  # videos largos
W, H, FPS = (1920, 1080, 30) if HORIZONTAL else (1080, 1920, 30)
ORIENTACION = "landscape" if HORIZONTAL else "portrait"
SR = 48000


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def run(cmd, quiet=True):
    """Ejecuta un comando; si falla muestra el final del error."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Falló: {' '.join(map(str, cmd[:6]))}...\n{r.stderr[-2500:]}")
    return r.stdout


def duracion(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    try:
        return float(out.strip())
    except ValueError:
        return 0.0


def slug(t, n=40):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()
    return t[:n].strip("-") or "video"


def leer_json(p, defecto=None):
    p = Path(p)
    if not p.exists():
        return defecto
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return defecto


def guardar_json(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def plantillas():
    return leer_json(RAIZ / "plantillas" / "plantillas.json")


def hex_ass(hx, alpha=0.0):
    """#RRGGBB -> &HAABBGGRR (alpha 0 = opaco)."""
    hx = (hx or "#FFFFFF").lstrip("#")
    if len(hx) == 3:
        hx = "".join(c * 2 for c in hx)
    r, g, b = hx[0:2], hx[2:4], hx[4:6]
    a = int(max(0, min(1, alpha)) * 255)
    return f"&H{a:02X}{b}{g}{r}".upper()


def rnd(seed):
    return random.Random(seed)
