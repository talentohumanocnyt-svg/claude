"""Consigue el material visual de cada toma: Pexels (video/foto), IA (Pollinations) o repertorio propio.
Si algo falla, cae al siguiente proveedor; nunca deja una toma vacía."""
import os, random, time, urllib.parse
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFilter
from .util import log, W, H

PEXELS = os.environ.get("PEXELS_API_KEY", "").strip()
_usados = set()
_cache_busq = {}


def _bajar(url, destino, timeout=180, headers=None):
    r = requests.get(url, timeout=timeout, stream=True, headers=headers or {"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    with open(destino, "wb") as f:
        for b in r.iter_content(1 << 16):
            f.write(b)
    if Path(destino).stat().st_size < 5000:
        raise RuntimeError("archivo demasiado pequeño")
    return destino


def _pexels(ruta, params):
    if not PEXELS:
        return None
    clave = ruta + str(sorted(params.items()))
    if clave in _cache_busq:
        return _cache_busq[clave]
    r = requests.get(f"https://api.pexels.com/{ruta}", params=params, headers={"Authorization": PEXELS}, timeout=40)
    if r.status_code != 200:
        log("Pexels", r.status_code, r.text[:120])
        return None
    _cache_busq[clave] = r.json()
    return _cache_busq[clave]


def pexels_video(busqueda, destino, min_dur=2.0):
    for q in [busqueda, " ".join(busqueda.split()[:2])]:
        d = _pexels("videos/search", {"query": q, "orientation": "portrait", "per_page": 30, "size": "medium"})
        if not d:
            continue
        for v in d.get("videos", []):
            if ("v", v["id"]) in _usados or v.get("duration", 0) < min_dur:
                continue
            archivos = [f for f in v.get("video_files", []) if f.get("height") and f.get("width")
                        and f["height"] >= f["width"] and f["height"] >= 1280 and f.get("file_type") == "video/mp4"]
            if not archivos:
                continue
            archivos.sort(key=lambda f: abs(f["height"] - 1920))
            try:
                _bajar(archivos[0]["link"], destino)
                _usados.add(("v", v["id"]))
                return {"tipo": "video", "ruta": str(destino), "dur": v.get("duration", 0),
                        "credito": f"Pexels: {v.get('user', {}).get('name', '')}"}
            except Exception as e:
                log("No bajó video Pexels:", e)
    return None


def pexels_foto(busqueda, destino):
    for q in [busqueda, " ".join(busqueda.split()[:2])]:
        d = _pexels("v1/search", {"query": q, "orientation": "portrait", "per_page": 30})
        if not d:
            continue
        for p in d.get("photos", []):
            if ("f", p["id"]) in _usados:
                continue
            url = p["src"].get("large2x") or p["src"]["original"]
            try:
                _bajar(url, destino)
                _usados.add(("f", p["id"]))
                return {"tipo": "foto", "ruta": str(destino), "credito": f"Pexels: {p.get('photographer', '')}"}
            except Exception as e:
                log("No bajó foto Pexels:", e)
    return None


_ultima_ia = [0.0]


def ia(prompt, destino, semilla):
    """Pollinations (gratis, sin clave)."""
    p = prompt.strip()[:900] + ", vertical composition, highly detailed, no text, no watermark"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p) +
           f"?width={W}&height={H}&nologo=true&seed={semilla}&model=flux")
    for k in range(3):
        espera = 6 - (time.time() - _ultima_ia[0])
        if espera > 0:
            time.sleep(espera)
        try:
            _ultima_ia[0] = time.time()
            _bajar(url, destino, timeout=240)
            Image.open(destino).verify()
            return {"tipo": "foto", "ruta": str(destino), "credito": "IA (Pollinations)"}
        except Exception as e:
            log(f"IA falló intento {k+1}:", str(e)[:120])
            time.sleep(10 * (k + 1))
    return None


def tarjeta(texto, destino, semilla):
    """Último recurso: fondo degradado animable con formas (nunca falla)."""
    rr = random.Random(semilla)
    c1 = tuple(rr.randint(10, 70) for _ in range(3))
    c2 = tuple(rr.randint(80, 200) for _ in range(3))
    im = Image.new("RGB", (W, H), c1)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)))
    for _ in range(14):
        x, y, r = rr.randint(0, W), rr.randint(0, H), rr.randint(60, 380)
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=rr.randint(2, 8))
    im = im.filter(ImageFilter.GaussianBlur(3))
    im.save(destino, quality=92)
    return {"tipo": "foto", "ruta": str(destino), "credito": ""}


def conseguir(visual, carpeta, idx, modo_canal, repertorio=None, min_dur=2.0, alterna=0):
    """visual = {"tipo","busqueda","prompt_ia","archivo"}; alterna>0 pide otra variante de la misma escena."""
    carpeta = Path(carpeta)
    tipo = (visual.get("tipo") or "video").lower()
    if modo_canal == "stock" and tipo == "ia":
        tipo = "video"
    if modo_canal == "ia" and tipo in ("video", "foto"):
        tipo = "ia"
    busq = visual.get("busqueda") or "cinematic landscape"
    prompt = visual.get("prompt_ia") or busq
    if alterna:
        prompt += [", different angle, close-up", ", wide establishing shot", ", detail shot, shallow depth of field",
                   ", dramatic low angle"][alterna % 4]
    if tipo == "repertorio" and repertorio:
        nombre = visual.get("archivo", "")
        for r in repertorio:
            if Path(r).name == nombre or Path(r).stem == Path(nombre).stem:
                ext = Path(r).suffix.lower()
                return {"tipo": "video" if ext in (".mp4", ".mov", ".webm", ".mkv") else "foto", "ruta": r,
                        "dur": 0, "credito": "repertorio"}
        tipo = "video"
    base = carpeta / f"toma_{idx:03d}"
    orden = {"video": ["video", "foto", "ia"], "foto": ["foto", "video", "ia"], "ia": ["ia", "foto", "video"]}.get(tipo, ["video", "foto", "ia"])
    for o in orden:
        try:
            if o == "video":
                r = pexels_video(busq, base.with_suffix(".mp4"), min_dur)
            elif o == "foto":
                r = pexels_foto(busq, base.with_suffix(".jpg"))
            else:
                r = ia(prompt, base.with_suffix(".jpg"), 1000 + idx * 7)
            if r:
                return r
        except Exception as e:
            log(f"Proveedor {o} falló:", str(e)[:150])
    return tarjeta(busq, base.with_suffix(".jpg"), idx)
