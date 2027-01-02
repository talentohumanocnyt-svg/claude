"""Publicación en YouTube (Data API v3, gratis: hasta 100 subidas al día).
Cada canal de la app guarda su propio permiso (token) como secreto YT_<ID_DEL_CANAL>."""
import datetime, json, os, re, time
from pathlib import Path
import requests
from .util import log

COLOMBIA = datetime.timezone(datetime.timedelta(hours=-5))


def _secretos():
    return os.environ


def nombre_secreto(canal):
    return f"YT_{canal.get('yt_slot', 0)}"


def conectado(canal):
    s = _secretos()
    return bool(canal.get("yt_slot") and s.get("YT_CLIENT_ID") and s.get("YT_CLIENT_SECRET") and s.get(nombre_secreto(canal)))


def _token(canal):
    s = _secretos()
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": s["YT_CLIENT_ID"], "client_secret": s["YT_CLIENT_SECRET"],
        "refresh_token": s[nombre_secreto(canal)], "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise RuntimeError("YouTube rechazó el permiso del canal; reconéctalo en la app (" + r.text[:150] + ")")
    return r.json()["access_token"]


def _hora_programada(canal, ocupadas):
    """Siguiente hora libre: la hora elegida del canal; si ya hay un video ahí, 3 h después o antes; si no, al otro día."""
    elegidas = [x.strip() for x in str(canal.get("yt_horas") or canal.get("yt_hora") or "18:00").split(",") if re.fullmatch(r"\d{1,2}:\d{2}", x.strip())] or ["18:00"]
    hm = sorted({(int(x.split(":")[0]), int(x.split(":")[1])) for x in elegidas})  # las horas del piloto automático
    ahora = datetime.datetime.now(COLOMBIA)
    for dia in range(30):
        base = (ahora + datetime.timedelta(days=dia)).replace(second=0, microsecond=0)
        candidatas = hm + [(h + d, m) for h, m in hm[:1] for d in (3, -3, 2, -2)]
        for hora, mi in candidatas:
            if not 7 <= hora <= 22:
                continue
            t = base.replace(hour=hora, minute=mi)
            if t > ahora + datetime.timedelta(minutes=20) and t.isoformat() not in ocupadas:
                return t
    return ahora + datetime.timedelta(hours=1)


def realista_ia(canal, registro=None):
    """YouTube pide avisar solo cuando la IA se ve o suena REAL (personas o lugares que parecen grabados, o la voz clonada de otra persona narrando).
    Animación 3D, muñecos, pinturas de dioses y la voz del propio dueño no lo necesitan."""
    return canal.get("estilo_visual") in ("ia", "ugc") or (registro or {}).get("narra_voz") == "amiga"


def subir(canal, video, registro, ocupadas=(), cuando=None):
    """Sube el video. Devuelve dict con id, url, estado y hora de publicación."""
    token = _token(canal)
    titulo = re.sub(r"[<>]", "", registro.get("titulo") or "Short")[:100]
    tags = registro.get("etiquetas") or [h.lstrip("#") for h in registro.get("hashtags", []) if h.strip("#")][:15]
    largo = registro.get("formato") == "largo"
    hashtags = " ".join(registro.get("hashtags", []))
    if not largo and "#shorts" not in hashtags.lower():
        hashtags += " #Shorts"
    enlace = ""
    if registro.get("largo"):  # short derivado: lleva al video completo
        from .util import DATA, leer_json
        v = next((x for x in leer_json(DATA / "videos.json", {"videos": []})["videos"] if x.get("tag") == registro["largo"]), {})
        url = (v.get("youtube") or {}).get("id")
        if url:
            enlace = f"▶ Historia completa: https://youtu.be/{url}\n\n"
    descripcion = f"{enlace}{registro.get('descripcion', '')}\n\n{hashtags}".strip()[:4900]
    vis = canal.get("yt_visibilidad", "public")
    status = {"selfDeclaredMadeForKids": False, "containsSyntheticMedia": realista_ia(canal, registro), "embeddable": True}
    publica_en = None
    if cuando is not None:  # hora fijada por el calendario
        if cuando > datetime.datetime.now(COLOMBIA) + datetime.timedelta(minutes=15):
            publica_en = cuando
            status.update(privacyStatus="private", publishAt=publica_en.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
        else:
            status["privacyStatus"] = "public" if vis == "programado" else (vis if vis in ("public", "private", "unlisted") else "public")
    elif vis == "programado":
        publica_en = _hora_programada(canal, set(ocupadas))
        status.update(privacyStatus="private", publishAt=publica_en.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
    else:
        status["privacyStatus"] = vis if vis in ("public", "private", "unlisted") else "public"
    idioma = canal.get("idioma", "es")
    cuerpo = {"snippet": {"title": titulo, "description": descripcion, "tags": tags,
                          "categoryId": str(canal.get("yt_categoria", "24")),
                          "defaultLanguage": idioma, "defaultAudioLanguage": idioma}, "status": status}
    tam = Path(video).stat().st_size
    ini = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
                                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(tam)},
                        data=json.dumps(cuerpo), timeout=60)
    if ini.status_code != 200:
        raise RuntimeError(f"YouTube no aceptó la subida ({ini.status_code}): {ini.text[:300]}")
    url = ini.headers["Location"]
    for k in range(4):
        with open(video, "rb") as f:
            r = requests.put(url, data=f, headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"}, timeout=900)
        if r.status_code in (200, 201):
            vid = r.json()["id"]
            log(f"▶ Subido a YouTube: https://youtu.be/{vid}")
            if largo and registro.get("miniatura"):
                try:
                    img = requests.get(registro["miniatura"], timeout=60).content
                    t = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", data=img, timeout=60,
                                      headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"})
                    log("Miniatura:", "lista" if t.status_code == 200 else f"no se pudo ({t.status_code}: verifica tu canal con teléfono en YouTube)")
                except Exception as e:
                    log("Miniatura no subida:", str(e)[:120])
            return {"id": vid, "url": f"https://youtu.be/{vid}" if largo else f"https://youtube.com/shorts/{vid}", "estado": "programado" if publica_en else status["privacyStatus"],
                    "publica": publica_en.isoformat() if publica_en else None, "subido": datetime.datetime.utcnow().isoformat() + "Z"}
        if r.status_code in (500, 502, 503, 504):
            time.sleep(10 * (k + 1))
            continue
        raise RuntimeError(f"Error subiendo a YouTube ({r.status_code}): {r.text[:300]}")
    raise RuntimeError("YouTube no respondió al subir el video")


def poner_enlace(canal, video_id, linea):
    """Agrega una línea al inicio de la descripción de un video ya subido (p. ej. el enlace al largo)."""
    token = _token(canal)
    h = {"Authorization": f"Bearer {token}"}
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "snippet", "id": video_id}, headers=h, timeout=30)
    r.raise_for_status()
    it = (r.json().get("items") or [None])[0]
    if not it:
        return False
    sn = it["snippet"]
    if linea.strip() in sn.get("description", ""):
        return True
    sn["description"] = (linea + "\n\n" + sn.get("description", ""))[:4900]
    cuerpo = {"id": video_id, "snippet": {k: sn[k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
    r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=snippet", json=cuerpo, headers=h, timeout=30)
    return r.status_code == 200


def estadisticas(canal, ids):
    """Vistas, likes y comentarios de los videos (gratis, 1 unidad de cupo por cada 50 videos)."""
    token = _token(canal)
    out = {}
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=30,
                         params={"part": "statistics", "id": ",".join(ids[i:i + 50])},
                         headers={"Authorization": f"Bearer {token}"})
        r.raise_for_status()
        for it in r.json().get("items", []):
            st = it.get("statistics", {})
            out[it["id"]] = {"vistas": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                             "comentarios": int(st.get("commentCount", 0))}
    return out


def analitica(canal, ids, desde="2025-01-01"):
    """Retención y suscriptores por video (YouTube Analytics). Si el permiso no está, devuelve {}."""
    token = _token(canal)
    hoy = datetime.date.today().isoformat()
    out = {}
    for i in range(0, len(ids), 100):
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", timeout=40, headers={"Authorization": f"Bearer {token}"},
                         params={"ids": "channel==MINE", "startDate": desde, "endDate": hoy, "dimensions": "video",
                                 "metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained,shares",
                                 "filters": "video==" + ",".join(ids[i:i + 100]), "maxResults": 200})
        if r.status_code != 200:
            raise RuntimeError(f"Analytics {r.status_code}: {r.text[:160]}")
        cols = [c["name"] for c in r.json().get("columnHeaders", [])]
        for fila in r.json().get("rows", []) or []:
            d = dict(zip(cols, fila))
            out[d["video"]] = {"retencion": round(float(d.get("averageViewPercentage", 0)), 1),
                               "seg_vistos": round(float(d.get("averageViewDuration", 0)), 1),
                               "subs": int(d.get("subscribersGained", 0)), "compartidos": int(d.get("shares", 0))}
    return out


def desprogramar(canal, video_id):
    """Deja en privado, sin fecha, un video que estaba programado (no lo borra)."""
    h = {"Authorization": f"Bearer {_token(canal)}"}
    r = requests.put("https://www.googleapis.com/youtube/v3/videos?part=status", headers=h, timeout=30, json={"id": video_id, "status": {
        "privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": realista_ia(canal), "embeddable": True}})
    if r.status_code != 200:
        raise RuntimeError(f"YouTube no dejó quitar la programación ({r.status_code}): {r.text[:200]}")
