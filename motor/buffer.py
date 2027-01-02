"""TikTok automático por Buffer (plan gratis): Buffer ya está aprobado por TikTok y publica solo, en público, sin abrir la app.
Hace falta BUFFER_API_KEY (secreto de GitHub). Cada canal guarda en «buffer_tt» cuál de las cuentas de TikTok de Buffer es la suya."""
import datetime, os
import requests
from .util import DATA, leer_json, guardar_json, log

API, SUBIDAS = "https://api.buffer.com", "https://uploads.buffer.com/uploads/url"


def _h():
    return {"Authorization": "Bearer " + os.environ.get("BUFFER_API_KEY", ""), "Content-Type": "application/json"}


def _q(consulta, variables=None):
    r = requests.post(API, headers=_h(), json={"query": consulta, "variables": variables or {}}, timeout=90)
    try:
        d = r.json()
    except ValueError:
        raise RuntimeError(f"Buffer no respondió bien ({r.status_code})")
    if d.get("errors") or r.status_code >= 400:
        raise RuntimeError("Buffer: " + str((d.get("errors") or [{}])[0].get("message") or d)[:250])
    return d["data"]


def conectado(canal):
    return bool(os.environ.get("BUFFER_API_KEY") and (canal.get("buffer_tt") or {}).get("id"))


def cuentas():
    """Cuentas de TikTok que Diego conectó en Buffer."""
    out = []
    for o in _q("query { account { organizations { id } } }")["account"]["organizations"]:
        for c in _q("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name displayName service isDisconnected } }", {"o": o["id"]})["channels"]:
            if str(c["service"]).lower() == "tiktok":
                out.append({"id": c["id"], "org": o["id"], "nombre": c["name"], "visible": c.get("displayName") or c["name"], "caida": bool(c.get("isDisconnected"))})
    return out


def conectar(canales):
    """Lee las cuentas y las empareja solas con los canales que ya tenían ese mismo TikTok. Devuelve cuántas hay."""
    cs = cuentas(); lim = lambda x: "".join(ch for ch in str(x or "").lower() if ch.isalnum())
    guardar_json(DATA / "buffer.json", {"cuentas": cs, "actualizado": datetime.datetime.now(datetime.timezone.utc).isoformat()})
    for c in canales:
        mio = next((x for x in cs if x["id"] == (c.get("buffer_tt") or {}).get("id")), None)
        t = lim((c.get("tiktok") or {}).get("nombre"))
        mio = mio or (next((x for x in cs if t and t in (lim(x["nombre"]), lim(x["visible"]))), None))
        if mio:
            c["buffer_tt"] = {"id": mio["id"], "org": mio["org"], "nombre": mio["nombre"]}
    return cs


def texto(reg):
    t = f"{reg.get('titulo', '')} {' '.join(reg.get('hashtags') or [])} {' '.join(reg.get('tiktok_tags') or ['#fyp', '#parati'])}"
    return " ".join(x for x in t.split() if x.lower() != "#shorts")[:2100]


def publicar(canal, reg, cuando=None, ia=False):
    """Publica ya o deja programado el video en TikTok. El video se toma de su enlace público."""
    b = canal["buffer_tt"]; video = {"url": reg["video"]}
    try:  # Buffer guarda su propia copia
        r = requests.post(SUBIDAS, headers={**_h(), "Prefer": "wait=60"}, timeout=120, json={"url": reg["video"], "metadata": {"filename": "video.mp4", "organizationId": b.get("org")}})
        if r.status_code == 200 and r.json().get("id"):
            video = {"id": r.json()["id"]}
    except (requests.RequestException, ValueError):
        pass
    ahora = datetime.datetime.now(datetime.timezone.utc)
    prog = bool(cuando and (cuando - ahora).total_seconds() > 300)
    ent = {"channelId": b["id"], "text": texto(reg), "schedulingType": "automatic", "mode": "customScheduled" if prog else "shareNow", "assets": [{"video": video}],
           "metadata": {"tiktok": {"isAiGenerated": bool(ia)}}}
    if prog:
        ent["dueAt"] = cuando.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    d = _q("mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }", {"i": ent})["createPost"]
    if not d.get("post"):
        raise RuntimeError("Buffer: " + str(d.get("message") or d)[:250])
    log("📲 TikTok (Buffer):", "programado " + cuando.isoformat(timespec="minutes") if prog else "publicando")
    return {"buffer_id": d["post"]["id"], "estado": "programado" if prog else "publicando", "enviado": ahora.isoformat(), **({"publica": cuando.isoformat(timespec="minutes")} if prog else {})}


def revisar(videos):
    """Pregunta a Buffer cómo van los envíos pendientes. Devuelve {tag: tiktok_actualizado}."""
    cambios = {}
    ahora = datetime.datetime.now(datetime.timezone.utc)
    for v in videos:
        tk = v.get("tiktok") if isinstance(v.get("tiktok"), dict) else None
        if not tk or not tk.get("buffer_id") or tk.get("status") in ("PUBLISH_COMPLETE", "FAILED"):
            continue
        if tk.get("publica") and datetime.datetime.fromisoformat(tk["publica"]) > ahora:
            continue
        p = _q("query($i: PostInput!) { post(input: $i) { status externalLink error { message } } }", {"i": {"id": tk["buffer_id"]}})["post"]
        if p["status"] == "sent":
            cambios[v["tag"]] = {**tk, "estado": "publicado en TikTok", "status": "PUBLISH_COMPLETE", "url": p.get("externalLink")}
        elif p["status"] == "error":
            cambios[v["tag"]] = {**tk, "estado": "TikTok no lo publicó", "status": "FAILED", "error": str((p.get("error") or {}).get("message") or "")[:250]}
    return cambios
