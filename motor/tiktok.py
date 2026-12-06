"""TikTok: manda los videos a la bandeja de borradores de tu cuenta (Content Posting API, permiso video.upload).
Tú abres la notificación en TikTok y publicas con un toque. (Publicar directo en público exige que TikTok audite la app.)
Los permisos se guardan cifrados en data/tiktok.json con una llave que solo existe en los secretos de GitHub."""
import base64, datetime, hashlib, json, math, os, time
from pathlib import Path
import requests
from .util import DATA, leer_json, guardar_json, log

API = "https://open.tiktokapis.com/v2"
RUTA = DATA / "tiktok.json"


def _fernet():
    from cryptography.fernet import Fernet
    secreto = os.environ.get("TT_CLIENT_SECRET", "")
    if not secreto:
        raise RuntimeError("Faltan las claves de TikTok en Ajustes")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("fabrica:" + secreto).encode()).digest()))


def _guardar_tokens(cid, datos):
    todo = leer_json(RUTA, {}) or {}
    todo[cid] = _fernet().encrypt(json.dumps(datos).encode()).decode()
    guardar_json(RUTA, todo)


def _tokens(cid):
    t = (leer_json(RUTA, {}) or {}).get(cid)
    return json.loads(_fernet().decrypt(t.encode())) if t else None


def conectado(canal):
    try:
        return bool(os.environ.get("TT_CLIENT_KEY") and _tokens(canal["id"]))
    except Exception:
        return False


def conectar(canal, code, redirect):
    r = requests.post(f"{API}/oauth/token/", timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": os.environ["TT_CLIENT_KEY"], "client_secret": os.environ["TT_CLIENT_SECRET"], "code": code,
                            "grant_type": "authorization_code", "redirect_uri": redirect})
    d = r.json()
    if "access_token" not in d:
        raise RuntimeError(f"TikTok no aceptó la conexión: {d}")
    d["vence"] = time.time() + int(d.get("expires_in", 86400)) - 300
    _guardar_tokens(canal["id"], d)
    u = requests.get(f"{API}/user/info/?fields=display_name,avatar_url", headers={"Authorization": f"Bearer {d['access_token']}"}, timeout=30).json()
    info = (u.get("data") or {}).get("user") or {}
    return {"nombre": info.get("display_name", "TikTok"), "foto": info.get("avatar_url", ""), "conectado": datetime.date.today().isoformat()}


def _acceso(canal):
    t = _tokens(canal["id"])
    if not t:
        raise RuntimeError("El canal no está conectado a TikTok")
    if time.time() < t.get("vence", 0):
        return t["access_token"]
    r = requests.post(f"{API}/oauth/token/", timeout=30, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": os.environ["TT_CLIENT_KEY"], "client_secret": os.environ["TT_CLIENT_SECRET"],
                            "grant_type": "refresh_token", "refresh_token": t["refresh_token"]})
    d = r.json()
    if "access_token" not in d:
        raise RuntimeError(f"TikTok venció el permiso; reconecta el canal ({d.get('error_description') or d})")
    d["vence"] = time.time() + int(d.get("expires_in", 86400)) - 300
    _guardar_tokens(canal["id"], d)
    return d["access_token"]


def subir(canal, video):
    """Envía el video a la bandeja de TikTok del usuario. Devuelve publish_id."""
    token = _acceso(canal)
    tam = Path(video).stat().st_size
    trozo = tam if tam <= 64 * 1024 * 1024 else 10 * 1024 * 1024
    n = max(1, tam // trozo)
    r = requests.post(f"{API}/post/publish/inbox/video/init/", timeout=60,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                      json={"source_info": {"source": "FILE_UPLOAD", "video_size": tam, "chunk_size": trozo, "total_chunk_count": n}})
    d = r.json()
    if (d.get("error") or {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok: {d['error'].get('code')} — {d['error'].get('message')}")
    url, pid = d["data"]["upload_url"], d["data"]["publish_id"]
    with open(video, "rb") as f:
        for k in range(n):
            ini = k * trozo
            fin = tam - 1 if k == n - 1 else ini + trozo - 1
            f.seek(ini)
            datos = f.read(fin - ini + 1)
            r = requests.put(url, data=datos, timeout=600, headers={"Content-Type": "video/mp4", "Content-Length": str(len(datos)),
                                                                    "Content-Range": f"bytes {ini}-{fin}/{tam}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok no recibió el video ({r.status_code}): {r.text[:200]}")
    log(f"📲 Enviado a la bandeja de TikTok (publish_id {pid})")
    return {"publish_id": pid, "estado": "en tu bandeja de TikTok", "enviado": datetime.datetime.utcnow().isoformat() + "Z"}
