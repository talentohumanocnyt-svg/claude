"""Fórmulas virales: la IA mira videos que ya explotaron (sobre todo en inglés) y saca su receta —gancho, estructura
segundo a segundo, ritmo, textos en pantalla, cierre— para que los guiones la copien en el idioma del canal.
Los videos se buscan solos (lo más visto del nicho en las últimas semanas) o el dueño pega el enlace."""
import datetime, json, os, re, subprocess, uuid
from pathlib import Path
import requests
from . import gemini
from .util import DATA, leer_json, guardar_json, log

YT = re.compile(r"(?:youtube\.com/(?:shorts/|watch\?v=|embed/)|youtu\.be/)([\w-]{11})")


def ruta(cid):
    return DATA / "formulas" / f"{cid}.json"


def cargar(cid):
    return leer_json(ruta(cid), {"formulas": []})


def _existe_yt(vid):
    try:
        r = requests.get("https://www.youtube.com/oembed", params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"}, timeout=20)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


PROMPT = """Eres analista de videos virales (Shorts/TikTok/Reels). Mira y escucha TODO este video{extra}.
Saca su RECETA para que otro canal la copie en {idioma} con otro tema parecido. No copies el contenido: describe el formato.
Responde SOLO JSON:
{{"nombre":"nombre corto de la fórmula (ej. «3 apps secretas + demo en pantalla»)","idioma_original":"","tema_original":"",
"duracion_s":0,"por_que_funciona":"2-3 razones concretas (retención, curiosidad, utilidad, emoción)",
"gancho":{{"tipo":"pregunta|afirmación polémica|resultado primero|POV|error común|lista|reto|secreto","texto_original":"lo que dice/muestra en el segundo 0-2","plantilla":"cómo escribir un gancho igual (con huecos)"}},
"estructura":[{{"seg":"0-2","que_pasa":"","texto_pantalla":"","visual":"plano/toma/pantalla/cara/producto"}}],
"ritmo":"cada cuántos segundos cambia la imagen y cómo",
"textos_pantalla":"cómo usa títulos/subtítulos (tamaño, color, palabras clave)",
"voz":"tono, velocidad, persona (1ª/2ª), energía","musica_sonidos":"",
"cierre":"cómo termina (bucle, CTA, pregunta, cliffhanger)","cta":"",
"para_ugc":"si sirve para recomendar un producto, cómo se adapta (si no, vacío)",
"adaptacion":"instrucciones concretas para replicarlo en {idioma} sin que sea copia literal"}}"""


def _video_parte(url, tmp, dur=0):
    m = YT.search(url)
    if m:
        parte = {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={m.group(1)}"}}
        if dur and dur > 300:  # video largo: basta con los primeros minutos para ver gancho, ritmo y estilo
            parte["video_metadata"] = {"start_offset": "0s", "end_offset": "240s"}
        return parte
    # TikTok / Instagram / otros: se baja liviano y se sube a Gemini
    from .gameplay import subir_a_gemini
    destino = Path(tmp) / f"ref_{uuid.uuid4().hex[:6]}.mp4"
    r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "mp4[height<=720]/best[height<=720]/best", "--max-filesize", "80M",
                        "-o", str(destino), url], capture_output=True, text=True, timeout=300)
    if not destino.exists():
        raise RuntimeError(f"No pude bajar ese video ({(r.stderr or '')[-200:]})")
    return {"file_data": {"mime_type": "video/mp4", "file_uri": subir_a_gemini(destino)["uri"]}}


def aprender(canal, url, meta=None):
    """Mira el video y guarda su fórmula en el canal. Devuelve la fórmula."""
    datos = cargar(canal["id"])
    if any(f.get("url") == url for f in datos["formulas"]):
        log("Esa fórmula ya estaba guardada:", url)
        return None
    tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica"
    tmp.mkdir(parents=True, exist_ok=True)
    extra = f" («{meta.get('titulo')}», {meta.get('vistas', 0):,} vistas)" if meta and meta.get("titulo") else ""
    parte = _video_parte(url, tmp, (meta or {}).get("dur", 0))
    f = gemini.generar([parte, {"text": PROMPT.format(extra=extra, idioma=canal.get("idioma", "es"))}], json_mode=True, temperatura=0.3)
    if not f.get("estructura"):
        raise RuntimeError("La IA no pudo sacar la fórmula de ese video")
    f.update(id=uuid.uuid4().hex[:6], url=url, activo=True, fecha=datetime.date.today().isoformat(), usos=0,
             **({k: meta[k] for k in ("titulo", "vistas", "canal_origen", "origen") if meta and meta.get(k)}))
    datos["formulas"].append(f)
    guardar_json(ruta(canal["id"]), datos)
    log(f"🧬 Fórmula guardada: {f.get('nombre')} ← {url}")
    return f


def _consultas(canal):
    ugc = canal.get("estilo_visual") == "ugc"
    p = (f"Canal: {canal.get('nombre')}. Tema: {canal.get('tema')}. Público: {canal.get('publico') or '-'}."
         + (" Es un canal de UGC: creador que recomienda/reseña productos." if ugc else "")
         + "\nDame 4 búsquedas EN INGLÉS (2-4 palabras) para encontrar en YouTube los Shorts más virales de este nicho"
         + (" (reseñas UGC, 'TikTok made me buy it', demos de apps/productos de IA)" if ugc else "")
         + '. Responde SOLO JSON: {"consultas":["..."]}')
    try:
        return gemini.generar(p, json_mode=True, temperatura=0.5).get("consultas", [])[:4]
    except Exception:
        return [canal.get("tema", "")]


def _buscar_api(canal, consultas, dias=45):
    """Lo más visto del nicho con la API de YouTube (usa cualquier canal conectado)."""
    from . import youtube
    from .main import canales
    con = next((c for c in canales() if youtube.conectado(c) and not c.get("yt_caido")), None)
    if not con:
        return []
    h = {"Authorization": f"Bearer {youtube._token(con)}"}
    desde = (datetime.datetime.utcnow() - datetime.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in consultas:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", headers=h, timeout=30, params={
            "part": "snippet", "q": q + " #shorts", "type": "video", "videoDuration": "short", "order": "viewCount",
            "publishedAfter": desde, "relevanceLanguage": "en", "maxResults": 10})
        if r.status_code == 200:
            ids += [it["id"]["videoId"] for it in r.json().get("items", [])]
    if not ids:
        return []
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=h, timeout=30,
                     params={"part": "snippet,statistics", "id": ",".join(dict.fromkeys(ids))[:2000]})
    out = [{"url": f"https://www.youtube.com/shorts/{it['id']}", "titulo": it["snippet"]["title"], "canal_origen": it["snippet"]["channelTitle"],
            "vistas": int(it["statistics"].get("viewCount", 0))} for it in r.json().get("items", [])]
    return sorted(out, key=lambda x: -x["vistas"])


def _buscar_ytdlp(consultas):
    """Búsqueda directa en YouTube (sin cuenta): Shorts del último mes, ordenados por vistas."""
    import urllib.parse
    out = {}
    for q in consultas:
        qq = urllib.parse.quote(q + " #shorts")
        for url in (f"https://www.youtube.com/results?search_query={qq}&sp=CAMSAhAB",  # por vistas
                    f"ytsearch30:{q} shorts"):
            r = subprocess.run(["yt-dlp", "-J", "--flat-playlist", "--playlist-end", "25", "--no-warnings", url],
                               capture_output=True, text=True, timeout=120)
            try:
                ents = json.loads(r.stdout or "{}").get("entries") or []
            except json.JSONDecodeError:
                ents = []
            for e in ents:
                if not e.get("id") or (e.get("duration") or 0) > 90:
                    continue
                out[e["id"]] = {"url": f"https://www.youtube.com/shorts/{e['id']}", "titulo": e.get("title", ""),
                                "canal_origen": e.get("channel") or e.get("uploader") or "", "vistas": int(e.get("view_count") or 0)}
            if ents:
                break
            log("YouTube directo sin resultados:", (r.stderr or "")[-160:].strip())
    return sorted(out.values(), key=lambda x: -x["vistas"])


def _buscar_web(canal, consultas):
    """Sin YouTube conectado: la IA busca en Google y cada enlace se verifica que exista."""
    p = (f"Busca en Google videos de YouTube Shorts EN INGLÉS que se hicieron virales en las últimas semanas sobre: {', '.join(consultas)}.\n"
         'Responde SOLO JSON: {"videos":[{"url":"https://www.youtube.com/shorts/ID","titulo":"","vistas_aprox":0}]} con 8 videos reales.')
    try:
        vs = gemini.generar(p, buscar=True, temperatura=0.4).get("videos", [])
    except Exception:
        return []
    out = []
    for v in vs:
        m = YT.search(str(v.get("url", "")))
        info = _existe_yt(m.group(1)) if m else None
        if info:
            out.append({"url": f"https://www.youtube.com/shorts/{m.group(1)}", "titulo": info.get("title", ""), "canal_origen": info.get("author_name", ""),
                        "vistas": int(v.get("vistas_aprox") or 0)})
    return out


MIN_VISTAS = 200_000  # solo se copia lo que de verdad explotó


def buscar_y_aprender(canal, n=3):
    """Encuentra los videos más virales del nicho (en inglés) y aprende la fórmula de los mejores."""
    consultas = _consultas(canal)
    log("🔎 Buscando virales en inglés:", consultas)
    vids = []
    try:
        vids = _buscar_api(canal, consultas)
    except Exception as e:
        log("Búsqueda en YouTube falló; uso Google:", str(e)[:150])
    if not vids:
        try:
            vids = _buscar_ytdlp(consultas)
            log(f"YouTube directo: {len(vids)} shorts" + (f" (el más visto: {vids[0]['vistas']:,})" if vids else ""))
        except Exception as e:
            log("Búsqueda directa falló:", str(e)[:150])
    if not vids:
        vids = _buscar_web(canal, consultas)
    vids = [v for v in vids if v.get("vistas", 0) >= MIN_VISTAS]
    if not vids:
        log(f"No encontré videos con más de {MIN_VISTAS:,} vistas; no aprendo de videos flojos")
        return 0
    ya = {f.get("url") for f in cargar(canal["id"])["formulas"]}
    hechas = 0
    for v in vids:
        if hechas >= n or v["url"] in ya:
            continue
        try:
            if aprender(canal, v["url"], v):
                hechas += 1
        except Exception as e:
            log("No pude analizar", v["url"], str(e)[:150])
    return hechas


def elegir(canal, fid=None):
    fs = [f for f in cargar(canal["id"])["formulas"] if f.get("activo", True)]
    if fid:
        f = next((x for x in fs if x["id"] == fid), None)
        if f:
            return f
    if not fs:
        return None
    # si el canal tiene canales de referencia, casi siempre se copia una receta de ellos
    import random
    de_ref = [f for f in fs if f.get("origen") == "referencia"]
    if de_ref and canal.get("referencias") and random.random() < 0.75:
        fs = de_ref
    # la que mejor le ha ido en este canal; si no hay datos, la menos usada
    from .main import leer_json as lj
    vids = lj(DATA / "videos.json", {"videos": []})["videos"]
    def puntaje(f):
        vs = [((v.get("youtube") or {}).get("stats") or {}).get("vistas", 0) for v in vids if v.get("formula") == f["id"] and v.get("canal") == canal["id"]]
        return (sum(vs) / len(vs) if vs else 1e9 / (1 + f.get("usos", 0)))
    return max(fs, key=puntaje)


def contar_uso(cid, fid):
    d = cargar(cid)
    for f in d["formulas"]:
        if f["id"] == fid:
            f["usos"] = f.get("usos", 0) + 1
    guardar_json(ruta(cid), d)


def bloque_guion(f):
    receta = {k: f.get(k) for k in ("nombre", "por_que_funciona", "gancho", "estructura", "ritmo", "textos_pantalla", "voz", "cierre", "cta", "para_ugc", "adaptacion") if f.get(k)}
    return (f"\nFÓRMULA VIRAL A COPIAR (sacada de un video que ya explotó{(' con ' + format(f['vistas'], ',') + ' vistas') if f.get('vistas') else ''}):\n"
            f"{json.dumps(receta, ensure_ascii=False)}\n"
            "Copia el FORMATO: mismo tipo de gancho, misma estructura y orden de momentos, mismo ritmo y tipo de cierre. "
            "No copies frases ni datos del original: cuéntalo con la idea de arriba, en el idioma del canal, natural (no suena a traducción). "
            "Mejóralo donde puedas (gancho más corto, giro extra).")
