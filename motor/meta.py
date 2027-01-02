"""Instagram Reels y Facebook Reels con la API de Meta (gratis).
Una app de Meta en modo desarrollo sirve para tus propias cuentas sin revisión: la cuenta de Instagram tiene que ser
profesional (creador o empresa) y estar vinculada a una página de Facebook. Los permisos se guardan cifrados en
data/meta.json con una llave que solo existe en los secretos de GitHub."""
import base64, datetime, hashlib, json, os, time
from pathlib import Path
import requests
from .util import DATA, leer_json, guardar_json, log

V = "v25.0"
G = f"https://graph.facebook.com/{V}"
RUTA = DATA / "meta.json"
PERMISOS = "pages_show_list,pages_read_engagement,pages_manage_posts,instagram_basic,instagram_content_publish,instagram_manage_insights,read_insights,business_management"


def _fernet():
    from cryptography.fernet import Fernet
    s = os.environ.get("META_APP_SECRET", "")
    if not s:
        raise RuntimeError("Faltan las claves de Meta en Ajustes")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("fabrica-meta:" + s).encode()).digest()))


def _guardar(cid, datos):
    todo = leer_json(RUTA, {}) or {}
    todo[cid] = _fernet().encrypt(json.dumps(datos).encode()).decode()
    guardar_json(RUTA, todo)


def _datos(cid):
    t = (leer_json(RUTA, {}) or {}).get(cid)
    return json.loads(_fernet().decrypt(t.encode())) if t else None


def conectado(canal):
    try:
        return bool(os.environ.get("META_APP_ID") and _datos(canal["id"]))
    except Exception:
        return False


def _ok(r, que):
    try:
        d = r.json()
    except ValueError:
        d = {"error": {"message": r.text[:200]}}
    if r.status_code >= 400 or "error" in d:
        raise RuntimeError(f"Meta rechazó {que}: {(d.get('error') or {}).get('message', d)}")
    return d


def conectar(canal, code, redirect, pagina=""):
    """Cambia el código de inicio de sesión por un permiso de página que no vence y busca la cuenta de Instagram."""
    app, sec = os.environ["META_APP_ID"], os.environ["META_APP_SECRET"]
    d = _ok(requests.get(f"{G}/oauth/access_token", timeout=30, params={"client_id": app, "client_secret": sec, "redirect_uri": redirect, "code": code}), "el inicio de sesión")
    largo = _ok(requests.get(f"{G}/oauth/access_token", timeout=30, params={"grant_type": "fb_exchange_token", "client_id": app, "client_secret": sec,
                                                                          "fb_exchange_token": d["access_token"]}), "el permiso largo")["access_token"]
    try:
        paginas = _ok(requests.get(f"{G}/me/accounts", timeout=30, params={"access_token": largo, "fields": "id,name,access_token,instagram_business_account{id,username}"}), "la lista de páginas").get("data", [])
    except RuntimeError:  # la app solo tiene permisos de página (sin Instagram): se pide la lista sin ese campo
        paginas = _ok(requests.get(f"{G}/me/accounts", timeout=30, params={"access_token": largo, "fields": "id,name,access_token"}), "la lista de páginas").get("data", [])
    if not paginas:
        raise RuntimeError("Tu usuario de Facebook no administra ninguna página. Crea una página y vincula tu Instagram profesional a ella.")
    p = next((x for x in paginas if pagina and (x["id"] == pagina or x["name"].lower() == pagina.lower())), None) \
        or next((x for x in paginas if x.get("instagram_business_account")), paginas[0])
    ig = p.get("instagram_business_account") or {}
    _guardar(canal["id"], {"pagina_id": p["id"], "pagina": p["name"], "token": p["access_token"], "ig_id": ig.get("id"), "ig_usuario": ig.get("username")})
    foto = f"https://graph.facebook.com/{p['id']}/picture?type=large"
    try:  # guardar la foto real de la página (la pública a veces sale como silueta)
        from .util import DATA
        u = requests.get(f"{G}/{p['id']}/picture", params={"type": "large", "redirect": "false", "access_token": p["access_token"]}, timeout=30).json()["data"]["url"]
        img = requests.get(u, timeout=60).content
        if len(img) > 2000:
            (DATA / "fotos").mkdir(exist_ok=True)
            (DATA / "fotos" / f"{canal['id']}.jpg").write_bytes(img)
            foto = f"data/fotos/{canal['id']}.jpg"
    except Exception:
        pass
    return {"pagina": p["name"], "pagina_id": p["id"], "foto": foto,
            "instagram": ig.get("username") or "", "conectado": datetime.date.today().isoformat(),
            "otras_paginas": [x["name"] for x in paginas if x["id"] != p["id"]]}


def _leyenda(info):
    tags = " ".join(info.get("hashtags", []))
    return (f"{info.get('titulo', '')}\n\n{info.get('descripcion', '')}\n\n{tags}").strip()[:2150]


def subir_instagram(canal, video, info):
    d = _datos(canal["id"])
    if not d or not d.get("ig_id"):
        raise RuntimeError("No hay Instagram profesional vinculado a la página de Facebook conectada")
    h = {"Authorization": f"OAuth {d['token']}"}
    c = _ok(requests.post(f"{G}/{d['ig_id']}/media", headers=h, timeout=60,
                          data={"media_type": "REELS", "upload_type": "resumable", "caption": _leyenda(info), "share_to_feed": "true"}), "el Reel de Instagram")
    datos = Path(video).read_bytes()
    _ok(requests.post(f"https://rupload.facebook.com/ig-api-upload/{V}/{c['id']}", timeout=600, data=datos,
                      headers={**h, "offset": "0", "file_size": str(len(datos))}), "la subida a Instagram")
    for _ in range(60):  # Instagram procesa el video antes de dejarlo publicar
        st = _ok(requests.get(f"{G}/{c['id']}", headers=h, params={"fields": "status_code,status"}, timeout=30), "el estado")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram no pudo procesar el video: {st.get('status')}")
        time.sleep(5)
    m = _ok(requests.post(f"{G}/{d['ig_id']}/media_publish", headers=h, data={"creation_id": c["id"]}, timeout=60), "la publicación en Instagram")
    link = _ok(requests.get(f"{G}/{m['id']}", headers=h, params={"fields": "permalink"}, timeout=30), "el enlace").get("permalink", "")
    log("📸 Instagram:", link)
    return {"id": m["id"], "url": link, "subido": datetime.datetime.now(datetime.timezone.utc).isoformat()}


def subir_facebook(canal, video, info, cuando=None):
    """Reel en la página. Con `cuando` (más de 15 min adelante) queda programado a esa hora."""
    d = _datos(canal["id"])
    if not d:
        raise RuntimeError("El canal no está conectado a Facebook")
    tok = d["token"]
    ini = _ok(requests.post(f"{G}/{d['pagina_id']}/video_reels", json={"upload_phase": "start", "access_token": tok}, timeout=60), "el Reel de Facebook")
    datos = Path(video).read_bytes()
    _ok(requests.post(f"https://rupload.facebook.com/video-upload/{V}/{ini['video_id']}", timeout=600, data=datos,
                      headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(datos))}), "la subida a Facebook")
    fin = {"access_token": tok, "video_id": ini["video_id"], "upload_phase": "finish", "video_state": "PUBLISHED", "description": _leyenda(info)}
    programado = cuando and (cuando - datetime.datetime.now(cuando.tzinfo)).total_seconds() > 15 * 60
    if programado:
        fin.update(video_state="SCHEDULED", scheduled_publish_time=int(cuando.timestamp()))
    _ok(requests.post(f"{G}/{d['pagina_id']}/video_reels", timeout=60, data=fin), "la publicación en Facebook")
    link = f"https://www.facebook.com/reel/{ini['video_id']}"
    log("📘 Facebook:", link, "· programado " + cuando.isoformat(timespec="minutes") if programado else "")
    return {"id": ini["video_id"], "url": link, "subido": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            **({"estado": "programado", "publica": cuando.isoformat(timespec="minutes")} if programado else {})}


def estadisticas(canal, ig_ids=(), fb_ids=()):
    """Vistas de los Reels (para aprender qué funciona y calcular lo ganado)."""
    d = _datos(canal["id"])
    out = {}
    if not d:
        return out
    h = {"Authorization": f"OAuth {d['token']}"}
    for i in ig_ids:
        try:
            r = requests.get(f"{G}/{i}/insights", headers=h, params={"metric": "views,likes,comments,shares,saved"}, timeout=30).json()
            m = {x["name"]: (x.get("values") or [{}])[0].get("value", 0) for x in r.get("data", [])}
            out[i] = {"vistas": int(m.get("views", 0)), "likes": int(m.get("likes", 0)), "comentarios": int(m.get("comments", 0)),
                      "compartidos": int(m.get("shares", 0)), "guardados": int(m.get("saved", 0))}
        except Exception as e:
            log("Sin datos de Instagram para", i, str(e)[:80])
    for i in fb_ids:
        try:
            r = requests.get(f"{G}/{i}/video_insights", headers=h, params={"metric": "blue_reels_play_count,post_impressions_unique"}, timeout=30).json()
            m = {x["name"]: (x.get("values") or [{}])[0].get("value", 0) for x in r.get("data", [])}
            out[i] = {"vistas": int(m.get("blue_reels_play_count") or 0), "alcance": int(m.get("post_impressions_unique") or 0)}
        except Exception as e:
            log("Sin datos de Facebook para", i, str(e)[:80])
    return out


def quitar(canal, video_id):
    """Borra de la página un Reel programado que todavía no ha salido."""
    d = _datos(canal["id"])
    _ok(requests.delete(f"{G}/{video_id}", params={"access_token": d["token"]}, timeout=60), "quitar el Reel programado")
