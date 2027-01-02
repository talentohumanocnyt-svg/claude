"""Calendario de contenido y ciclos de aprendizaje.

data/calendario.json = {"<canal>": {"plan": [huecos], "ciclos": [ciclos], "lecciones": [textos]}}
hueco  = {"id","fecha":"AAAA-MM-DD","hora":"HH:MM","idea","titulo","estado","tag","yt_url","error"}
         estados: planeado → produciendo → listo (espera tu visto bueno) → programado → publicado | error
ciclo  = {"id","nombre","inicio","fin","objetivo","estado":"activo|cerrado","metricas","analisis"}
"""
import datetime, json, statistics, traceback
from .util import DATA, leer_json, guardar_json, log
from .youtube import COLOMBIA

RUTA = DATA / "calendario.json"
CAMPOS_APLICABLES = {"duracion", "por_dia", "yt_hora", "estrategia", "visual", "velocidad", "plantilla.subtitulos", "plantilla.edicion", "musica"}


def cargar():
    return leer_json(RUTA, {}) or {}


def guardar(d):
    guardar_json(RUTA, d)


def de_canal(d, cid):
    return d.setdefault(cid, {"plan": [], "ciclos": [], "lecciones": []})


def hoy():
    return datetime.datetime.now(COLOMBIA).date()


def momento(h):
    hh, mm = (h.get("hora") or "18:00").split(":")
    f = datetime.date.fromisoformat(h["fecha"])
    return datetime.datetime(f.year, f.month, f.day, int(hh), int(mm), tzinfo=COLOMBIA)


def canales_con_plan_proximo(canales):
    d, limite = cargar(), hoy() + datetime.timedelta(days=1)
    out = set()
    for c in canales:
        for h in de_canal(d, c["id"])["plan"]:
            if h.get("estado") == "planeado" and datetime.date.fromisoformat(h["fecha"]) <= limite:
                out.add(c["id"])
    return out


def lecciones_txt(cid):
    d = cargar().get(cid) or {}
    ls = d.get("lecciones") or []
    if not ls:
        return ""
    return "LECCIONES DE CICLOS ANTERIORES (aplícalas):\n" + "\n".join(f"- {x}" for x in ls[-8:])


def _guardar_hueco(cid, hid, cambios):
    d = cargar()
    for h in de_canal(d, cid)["plan"]:
        if h.get("id") == hid:
            h.update(cambios)
    guardar(d)


def marcar_subido(cid, tag, yt):
    d = cargar()
    cambiado = False
    for h in de_canal(d, cid)["plan"]:
        if h.get("tag") == tag:
            h["estado"] = "programado" if yt.get("estado") == "programado" else "publicado"
            h["yt_url"] = yt.get("url")
            cambiado = True
    if cambiado:
        guardar(d)


QUEDAN = [0]


def ejecutar(canales, solo="", dias=1, hueco="", tope_min=230):
    """Produce los huecos planeados hasta `dias` días adelante (o uno solo); si el canal publica solo, los deja programados.
    Para no pasar el límite de tiempo de GitHub, deja de empezar videos nuevos tras `tope_min` minutos (QUEDAN dice cuántos faltan)."""
    import time as _t
    from . import main as M, youtube
    hechos, t0 = 0, _t.time()
    QUEDAN[0] = 0
    limite = hoy() + datetime.timedelta(days=dias)
    for c in canales:
        if solo and c["id"] != solo:
            continue
        c_orig = c
        plan = sorted(de_canal(cargar(), c["id"])["plan"], key=lambda h: (h["fecha"], h.get("hora", "")))
        for h in plan:
            if hueco and h.get("id") != hueco:
                continue
            if h.get("estado") != "planeado" or (not hueco and datetime.date.fromisoformat(h["fecha"]) > limite):
                continue
            if _t.time() - t0 > tope_min * 60:
                QUEDAN[0] += 1
                continue
            idea, datos = None, None
            try:
                log(f"📅 {c['nombre']}: hueco {h['fecha']} {h.get('hora')}")
                _guardar_hueco(c["id"], h["id"], {"estado": "produciendo"})
                datos = M.ideas_de(c["id"])
                idea = next((i for i in datos["ideas"] if i.get("id") == h.get("idea") and i.get("estado", "pendiente") in ("pendiente", "error")), None)
                if not idea:
                    idea, datos = M.elegir_idea(c, "")
                idea["estado"] = "en_produccion"
                M.guardar_ideas(c["id"], datos)
                if h.get("variante"):  # experimento A/B del ciclo
                    c = aplicar_cambio(json.loads(json.dumps(c_orig)), h["variante"]["campo"], h["variante"]["valor"])
                else:
                    c = c_orig
                if h.get("tipo") == "largo":
                    from . import largo as L
                    reg, _ = L.hacer_largo(c, idea, hueco=h)
                    idea["estado"], idea["video"] = "hecho", reg["tag"]
                    M.guardar_ideas(c["id"], datos)
                    v = next((x for x in M.leer_json(M.DATA / "videos.json", {"videos": []})["videos"] if x.get("tag") == reg["tag"]), {})
                    yt = v.get("youtube") or {}
                    _guardar_hueco(c["id"], h["id"], {"estado": "programado" if yt.get("estado") == "programado" else ("publicado" if yt.get("url") else "listo"),
                                                      "tag": reg["tag"], "titulo": reg["titulo"], "yt_url": yt.get("url"), "error": None})
                    hechos += 1
                    continue
                salida, mini, info_p, info = M.producir(M.relevo_3d(c, idea), idea)
                if h.get("variante"):
                    info["variante"] = f"{h['variante']['campo']}={h['variante']['valor']}"
                reg = M.publicar(c, salida, mini, info_p, info)
                idea["estado"], idea["video"] = "hecho", reg["tag"]
                M.guardar_ideas(c["id"], datos)
                cambios = {"estado": "listo", "tag": reg["tag"], "titulo": info["titulo"], "idea": idea.get("id"), "error": None}
                M.a_tiktok(c, salida, reg)
                M.a_meta(c, salida, reg, cuando=momento(h))
                if c.get("yt_publicar") == "auto" and youtube.conectado(c):
                    yt = M.a_youtube(c, salida, reg, cuando=momento(h))
                    if yt:
                        cambios.update(estado="programado" if yt.get("estado") == "programado" else "publicado", yt_url=yt.get("url"))
                _guardar_hueco(c["id"], h["id"], cambios)
                M.git_guardar(f"📅 {c['nombre']} {h['fecha']}: {info['titulo']}")
                hechos += 1
                M.versiones(c, idea, info, reg)
            except Exception as e:
                traceback.print_exc()
                _guardar_hueco(c["id"], h["id"], {"estado": "error", "error": str(e)[:300]})
                if idea is not None and datos is not None:
                    idea["estado"], idea["error"] = "error", str(e)[:300]
                    M.guardar_ideas(c["id"], datos)
                M.git_guardar(f"⚠ calendario {c['nombre']}")
    return hechos


# ---------------- ciclos de aprendizaje ----------------
def _fecha_pub(v):
    y = v.get("youtube") or {}
    f = y.get("publica") or y.get("subido") or v.get("fecha")
    try:
        return datetime.datetime.fromisoformat(f.replace("Z", "+00:00")).astimezone(COLOMBIA).date()
    except Exception:
        return None


def videos_del_ciclo(cid, ciclo):
    ini, fin = datetime.date.fromisoformat(ciclo["inicio"]), datetime.date.fromisoformat(ciclo["fin"])
    out = []
    for v in leer_json(DATA / "videos.json", {"videos": []})["videos"]:
        if v.get("canal") != cid or not (v.get("youtube") or {}).get("id"):
            continue
        f = _fecha_pub(v)
        if f and ini <= f <= fin:
            out.append(v)
    return out


def metricas(vids):
    st = [v["youtube"].get("stats") or {} for v in vids]
    vistas = [s.get("vistas", 0) for s in st]
    ret = [s["retencion"] for s in st if s.get("retencion") is not None]
    likes = sum(s.get("likes", 0) for s in st)
    if not vids:
        return {"videos": 0}
    mejor = max(vids, key=lambda v: (v["youtube"].get("stats") or {}).get("vistas", 0))
    return {"videos": len(vids), "vistas": sum(vistas), "promedio": round(sum(vistas) / len(vids)),
            "mediana": round(statistics.median(vistas)), "likes_por_mil": round(1000 * likes / max(1, sum(vistas)), 1),
            "retencion": round(sum(ret) / len(ret), 1) if ret else None,
            "subs": sum(s.get("subs", 0) for s in st), "mejor": {"titulo": mejor["titulo"], "vistas": (mejor["youtube"].get("stats") or {}).get("vistas", 0)}}


def analizar(cid, ciclo_id=""):
    """Analiza un ciclo con IA: qué funcionó, qué no y qué cambiar. Guarda lecciones para el resto de la fábrica."""
    from . import gemini, main as M
    d = cargar()
    dc = de_canal(d, cid)
    ciclos = [x for x in dc["ciclos"] if not ciclo_id or x["id"] == ciclo_id]
    if not ciclos:
        log("No encontré el ciclo", ciclo_id)
        return
    canal = next((c for c in M.canales() if c["id"] == cid), {"id": cid, "nombre": cid})
    ciclo = ciclos[-1]
    vids = videos_del_ciclo(cid, ciclo)
    met = metricas(vids)
    anteriores = [x for x in dc["ciclos"] if x["fin"] < ciclo["inicio"] and x.get("metricas", {}).get("videos")]
    previo = anteriores[-1]["metricas"] if anteriores else None
    filas = []
    for v in vids:
        s = v["youtube"].get("stats") or {}
        filas.append({"titulo": v["titulo"], "vistas": s.get("vistas", 0), "likes": s.get("likes", 0), "comentarios": s.get("comentarios", 0),
                      "retencion_pct": s.get("retencion"), "seg_vistos": s.get("seg_vistos"), "subs": s.get("subs"),
                      "duracion": v.get("duracion"), "estilo": v.get("estilo"), "publicado": str(_fecha_pub(v)),
                      "hora": (v["youtube"].get("publica") or v["youtube"].get("subido") or "")[11:16], "variante": v.get("variante")})
    ciclo["metricas"] = met
    if not vids:
        ciclo["analisis"] = {"resumen": "En este ciclo no hubo videos publicados en YouTube, así que no hay nada que medir todavía."}
        ciclo["estado"] = "cerrado" if datetime.date.fromisoformat(ciclo["fin"]) < hoy() else ciclo.get("estado", "activo")
        guardar(d)
        M.git_guardar(f"🔬 ciclo {ciclo['nombre']}")
        return
    prompt = f"""Eres analista de crecimiento de YouTube Shorts. Analiza este ciclo de contenido y di con claridad qué mejorar.
Canal: {canal.get('nombre')} · Tema: {canal.get('tema')} · Idioma: {canal.get('idioma')}
Ajustes actuales: duración {canal.get('duracion', 45)} s, plantilla {json.dumps(canal.get('plantilla', {}), ensure_ascii=False)}, estrategia {canal.get('estrategia')}, hora {canal.get('yt_hora')}, {canal.get('por_dia', 1)} por día.
Ciclo «{ciclo['nombre']}» del {ciclo['inicio']} al {ciclo['fin']}. Objetivo / hipótesis del dueño: {ciclo.get('objetivo') or '—'}
{('EXPERIMENTO A/B: se alternó ' + ciclo['experimento']['campo'] + ' entre ' + ' y '.join(map(str, ciclo['experimento']['valores'])) + '. Compara los grupos (campo "variante" de cada video) y declara un ganador solo si la diferencia es clara.') if ciclo.get('experimento') else ''}
Métricas del ciclo: {json.dumps(met, ensure_ascii=False)}
Ciclo anterior: {json.dumps(previo, ensure_ascii=False) if previo else 'no hay'}
Videos (cada uno con sus números): {json.dumps(filas, ensure_ascii=False)}
Lecciones que ya teníamos: {json.dumps(dc.get('lecciones', [])[-8:], ensure_ascii=False)}

Busca patrones reales (temas, ganchos, duración, retención, hora, estilo) comparando los mejores con los peores. Sé concreto y honesto; si hay pocos datos, dilo.
Responde SOLO JSON:
{{"resumen":"2-3 frases en español sencillo","veredicto_hipotesis":"si se cumplió o no el objetivo y por qué (o vacío)",
"funciono":["..."],"no_funciono":["..."],
"recomendaciones":[{{"texto":"acción concreta","campo":"duracion|por_dia|yt_hora|estrategia|visual|velocidad|plantilla.subtitulos|plantilla.edicion|musica|ninguno","valor":"nuevo valor o vacío"}}],
"lecciones":["reglas cortas para los próximos guiones e ideas, máx 4"],
"siguiente_ciclo":{{"nombre":"...","objetivo":"qué probar en el próximo ciclo"}}}}
Valores válidos: duracion 20-90; por_dia 1-5; yt_hora HH:MM; estrategia replicar|creativa; visual auto|stock|ia|mixto; velocidad como +8%; plantilla.subtitulos pro|karaoke|palabra|documental; plantilla.edicion dinamica|documental|cinta; musica auto|libre|generada|ninguna."""
    try:
        a = gemini.generar(prompt, json_mode=True, temperatura=0.4)
    except Exception as e:
        log("No pude analizar el ciclo:", str(e)[:200])
        a = {"resumen": "La IA no tenía cupo para analizar; vuelve a tocar «Analizar» más tarde.", "error": str(e)[:200]}
    a["recs"] = [r for r in a.get("recomendaciones", []) if isinstance(r, dict)]
    for r in a["recs"]:
        r["aplicable"] = r.get("campo") in CAMPOS_APLICABLES and str(r.get("valor", "")).strip() != ""
    a.pop("recomendaciones", None)
    a["fecha"] = datetime.datetime.utcnow().isoformat() + "Z"
    ciclo["analisis"] = a
    if datetime.date.fromisoformat(ciclo["fin"]) < hoy():
        ciclo["estado"] = "cerrado"
    nuevas = [x for x in a.get("lecciones", []) if isinstance(x, str)]
    dc["lecciones"] = (dc.get("lecciones", []) + nuevas)[-12:]
    guardar(d)
    log(f"🔬 Ciclo «{ciclo['nombre']}» analizado: {met.get('videos')} videos, {met.get('vistas')} vistas")
    M.git_guardar(f"🔬 análisis del ciclo {ciclo['nombre']}")


def cerrar_vencidos(canales):
    """Cada mañana: analiza solo los ciclos que ya terminaron y no tienen análisis final."""
    d = cargar()
    for c in canales:
        for x in de_canal(d, c["id"])["ciclos"]:
            if x.get("estado") != "cerrado" and datetime.date.fromisoformat(x["fin"]) < hoy():
                analizar(c["id"], x["id"])
                x2 = next((y for y in de_canal(cargar(), c["id"])["ciclos"] if y["id"] == x["id"]), x)
                mejora_automatica(c["id"], x2)


def aplicar_cambio(canal, campo, valor):
    """Cambia un ajuste del canal (también 'plantilla.subtitulos' etc.)."""
    if campo in ("duracion", "por_dia", "largos_semana"):
        try:
            valor = int(valor)
        except (TypeError, ValueError):
            return canal
    if campo.startswith("plantilla."):
        p = canal.setdefault("plantilla", {})
        p[campo.split(".", 1)[1]] = valor
        p["creativa"] = False
        p["usar_guardado"] = False
    else:
        canal[campo] = valor
        if campo == "yt_hora":
            canal["yt_horas"] = valor
    return canal


def mejora_automatica(cid, ciclo):
    """Si el canal tiene 'mejora automática': aplica las recomendaciones y arranca el siguiente ciclo solo."""
    from . import main as M
    a = ciclo.get("analisis") or {}
    recs = [r for r in a.get("recs", []) if r.get("aplicable")]
    if not recs and not a.get("siguiente_ciclo"):
        return
    canales = leer_json(DATA / "canales.json", {"canales": []})
    c = next((x for x in canales["canales"] if x["id"] == cid), None)
    if not c or not c.get("auto_mejora"):
        return
    hechos = []
    for r in recs[:3]:
        aplicar_cambio(c, r["campo"], r["valor"])
        r["aplicada"] = True
        hechos.append(r["texto"])
    guardar_json(DATA / "canales.json", canales)
    d = cargar()
    dc = de_canal(d, cid)
    for x in dc["ciclos"]:
        if x["id"] == ciclo["id"]:
            x["analisis"] = a
    sig = a.get("siguiente_ciclo") or {}
    ini = hoy()
    if not any(x.get("estado") != "cerrado" and x["fin"] >= ini.isoformat() for x in dc["ciclos"]):
        dc["ciclos"].append({"id": uuid_corto(), "nombre": sig.get("nombre") or f"Ciclo {ini.isoformat()}", "inicio": ini.isoformat(),
                             "fin": (ini + datetime.timedelta(days=13)).isoformat(), "objetivo": sig.get("objetivo", ""), "estado": "activo", "auto": True})
    if hechos:
        dc["lecciones"] = (dc.get("lecciones", []) + [f"Aplicado automáticamente: {h}" for h in hechos])[-12:]
    guardar(d)
    log(f"🤖 Mejora automática en {c['nombre']}: {len(hechos)} cambios aplicados")
    M.git_guardar(f"🤖 mejora automática {c['nombre']}")


def uuid_corto():
    import uuid
    return uuid.uuid4().hex[:7]
