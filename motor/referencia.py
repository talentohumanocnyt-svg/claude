"""Canales de referencia: el dueño pega el enlace de un canal de YouTube o TikTok que ya la rompe y la fábrica
aprende de él — qué temas le dan más vistas, cómo titula, cuánto duran sus videos y la receta (gancho, ritmo,
estructura) de sus videos más vistos. Las ideas y los guiones del canal copian ese FORMATO con contenido propio
(nunca se resube ni se copia el video original: eso tumba el canal por derechos y por «contenido reutilizado»)."""
import datetime, json, re, subprocess
import requests
from . import gemini, referentes
from .util import DATA, leer_json, guardar_json, log

API = "https://www.googleapis.com/youtube/v3"


def ruta(cid):
    return DATA / "referencias" / f"{cid}.json"


def cargar(cid):
    return leer_json(ruta(cid), {"canales": []})


def plataforma(url):
    return "tiktok" if "tiktok.com" in url else "youtube" if re.search(r"youtube\.com|youtu\.be", url) else "otra"


# ---------- YouTube ----------
def _token_api():
    from . import youtube
    from .main import canales
    c = next((c for c in canales() if youtube.conectado(c) and not c.get("yt_caido")), None)
    return {"Authorization": f"Bearer {youtube._token(c)}"} if c else None


def _iso_seg(d):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + s


def _yt_api(url, h, n=50):
    m_id = re.search(r"/channel/(UC[\w-]{22})", url)
    m_handle = re.search(r"/@([\w.\-]+)", url)
    m_user = re.search(r"/(?:c|user)/([\w.\-]+)", url)
    params = {"part": "snippet,contentDetails,statistics"}
    if m_id:
        params["id"] = m_id.group(1)
    elif m_handle:
        params["forHandle"] = "@" + m_handle.group(1)
    elif m_user:
        params["forUsername"] = m_user.group(1)
    else:
        return None
    it = (requests.get(f"{API}/channels", headers=h, params=params, timeout=30).json().get("items") or [None])[0]
    if not it:
        return None
    subidas = it["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while len(ids) < n:
        r = requests.get(f"{API}/playlistItems", headers=h, timeout=30,
                         params={"part": "contentDetails", "playlistId": subidas, "maxResults": 50, **({"pageToken": tok} if tok else {})}).json()
        ids += [x["contentDetails"]["videoId"] for x in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids = []
    for i in range(0, len(ids[:n]), 50):
        r = requests.get(f"{API}/videos", headers=h, timeout=30, params={"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}).json()
        for v in r.get("items", []):
            dur = _iso_seg(v["contentDetails"].get("duration"))
            vids.append({"url": f"https://www.youtube.com/{'shorts/' if dur <= 180 else 'watch?v='}{v['id']}", "titulo": v["snippet"]["title"],
                         "vistas": int(v["statistics"].get("viewCount", 0)), "dur": dur, "fecha": v["snippet"]["publishedAt"][:10]})
    return {"nombre": it["snippet"]["title"], "seguidores": int(it["statistics"].get("subscriberCount", 0) or 0),
            "descripcion": it["snippet"].get("description", "")[:600], "videos": vids}


def _ytdlp_lista(url, n=60):
    r = subprocess.run(["yt-dlp", "-J", "--flat-playlist", "--playlist-end", str(n), "--no-warnings", url],
                       capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        d = {}
    if not d.get("entries"):
        raise RuntimeError((r.stderr or "sin videos").strip()[-220:])
    return d


def _yt_directo(url, n=60):
    base = re.sub(r"/(shorts|videos|featured|streams)/?$", "", url.split("?")[0].rstrip("/"))
    vids, nombre = {}, ""
    for pest in ("/shorts", "/videos"):
        try:
            d = _ytdlp_lista(base + pest, n)
        except Exception as e:
            log("YouTube", pest, "sin lista:", str(e)[:120])
            continue
        nombre = nombre or d.get("channel") or d.get("uploader") or d.get("title", "")
        for e in d["entries"]:
            if e.get("id"):
                dur = int(e.get("duration") or (45 if pest == "/shorts" else 600))
                vids[e["id"]] = {"url": f"https://www.youtube.com/{'shorts/' if pest == '/shorts' else 'watch?v='}{e['id']}",
                                 "titulo": e.get("title", ""), "vistas": int(e.get("view_count") or 0), "dur": dur}
    if not vids:
        raise RuntimeError("No pude leer los videos de ese canal de YouTube")
    return {"nombre": nombre, "videos": list(vids.values())}


# ---------- TikTok ----------
def _tiktok(url, n=40):
    m = re.search(r"tiktok\.com/@([\w.\-]+)", url)
    if not m:
        raise RuntimeError("Pega el enlace del perfil de TikTok (tiktok.com/@usuario)")
    d = _ytdlp_lista(f"https://www.tiktok.com/@{m.group(1)}", n)
    vids = [{"url": e.get("url") or e.get("webpage_url") or f"https://www.tiktok.com/@{m.group(1)}/video/{e['id']}", "titulo": e.get("title") or e.get("description") or "",
             "vistas": int(e.get("view_count") or 0), "dur": int(e.get("duration") or 30)} for e in d["entries"] if e.get("id")]
    return {"nombre": "@" + m.group(1), "videos": vids}


def leer_canal(url):
    if plataforma(url) == "tiktok":
        return _tiktok(url)
    h = None
    try:
        h = _token_api()
    except Exception as e:
        log("Sin API de YouTube:", str(e)[:120])
    if h:
        try:
            d = _yt_api(url, h)
            if d and d["videos"]:
                return d
        except Exception as e:
            log("API de YouTube falló; leo directo:", str(e)[:150])
    return _yt_directo(url)


# ---------- análisis ----------
PERFIL = """Eres analista de canales virales. Este es el canal «{nombre}» ({plataforma}{seg}).
Sus videos más vistos y los más flojos (título · vistas · duración):
TOP:
{top}
FLOJOS:
{flojos}
{desc}
Saca su PERFIL para que otro canal en {idioma} haga contenido con el mismo formato (sin copiar videos). Responde SOLO JSON:
{{"nicho":"de qué trata exactamente","formato":"cómo son sus videos (narrado faceless, lista, historia, POV, explicación con imágenes, clips…)",
"duracion_tipica_s":0,"temas_ganadores":["8 temas concretos que más vistas le dan"],"temas_flojos":["temas que no le funcionan"],
"patron_titulos":"cómo escribe los títulos que explotan (con ejemplos de plantilla con huecos)","tono":"",
"gancho_tipico":"cómo arranca","publico":"","por_que_funciona":"3 razones","ideas_para_nosotros":["10 ideas NUEVAS en {idioma} con el mismo formato y temas parecidos, que no sean copia de un video suyo"]}}"""


def analizar(canal, url, n_formulas=2):
    """Lee el canal de referencia, saca su perfil y aprende la receta de sus videos más vistos."""
    d = leer_canal(url)
    vids = sorted([v for v in d["videos"] if v.get("url")], key=lambda v: -v.get("vistas", 0))
    if not vids:
        raise RuntimeError("Ese canal no tiene videos que pueda leer")
    # si el canal hace shorts, se aprende de shorts (o de largos si el canal de destino es de largos)
    cortos = [v for v in vids if v.get("dur", 0) <= 180]
    base = cortos if len(cortos) >= 3 else vids
    fila = lambda v: f"- {v['titulo'][:110]} · {v.get('vistas', 0):,} · {v.get('dur', 0)}s"
    seg = f", {d['seguidores']:,} suscriptores" if d.get("seguidores") else ""
    perfil = gemini.generar(PERFIL.format(nombre=d["nombre"], plataforma=plataforma(url), seg=seg, idioma=canal.get("idioma", "es"),
                                          top="\n".join(fila(v) for v in base[:20]), flojos="\n".join(fila(v) for v in base[-8:]) or "-",
                                          desc=("Descripción del canal: " + d["descripcion"]) if d.get("descripcion") else ""), json_mode=True, temperatura=0.5)
    datos = cargar(canal["id"])
    ref = next((r for r in datos["canales"] if r["url"] == url), None)
    if not ref:
        ref = {"url": url}
        datos["canales"].append(ref)
    ref.update(nombre=d["nombre"], plataforma=plataforma(url), seguidores=d.get("seguidores", 0), perfil=perfil,
               top=[{k: v.get(k) for k in ("url", "titulo", "vistas", "dur")} for v in base[:15]],
               total_videos=len(vids), actualizado=datetime.date.today().isoformat())
    guardar_json(ruta(canal["id"]), datos)
    log(f"🧲 Referencia {d['nombre']}: {len(vids)} videos · el más visto {base[0].get('vistas', 0):,}")
    # receta de sus videos más vistos que aún no se han estudiado
    ya = {f.get("url") for f in referentes.cargar(canal["id"])["formulas"]}
    hechas = 0
    for v in base[:12]:
        if hechas >= n_formulas:
            break
        if v["url"] in ya:
            continue
        try:
            if referentes.aprender(canal, v["url"], {**v, "canal_origen": d["nombre"], "origen": "referencia"}):
                hechas += 1
        except Exception as e:
            log("No pude estudiar", v["url"], str(e)[:150])
    ref["formulas"] = ref.get("formulas", 0) + hechas
    guardar_json(ruta(canal["id"]), datos)
    return ref


def aprender_todas(canal, n_formulas=2):
    hechas = 0
    for url in canal.get("referencias") or []:
        try:
            analizar(canal, url, n_formulas)
            hechas += 1
        except Exception as e:
            log("⚠ Referencia", url, str(e)[:200])
            d = cargar(canal["id"])
            r = next((r for r in d["canales"] if r["url"] == url), None) or {"url": url}
            if r not in d["canales"]:
                d["canales"].append(r)
            r["error"] = str(e)[:200]
            guardar_json(ruta(canal["id"]), d)
    return hechas


def bloque_ideas(canal):
    """Para el radar de ideas: lo que le funciona a los canales de referencia."""
    refs = [r for r in cargar(canal["id"])["canales"] if r.get("perfil") and r["url"] in (canal.get("referencias") or [])]
    if not refs:
        return ""
    out = []
    for r in refs[:3]:
        p = r["perfil"]
        out.append({"canal": r.get("nombre"), "formato": p.get("formato"), "temas_ganadores": p.get("temas_ganadores"),
                    "patron_titulos": p.get("patron_titulos"), "gancho_tipico": p.get("gancho_tipico"),
                    "sus_mas_vistos": [f"{t['titulo']} ({(t.get('vistas') or 0):,})" for t in (r.get("top") or [])[:8]]})
    return ("\n\nCANALES DE REFERENCIA del dueño (este canal debe parecerse a ellos: mismo formato, mismo tipo de temas y de títulos; "
            "la mayoría de las ideas deben salir de aquí, pero NUNCA un video suyo copiado; cada idea con datos y ángulo propios):\n"
            + json.dumps(out, ensure_ascii=False))


NUEVO = """Con este perfil de un canal que ya funciona, arma la ficha de un canal NUEVO nuestro en {idioma} que haga el mismo formato.
Perfil: {perfil}
Responde SOLO JSON: {{"nombre":"nombre pegajoso y original (no el mismo del referente)","tema":"nicho concreto","publico":"",
"duracion":20-90,"estilo_visual":"real|ia|animado3d|animado2d","edicion":"dinamica|documental|cinta","subtitulos":"karaoke|palabra|documental|pro",
"notas":"instrucciones de tono y formato para la IA, en 2-4 frases"}}"""


def crear_canal(url, idioma="es"):
    """Arma un canal nuevo a partir de un canal de referencia (mismo formato, contenido propio)."""
    import uuid
    d = leer_canal(url)
    vids = sorted(d["videos"], key=lambda v: -v.get("vistas", 0))
    perfil = {"canal": d["nombre"], "top": [f"{v['titulo']} ({v.get('vistas', 0):,}, {v.get('dur', 0)}s)" for v in vids[:20]]}
    f = gemini.generar(NUEVO.format(idioma=idioma, perfil=json.dumps(perfil, ensure_ascii=False)), json_mode=True, temperatura=0.8)
    nombre = (f.get("nombre") or d["nombre"] + " ES").strip()[:40]
    cid = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")[:24] + "-" + uuid.uuid4().hex[:3]
    todo = leer_json(DATA / "canales.json", {"canales": []})
    plant = {"subtitulos": f.get("subtitulos") if f.get("subtitulos") in ("karaoke", "palabra", "documental", "pro") else "pro",
             "edicion": f.get("edicion") if f.get("edicion") in ("dinamica", "documental", "cinta") else "dinamica"}
    canal = {"id": cid, "nombre": nombre, "tema": f.get("tema") or d["nombre"], "idioma": idioma, "publico": f.get("publico", ""),
             "duracion": max(20, min(90, int(f.get("duracion") or 45))), "estilo_visual": f.get("estilo_visual") if f.get("estilo_visual") in ("real", "ia", "animado3d", "animado2d") else "real",
             "estrategia": "replicar", "visual": "auto", "plantilla": plant, "notas": f.get("notas", "") + f" Referencia: {d['nombre']} ({url}).",
             "referencias": [url], "auto": False, "por_dia": 1, "yt_publicar": "manual", "yt_visibilidad": "public", "velocidad": "+8%", "musica": "auto"}
    todo["canales"].append(canal)
    guardar_json(DATA / "canales.json", todo)
    log(f"🧲 Canal nuevo «{nombre}» creado desde {d['nombre']}")
    try:
        analizar(canal, url, n_formulas=3)
    except Exception as e:
        log("⚠ No pude estudiar el referente:", str(e)[:200])
    return canal


# ---------- descubrir canales "outlier" en otros idiomas ----------
CONSULTAS = """Canal nuestro: «{nombre}» — tema: {tema}. Idioma nuestro: {idioma}.
Dame búsquedas de YouTube para encontrar canales que estén explotando con este tema en OTROS idiomas (sobre todo inglés, y también {otros}).
Responde SOLO JSON: {{"busquedas":[{{"q":"búsqueda corta en ese idioma","idioma":"en|pt|de|fr|hi|ko|ja"}}]}} con 6 búsquedas."""


def descubrir(canal, formato="todos"):
    """Busca videos recientes de otros idiomas con muchas más vistas que suscriptores (outliers) y
    devuelve los canales más replicables. Se guarda en data/referencias/<canal>.json → descubiertos."""
    h = _token_api()
    if not h:
        raise RuntimeError("Necesito al menos un canal de YouTube conectado para buscar")
    otros = "portugués y alemán" if canal.get("idioma", "es") == "es" else "español y portugués"
    qs = gemini.generar(CONSULTAS.format(nombre=canal.get("nombre"), tema=canal.get("tema"), idioma=canal.get("idioma", "es"), otros=otros),
                        json_mode=True, temperatura=0.6).get("busquedas", [])[:6]
    desde = (datetime.datetime.utcnow() - datetime.timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
    vids = {}
    for q in qs:
        params = {"part": "snippet", "q": q["q"], "type": "video", "order": "viewCount", "maxResults": 25, "publishedAfter": desde,
                  "relevanceLanguage": q.get("idioma", "en")}
        if formato == "largo":
            params["videoDuration"] = "medium"
        elif formato == "short":
            params["videoDuration"] = "short"
        r = requests.get(f"{API}/search", headers=h, params=params, timeout=30).json()
        if "error" in r:
            log("Búsqueda falló:", str(r["error"])[:150]); continue
        for it in r.get("items", []):
            vids[it["id"]["videoId"]] = {"canal_id": it["snippet"]["channelId"], "canal": it["snippet"]["channelTitle"], "titulo": it["snippet"]["title"], "idioma": q.get("idioma")}
    if not vids:
        raise RuntimeError("YouTube no devolvió resultados")
    ids = list(vids)
    for i in range(0, len(ids), 50):
        r = requests.get(f"{API}/videos", headers=h, timeout=30, params={"part": "statistics,contentDetails", "id": ",".join(ids[i:i + 50])}).json()
        for v in r.get("items", []):
            vids[v["id"]].update(vistas=int(v["statistics"].get("viewCount", 0)), dur=_iso_seg(v["contentDetails"].get("duration")))
    cids = list({v["canal_id"] for v in vids.values()})
    subs = {}
    for i in range(0, len(cids), 50):
        r = requests.get(f"{API}/channels", headers=h, timeout=30, params={"part": "statistics,snippet", "id": ",".join(cids[i:i + 50])}).json()
        for c in r.get("items", []):
            subs[c["id"]] = {"subs": int(c["statistics"].get("subscriberCount", 0) or 0), "videos": int(c["statistics"].get("videoCount", 0) or 0),
                             "handle": c["snippet"].get("customUrl", "")}
    canales = {}
    for vid, v in vids.items():
        s = subs.get(v["canal_id"], {})
        if not v.get("vistas"):
            continue
        ratio = v["vistas"] / max(1000, s.get("subs", 0))
        c = canales.setdefault(v["canal_id"], {"nombre": v["canal"], "idioma": v["idioma"], "subs": s.get("subs", 0), "videos_canal": s.get("videos", 0),
                                               "url": f"https://www.youtube.com/{s['handle']}" if s.get("handle") else f"https://www.youtube.com/channel/{v['canal_id']}",
                                               "outlier": 0, "mejor": None})
        if ratio > c["outlier"]:
            c.update(outlier=round(ratio, 1), mejor={"titulo": v["titulo"], "vistas": v["vistas"], "dur": v.get("dur", 0), "url": f"https://www.youtube.com/watch?v={vid}"})
    # replicables: canales pequeños o medianos con un video que explotó (no los gigantes, que viven de su fama)
    lista = sorted([c for c in canales.values() if c["outlier"] >= 3 and c["subs"] < 2_000_000], key=lambda c: -c["outlier"])[:15]
    datos = cargar(canal["id"])
    datos["descubiertos"] = lista
    datos["descubiertos_fecha"] = datetime.date.today().isoformat()
    guardar_json(ruta(canal["id"]), datos)
    log(f"🔍 {len(lista)} canales outlier: " + ", ".join(f"{c['nombre']} ({c['outlier']}x)" for c in lista[:6]))
    return lista
