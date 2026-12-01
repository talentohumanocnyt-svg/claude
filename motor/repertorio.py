"""Repertorio propio desde una carpeta de Google Drive compartida como 'Cualquier persona con el enlace'."""
from pathlib import Path
from .util import log

AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac"}
IMG = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VID = {".mp4", ".mov", ".webm", ".mkv"}
_cache = {}


def cargar(url, carpeta):
    vacio = {"musica": [], "sonidos": [], "visuales": []}
    if not url or "drive.google.com" not in url:
        return vacio
    if url in _cache:
        return _cache[url]
    destino = Path(carpeta) / "repertorio"
    try:
        import gdown
        try:
            gdown.download_folder(url=url, output=str(destino), quiet=True, use_cookies=False, remaining_ok=True)
        except TypeError:
            gdown.download_folder(url=url, output=str(destino), quiet=True, use_cookies=False)
    except Exception as e:
        log("No pude bajar el repertorio de Drive (¿está compartido con enlace?):", str(e)[:200])
        _cache[url] = vacio
        return vacio
    rep = {"musica": [], "sonidos": [], "visuales": []}
    for f in destino.rglob("*"):
        if not f.is_file():
            continue
        ruta = str(f)
        bajo = ruta.lower()
        ext = f.suffix.lower()
        if ext in AUDIO:
            (rep["musica"] if any(k in bajo for k in ("music", "musica", "música", "fondo", "bg")) else rep["sonidos"]).append(ruta)
        elif ext in IMG or ext in VID:
            rep["visuales"].append(ruta)
    log(f"Repertorio: {len(rep['musica'])} músicas, {len(rep['sonidos'])} sonidos, {len(rep['visuales'])} visuales")
    _cache[url] = rep
    return rep


def sonido_para(rep, nombre):
    """Busca en el repertorio un sonido cuyo nombre contenga la palabra (whoosh, boom, pop…)."""
    for r in rep.get("sonidos", []):
        if nombre in Path(r).stem.lower():
            return r
    return None
