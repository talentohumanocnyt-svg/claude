"""Consigue el material visual de cada toma: Pexels (video/foto), IA (Pollinations) o repertorio propio.
Si algo falla, cae al siguiente proveedor; nunca deja una toma vacía."""
import shutil, os, random, re, time, urllib.parse
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFilter
from .util import log, W, H, HORIZONTAL, ORIENTACION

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
        d = _pexels("videos/search", {"query": q, "orientation": ORIENTACION, "per_page": 30, "size": "medium"})
        if not d:
            continue
        for v in d.get("videos", []):
            if ("v", v["id"]) in _usados or v.get("duration", 0) < min_dur:
                continue
            archivos = [f for f in v.get("video_files", []) if f.get("height") and f.get("width")
                        and (f["width"] >= f["height"] if HORIZONTAL else f["height"] >= f["width"]) and max(f["height"], f["width"]) >= 1280 and f.get("file_type") == "video/mp4"]
            if not archivos:
                continue
            archivos.sort(key=lambda f: abs(max(f["height"], f["width"]) - max(W, H)))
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
        d = _pexels("v1/search", {"query": q, "orientation": ORIENTACION, "per_page": 30})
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
_apagado = set()
_exitos = []
_gem_modelos = None


def _gemini_imagen(prompt, destino):
    """Imagen con la misma clave gratis de Gemini (si la cuenta tiene cupo de imágenes)."""
    global _gem_modelos
    clave = os.environ.get("GEMINI_API_KEY", "").strip()
    if not clave or "gemini" in _apagado:
        return None
    base = "https://generativelanguage.googleapis.com/v1beta"
    if _gem_modelos is None:
        try:
            r = requests.get(f"{base}/models", params={"key": clave, "pageSize": 200}, timeout=30)
            _gem_modelos = [m["name"].split("/")[-1] for m in r.json().get("models", [])
                            if "image" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
            _gem_modelos.sort(key=lambda n: ("preview" in n, n), reverse=False)
            log("Modelos de imagen Gemini:", _gem_modelos[:3])
        except Exception:
            _gem_modelos = []
    texto = prompt + (". Horizontal 16:9 composition," if HORIZONTAL else ". Vertical 9:16 composition,") + " cinematic, photorealistic or painterly, no text, no letters, no watermark."
    for m in _gem_modelos:
        for cfg in ({"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": "16:9" if HORIZONTAL else "9:16"}},
                    {"responseModalities": ["TEXT", "IMAGE"]}):
            try:
                r = requests.post(f"{base}/models/{m}:generateContent", params={"key": clave}, timeout=120,
                                  json={"contents": [{"parts": [{"text": texto}]}], "generationConfig": cfg})
                if r.status_code == 400:
                    continue
                if r.status_code in (403, 404, 429):
                    log(f"Imagen Gemini {m}: {r.status_code}")
                    break
                r.raise_for_status()
                for parte in r.json()["candidates"][0]["content"]["parts"]:
                    datos = parte.get("inlineData") or parte.get("inline_data")
                    if datos and datos.get("data"):
                        import base64
                        Path(destino).write_bytes(base64.b64decode(datos["data"]))
                        Image.open(destino).verify()
                        return {"tipo": "foto", "ruta": str(destino), "credito": "IA (Gemini)"}
            except Exception as e:
                log(f"Imagen Gemini {m} falló:", str(e)[:120])
                break
    _apagado.add("gemini")
    return None


def _pollinations(prompt, destino, semilla):
    if "pollinations" in _apagado:
        return None
    p = prompt.strip()[:900] + (", horizontal composition" if HORIZONTAL else ", vertical composition") + ", highly detailed, no text, no watermark"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(p) +
           f"?width={W}&height={H}&nologo=true&seed={semilla}&model=flux")
    for k in range(2):
        espera = 8 - (time.time() - _ultima_ia[0])
        if espera > 0:
            time.sleep(espera)
        try:
            _ultima_ia[0] = time.time()
            _bajar(url, destino, timeout=150)
            Image.open(destino).verify()
            return {"tipo": "foto", "ruta": str(destino), "credito": "IA (Pollinations)"}
        except Exception as e:
            log(f"Pollinations falló:", str(e)[:90])
            if "402" in str(e) or "401" in str(e) or "403" in str(e):
                _apagado.add("pollinations")
                return None
            time.sleep(6)
    return None


def _cloudflare(prompt, destino, semilla, estilo=""):
    """Cloudflare Workers AI (FLUX schnell): gratis ~100+ imágenes al día con cuenta gratuita."""
    cuenta, token = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not cuenta or not token or "cloudflare" in _apagado:
        return None
    import base64
    texto = (estilo + prompt).strip()[:1800] + (", horizontal 16:9" if HORIZONTAL else ", vertical 9:16 portrait composition") + ", no text, no watermark"
    try:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{cuenta}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                          headers={"Authorization": f"Bearer {token}"}, json={"prompt": texto, "steps": 6, "seed": semilla % 100000}, timeout=120)
        if r.status_code in (401, 403, 429):
            log("Cloudflare IA:", r.status_code, r.text[:150])
            if r.status_code != 429:
                _apagado.add("cloudflare")
            return None
        r.raise_for_status()
        img = r.json().get("result", {}).get("image")
        if not img:
            return None
        Path(destino).write_bytes(base64.b64decode(img))
        Image.open(destino).verify()
        return {"tipo": "foto", "ruta": str(destino), "credito": "IA (FLUX)"}
    except Exception as e:
        log("Cloudflare IA falló:", str(e)[:120])
        return None


ESTILO_IA = {"ia": "", "animado3d": "3D animated render, Pixar style, soft global illumination, cute stylized, vibrant colors, clean background, "}


def ia(prompt, destino, semilla, estilo=""):
    return _cloudflare(prompt, destino, semilla, estilo) or _gemini_imagen(estilo + prompt, destino) or _pollinations(estilo + prompt, destino, semilla)


def _cands_wiki(busq, n=5):
    """Fotos reales de Wikimedia Commons (eventos, lugares, personajes históricos), con licencia libre."""
    paginas = None
    for intento in range(3):  # Wikimedia a veces responde vacío si se le pregunta muy seguido
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", timeout=30, headers={"User-Agent": "FabricaDeShorts/1.0 (https://github.com/talentohumanocnyt-svg/claude)"},
                             params={"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{busq} filetype:bitmap",
                                     "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1600})
            paginas = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
            break
        except Exception as e:
            if intento == 2:
                log("Wikimedia falló:", str(e)[:100])
                return []
            time.sleep(2 + intento * 3)
    out = []
    for p in paginas:
        ii = (p.get("imageinfo") or [{}])[0]
        if not ii.get("thumburl") or min(ii.get("width", 0), ii.get("height", 0)) < 500 or ("w", p.get("pageid")) in _usados:
            continue
        meta = ii.get("extmetadata", {})
        autor = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60]
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        out.append({"tipo": "foto", "clave": ("w", p.get("pageid")), "thumb": ii["thumburl"].replace("1600px-", "320px-"), "url": ii["thumburl"],
                    "credito": f"Wikimedia Commons: {autor or 'autor desconocido'} ({lic})"})
        if len(out) >= n:
            break
    return out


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
    return {"tipo": "foto", "ruta": str(destino), "credito": "", "respaldo": True}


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
                _exitos.append(r)
                return r
        except Exception as e:
            log(f"Proveedor {o} falló:", str(e)[:150])
    if _exitos:
        log("Reutilizo una imagen anterior para esta toma")
        return dict(random.Random(idx).choice(_exitos))
    return tarjeta(busq, base.with_suffix(".jpg"), idx)


# ---------------- selección inteligente por escena ----------------
def _cands_video(busq, min_dur):
    out = []
    for q in dict.fromkeys([busq, " ".join(busq.split()[:2])]):
        d = _pexels("videos/search", {"query": q, "orientation": ORIENTACION, "per_page": 30, "size": "medium"}) or {}
        for v in d.get("videos", []):
            if ("v", v["id"]) in _usados or v.get("duration", 0) < min(min_dur, 4):
                continue
            arch = [f for f in v.get("video_files", []) if f.get("height") and f.get("width") and (f["width"] >= f["height"] if HORIZONTAL else f["height"] >= f["width"])
                    and max(f["height"], f["width"]) >= 1280 and f.get("file_type") == "video/mp4"]
            if not arch or not v.get("image"):
                continue
            arch.sort(key=lambda f: abs(max(f["height"], f["width"]) - max(W, H)))
            out.append({"tipo": "video", "clave": ("v", v["id"]), "thumb": v["image"], "url": arch[0]["link"],
                        "dur": v.get("duration", 0), "credito": f"Pexels: {v.get('user', {}).get('name', '')}"})
        if len(out) >= 8:
            break
    return out[:10]


def _cands_foto(busq):
    out = []
    for q in dict.fromkeys([busq, " ".join(busq.split()[:2])]):
        d = _pexels("v1/search", {"query": q, "orientation": ORIENTACION, "per_page": 30}) or {}
        for p in d.get("photos", []):
            if ("f", p["id"]) in _usados:
                continue
            out.append({"tipo": "foto", "clave": ("f", p["id"]), "thumb": p["src"].get("medium") or p["src"]["small"],
                        "url": p["src"].get("large2x") or p["src"]["original"], "credito": f"Pexels: {p.get('photographer', '')}"})
        if len(out) >= 8:
            break
    return out[:10]


def _miniatura_b64(url):
    import base64, io
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    im = Image.open(io.BytesIO(r.content)).convert("RGB")
    im.thumbnail((200, 360))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=72)
    return base64.b64encode(b.getvalue()).decode()


def elegir_con_ia(texto, busq, cands, n, gancho=False):
    """Gemini mira las opciones y elige las que mejor muestran lo que dice la frase."""
    from . import gemini
    if not gemini.clave() or len(cands) <= 1 or "vision" in _apagado:
        return list(range(len(cands))), False
    partes, validos = [], []
    for i, c in enumerate(cands):
        try:
            partes += [{"text": f"Opción {len(validos)}:"}, {"inline_data": {"mime_type": "image/jpeg", "data": _miniatura_b64(c["thumb"])}}]
            validos.append(i)
        except Exception:
            continue
    if len(validos) <= 1:
        return validos or list(range(len(cands))), False
    instr = (f"Eres editor de shorts virales verticales. Frase que se narra en esta toma: «{texto}». "
             f"{'Es el GANCHO del video (primeros 2 segundos): prioriza la imagen más impactante y llamativa que siga siendo fiel a la frase. ' if gancho else ''}"
             f"Mira las {len(validos)} opciones y elige las {n} que mejor muestran LITERALMENTE lo que dice la frase, "
             "que se vean bien en vertical, nítidas, sin texto ni logos, sin gente posando sin motivo. Ordénalas de mejor a peor. "
             "Si ninguna tiene relación real con la frase, pon ninguna_sirve en true. "
             'Responde SOLO JSON: {"elegidas":[números de opción], "ninguna_sirve": false}')
    try:
        res = gemini.generar([{"text": instr}] + partes, json_mode=True, temperatura=0.2, intentos=2)
        el = [validos[int(x)] for x in res.get("elegidas", []) if str(x).isdigit() and int(x) < len(validos)]
        el = list(dict.fromkeys(el))
        resto = [i for i in validos if i not in el]
        return el + resto, bool(res.get("ninguna_sirve")) and not el
    except Exception as e:
        log("La IA no pudo elegir tomas (sigo con el orden del buscador):", str(e)[:150])
        if "429" in str(e) or "cupo" in str(e):
            _apagado.add("vision")
        return list(range(len(cands))), False


def escena(visual, texto, n, carpeta, idx0, modo_canal, repertorio=None, largo=2.0, gancho=False):
    """Devuelve n tomas para una escena, elegidas por la IA entre varias opciones."""
    carpeta = Path(carpeta)
    tipo = (visual.get("tipo") or "video").lower()
    if modo_canal == "stock" and tipo == "ia":
        tipo = "video"
    if modo_canal == "ia" and tipo in ("video", "foto"):
        tipo = "ia"
    busq = visual.get("busqueda") or "cinematic landscape"
    prompt = visual.get("prompt_ia") or busq
    tomas = []
    if tipo == "repertorio" and repertorio:
        r = conseguir(visual, carpeta, idx0, modo_canal, repertorio, largo)
        if r.get("credito") == "repertorio":
            tomas.append(r)
        tipo = "video"
    variantes = ["", ", different angle, close-up", ", wide establishing shot", ", detail shot, shallow depth of field", ", dramatic low angle"]
    if tipo == "ia":
        for k in range(n - len(tomas)):
            r = ia(prompt + variantes[k % 5], carpeta / f"toma_{idx0 + len(tomas):03d}.jpg", 1000 + (idx0 + k) * 7)
            if not r:
                break
            _exitos.append(r)
            tomas.append(r)
        if len(tomas) >= n:
            return tomas
    cands = []
    if PEXELS and len(tomas) < n:
        cands = _cands_foto(busq) + _cands_video(busq, largo) if tipo == "foto" else _cands_video(busq, largo) + _cands_foto(busq)
        cands = cands[:12]
    if cands:
        orden, ninguna = elegir_con_ia(texto, busq, cands, n - len(tomas), gancho)
        if ninguna and tipo != "ia":
            log(f"Ninguna toma de stock encaja con «{texto[:40]}…»; pruebo imagen IA")
            r = ia(prompt, carpeta / f"toma_{idx0 + len(tomas):03d}.jpg", 1000 + idx0 * 7)
            if r:
                _exitos.append(r)
                tomas.append(r)
        for i in orden:
            if len(tomas) >= n:
                break
            c = cands[i]
            destino = carpeta / f"toma_{idx0 + len(tomas):03d}{'.mp4' if c['tipo'] == 'video' else '.jpg'}"
            try:
                _bajar(c["url"], destino)
                _usados.add(c["clave"])
                r = {"tipo": c["tipo"], "ruta": str(destino), "dur": c.get("dur", 0), "credito": c["credito"]}
                _exitos.append(r)
                tomas.append(r)
            except Exception as e:
                log("No bajó una toma:", str(e)[:100])
    while len(tomas) < n:
        tomas.append(conseguir(visual, carpeta, idx0 + len(tomas), modo_canal, repertorio, largo, alterna=len(tomas)))
    return tomas


# ---------------- selección por lote: UNA sola consulta a la IA por video ----------------
def preparar(visual, modo_canal, largo, estilo="real"):
    tipo = (visual.get("tipo") or "video").lower()
    if modo_canal == "stock" and tipo == "ia":
        tipo = "video"
    if modo_canal == "ia" and tipo in ("video", "foto"):
        tipo = "ia"
    busq = visual.get("busqueda") or "cinematic landscape"
    cands = []
    if PEXELS:  # también para escenas de IA: si la imagen IA no sale, ya hay tomas de stock elegidas
        try:
            if HORIZONTAL:  # videos largos: cuidar el límite de Pexels (200 búsquedas/hora)
                cands = _cands_video(busq, largo)
                if len(cands) < 3:
                    cands += _cands_foto(busq)
            else:
                cands = (_cands_foto(busq) + _cands_video(busq, largo)) if tipo in ("foto", "ia") else (_cands_video(busq, largo) + _cands_foto(busq))
        except Exception as e:
            log("Pexels falló:", str(e)[:120])
    real = (visual.get("real") or "").strip()
    if real and estilo in ("real", "ia"):  # foto de archivo del caso real: va primero
        wiki = _cands_wiki(real, 3)
        if wiki:
            log(f"📷 Archivo real: {real} ({len(wiki)})")
        cands = wiki + cands
    elif estilo == "real" and tipo in ("foto", "ia", "video") and not HORIZONTAL:
        wiki = _cands_wiki(busq, 2)
        cands = (wiki + cands) if tipo != "video" else (cands[:4] + wiki)
    return {"tipo": tipo, "cands": cands[:8]}


def elegir_lote(escenas, bloque=12):
    """escenas: [{"texto", "n", "cands", "gancho"}] -> por escena: (orden, ninguna_sirve). En bloques para videos largos."""
    if len(escenas) > bloque:
        out = []
        for i in range(0, len(escenas), bloque):
            out += elegir_lote(escenas[i:i + bloque], bloque)
        return out
    from . import gemini
    sin = [(list(range(len(e["cands"]))), False) for e in escenas]
    if not gemini.clave() or "vision" in _apagado or not any(len(e["cands"]) > 1 for e in escenas):
        return sin
    partes, mapa = [], []
    for k, e in enumerate(escenas):
        validos = []
        if len(e["cands"]) <= 1:
            mapa.append(validos)
            continue
        partes.append({"text": f"\nESCENA {k}{' (GANCHO: lo más impactante)' if e.get('gancho') else ''}: «{e['texto']}» — necesito {e['n']} toma(s)."})
        for i, c in enumerate(e["cands"]):
            try:
                partes += [{"text": f"{k}-{len(validos)}"}, {"inline_data": {"mime_type": "image/jpeg", "data": _miniatura_b64(c["thumb"])}}]
                validos.append(i)
            except Exception:
                continue
        mapa.append(validos)
    instr = ("Eres editor de shorts virales verticales. Para cada ESCENA hay opciones de imagen etiquetadas 'escena-opción'. "
             "Elige para cada escena las que mejor muestran LITERALMENTE lo que dice su frase (el objeto, la persona o la acción que se nombra), "
             "de la época y el lugar correctos (nada moderno si la historia es antigua), nítidas, sin texto ni logos, que se vean bien en vertical; "
             "ordénalas de mejor a peor. Una foto de archivo real del caso gana siempre. Una imagen bonita pero que no muestra lo que se dice NO sirve: "
             "si ninguna muestra lo que dice la frase, marca ninguna_sirve. "
             'Responde SOLO JSON: {"escenas":[{"escena":0,"elegidas":[2,0],"ninguna_sirve":false}]}')
    try:
        res = gemini.generar([{"text": instr}] + partes, json_mode=True, temperatura=0.2, intentos=2)
        out = list(sin)
        for item in res.get("escenas", []):
            k = int(item.get("escena", -1))
            if not 0 <= k < len(escenas) or not mapa[k]:
                continue
            el = [mapa[k][int(x)] for x in item.get("elegidas", []) if str(x).isdigit() and int(x) < len(mapa[k])]
            el = list(dict.fromkeys(el))
            # lo que la IA no eligió va después; las fotos de archivo no elegidas, al final (una foto real equivocada se nota mucho)
            resto = sorted((i for i in range(len(escenas[k]["cands"])) if i not in el), key=lambda i: escenas[k]["cands"][i].get("clave", ("",))[0] == "w")
            out[k] = (el + resto, bool(item.get("ninguna_sirve")) and not el)
        log(f"La IA eligió las tomas de {len(res.get('escenas', []))} escenas")
        return out
    except Exception as e:
        log("La IA no pudo elegir tomas (uso el orden del buscador):", str(e)[:150])
        _apagado.add("vision")
        return sin


def materializar(visual, prep, orden, ninguna, n, carpeta, idx0, modo_canal, repertorio=None, largo=2.0, estilo="real"):
    carpeta = Path(carpeta)
    busq = visual.get("busqueda") or "cinematic landscape"
    prompt = visual.get("prompt_ia") or busq
    tomas = []
    variantes = ["", ", different angle, close-up", ", wide establishing shot", ", detail shot, shallow depth of field", ", dramatic low angle"]
    if (visual.get("tipo") or "").lower() == "repertorio" and repertorio:
        r = conseguir(visual, carpeta, idx0, modo_canal, repertorio, largo)
        if r.get("credito") == "repertorio":
            tomas.append(r)
    if prep["tipo"] == "ia" or ninguna or estilo in ESTILO_IA:
        for k in range(n - len(tomas)):
            r = ia(prompt + variantes[k % 5], carpeta / f"toma_{idx0 + len(tomas):03d}.jpg", 1000 + (idx0 + k) * 7, ESTILO_IA.get(estilo, ""))
            if not r:
                break
            _exitos.append(r)
            tomas.append(r)
    for i in orden:
        if len(tomas) >= n:
            break
        c = prep["cands"][i]
        destino = carpeta / f"toma_{idx0 + len(tomas):03d}{'.mp4' if c['tipo'] == 'video' else '.jpg'}"
        try:
            _bajar(c["url"], destino)
            _usados.add(c["clave"])
            r = {"tipo": c["tipo"], "ruta": str(destino), "dur": c.get("dur", 0), "credito": c["credito"]}
            _exitos.append(r)
            tomas.append(r)
        except Exception as e:
            log("No bajó una toma:", str(e)[:100])
    while len(tomas) < n:
        tomas.append(conseguir(visual, carpeta, idx0 + len(tomas), modo_canal, repertorio, largo, alterna=len(tomas)))
    return tomas


def producto(url, destino):
    """Foto/pantalla real del producto como tarjeta con esquinas redondeadas y sombra sobre su propio fondo
    desenfocado y oscurecido; deja libre la parte de abajo para que el subtítulo se lea siempre."""
    from PIL import ImageEnhance
    try:
        if str(url).startswith("http"):
            _bajar(url, destino, timeout=60)
        else:
            shutil.copy(url, destino)
        im = Image.open(destino).convert("RGB")
        fondo = ImageEnhance.Brightness(im.resize((W, H)).filter(ImageFilter.GaussianBlur(45))).enhance(0.42)
        maxw, maxh = int(W * (0.62 if HORIZONTAL else 0.84)), int(H * (0.78 if HORIZONTAL else 0.56))
        im.thumbnail((maxw, maxh), Image.LANCZOS)
        if im.width < maxw * 0.7 and im.height < maxh * 0.7:  # fotos chicas: se agrandan
            k = min(maxw / im.width, maxh / im.height)
            im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        r = max(18, int(min(im.size) * 0.05))
        masc = Image.new("L", im.size, 0)
        ImageDraw.Draw(masc).rounded_rectangle([0, 0, im.width - 1, im.height - 1], r, fill=255)
        x, y = (W - im.width) // 2, int(H * (0.46 if HORIZONTAL else 0.33) - im.height / 2)
        y = max(int(H * 0.05), y)
        sombra = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sombra).rounded_rectangle([x + 10, y + 22, x + im.width + 10, y + im.height + 22], r, fill=170)
        fondo.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), sombra.filter(ImageFilter.GaussianBlur(28)))
        fondo.paste(im, (x, y), masc)
        fondo.save(destino, quality=92)
        return {"tipo": "foto", "ruta": str(destino), "credito": "producto"}
    except Exception as e:
        log("No pude usar la imagen del producto:", str(e)[:100])
        return None
