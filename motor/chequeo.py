"""Chequeo de conexiones: prueba cada clave contra su servicio de verdad y guarda el resultado para el panel."""
import datetime, os, tempfile
import requests
from .util import DATA, guardar_json, log


def _r(ok, msg):
    return {"ok": ok, "msg": msg}


def correr(canales, config):
    res = {}
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if not k:
        res["Gemini"] = _r(False, "falta la clave")
    else:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": k}, timeout=30)
        res["Gemini"] = _r(r.status_code == 200, "funciona" if r.status_code == 200 else f"rechazada ({r.status_code})")
    k = os.environ.get("PEXELS_API_KEY", "").strip()
    if not k:
        res["Pexels"] = _r(False, "falta la clave")
    else:
        r = requests.get("https://api.pexels.com/v1/search", params={"query": "ocean", "per_page": 1}, headers={"Authorization": k}, timeout=30)
        res["Pexels"] = _r(r.status_code == 200, "funciona" if r.status_code == 200 else f"rechazada ({r.status_code})")
    cu, tk = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not cu or not tk:
        res["Cloudflare (imágenes IA)"] = _r(False, "falta " + ("Account ID" if not cu else "API Token"))
    else:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{cu}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                          headers={"Authorization": f"Bearer {tk}"}, json={"prompt": "an old camera on a wooden table", "steps": 4}, timeout=120)
        ok = r.status_code == 200 and bool((r.json().get("result") or {}).get("image"))
        res["Cloudflare (imágenes IA)"] = _r(ok, "genera imágenes" if ok else f"rechazada ({r.status_code}: {r.text[:120]})")
    from . import sonido
    n = sum(len(v) for v in sonido._catalogo().values())
    res["Tus sonidos"] = _r(n > 0, f"{n} efectos listos" if n else ("falta la clave" if not os.environ.get("SFX_CLAVE") else "la clave no abre el banco (revisa que esté completa)"))
    mi, ms = os.environ.get("META_APP_ID", "").strip(), os.environ.get("META_APP_SECRET", "").strip()
    if mi and ms:
        r = requests.get(f"https://graph.facebook.com/v25.0/{mi}", params={"fields": "name", "access_token": f"{mi}|{ms}"}, timeout=30)
        res["Meta (app de Instagram/Facebook)"] = _r(r.status_code == 200, f"app «{r.json().get('name', '')}» lista" if r.status_code == 200 else f"rechazada ({r.text[:120]})")
    from . import meta as _meta
    for c in canales:
        if c.get("meta") or _meta.conectado(c):
            try:
                d = _meta._datos(c["id"])
                r = requests.get(f"https://graph.facebook.com/v25.0/{d['pagina_id']}", params={"fields": "name", "access_token": d["token"]}, timeout=30)
                res[f"Instagram/Facebook · {c['nombre']}"] = _r(r.status_code == 200, f"página «{d.get('pagina')}» · Instagram @{d.get('ig_usuario') or '—'}" if r.status_code == 200 else f"permiso vencido: reconecta ({r.text[:100]})")
            except Exception as e:
                res[f"Instagram/Facebook · {c['nombre']}"] = _r(False, str(e)[:140])
    from . import youtube
    yi, ys = os.environ.get("YT_CLIENT_ID", "").strip(), os.environ.get("YT_CLIENT_SECRET", "").strip()
    res["YouTube (app de Google)"] = _r(bool(yi and ys), "ID y secreto puestos" if yi and ys else "falta ID o secreto del cliente")
    for c in canales:
        nombre = f"YouTube · {c['nombre']}"
        if not c.get("yt_slot"):
            res[nombre] = _r(None, "sin conectar (opcional)")
            continue
        if not youtube.conectado(c):
            res[nombre] = _r(False, "el permiso del canal no está guardado; conéctalo de nuevo")
            continue
        try:
            h = {"Authorization": f"Bearer {youtube._token(c)}"}
            r = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"}, headers=h, timeout=30)
            it = (r.json().get("items") or [{}])[0]
            res[nombre] = _r(r.status_code == 200, f"conectado a «{it.get('snippet', {}).get('title', '?')}»" if r.status_code == 200 else f"error {r.status_code}")
        except Exception as e:
            res[nombre] = _r(False, "permiso vencido o revocado: reconéctalo" if "invalid_grant" in str(e) else str(e)[:140])
    # estado real de los videos publicados con pocas vistas (restricciones, "para niños", rechazos)
    import json as _j
    vids = _j.loads((DATA / "videos.json").read_text())["videos"]
    for c in canales:
        if not youtube.conectado(c) or c.get("yt_caido"):
            continue
        ids = [v["youtube"]["id"] for v in vids if v.get("canal") == c["id"] and (v.get("youtube") or {}).get("id")
               and ((v["youtube"].get("stats") or {}).get("vistas") or 0) < 150 and (v["youtube"].get("publica") or "") < datetime.datetime.now().isoformat()]
        if not ids:
            continue
        h = {"Authorization": f"Bearer {youtube._token(c)}"}
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=h, timeout=30,
                         params={"part": "status,contentDetails,statistics,snippet", "id": ",".join(ids[:50])})
        for it in r.json().get("items", []):
            st, cd = it.get("status", {}), it.get("contentDetails", {})
            log("🔍", it["snippet"]["title"][:45], "| privacidad:", st.get("privacyStatus"), "| subida:", st.get("uploadStatus"),
                "| rechazo:", st.get("rejectionReason"), "| para niños:", st.get("madeForKids"), "| restricción edad:", (cd.get("contentRating") or {}).get("ytRating"),
                "| bloqueo región:", cd.get("regionRestriction"), "| vistas:", it.get("statistics", {}).get("viewCount"), "| publicado:", it["snippet"].get("publishedAt"))
    url = config.get("repertorio", "")
    if url:
        try:
            import gdown
            with tempfile.TemporaryDirectory() as t:
                gdown.download_folder(url=url, output=t, quiet=True, use_cookies=False, skip_download=True)
            res["Carpeta de repertorio (Drive)"] = _r(True, "se puede abrir")
        except TypeError:
            res["Carpeta de repertorio (Drive)"] = _r(None, "no pude probarla con esta versión")
        except Exception as e:
            res["Carpeta de repertorio (Drive)"] = _r(False, "no se puede abrir: compártela como «Cualquier persona con el enlace»" if "401" in str(e) or "permission" in str(e).lower() else str(e)[:140])
    for nombre, r in res.items():
        log(("✅" if r["ok"] else "⚪" if r["ok"] is None else "❌"), nombre, "—", r["msg"])
    guardar_json(DATA / "chequeo.json", {"fecha": datetime.datetime.now().isoformat(timespec="minutes"), "resultados": res})
    return res
