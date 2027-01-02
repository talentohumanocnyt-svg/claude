"""Fábrica de Shorts — motor.
Uso (lo llama GitHub Actions):
  ACCION=producir CANAL=<id|vacío> IDEA=<id|texto libre|vacío> CANTIDAD=1 python -m motor.main
  ACCION=radar CANAL=<id> python -m motor.main
  ACCION=diario python -m motor.main      (todos los canales con 'auto')
  ACCION=demo python -m motor.main        (prueba sin claves)
"""
import datetime, json, os, re, shutil, subprocess, sys, time, traceback, uuid
from pathlib import Path
import numpy as np
from . import guion as G, voz, visuales, subtitulos, edicion, sonido, repertorio, youtube
from .util import RAIZ, DATA, SR, HORIZONTAL, log, leer_json, guardar_json, plantillas, slug, run

TMP = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica"
REPO = os.environ.get("GITHUB_REPOSITORY", "local/fabrica")
OPC = None


def canales():
    return leer_json(DATA / "canales.json", {"canales": []}).get("canales", [])


def config():
    return leer_json(DATA / "config.json", {})


def ideas_de(cid):
    return leer_json(DATA / "ideas" / f"{cid}.json", {"ideas": []})


def guardar_ideas(cid, d):
    guardar_json(DATA / "ideas" / f"{cid}.json", d)


# ---------- estilo ----------
def _num(v, a, b, defecto):
    try:
        return max(a, min(b, float(v)))
    except Exception:
        return defecto


def _hex(v, defecto):
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else defecto


def validar_estilo(sub, ed, base_sub, base_ed):
    o = plantillas()["opciones"]
    s = dict(base_sub)
    s.update({k: v for k, v in (sub or {}).items() if v is not None})
    s["modo"] = s["modo"] if s.get("modo") in o["modos"] else base_sub["modo"]
    s["fuente"] = s["fuente"] if s.get("fuente") in o["fuentes"] else base_sub["fuente"]
    s["anim"] = s["anim"] if s.get("anim") in o["anims"] else "pop"
    s["tam"] = int(_num(s.get("tam"), 56, 170, base_sub["tam"]))
    s["palabras"] = int(_num(s.get("palabras"), 1, 8, base_sub["palabras"]))
    s["pos"] = _num(s.get("pos"), 0.4, 0.72, base_sub["pos"])
    for k in ("subrayado", "golpes", "mayus", "caja", "rotar"):
        s[k] = bool(s.get(k, base_sub.get(k, False)))
    s["grosor"] = _num(s.get("grosor"), 0, 14, base_sub["grosor"])
    s["sombra"] = _num(s.get("sombra"), 0, 10, base_sub["sombra"])
    s["caja_opacidad"] = _num(s.get("caja_opacidad"), 0, 1, 0.55)
    for k in ("color", "resalte", "borde", "caja_color"):
        s[k] = _hex(s.get(k), base_sub.get(k, "#FFFFFF"))
    e = dict(base_ed)
    e.update({k: v for k, v in (ed or {}).items() if v is not None})
    e["movimiento"] = e["movimiento"] if e.get("movimiento") in o["movimientos"] else base_ed["movimiento"]
    e["transicion"] = e["transicion"] if e.get("transicion") in o["transiciones"] else base_ed["transicion"]
    e["sfx"] = e["sfx"] if e.get("sfx") in o["sfx"] else base_ed["sfx"]
    e["musica"] = e["musica"] if e.get("musica") in o["musicas"] else base_ed["musica"]
    e["ritmo"] = _num(e.get("ritmo"), 1.3, 6, base_ed["ritmo"])
    e["trans_dur"] = _num(e.get("trans_dur"), 0.08, 0.7, base_ed["trans_dur"])
    e["contraste"] = _num(e.get("contraste"), 0.85, 1.3, 1.05)
    e["saturacion"] = _num(e.get("saturacion"), 0.3, 1.5, 1.0)
    e["calidez"] = _num(e.get("calidez"), -0.15, 0.15, 0)
    e["grano"] = int(_num(e.get("grano"), 0, 30, 0))
    e["musica_vol"] = _num(e.get("musica_vol"), 0.05, 0.35, 0.2)
    return s, e


def estilos_canal(canal, g):
    pl = plantillas()
    p = canal.get("plantilla", {})
    base_sub = pl["subtitulos"].get(p.get("subtitulos", "karaoke"), pl["subtitulos"]["karaoke"])
    base_ed = pl["edicion"].get(p.get("edicion", "dinamica"), pl["edicion"]["dinamica"])
    sub, ed, nombre = {}, {}, f"{base_sub['nombre']} + {base_ed['nombre']}"
    if p.get("creativa"):
        est = (g or {}).get("estilo") or p.get("estilo_ia") or {}
        sub, ed = est.get("subtitulos", {}), est.get("edicion", {})
        nombre = "Creativa IA: " + est.get("nombre", "estilo único")
    elif p.get("estilo_ia") and p.get("usar_guardado"):
        sub, ed = p["estilo_ia"].get("subtitulos", {}), p["estilo_ia"].get("edicion", {})
        nombre = p["estilo_ia"].get("nombre", nombre)
    s, e = validar_estilo(sub, ed, base_sub, base_ed)
    return s, e, nombre


# ---------- producción ----------
def _norm(w):
    return re.sub(r"[^\w]", "", w.lower())


SFX_GUION = ("whoosh", "boom", "pop", "riser", "ding", "suspenso", "susto", "giro", "dinero", "camara", "golpe", "error")


def _cortes_escena(esc, i, ini, d, palabras, max_largo):
    """Divide la escena en tomas que siguen la narración: cada toma del guion entra justo cuando se dice su frase.
    Devuelve [(inicio, largo, visual, frase)]."""
    v0 = esc.get("visual") or {}
    tl = [t for t in (esc.get("tomas") or []) if isinstance(t, dict) and (t.get("busqueda") or t.get("real"))][:8]
    if not tl:
        return None
    pals = [p for p in palabras if p["escena"] == i]
    inicios, pos = [ini], 0
    for t in tl[1:]:
        clave = [w for w in (_norm(x) for x in str(t.get("frase", "")).split()) if w][:2]
        hallado = None
        for j in range(pos, len(pals)):
            if clave and all(j + q < len(pals) and _norm(pals[j + q]["w"]) == clave[q] for q in range(len(clave))):
                hallado = j
                break
        inicios.append(pals[hallado]["s"] if hallado is not None else None)
        if hallado is not None:
            pos = hallado + 1
    # las frases que no se encontraron se reparten entre las vecinas
    inicios.append(ini + d)
    k = 0
    while k < len(inicios):
        if inicios[k] is None:
            j = k
            while inicios[j] is None:
                j += 1
            a, b = inicios[k - 1], inicios[j]
            for q in range(k, j):
                inicios[q] = a + (b - a) * (q - k + 1) / (j - k + 1)
            k = j
        k += 1
    cortes = []
    for k, t in enumerate(tl):
        a, b = max(inicios[k], ini), min(inicios[k + 1], ini + d)
        if b - a < 0.7 and cortes:  # demasiado corta: la anterior se alarga
            cortes[-1][1] += max(0, b - a)
            continue
        vis = {"tipo": t.get("tipo") or v0.get("tipo") or "video", "busqueda": t.get("busqueda") or v0.get("busqueda"),
               "prompt_ia": t.get("prompt_ia") or t.get("busqueda"), "real": t.get("real") or ""}
        cortes.append([a, b - a, vis, t.get("frase") or esc["texto"]])
    out = []
    for a, L, vis, fr in cortes:  # tomas muy largas se parten en dos (misma idea, otra imagen)
        partes = max(1, int(np.ceil(L / (max_largo * 1.15))))
        out += [(a + q * L / partes, L / partes, vis, fr) for q in range(partes)]
    return out


def _toma_producto(m, base, largo):
    """Foto o video real del proveedor convertido en toma."""
    try:
        if m.get("tipo") == "video":
            destino = base.with_suffix(".mp4")
            r = __import__("requests").get(m["url"], timeout=300) if str(m.get("url", "")).startswith("http") else None
            if r is not None:
                r.raise_for_status()
                destino.write_bytes(r.content)
            else:
                shutil.copy(m["url"], destino)
            return {"tipo": "video", "ruta": str(destino), "dur": m.get("dur", largo), "credito": "producto"}
        return visuales.producto(m["url"], base.with_suffix(".jpg"))
    except Exception as e:
        log("No pude usar un archivo del producto:", str(e)[:120])
        return None


def producir(canal, idea, demo=False, g_base=None, vis_base=None):
    t0 = time.time()
    cid = canal["id"]
    carpeta = TMP / f"{cid}-{uuid.uuid4().hex[:6]}"
    carpeta.mkdir(parents=True, exist_ok=True)
    rep = repertorio.cargar(canal.get("repertorio") or config().get("repertorio"), carpeta)
    nombres_rep = [Path(r).name for r in rep["visuales"]]
    log(f"▶ {canal['nombre']}: {idea.get('titulo')}")

    # producto real para UGC (carpeta de Drive del proveedor)
    prod = None
    if canal.get("estilo_visual") == "ugc" and not g_base:
        from . import productos
        prod = productos.elegir(canal, idea.get("producto"))
        if prod:
            canal = {**canal, "_producto": prod}
            log(f"🛍 Producto: {prod.get('nombre')} ({len(prod.get('medios', []))} archivos reales)")

    # fórmula viral a copiar (aprendida de videos que ya explotaron)
    if not g_base and canal.get("usar_formulas", True) and canal.get("estilo_visual") != "mitologia":
        from . import referentes
        try:
            f = referentes.elegir(canal, idea.get("formula"))
        except Exception as e:
            f = None
            log("Sin fórmula:", str(e)[:100])
        if f:
            canal = {**canal, "_formula": f}
            idea = {**idea, "formula": f["id"]}
            referentes.contar_uso(cid, f["id"])
            log(f"🧬 Fórmula: {f.get('nombre')}")

    # 1. Guion
    from . import gemini as _gm
    if g_base:
        g = json.loads(json.dumps(g_base))
    elif demo and not _gm.clave():
        g = json.loads(json.dumps(G.GUION_DEMO))
    elif canal.get("estilo_visual") == "fisica3d" and canal.get("motor_3d") == "blender":
        from . import fisica_blender
        g = fisica_blender.guion(canal, idea)  # situación dirigida a mano: narración y tomas fijas, cifras calculadas
    elif canal.get("estilo_visual") == "bloques3d":
        from . import bloques
        g = bloques.guion(canal, idea)
    elif canal.get("estilo_visual") == "mitologia":
        from . import mitologia
        g = mitologia.guion(canal, idea)
    else:
        g = G.guion(canal, idea, estilo_creativo=canal.get("plantilla", {}).get("creativa", False), repertorio=nombres_rep)
    G.pulir_metadatos(g, canal.get("idioma", "es"))
    guardar_json(carpeta / "guion.json", g)
    sub, ed, nombre_estilo = estilos_canal(canal, g)
    if canal.get("_ritmo_min"):
        ed["ritmo"] = max(ed["ritmo"], float(canal["_ritmo_min"]))
    log(f"Guion listo: {len(g['escenas'])} escenas · estilo {nombre_estilo}")

    # 2. Voz
    idioma = canal.get("idioma", "es")
    pl = plantillas()
    voz_id = canal.get("voz") or pl["voces"].get(idioma, pl["voces"]["es"])[0][0]
    velocidad = canal.get("velocidad", "+8%")
    pausa = 0.14
    pistas, palabras, escenas_t, t = [], [], [], 0.0
    ref_natural = None
    if canal.get("voz_motor") == "natural":
        try:
            ref_natural = voz.referencia_natural(canal, idioma, voz_id, velocidad, carpeta)
            log("🎙 Voz natural (Chatterbox) activada")
        except Exception as e:
            log("⚠ Sin voz natural, uso la normal:", str(e)[:200])
    estilo_v = canal.get("estilo_visual")
    for i, esc in enumerate(g["escenas"]):
        audio = None
        if esc.get("_natural"):  # personajes del Barrio: voces reales con permiso (Diego y su amiga), cada una con su tono
            try:
                nom_, semi_, emo_ = esc["_natural"]
                audio, pals = voz.sintetizar_natural(esc["texto"], idioma, esc["_voz"][0], esc["_voz"][2], carpeta, i, voz.referencia_de(nom_, carpeta), semi_, emo_, 3.1)
            except Exception as e:
                traceback.print_exc()
                raise RuntimeError("Falló la voz natural del Barrio: " + str(e)[:200])
        elif ref_natural:
            try:
                audio, pals = voz.sintetizar_natural(esc["texto"], idioma, voz_id, velocidad, carpeta, i, ref_natural)
            except Exception as e:
                traceback.print_exc()
                log("⚠ La voz natural falló; sigo con la normal:", str(e)[:200])
                ref_natural, audio = None, None
        if audio is None:
            v_, tono_, vel_ = esc.get("_voz") or (voz_id, "", velocidad)  # en el Barrio 3D cada personaje tiene su voz
            audio, pals = voz.sintetizar(esc["texto"], idioma, f"{v_}|{tono_}" if tono_ else v_, vel_, carpeta, i)
        enf = {_norm(w) for frase in esc.get("enfasis", []) for w in str(frase).split()}
        for p in pals:
            palabras.append({"w": p["w"], "s": t + p["s"], "e": t + p["e"], "escena": i, "enfasis": _norm(p["w"]) in enf})
        extra = pausa if i < len(g["escenas"]) - 1 else (0.06 if estilo_v == "bloques3d" else 0.3 if canal.get("bucle", True) else 0.7)
        d = len(audio) / SR + extra
        pistas.append(np.concatenate([audio, np.zeros(int(extra * SR), dtype=np.float32)]))
        escenas_t.append((t, d))
        t += d
    total = t
    voz_total = np.concatenate(pistas)
    log(f"Voz lista: {total:.1f} s, {len(palabras)} palabras")

    # 3. Visuales: candidatos de cada escena -> la IA elige en una sola consulta -> descarga
    tomas, eventos, vis_escenas = [], [], []
    import random as _rnd
    azar_sfx = _rnd.Random(len(g.get("titulo", "")) * 7 + len(g["escenas"]))
    estilo = canal.get("estilo_visual", "real")
    modo_visual = "ia" if estilo == "ia" else canal.get("visual", "auto")
    anim = None
    if estilo in ("animado2d", "animado3d", "maqueta3d") and not vis_base and not HORIZONTAL:
        try:
            from . import animacion
            anim = animacion.generar(g, escenas_t, carpeta, estilo, canal)
            ed.update(movimiento="estatico", transicion="corte" if estilo == "maqueta3d" else "fade", trans_dur=0.25, grano=0, vhs=False, rec=False)
            sub["pos"] = 0.745  # debajo de la ilustración (la animación deja libre desde el 58 %)
        except Exception as e:
            traceback.print_exc()
            log("⚠ La animación falló; uso imágenes reales:", str(e)[:200])
            anim = None
    if estilo == "devo" and not vis_base:  # gameplay libre de derechos + tarjetas animadas + mascota
        try:
            from . import devo
            anim = devo.generar(g, escenas_t, carpeta, canal)
            ed.update(movimiento="estatico", transicion="corte", trans_dur=0.0, grano=0, vhs=False, rec=False)
            sub.update(modo="clave", golpes=False, subrayado=False, evitar=g.get("_tramos_devo") or [])  # palabras clave solo cuando no hay gráfico
            if not HORIZONTAL:
                sub["pos"] = 0.555
        except Exception as e:
            traceback.print_exc()
            log("⚠ El estilo gameplay+gráficos falló; uso imágenes reales:", str(e)[:200])
            anim = None
    if estilo == "fisica3d" and not vis_base:  # explicador 3D low-poly con cámara lenta (física de supervivencia / cuerpo)
        try:
            if g.get("_plantilla_3d"):
                from . import fisica_blender
                anim = fisica_blender.generar(g, escenas_t, carpeta, canal)
            else:
                from . import fisica
                anim = fisica.generar(g, escenas_t, carpeta, canal)
            ed.update(movimiento="estatico", transicion="corte", trans_dur=0.0, grano=0, vhs=False, rec=False, vineta=False, sacudida_gancho=False)
            sub.update(modo="bloque", fuente="JetBrains Mono ExtraBold", mayus=False, caja=True, caja_color="#0a0e18", caja_opacidad=0.8,
                       color="#FFFFFF", resalte="#FFFFFF", palabras=3, tam=56, golpes=False, subrayado=False, anim="fade", grosor=0, sombra=0, rotar=False)
            if not HORIZONTAL:
                sub["pos"] = 0.70
        except Exception as e:
            traceback.print_exc()
            raise RuntimeError("Falló el 3D de Física: " + str(e)[:250])  # nunca sale con fotos ni imágenes de IA
    if estilo == "bloques3d" and not vis_base:  # si el render falla se detiene y avisa: nunca sale con fotos de archivo
        from . import bloques
        anim = bloques.generar(g, escenas_t, palabras, carpeta, canal)
    if estilo == "mitologia" and not vis_base:
        from . import mitologia
        anim = mitologia.generar(g, escenas_t, carpeta, canal)
        ed.update(movimiento="estatico", transicion="corte", trans_dur=0.0, grano=0, vhs=False, rec=False, vineta=False, sacudida_gancho=False, contraste=1.04, saturacion=1.12, calidez=0.0,
                  cabeceras=[(escenas_t[i][0], max(2.2, escenas_t[i][1]), e["cabecera"]) for i, e in enumerate(g["escenas"]) if e.get("cabecera")])
        sub.update(modo="neon", fuente="Lilita One", mayus=True, caja=False, tam=92, golpes=False, subrayado=False, pos=0.72)
    if estilo == "bloques3d":
        ed.update(movimiento="estatico", transicion="corte", trans_dur=0.0, grano=0, vhs=False, rec=False, vineta=False, sacudida_gancho=False, contraste=1.0, saturacion=1.06, calidez=0.0)
        if not canal.get("plantilla", {}).get("usar_guardado"):
            sub.update(modo="karaoke", fuente="Poppins ExtraBold", mayus=False, caja=False, color="#FFFFFF", resalte="#FFD43B", borde="#101014", grosor=9, sombra=3, palabras=3, tam=82, golpes=False, subrayado=False, anim="pop", rotar=False, pos=0.755)
    plan, por_frase = [], {}
    max_largo = 5.5 if HORIZONTAL else 2.6  # en shorts la imagen cambia cada ~2 s (como los virales)
    for i, esc in enumerate(g["escenas"]):
        ini, d = escenas_t[i]
        es_anim = vis_base and i < len(vis_base) and len(vis_base[i]) == 1 and vis_base[i][0].get("credito") == "animación propia"
        es_prod = estilo == "ugc" and (esc.get("visual") or {}).get("tipo") == "producto"
        cortes = None if (vis_base or anim or es_prod) else _cortes_escena(esc, i, ini, d, palabras, max_largo)
        if cortes:
            por_frase[i] = [(a, L, vis, fr, visuales.preparar(vis, modo_visual, L, estilo)) for a, L, vis, fr in cortes]
            plan.append((ini, d, len(cortes), {"tipo": "frases", "cands": []}))
            continue
        n = 1 if (anim or es_anim) else max(1, int(round(d / min(ed["ritmo"], max_largo))))
        if i == 0 and n == 1 and d > 2.4 and not anim and not es_anim:
            n = 2
        prep = {"tipo": "base", "cands": []} if (vis_base or anim) else visuales.preparar(esc.get("visual", {}), modo_visual, d / n, estilo)
        plan.append((ini, d, n, prep))
    if vis_base or anim:
        elecciones, elec_frase = [([], False)] * len(plan), {}
    else:  # la IA mira las opciones de TODAS las tomas y elige la que muestra literalmente cada frase
        items, idx = [], []
        for i, esc in enumerate(g["escenas"]):
            if i in por_frase:
                for k, (a, L, vis, fr, pr) in enumerate(por_frase[i]):
                    items.append({"texto": fr, "n": 1, "cands": pr["cands"], "gancho": i == 0 and k == 0})
                    idx.append((i, k))
            else:
                items.append({"texto": esc["texto"], "n": plan[i][2], "cands": plan[i][3]["cands"], "gancho": i == 0})
                idx.append((i, None))
        res = visuales.elegir_lote(items)
        elecciones, elec_frase = [([], False)] * len(plan), {}
        for (i, k), r in zip(idx, res):
            if k is None:
                elecciones[i] = r
            else:
                elec_frase[(i, k)] = r
    for i, esc in enumerate(g["escenas"]):
        ini, d, n, prep = plan[i]
        largo = d / n
        orden, ninguna = elecciones[i]
        if anim:
            vs = [anim[i]]
        elif estilo == "ugc" and (esc.get("visual") or {}).get("tipo") == "producto" and prod and prod.get("medios") and not vis_base:
            vs = []
            for k in range(n):
                ms = prod["medios"]
                m = (productos.medio(prod, (esc.get("visual") or {}).get("archivo")) if k == 0 else None) or ms[(len(tomas) + k) % len(ms)]
                vs.append(_toma_producto(m, carpeta / f"prod_{len(tomas) + k:03d}", largo)
                          or visuales.conseguir(esc.get("visual", {}), carpeta, len(tomas) + k, "stock", rep["visuales"], largo))
        elif estilo == "ugc" and (esc.get("visual") or {}).get("tipo") == "producto" and canal.get("producto_imagenes") and not vis_base:
            imgs = [u for u in canal["producto_imagenes"] if u]
            vs = []
            for k in range(n):
                r = visuales.producto(imgs[(len(tomas) + k) % len(imgs)], carpeta / f"prod_{len(tomas) + k:03d}.jpg")
                vs.append(r or visuales.conseguir(esc.get("visual", {}), carpeta, len(tomas) + k, "stock", rep["visuales"], largo))
        elif vis_base:  # versión en otro idioma: mismas tomas, nuevos tiempos
            base_i = vis_base[i] if i < len(vis_base) and vis_base[i] else [x for v in vis_base for x in v]
            vs = [base_i[k % len(base_i)] for k in range(n)]
        elif i in por_frase:
            vs, largos = [], []
            for k, (a, L, vis, fr, pr) in enumerate(por_frase[i]):
                o, ning = elec_frase.get((i, k), (list(range(len(pr["cands"]))), False))
                r = visuales.materializar(vis, pr, o, ning, 1, carpeta, len(tomas) + len(vs), modo_visual, rep["visuales"], L, estilo)
                vs += r[:1]
                largos.append(L)
        else:
            vs = visuales.materializar(esc.get("visual", {}), prep, orden, ninguna, n, carpeta, len(tomas), modo_visual,
                                       rep["visuales"], largo, estilo)
        if i not in por_frase or anim:
            largos = [largo] * len(vs)
        vis_escenas.append([{k: v[k] for k in v if k != "largo"} for v in vs])
        tc = ini
        for k, v in enumerate(vs):
            tomas.append({**v, "largo": largos[k]})
            if (k > 0 or i > 0) and ed["sfx"] != "ninguno" and azar_sfx.random() < (0.3 if HORIZONTAL else 0.75):  # casi cada corte lleva su whoosh
                eventos.append((tc, "whoosh" if ed["sfx"] in ("whoosh", "suave", "estatica") else ed["sfx"], 0.25))
            tc += largos[k]
        sx = esc.get("sfx", "ninguno")
        if i == 0:
            eventos.append((0.0, "boom", 0.55))
        elif sx in SFX_GUION:
            eventos.append((ini, sx, 0.45))
    buenas = [t for t in tomas if not t.get("respaldo")]
    for i, t in enumerate(tomas):
        if t.get("respaldo") and buenas:
            tomas[i] = {**buenas[(i * 3) % len(buenas)], "largo": t["largo"]}
    tomas[-1]["largo"] += 0.1
    log(f"Visuales listos: {len(tomas)} tomas ({len(tomas) - len(buenas)} de respaldo)")

    if g.get("_sfx_devo"):  # sonidos de los gráficos del estilo gameplay (clics, checks, teclas…)
        eventos += g["_sfx_devo"]
    # 4. Sonido
    musica, credito_musica = None, None
    modo_musica = canal.get("musica", "auto")
    estilo_musica = g.get("musica") if g.get("musica") in plantillas()["opciones"]["musicas"] else ed.get("musica", "ninguna")
    if modo_musica != "ninguna" and estilo_musica != "ninguna":
        if rep["musica"] and modo_musica == "auto":
            import random
            musica = sonido.cargar_audio(random.Random(cid + str(time.time())).choice(rep["musica"]), total + 0.2)
        if musica is None and modo_musica in ("auto", "libre"):
            musica, credito_musica = sonido.musica_libre(estilo_musica, total + 0.2, carpeta, semilla=int(time.time()), bucle=estilo == "bloques3d")
        if musica is None:
            musica = sonido.musica(estilo_musica, total + 0.2, semilla=len(idea.get("titulo", "")))
    tono_sfx = canal.get("sfx_tono") or ("chiste" if re.search(r"humor|gracios|comedia|memes|chistes", (canal.get("tema", "") + canal.get("notas", "")).lower()) else "serio")
    if sub.get("golpes") and sub.get("modo") != "palabra":
        for q, (t_g, _) in enumerate(subtitulos.tiempos_golpe(palabras)):
            eventos.append((t_g, "golpe" if q % 2 == 0 else "pop", 0.5))
    # datos en pantalla (fecha, lugar, cifra) con su golpecito de sonido
    datos = []
    for i, esc in enumerate(g["escenas"]):
        dt = str(esc.get("dato") or "").strip()
        if dt and len(dt) <= 32:
            t_d = escenas_t[i][0] + (2.5 if i == 0 else 0.25)
            if t_d < total - 1:
                datos.append((t_d, min(2.4, escenas_t[i][1] + 0.6), dt))
                eventos.append((t_d, "camara" if re.search(r"foto|cámara|camera|bild|imagen", esc["texto"].lower()) else "pop", 0.4))
    if estilo in ("devo", "fisica3d", "bloques3d", "mitologia") and anim:  # las tarjetas/textos del estilo ya muestran los datos: sin recuadros amarillos encima
        datos = []
    ed["datos"] = datos
    # videos largos: tarjeta de capítulo (documental) con subida + golpe al entrar
    ed["capitulos_txt"] = []
    if HORIZONTAL and g.get("_capitulos"):
        for n_c, (titulo_c, idx_c) in enumerate(g["_capitulos"]):
            if 0 < idx_c < len(escenas_t) and titulo_c:
                t_c = escenas_t[idx_c][0]
                ed["capitulos_txt"].append((t_c, n_c + 1, titulo_c))
                eventos += [(t_c, "riser", 0.3), (t_c, "boom", 0.45)]
        ed["datos"] = [d_ for d_ in datos if not any(abs(d_[0] - c_[0]) < 3 for c_ in ed["capitulos_txt"])]
    # palabras que piden su sonido (dinero, fotos), máximo 2 de cada uno
    usados = {}
    for p_ in palabras:
        w = _norm(p_["w"])
        cat = "dinero" if re.match(r"(dólar|dolar|millon|millones|dinero|pesos|euros|fortuna|money|dollar|geld)", w) else \
              "camara" if re.match(r"(foto|fotos|fotografía|fotografias|cámara|camara|photo|camera|kamera)", w) else None
        if cat and usados.get(cat, 0) < 2:
            eventos.append((p_["s"], cat, 0.4))
            usados[cat] = usados.get(cat, 0) + 1
    # antes de la última escena (el giro/revelación): subida que explota justo cuando entra
    if len(escenas_t) >= 4 and total > 15:
        t_ult = escenas_t[-1][0]
        eventos += [(t_ult, "riser", 0.38), (t_ult, "boom", 0.5)]
    # no amontonar sonidos: si dos caen casi juntos, queda el más fuerte
    eventos.sort(key=lambda e: (e[0], -e[2]))
    limpio_ev = []
    for e in eventos:
        if e[1] != "riser" and any(abs(e[0] - x[0]) < 0.22 and x[1] != "riser" for x in limpio_ev):
            continue
        limpio_ev.append(e)
    eventos = limpio_ev
    if estilo == "bloques3d" and canal.get("efectos") != "ninguno":  # solo sonidos que cuentan la historia: nada al azar
        from . import ambiente
        eventos = ambiente.eventos(g, escenas_t)
    if canal.get("efectos") == "ninguno":  # canal limpio como su referencia: solo voz y música, sin whooshes ni golpes
        eventos = []
        log("🔇 Sin efectos de sonido (como la referencia)")
    propios = {}
    for nombre in ("whoosh", "boom", "pop", "riser", "ding", "estatica"):
        r = repertorio.sonido_para(rep, nombre)
        if r:
            propios[nombre] = voz.decodificar(r)
    if estilo == "bloques3d" and canal.get("efectos") != "ninguno":
        propios.update(ambiente.pistas(g, escenas_t, total))
    audio_wav = sonido.mezclar(voz_total, eventos, musica, ed["musica_vol"], carpeta / "mezcla.wav", propios, tono=tono_sfx,
                               semilla=len(g.get("titulo", "")) + int(total * 10))

    # 5. Subtítulos + edición
    golpes = [t for t, _ in subtitulos.tiempos_golpe(palabras)] if sub.get("golpes") and sub.get("modo") != "palabra" else []
    if canal.get("estilo_visual") in ("animado3d", "animado2d", "animado_svg", "maqueta3d"):
        ed = {**ed, "gancho_caja": True}  # sobre animación el gancho va en caja oscura arriba, para no tapar los íconos
    gancho_sub = "" if (canal.get("estilo_visual") == "fisica3d" and anim) else g.get("texto_gancho", "")  # en 3D el título va dentro de la toma
    ass = subtitulos.generar(palabras, sub, gancho_sub, total, ed, carpeta / "subs.ass", idioma)
    base = edicion.montar(tomas, ed, carpeta, carpeta / "base.mp4")
    nombre_archivo = slug(g.get("titulo", "video"))
    salida = carpeta / f"{nombre_archivo}.mp4"
    edicion.final(base, audio_wav, ass, ed, salida, total, carpeta, golpes=golpes,
                  zona=None if sub.get("caja") else (0.84 if HORIZONTAL else min(0.72, float(sub.get("pos", 0.62)))))
    mini = edicion.miniatura(salida, carpeta / "miniatura.jpg", min(0.8, total / 2))
    log(f"✔ Video listo en {time.time()-t0:.0f} s: {salida.name}")

    wiki = sorted({t["credito"].replace("Wikimedia Commons: ", "") for t in tomas if str(t.get("credito", "")).startswith("Wikimedia")})
    credito_img = ("Imágenes: Wikimedia Commons — " + "; ".join(wiki))[:600] if wiki else ""
    if estilo == "ugc" and canal.get("ugc_publicidad", True):
        aviso = "#publicidad · Voz creada con IA." if prod else "#publicidad · Voz e imágenes creadas con IA."
        extra = "\n".join(x for x in ((f"🔗 {prod['enlace']}" if prod and prod.get("enlace") else ""), (f"🎟 Código: {prod['codigo']}" if prod and prod.get("codigo") else "")) if x)
        credito_img = (extra + "\n\n" if extra else "") + (credito_img + "\n\n" if credito_img else "") + aviso
    if credito_musica and idioma != "es":  # el crédito CC BY en el idioma del canal (inglés como neutro)
        credito_musica = credito_musica.replace("Música:", "Musik:" if idioma == "de" else "Music:").replace(" de Kevin", " von Kevin" if idioma == "de" else " by Kevin").replace("Licencia", "Lizenz" if idioma == "de" else "License")
    if credito_img and idioma != "es":
        credito_img = credito_img.replace("Imágenes:", "Bilder:" if idioma == "de" else "Images:").replace("#publicidad · Voz e imágenes creadas con IA.", "#werbung · Stimme und Bilder mit KI erstellt." if idioma == "de" else "#ad · Voice and images made with AI.").replace("#publicidad · Voz creada con IA.", "#werbung · Stimme mit KI erstellt." if idioma == "de" else "#ad · AI voice.").replace("Código:", "Code:")
    info = {"titulo": g.get("titulo"), "descripcion": g.get("descripcion", "") + "".join(f"\n\n{x}" for x in (credito_musica, credito_img) if x), "hashtags": g.get("hashtags", []), "etiquetas": g.get("etiquetas", []),
            "comentario_fijado": g.get("comentario_fijado", ""), "guion": " ".join(e["texto"] for e in g["escenas"]),
            "estilo": nombre_estilo, "estilo_sub": sub, "estilo_ed": ed, "duracion": round(total, 1),
            "creditos": sorted({t.get("credito", "") for t in tomas if t.get("credito")}),
            "canal": cid, "idea": idea.get("id"), "voz": voz_id, **({"producto": prod["id"]} if prod else {}),
            **({"narra_voz": "amiga"} if g.get("_narra") == "vecina" else {}),
            **({"formula": idea["formula"]} if idea.get("formula") else {}), **({"tomas_3d": g["_fisica_spec"]} if g.get("_fisica_spec") else {})}
    if prod:
        productos.contar_uso(cid, prod["id"])
        vistos = set()
        info["hashtags"] = [h for h in info["hashtags"] + (prod.get("hashtags_marca") or [])[:2] if not (h.lower() in vistos or vistos.add(h.lower()))]
    guardar_json(carpeta / "info.json", info)
    info["_g"], info["_vis"], info["_tiempos"] = g, vis_escenas, [round(t, 2) for t, _ in escenas_t]
    return salida, mini, carpeta / "info.json", info


def publicar(canal, salida, mini, info_path, info):
    ahora = datetime.datetime.utcnow()
    tag = f"{canal['id']}-{ahora:%Y%m%d-%H%M%S}"
    url = f"https://github.com/{REPO}/releases/download/{tag}"
    registro = {"tag": tag, "canal": canal["id"], "canal_nombre": canal["nombre"], "titulo": info["titulo"],
                "fecha": ahora.isoformat() + "Z", "video": f"{url}/{salida.name}", "miniatura": f"{url}/miniatura.jpg",
                "descripcion": info["descripcion"], "hashtags": info["hashtags"], "etiquetas": info.get("etiquetas", []), "comentario_fijado": info["comentario_fijado"],
                "estilo": info["estilo"], "duracion": info["duracion"], "idea": info.get("idea"), "idioma": canal.get("idioma"),
                "formato": info.get("formato", "short"), **({"largo": info["largo"]} if info.get("largo") else {}),
                **({"variante": info["variante"]} if info.get("variante") else {}),
                **{k: info[k] for k in ("producto", "formula", "narra_voz") if info.get(k)}}
    if os.environ.get("GITHUB_ACTIONS"):
        cuerpo = (f"**{info['titulo']}**\n\n{info['descripcion']}\n\n{' '.join(info['hashtags'])}\n\n"
                  f"Comentario fijado: {info['comentario_fijado']}\n\nCanal: {canal['nombre']} · Estilo: {info['estilo']}")
        run(["gh", "release", "create", tag, str(salida), str(mini), str(info_path), "--title",
             f"{canal['nombre']} · {info['titulo']}"[:120], "--notes", cuerpo, "--repo", REPO])
    else:
        dest = RAIZ / "salidas" / tag
        dest.mkdir(parents=True, exist_ok=True)
        for f in (salida, mini, info_path):
            shutil.copy(f, dest)
        log("Copia local en", dest)
    vids = leer_json(DATA / "videos.json", {"videos": []})
    vids["videos"].insert(0, registro)
    guardar_json(DATA / "videos.json", vids)
    return registro


def actualizar_video(tag, campos):
    vids = leer_json(DATA / "videos.json", {"videos": []})
    for v in vids["videos"]:
        if v.get("tag") == tag:
            v.update(campos)
    guardar_json(DATA / "videos.json", vids)


def ocupadas(canal_id):
    vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
    return {v["youtube"]["publica"] for v in vids if v.get("canal") == canal_id and (v.get("youtube") or {}).get("publica")}


def a_youtube(canal, video, registro, cuando=None):
    """Sube y guarda el resultado; un fallo aquí no daña el video ya hecho."""
    try:
        yt = youtube.subir(canal, video, registro, ocupadas(canal["id"]), cuando=cuando)
    except Exception as e:
        log("⚠ No se pudo subir a YouTube:", str(e)[:300])
        actualizar_video(registro["tag"], {"youtube": {"error": str(e)[:300]}})
        if "invalid_grant" in str(e) or "reconéctalo" in str(e):
            _marcar_canal(canal["id"], {"yt_caido": datetime.date.today().isoformat()})  # el panel avisa en grande
        return None
    actualizar_video(registro["tag"], {"youtube": yt})
    if canal.get("yt_caido"):
        _marcar_canal(canal["id"], {"yt_caido": None})
    if registro.get("formato") == "largo":  # los shorts de este largo que ya estaban subidos ganan el enlace al video completo
        for v in leer_json(DATA / "videos.json", {"videos": []})["videos"]:
            if v.get("largo") == registro["tag"] and (v.get("youtube") or {}).get("id"):
                try:
                    youtube.poner_enlace(canal, v["youtube"]["id"], f"▶ Historia completa: {yt['url']}")
                except Exception as e:
                    log("No pude poner el enlace al largo en", v["titulo"], str(e)[:120])
    return yt


def _marcar_canal(cid, cambios):
    d = leer_json(DATA / "canales.json", {"canales": []})
    for c in d["canales"]:
        if c["id"] == cid:
            for k, v in cambios.items():
                if v is None:
                    c.pop(k, None)
                else:
                    c[k] = v
    guardar_json(DATA / "canales.json", d)


def actualizar_metricas():
    """Trae de YouTube las vistas de cada video subido para que la fábrica aprenda qué funciona."""
    vids = leer_json(DATA / "videos.json", {"videos": []})
    hoy = datetime.datetime.utcnow().isoformat() + "Z"
    n = 0
    for c in canales():
        if not youtube.conectado(c):
            continue
        ids = [v["youtube"]["id"] for v in vids["videos"] if v.get("canal") == c["id"] and (v.get("youtube") or {}).get("id")]
        if not ids:
            continue
        try:
            st = youtube.estadisticas(c, ids)
        except Exception as e:
            log("No pude leer estadísticas de", c["nombre"], str(e)[:200])
            continue
        try:
            ana = youtube.analitica(c, ids)
        except Exception as e:
            log("Retención no disponible (reconecta YouTube en la app y activa YouTube Analytics API):", str(e)[:160])
            ana = {}
        for v in vids["videos"]:
            y = v.get("youtube") or {}
            if y.get("id") in st:
                y["stats"] = {**(y.get("stats") or {}), **st[y["id"]], **ana.get(y["id"], {}), "actualizado": hoy}
                hist = y.setdefault("historial", [])
                if not hist or hist[-1].get("d") != hoy[:10]:
                    hist.append({"d": hoy[:10], "v": st[y["id"]]["vistas"]})
                y["historial"] = hist[-60:]
                n += 1
    from . import meta
    for c in canales():
        if not meta.conectado(c):
            continue
        ig = [v["instagram"]["id"] for v in vids["videos"] if v.get("canal") == c["id"] and (v.get("instagram") or {}).get("id")]
        fb = [v["facebook"]["id"] for v in vids["videos"] if v.get("canal") == c["id"] and (v.get("facebook") or {}).get("id")]
        try:
            st = meta.estadisticas(c, ig[:80], fb[:80])
        except Exception as e:
            log("No pude leer Instagram/Facebook de", c["nombre"], str(e)[:150])
            continue
        for v in vids["videos"]:
            for red in ("instagram", "facebook"):
                x = v.get(red) or {}
                if x.get("id") in st:
                    x["stats"] = {**st[x["id"]], "actualizado": hoy}
                    n += 1
    guardar_json(DATA / "videos.json", vids)
    log(f"Estadísticas actualizadas: {n} videos")
    git_guardar("📊 estadísticas de YouTube")


def rendimiento(canal_id):
    """Resumen de lo que mejor y peor le ha ido al canal (para dárselo a la IA)."""
    vids = [v for v in leer_json(DATA / "videos.json", {"videos": []})["videos"]
            if v.get("canal") == canal_id and ((v.get("youtube") or {}).get("stats") or {}).get("vistas") is not None]
    if len(vids) < 3:
        return ""
    vids.sort(key=lambda v: -v["youtube"]["stats"]["vistas"])
    linea = lambda v: (f'- "{v["titulo"]}" → {v["youtube"]["stats"]["vistas"]} vistas, {v["youtube"]["stats"]["likes"]} likes'
                       + (f', retención {v["youtube"]["stats"]["retencion"]}%' if v["youtube"]["stats"].get("retencion") is not None else "")
                       + f' (estilo {v.get("estilo", "")})')
    top, bajo = vids[:5], vids[-3:] if len(vids) > 5 else []
    prom = sum(v["youtube"]["stats"]["vistas"] for v in vids) // len(vids)
    return ("RESULTADOS REALES DE ESTE CANAL (aprende de ellos: repite lo que funcionó, evita lo que no):\n"
            f"Promedio: {prom} vistas en {len(vids)} videos.\nLos mejores:\n" + "\n".join(map(linea, top)) +
            ("\nLos peores:\n" + "\n".join(map(linea, bajo)) if bajo else ""))


def _hueco_tiktok(canal):
    """Cuántos borradores más caben hoy en la bandeja de TikTok de la cuenta de este canal (máx. 5 sin publicar en 24 h)."""
    from . import tiktok
    vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
    n, cambios = tiktok.pendientes(canal, vids, canales())
    for tag, tk in cambios.items():
        actualizar_video(tag, {"tiktok": tk})
    return tiktok.LIMITE - n


def a_tiktok(canal, video, registro, cuando=None):
    """Si el canal tiene «enviar a TikTok automáticamente», manda el video a la bandeja de borradores,
    sin pasar nunca de 5 borradores sin publicar en 24 h (si está llena, el video queda en espera y se manda después)."""
    if not canal.get("tt_auto") or registro.get("formato") == "largo":
        return
    try:
        from . import buffer
        if buffer.conectado(canal):  # publica solo y en público
            actualizar_video(registro["tag"], {"tiktok": buffer.publicar(canal, registro, cuando, youtube.realista_ia(canal, registro))})
            return
        from . import tiktok
        if not tiktok.conectado(canal):
            return
        cola_tiktok(canal)
        if _hueco_tiktok(canal) <= 0:
            log("⏸ TikTok: tu bandeja ya tiene 5 borradores sin publicar; este video queda en espera")
            actualizar_video(registro["tag"], {"tiktok": {"estado": "en espera: publica o descarta los borradores de tu bandeja de TikTok", "en_cola": True}})
            return
        actualizar_video(registro["tag"], {"tiktok": tiktok.subir(canal, video)})
    except Exception as e:
        log("⚠ TikTok:", str(e)[:200])
        actualizar_video(registro["tag"], {"tiktok": {"error": str(e)[:300]}})


def cola_tiktok(canal, forzar=False):
    """Manda a TikTok los videos que quedaron en espera (los más viejos primero, de la última semana) si ya hay hueco."""
    from . import tiktok, buffer
    if buffer.conectado(canal) or not (forzar or canal.get("tt_auto")) or not tiktok.conectado(canal):
        return
    vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
    hace7 = (datetime.datetime.utcnow() - datetime.timedelta(days=7)).isoformat()
    cola = [v for v in vids if v.get("canal") == canal["id"] and isinstance(v.get("tiktok"), dict) and v["tiktok"].get("en_cola")
            and str(v.get("fecha", "")) >= hace7]
    for v in sorted(cola, key=lambda v: str(v.get("fecha", ""))):
        if _hueco_tiktok(canal) <= 0:
            return
        try:
            destino = TMP / f"{v['tag']}_tt.mp4"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(__import__("requests").get(v["video"], timeout=600).content)
            actualizar_video(v["tag"], {"tiktok": tiktok.subir(canal, destino)})
        except Exception as e:
            log("⚠ TikTok (en espera):", str(e)[:200])
            return


def a_meta(canal, video, registro, cuando=None):
    """Reels: en el Instagram/Facebook del canal (si tiene «publicar también como Reel») y en la página de Facebook
    de imágenes vinculada al canal (fb_pagina), programado a la hora del calendario si la hay."""
    if registro.get("formato") == "largo":
        return
    from . import meta
    from . import facebook
    pag = next((x for x in facebook.paginas() if x["id"] == canal.get("fb_pagina")), None)
    if pag and pag.get("publicar") == "auto" and meta.conectado({"id": "fbp-" + pag["id"]}):  # «los apruebo yo» = no sube sola
        try:
            actualizar_video(registro["tag"], {"facebook": meta.subir_facebook({"id": "fbp-" + canal["fb_pagina"]}, video, registro, cuando)})
        except Exception as e:
            log("⚠ Reel en la página de Facebook:", str(e)[:200])
            actualizar_video(registro["tag"], {"facebook": {"error": str(e)[:300]}})
    if not canal.get("meta_auto") or not meta.conectado(canal):
        return
    redes = [("instagram", meta.subir_instagram)] + ([] if canal.get("fb_pagina") else [("facebook", lambda c, v, r: meta.subir_facebook(c, v, r, cuando))])
    for red, fn in redes:
        if red == "instagram" and not (canal.get("meta") or {}).get("instagram") and not (canal.get("meta") or {}).get("ig_id"):
            continue  # la página no tiene Instagram vinculado
        try:
            actualizar_video(registro["tag"], {red: fn(canal, video, registro)})
        except Exception as e:
            log(f"⚠ {red}:", str(e)[:200])
            actualizar_video(registro["tag"], {red: {"error": str(e)[:300]}})


def subir_pendientes(tags, canal_destino=""):
    vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
    todos = {c["id"]: c for c in canales()}
    hechos = 0
    for item in [t.strip() for t in tags.split(",") if t.strip()]:
        tag, _, hora = item.partition("@")
        cuando = None
        if hora:
            try:
                cuando = datetime.datetime.fromisoformat(hora).replace(tzinfo=youtube.COLOMBIA)
            except ValueError:
                cuando = None
        reg = next((v for v in vids if v.get("tag") == tag), None)
        c = todos.get(canal_destino or (reg or {}).get("canal")) if reg else None
        if not reg or not c:
            log("No encontré el video o su canal:", tag)
            continue
        subprocess.run(["git", "pull", "-q", "--rebase", "--autostash"], capture_output=True)  # por si otra corrida lo acaba de subir
        fresco = next((v for v in leer_json(DATA / "videos.json", {"videos": []})["videos"] if v.get("tag") == tag), {})
        if (fresco.get("youtube") or {}).get("url"):
            log("Ya está en YouTube, no lo subo otra vez:", fresco["youtube"]["url"])
            hechos += 1
            continue
        if not youtube.conectado(c):
            actualizar_video(tag, {"youtube": {"error": "El canal no está conectado a YouTube"}})
            continue
        destino = TMP / f"{tag}.mp4"
        destino.parent.mkdir(parents=True, exist_ok=True)
        r = __import__("requests").get(reg["video"], timeout=600)
        r.raise_for_status()
        destino.write_bytes(r.content)
        yt = a_youtube(c, destino, reg, cuando)
        if yt:
            hechos += 1
            from . import calendario
            calendario.marcar_subido(c["id"], tag, yt)
        git_guardar(f"▶ YouTube: {reg['titulo']}")
    return hechos


def _fusionar_videos():
    """Si otra corrida (o el clipper) guardó videos al mismo tiempo, el rebase deja solo nuestra lista: recupero los suyos."""
    try:
        rem = json.loads(subprocess.run(["git", "show", "origin/main:data/videos.json"], capture_output=True, text=True, check=True).stdout)["videos"]
        ruta = DATA / "videos.json"
        cur = json.loads(ruta.read_text(encoding="utf-8"))
        tags = {v.get("tag") for v in cur["videos"]}
        faltan = [v for v in rem if v.get("tag") not in tags]
        if not faltan:
            return
        cur["videos"] = sorted(faltan + cur["videos"], key=lambda v: str(v.get("fecha") or ""), reverse=True)
        ruta.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run(["git", "add", "data/videos.json"], check=True)
        subprocess.run(["git", "commit", "--amend", "--no-edit", "-q"], check=True, capture_output=True)
        log(f"🔀 Recuperé {len(faltan)} video(s) que guardó otra corrida al mismo tiempo")
    except Exception as e:
        log("fusión de videos:", str(e)[:150])


def git_guardar(msg):
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    for k in range(5):
        try:
            subprocess.run(["git", "add", "data"], check=True)
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
                return
            subprocess.run(["git", "commit", "-m", msg], check=True, capture_output=True)
            subprocess.run(["git", "pull", "--rebase", "-X", "theirs", "-q"], check=True, capture_output=True)
            _fusionar_videos()
            subprocess.run(["git", "push", "-q"], check=True, capture_output=True)
            return
        except subprocess.CalledProcessError as e:
            log("git reintento", k, (e.stderr or b"")[-200:])
            subprocess.run(["git", "rebase", "--abort"], capture_output=True)
            time.sleep(3 + k * 3)


def _anotar_error_formula(cid, url, err):
    from . import referentes
    d = referentes.cargar(cid)
    d.setdefault("errores", []).append({"url": url, "error": err[:200], "fecha": datetime.date.today().isoformat()})
    d["errores"] = d["errores"][-10:]
    guardar_json(referentes.ruta(cid), d)


def hacer_radar(canal):
    d = ideas_de(canal["id"])
    ideas, fuentes = G.radar(canal, [i["titulo"] for i in d["ideas"]])
    hoy = datetime.datetime.utcnow().strftime("%Y%m%d")
    for k, i in enumerate(ideas):
        i["id"] = f"{hoy}-{uuid.uuid4().hex[:6]}"
        i["estado"] = "pendiente"
        i["creada"] = datetime.datetime.utcnow().isoformat() + "Z"
        i["fuentes"] = fuentes[:6]
        d["ideas"].append(i)
    guardar_ideas(canal["id"], d)
    log(f"Radar: {len(ideas)} ideas nuevas para {canal['nombre']}")
    return d


def elegir_idea(canal, idea_arg):
    d = ideas_de(canal["id"])
    if idea_arg:
        for i in d["ideas"]:
            if i.get("id") == idea_arg:
                return i, d
        nueva = {"id": f"libre-{uuid.uuid4().hex[:6]}", "titulo": idea_arg, "angulo": idea_arg, "estado": "pendiente",
                 "creada": datetime.datetime.utcnow().isoformat() + "Z", "puntaje": 100, "referencia": "idea propia"}
        d["ideas"].append(nueva)
        return nueva, d
    if canal.get("estilo_visual") == "bloques3d":
        from . import bloques
        return bloques.siguiente_idea(canal, d)
    if solo_3d(canal):
        from . import fisica_blender
        n = situacion_3d_nueva(canal, d)
        if not n:
            raise RuntimeError("No quedan situaciones 3D nuevas en este canal")
        p = fisica_blender.PLANTILLAS[n]
        nueva = {"id": "3d-" + n, "titulo": p["titulo"], "angulo": p["titulo"], "plantilla_3d": n, "estado": "pendiente", "puntaje": 100}
        d["ideas"].append(nueva)
        return nueva, d
    pend = [i for i in d["ideas"] if i.get("estado", "pendiente") == "pendiente"]
    if not pend:
        d = hacer_radar(canal)
        pend = [i for i in d["ideas"] if i.get("estado") == "pendiente"]
    pend.sort(key=lambda i: -float(i.get("puntaje", 0) or 0))
    return pend[0], d


def versiones(canal, idea, info, reg):
    """El mismo video en los canales de otros idiomas: traduce y adapta el guion, reusa las tomas."""
    todos = {c["id"]: c for c in canales() + canal.get("_extra", [])}
    for cid2 in canal.get("clones", []):
        c2 = todos.get(cid2)
        if not c2 or c2.get("idioma") == canal.get("idioma"):
            continue
        try:
            log(f"🌎 Versión para {c2['nombre']} ({c2.get('idioma')})")
            g2 = G.traducir(info["_g"], c2)
            idea2 = {**idea, "titulo": g2.get("titulo", idea.get("titulo")), "id": f"{idea.get('id')}-{c2.get('idioma')}"}
            salida, mini, info_p, info2 = producir(c2, idea2, g_base=g2, vis_base=info["_vis"])
            reg2 = publicar(c2, salida, mini, info_p, info2)
            actualizar_video(reg2["tag"], {"original": reg["tag"]})
            if c2.get("yt_publicar") == "auto" and youtube.conectado(c2):
                a_youtube(c2, salida, reg2)
            git_guardar(f"🌎 {c2['nombre']}: {info2['titulo']}")
        except Exception as e:
            traceback.print_exc()
            log(f"⚠ No salió la versión para {c2.get('nombre')}:", str(e)[:200])


COL = datetime.timezone(datetime.timedelta(hours=-5))


def _dia_col(fecha_utc):
    """Día en Colombia de una fecha guardada en UTC (un video de las 9 p. m. cuenta para hoy, no para mañana)."""
    try:
        f = datetime.datetime.fromisoformat(str(fecha_utc).replace("Z", "+00:00"))
        return (f if f.tzinfo else f.replace(tzinfo=datetime.timezone.utc)).astimezone(COL).date()
    except ValueError:
        return None


def _programados(canal, vids):
    """Horas futuras en las que este canal ya tiene un video programado (YouTube o Facebook)."""
    ahora, out = datetime.datetime.now(COL), {}
    for v in vids:
        if v.get("canal") != canal["id"]:
            continue
        for red in ("youtube", "facebook"):
            p = (v.get(red) or {}).get("publica") if isinstance(v.get(red), dict) else None
            try:
                h = datetime.datetime.fromisoformat(str(p).replace("Z", "+00:00"))
            except ValueError:
                continue
            h = (h if h.tzinfo else h.replace(tzinfo=COL)).astimezone(COL)
            if h > ahora:
                out[v["tag"]] = h
    return out


def faltan_hoy(canal, vids):
    """Cuántos videos le faltan hoy al piloto automático: los del día menos los ya hechos (o los ya programados para las próximas 24 h)."""
    ahora = datetime.datetime.now(COL)
    meta_dia = int(canal.get("por_dia") or 1)
    hechos = sum(1 for v in vids if v.get("canal") == canal["id"] and v.get("formato") != "largo" and _dia_col(v.get("fecha")) == ahora.date())
    proximos = sum(1 for h in _programados(canal, vids).values() if h <= ahora + datetime.timedelta(hours=24))
    return max(0, meta_dia - max(hechos, proximos))


def hueco_facebook(canal):
    """Próxima hora libre del canal (sus horas de publicación) para dejar el Reel programado en Facebook."""
    horas = sorted({x.strip() for x in str(canal.get("yt_horas") or "12:00,19:00").split(",") if re.fullmatch(r"\d{1,2}:\d{2}", x.strip())}) or ["12:00"]
    ahora = datetime.datetime.now(COL)
    ocup = {h.strftime("%Y-%m-%d %H:%M") for h in _programados(canal, leer_json(DATA / "videos.json", {"videos": []})["videos"]).values()}
    for d in range(15):
        for h in horas:
            hh, mm = map(int, h.split(":"))
            m = (ahora + datetime.timedelta(days=d)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            if m > ahora + datetime.timedelta(minutes=20) and m.strftime("%Y-%m-%d %H:%M") not in ocup:
                return m
    return None


def solo_3d(canal):
    """Física al Límite: SOLO videos 3D dirigidos a mano (decisión de Diego). Nunca imágenes de archivo ni de IA."""
    return canal.get("estilo_visual") == "fisica3d" and canal.get("motor_3d") == "blender"


def render_largo(canal):
    """Canales cuyo video tarda horas (Blender): cada uno va por su propio carril para no frenar a los demás."""
    return solo_3d(canal) or canal.get("estilo_visual") in ("bloques3d", "mitologia")


def produciendo(canal):
    """Cuántos videos de este canal ya están en la fila o haciéndose ahora mismo."""
    n = 0
    for est in ("in_progress", "queued", "pending"):
        r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/runs?status={est}&per_page=50", "--jq", ".workflow_runs[].display_title"], capture_output=True, text=True)
        if r.returncode != 0:
            return 99  # si no se sabe, mejor no duplicar
        n += sum(1 for t in r.stdout.splitlines() if t.startswith(f"producir {canal['id']} "))
    return n


def situacion_3d_nueva(canal, d):
    """Primera situación 3D que este canal todavía no ha hecho (como idea lista), o None."""
    from . import fisica_blender as F
    hechas = {F.elegir(i, canal) for i in d["ideas"] if i.get("estado") == "hecho" and F.elegir(i, canal)}
    return next((n for n, p in F.PLANTILLAS.items() if n not in hechas and p.get("aprobada")), None)


def trabajo_canal(canal, idea_arg, cantidad, demo=False, programar=False):
    if canal.get("estilo_visual") == "clipper":  # los canales clipper no inventan videos: cortan los de sus campañas
        from . import clipper
        return len(clipper.hacer(canal, "", n=cantidad))
    hechos = 0
    borrador = idea_arg.endswith("|borrador")  # se hace y queda en Videos, sin publicarse en ninguna parte
    idea_arg = idea_arg.removesuffix("|borrador")
    if idea_arg.endswith("|auto"):  # un tema concreto, pero publicado a la siguiente hora libre
        idea_arg, programar = idea_arg.removesuffix("|auto"), True
    if idea_arg == "auto":  # lo mandó el piloto: tema automático y publicación a la siguiente hora libre del canal
        idea_arg, programar = "", True
    for n in range(cantidad):
        try:
            if demo:
                idea, d = canal.get("_idea_demo") or {"id": "demo", "titulo": "Un misterio real de la historia que nadie ha podido explicar",
                           "angulo": "Cuenta un misterio histórico real, poco conocido y sorprendente, con datos concretos"}, None
            else:
                if solo_3d(canal) and idea_arg.startswith("3d-"):
                    from . import fisica_blender as F3
                    d = ideas_de(canal["id"]); k3 = idea_arg[3:]
                    d["ideas"] = [i for i in d["ideas"] if i.get("id") != idea_arg]
                    idea = {"id": idea_arg, "titulo": F3.PLANTILLAS[k3]["titulo"], "angulo": "", "plantilla_3d": k3, "estado": "pendiente", "puntaje": 100}
                    d["ideas"].append(idea)
                else:
                    idea, d = elegir_idea(canal, idea_arg if n == 0 else "")
                idea["estado"] = "en_produccion"
                guardar_ideas(canal["id"], d)
            salida, mini, info_p, info = producir(canal, idea, demo)
            reg = publicar(canal, salida, mini, info_p, info)
            if not borrador:
                cuando = hueco_facebook(canal) if programar else None  # la misma hora en todas las redes
                if not demo and canal.get("yt_publicar") == "auto" and youtube.conectado(canal):
                    a_youtube(canal, salida, reg, cuando=cuando)
                if not demo:
                    a_tiktok(canal, salida, reg, cuando=cuando)
                    a_meta(canal, salida, reg, cuando=cuando)
            if d is not None:
                idea["estado"] = "hecho"
                idea["hecha"] = datetime.datetime.utcnow().isoformat() + "Z"
                idea["video"] = reg["tag"]
                guardar_ideas(canal["id"], d)
            git_guardar(f"🎬 {canal['nombre']}: {info['titulo']}")
            hechos += 1
            if not demo or canal.get("_extra"):
                versiones(canal, idea, info, reg)
        except Exception as e:
            traceback.print_exc()
            if not demo and "idea" in locals() and d is not None:
                idea["estado"] = "error"
                idea["error"] = str(e)[:400]
                guardar_ideas(canal["id"], d)
                git_guardar(f"⚠ error en {canal['nombre']}")
    return hechos


def main():
    accion = (os.environ.get("ACCION") or "producir").strip() or "producir"
    cid = (os.environ.get("CANAL") or "").strip()
    idea_arg = (os.environ.get("IDEA") or "").strip()
    cantidad = max(1, min(10, int((os.environ.get("CANTIDAD") or "1").strip() or 1)))
    if os.environ.get("EVENTO") == "schedule":
        accion = "diario"
    dias_cal, estilos_demo = 1, []
    if os.environ.get("EVENTO") == "push":
        # .github/prueba.txt puede pedir una acción: "calendario <canal> [días]", "metricas", "radar <canal>"
        orden = (RAIZ / ".github" / "prueba.txt").read_text(encoding="utf-8").split() if (RAIZ / ".github" / "prueba.txt").exists() else []
        estilos_demo = orden[1].split(",") if orden and orden[0] == "demo" and len(orden) > 1 else []
        if orden and orden[0] == "chequeo":
            accion = "chequeo"
        elif orden and orden[0] == "estilo_ref":  # estilo_ref <nombre> <url1,url2,...>
            accion, cid, idea_arg, cantidad = "estilo_ref", orden[1] if len(orden) > 1 else "estilo", orden[2] if len(orden) > 2 else "", 1
        elif orden and orden[0] in ("referencia", "clonar_canal", "facebook", "fb_estudiar", "fb_programar", "fb_reels", "fb_revisar", "descubrir_ref"):
            accion, cid = orden[0], (orden[1] if len(orden) > 1 else "")
            idea_arg = orden[2] if len(orden) > 2 and not orden[2].startswith("#") else ""
            cantidad = int(orden[3]) if len(orden) > 3 and orden[3].isdigit() else 2
            if accion == "clonar_canal":
                idea_arg, cid = cid, ""
        elif orden and orden[0] in ("clips", "publicar_ya"):
            accion, cid = orden[0], (orden[1] if len(orden) > 1 else "")
            idea_arg = orden[2] if len(orden) > 2 and not orden[2].startswith("#") else ""
            cantidad = int(orden[3]) if len(orden) > 3 and orden[3].isdigit() else 3
        elif orden and orden[0] in ("calendario", "metricas", "radar", "analizar", "largo", "productos", "referentes", "formula", "producir") and os.environ.get("GEMINI_API_KEY"):
            accion, cid = orden[0], (orden[1] if len(orden) > 1 else "")
            dias_cal = int(orden[2]) if len(orden) > 2 and orden[2].isdigit() else 0
            if accion in ("formula", "producir", "largo") and len(orden) > 2 and not orden[2].isdigit():
                resto = orden[2:]
                idea_arg = " ".join(resto[:next((k for k, x in enumerate(resto) if x.startswith("#")), len(resto))])
        else:
            accion = "demo"
    todos = canales()
    log(f"Acción={accion} canal={cid or '-'} cantidad={cantidad} canales={len(todos)}")
    if accion == "demo":
        c = (todos[0] if todos else {"id": "demo", "nombre": "Demo", "idioma": "es", "tema": "misterios reales de la historia",
                                     "plantilla": {"subtitulos": "pro", "edicion": "dinamica"}, "duracion": 35})
        c = {**c, "id": "demo", "nombre": "Demo"}
        if os.environ.get("EVENTO") == "push" and estilos_demo:
            ok = 0
            for est in estilos_demo:
                ideas_demo = {"animado2d": "Por qué los aviones no vuelan en línea recta en el mapa (explicado fácil)",
                              "maqueta3d": "Cómo es por dentro la gasolinera más grande del mundo",
                              "ugc": "Lámpara de luna 3D para el cuarto"}
                idea_demo = {"id": "demo-" + est, "titulo": ideas_demo.get(est, "Datos curiosos del mundo"), "angulo": ideas_demo.get(est, "")}
                ok += trabajo_canal({**c, "estilo_visual": est, "nombre": f"Demo {est}", "tema": "datos curiosos y cómo funcionan las cosas",
                                     "_idea_demo": idea_demo, "plantilla": {"subtitulos": "karaoke", "edicion": "dinamica"}}, "", 1, demo=True)
            sys.exit(0 if ok else 1)
        if os.environ.get("EVENTO") == "push" and os.environ.get("GEMINI_API_KEY"):
            c["clones"] = ["demo-en"]  # prueba también la versión en otro idioma
            c["_extra"] = [{"id": "demo-en", "nombre": "Demo EN", "idioma": "en", "tema": c.get("tema", ""),
                            "plantilla": {"subtitulos": "karaoke", "edicion": "dinamica"}}]
        ok = trabajo_canal(c, "", 1, demo=True)
        sys.exit(0 if ok else 1)
    if accion == "metricas":
        actualizar_metricas()
        return
    if accion == "chequeo":
        from . import chequeo
        chequeo.correr(todos, config())
        git_guardar("🩺 chequeo de conexiones")
        return
    if accion == "referencia":  # estudia los canales de referencia del canal
        from . import referencia
        c = next((x for x in todos if x["id"] == cid), None)
        if idea_arg.startswith("http"):  # prueba: estudiar un enlace suelto sin tocar la configuración del canal
            c = {**(c or {"id": cid or "prueba-ref", "nombre": "prueba", "idioma": "es"}), "referencias": [idea_arg]}
        if not c:
            log("Canal no encontrado"); sys.exit(1)
        n = referencia.aprender_todas(c, n_formulas=max(2, min(cantidad, 5)))
        git_guardar(f"🧲 referencias de {c['nombre']}")
        sys.exit(0 if n else 1)
    if accion == "descubrir_ref":  # canales outlier de otros idiomas para usar como referentes
        from . import referencia
        c = next((x for x in todos if x["id"] == cid), None)
        if not c:
            log("Canal no encontrado"); sys.exit(1)
        try:
            referencia.descubrir(c, idea_arg or "todos")
        except Exception as e:
            traceback.print_exc(); log("⚠", str(e)[:300]); sys.exit(1)
        git_guardar(f"🔍 referentes descubiertos para {c['nombre']}")
        return
    if accion == "clonar_canal":  # idea: "url|idioma"
        from . import referencia
        url, _, idi = idea_arg.partition("|")
        try:
            nuevo = referencia.crear_canal(url.strip(), (idi or "es").strip())
        except Exception as e:
            traceback.print_exc(); log("⚠", str(e)[:300]); sys.exit(1)
        git_guardar(f"🧲 canal nuevo desde referente: {nuevo['nombre']}")
        return
    if accion in ("productos", "referentes", "formula"):
        from . import productos, referentes
        c = next((x for x in todos if x["id"] == cid), None)
        if not c:
            log("Canal no encontrado"); sys.exit(1)
        try:
            if accion == "productos":
                productos.sincronizar(c)
                git_guardar(f"🛍 productos de {c['nombre']}")
            elif accion == "formula":
                for url in [u for u in re.split(r"[\s,]+", idea_arg) if u.startswith("http")][:5]:
                    try:
                        referentes.aprender(c, url)
                    except Exception as e:
                        log("⚠", url, str(e)[:200])
                        _anotar_error_formula(c["id"], url, str(e))
                git_guardar(f"🧬 fórmula para {c['nombre']}")
            else:
                n = referentes.buscar_y_aprender(c, n=cantidad if cantidad > 1 else 3)
                git_guardar(f"🧬 {n} fórmulas virales para {c['nombre']}")
        except Exception as e:
            traceback.print_exc()
            log("⚠", str(e)[:300]); sys.exit(1)
        return
    from . import calendario
    if accion == "buffer_conectar":
        from . import buffer
        d = leer_json(DATA / "canales.json", {"canales": []})
        cs = buffer.conectar(d["canales"])
        guardar_json(DATA / "canales.json", d)
        git_guardar("📲 TikTok automático conectado")
        log("📲 Cuentas de TikTok en Buffer:", [x["nombre"] for x in cs], "· canales:", [c["nombre"] for c in d["canales"] if c.get("buffer_tt")])
        return
    if accion in ("tiktok_conectar", "tiktok"):
        from . import tiktok
        if accion == "tiktok_conectar":
            p = json.loads(idea_arg)
            info = tiktok.conectar({"id": cid}, p["code"], p["redirect"])
            d = leer_json(DATA / "canales.json", {"canales": []})
            for x in d["canales"]:
                if x["id"] == cid:
                    x["tiktok"] = info
            guardar_json(DATA / "canales.json", d)
            git_guardar("📲 TikTok conectado")
            log("📲 TikTok conectado:", info.get("nombre"))
            return
        vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
        todos_c = {x["id"]: x for x in todos}
        for tag in [t for t in idea_arg.split(",") if t]:
            reg = next((v for v in vids if v.get("tag") == tag), None)
            c = todos_c.get(cid or (reg or {}).get("canal"))
            if not reg or not c:
                continue
            from . import buffer
            if buffer.conectado(c):
                try:
                    actualizar_video(tag, {"tiktok": buffer.publicar(c, reg, None, youtube.realista_ia(c, reg))})
                except Exception as e:
                    actualizar_video(tag, {"tiktok": {"error": str(e)[:300]}})
                git_guardar(f"📲 TikTok: {reg['titulo']}")
                continue
            destino = TMP / f"{tag}.mp4"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(__import__("requests").get(reg["video"], timeout=600).content)
            try:
                if _hueco_tiktok(c) <= 0:  # máx. 5 borradores sin publicar en 24 h
                    log("⏸ TikTok: tu bandeja ya tiene 5 borradores sin publicar; queda en espera")
                    actualizar_video(tag, {"tiktok": {"estado": "en espera: publica o descarta los borradores de tu bandeja de TikTok", "en_cola": True}})
                else:
                    actualizar_video(tag, {"tiktok": tiktok.subir(c, destino)})
            except Exception as e:
                actualizar_video(tag, {"tiktok": {"error": str(e)[:300]}})
            git_guardar(f"📲 TikTok: {reg['titulo']}")
        return
    if accion == "estilo_ref":  # aprende un estilo de edición de videos de referencia
        from . import estilo_ref
        try:
            estilo_ref.analizar([u for u in re.split(r"[,\s]+", idea_arg) if u.startswith("http")], cid or "estilo")
        except Exception as e:
            traceback.print_exc(); log("⚠", str(e)[:300]); sys.exit(1)
        git_guardar(f"🎞 estilo de edición: {cid}")
        return
    if accion in ("facebook", "fb_estudiar", "fb_programar", "fb_reels", "fb_revisar"):
        from . import facebook
        pag = next((x for x in facebook.paginas() if x["id"] == cid), None)
        if not pag:
            log("Página de Facebook no encontrada:", cid); sys.exit(1)
        try:
            if accion == "fb_estudiar":
                facebook.estudiar(pag)
                git_guardar(f"📘 estilo de {pag['nombre']}")
            elif accion == "fb_programar":
                n = facebook.programar(pag, [x for x in idea_arg.split(",") if x] or None)
                from . import fb_reels
                nr = fb_reels.programar(pag, [x for x in idea_arg.split(",") if x] or None)
                git_guardar(f"📘 {n} posts y {nr} Reels programados en {pag['nombre']}")
            elif accion == "fb_revisar":
                from . import fb_reels
                fb_reels.revisar(pag)
                git_guardar(f"🔎 Reels revisados en {pag['nombre']}")
            elif accion == "fb_reels":
                from . import fb_reels
                hechos = fb_reels.generar(pag, int(idea_arg) if idea_arg.isdigit() else None, solo_borrador=idea_arg == "prueba")
                git_guardar(f"🎬 {len(hechos)} Reels para {pag['nombre']}")
            else:
                facebook.metricas(pag)
                hechos = facebook.generar(pag, cantidad if os.environ.get("EVENTO") == "push" else (int(idea_arg) if idea_arg.isdigit() else None))
                if len(hechos) >= (pag.get("por_dia") or 30) * 0.8:  # si ya se hizo la tanda del día a mano, la automática no repite hoy
                    est = leer_json(DATA / "estado.json", {})
                    est.setdefault("facebook", {})[pag["id"]] = datetime.date.today().isoformat()
                    guardar_json(DATA / "estado.json", est)
                git_guardar(f"📘 {len(hechos)} posts para {pag['nombre']}")
        except Exception as e:
            traceback.print_exc(); log("⚠", str(e)[:300])
            git_guardar(f"⚠ Facebook {pag['nombre']}")
            sys.exit(1)
        return
    if accion == "meta_conectar":
        from . import meta
        p = json.loads(idea_arg)
        if cid.startswith("fbp-"):  # una página de Facebook de imágenes (no un canal de videos)
            from . import facebook
            try:
                info = meta.conectar({"id": cid}, p["code"], p["redirect"], p.get("pagina", ""))
                facebook._guardar_pagina(cid[4:], {"meta": info, "meta_error": None})
                git_guardar("📘 Página de Facebook conectada")
                log("📘 Conectada:", info)
            except Exception as e:
                log("⚠", str(e)[:300])
                facebook._guardar_pagina(cid[4:], {"meta_error": str(e)[:200]})
                git_guardar("⚠ Facebook no conectó")
                sys.exit(1)
            return
        try:
            c_ = next((x for x in canales() if x["id"] == cid), {})
            info = meta.conectar({"id": cid}, p["code"], p["redirect"], p.get("pagina") or c_.get("fb_nombre") or c_.get("nombre", ""))  # la página que se llama como el canal
        except Exception as e:
            log("⚠", str(e)[:300])
            _marcar_canal(cid, {"meta_error": str(e)[:200]})
            git_guardar("⚠ Meta no conectó")
            sys.exit(1)
        _marcar_canal(cid, {"meta": info, "meta_error": None})
        git_guardar("📸 Instagram y Facebook conectados")
        log("📸 Conectado:", info)
        return
    if accion == "clips":
        from . import clipper
        c = next((x for x in todos if x["id"] == cid), None)
        if not c:
            log("Canal no encontrado"); sys.exit(1)
        try:
            hechos = clipper.hacer(c, idea_arg.strip(), n=max(1, min(cantidad, 10)))
        except Exception as e:
            traceback.print_exc()
            log("⚠", str(e)[:300]); sys.exit(1)
        log(f"✂ {len(hechos)} clips listos")
        if not hechos:
            sys.exit(1)
        return
    if accion == "retirar":  # idea: "tag1,tag2|facebook" o "|youtube": quita lo programado que todavía no ha salido
        tags, _, red = idea_arg.partition("|")
        vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
        todos_c = {x["id"]: x for x in todos}
        for tag in [t for t in tags.split(",") if t]:
            reg = next((v for v in vids if v.get("tag") == tag), None)
            c, p = todos_c.get((reg or {}).get("canal")), ((reg or {}).get(red) or {})
            if not c or not p.get("id") or not p.get("publica") or datetime.datetime.fromisoformat(p["publica"]) <= datetime.datetime.now(COL):
                log("No está programado:", tag); continue
            if red == "facebook":
                from . import meta
                meta.quitar(c, p["id"])
                actualizar_video(tag, {"facebook": {"estado": "retirado"}})
            else:
                youtube.desprogramar(c, p["id"])
                actualizar_video(tag, {"youtube": {**p, "estado": "private", "publica": None}})
            log("✋ Retirado:", reg["titulo"])
        git_guardar("✋ programación retirada")
        return
    if accion == "retocar":  # idea: "tag|segundo final|LÍNEA 1/LÍNEA 2": cambia el letrero de un clip ya hecho y corta el final (el original se conserva)
        tag, fin, letrero = (idea_arg.split("|") + ["", ""])[:3]
        reg = next(v for v in leer_json(DATA / "videos.json", {"videos": []})["videos"] if v.get("tag") == tag)
        TMP.mkdir(parents=True, exist_ok=True)
        ori, sal = TMP / "retocar.mp4", TMP / "retocado.mp4"
        ori.write_bytes(__import__("requests").get(reg["video"], timeout=600).content)
        fin = float(fin or reg["duracion"]); vf = []
        if letrero:
            lineas = [x.strip() for x in letrero.split("/")][:2]
            vf.append("drawbox=x=86:y=162:w=908:h=172:color=white:t=fill")
            for i, x in enumerate(lineas):
                (TMP / f"letrero{i}.txt").write_text(x, encoding="utf-8")
                vf.append(f"drawtext=fontfile={(Path(__file__).parent.parent / 'assets/fonts/ArchivoBlack-Regular.ttf')}:textfile={TMP / f'letrero{i}.txt'}:fontsize={min(64, int(1250 / max(1, len(x))))}:fontcolor=black:x=(w-tw)/2:y={(180 + 74 * i) if len(lineas) > 1 else 217}")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(ori), "-t", f"{fin:.2f}", "-vf", ",".join(vf) or "null", "-af", f"afade=t=out:st={max(0, fin - .35):.2f}:d=0.35", "-c:v", "libx264", "-crf", "19",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(sal)])
        run(["gh", "release", "upload", tag, str(sal), "--clobber", "--repo", REPO])
        actualizar_video(tag, {"video": f"https://github.com/{REPO}/releases/download/{tag}/retocado.mp4", "duracion": round(fin, 1)})
        git_guardar(f"✏ Retocado: {reg['titulo']}")
        return
    if accion == "publicar_ya":  # idea: "tag1,tag2|youtube,instagram,facebook,tiktok"
        from . import clipper
        tags, _, redes = idea_arg.partition("|")
        redes, _, hora_ = redes.partition("@")
        cuando_ = datetime.datetime.fromisoformat(hora_).replace(tzinfo=COL) if hora_ else None
        redes = [r for r in redes.split(",") if r] or ["youtube", "instagram", "facebook", "tiktok"]
        vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
        todos_c = {x["id"]: x for x in todos}
        for tag in [t for t in tags.split(",") if t]:
            reg = next((v for v in vids if v.get("tag") == tag), None)
            c = todos_c.get((reg or {}).get("canal"))
            if not reg or not c:
                continue
            destino = TMP / f"{tag}.mp4"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(__import__("requests").get(reg["video"], timeout=600).content)
            clipper.publicar_ya(c, reg, destino, redes, cuando_)
            git_guardar(f"🚀 Publicado: {reg['titulo']}")
        return
    if accion == "gameplay":
        from . import gameplay
        c = next((x for x in todos if x["id"] == cid), None)
        try:
            pedido = json.loads(idea_arg)
        except ValueError:
            pedido = {"url": idea_arg.split("|")[0].strip(), "tema": idea_arg.split("|")[1].strip() if "|" in idea_arg else ""}
        if not c or not pedido.get("url"):
            log("Falta el canal o el enlace del gameplay"); sys.exit(1)
        hechos = gameplay.hacer(c, pedido["url"], pedido.get("tema", ""), int(pedido.get("n", 3)))
        log(f"🎮 {len(hechos)} clips de gameplay listos")
        sys.exit(0 if hechos else 1)
    if accion == "largo":
        from . import largo
        c = next((x for x in todos if x["id"] == cid), None)
        if not c:
            log("Canal no encontrado"); sys.exit(1)
        idea, d = elegir_idea(c, idea_arg)
        idea["estado"] = "en_produccion"; guardar_ideas(c["id"], d)
        try:
            largo.hacer_largo(c, idea)
            idea["estado"] = "hecho"
        except Exception as e:
            traceback.print_exc(); idea["estado"], idea["error"] = "error", str(e)[:300]
        guardar_ideas(c["id"], d); git_guardar("🎞 video largo")
        return
    if accion == "analizar":
        calendario.analizar(cid, idea_arg)
        return
    if accion == "calendario":
        hueco = ""
        if idea_arg.startswith("hueco:"):
            hueco = idea_arg[6:]
        elif idea_arg.startswith("dias:") and idea_arg[5:].isdigit():
            dias_cal = int(idea_arg[5:])
        n = calendario.ejecutar(todos, solo=cid, dias=dias_cal, hueco=hueco)
        log(f"Calendario: {n} video(s); quedan {calendario.QUEDAN[0]}")
        if calendario.QUEDAN[0] and os.environ.get("GITHUB_ACTIONS"):
            # sigue en otra corrida (GitHub limita cada corrida a 6 horas)
            subprocess.run(["gh", "workflow", "run", "fabrica.yml", "--repo", REPO, "-f", "accion=calendario",
                            "-f", f"canal={cid}", "-f", f"idea=dias:{dias_cal}", "-f", "cantidad=1"])
            log("Continúo con los que faltan en una nueva corrida")
        return
    if accion == "diario":
        estado = leer_json(DATA / "estado.json", {}) or {}
        hoy_txt = datetime.datetime.now(COL).date().isoformat()  # el día de Colombia, no el de Londres
        estado["ult_diario"] = hoy_txt
        guardar_json(DATA / "estado.json", estado)
        git_guardar("🗓 arranca el día")
        if os.environ.get("BUFFER_API_KEY"):
            try:
                from . import buffer
                for tag_, tk_ in buffer.revisar(leer_json(DATA / "videos.json", {"videos": []})["videos"]).items():
                    actualizar_video(tag_, {"tiktok": tk_})
            except Exception as e:
                log("⚠ Buffer:", str(e)[:150])
        for c in todos:  # videos que esperaban hueco en la bandeja de TikTok (máx. 5 borradores sin publicar)
            try:
                cola_tiktok(c, forzar=True)
            except Exception as e:
                log("⚠ Cola de TikTok:", str(e)[:150])
        if estado.get("metricas") != hoy_txt:  # vistas y análisis: una vez al día
            actualizar_metricas()
            calendario.cerrar_vencidos(todos)
            estado["metricas"] = hoy_txt
            guardar_json(DATA / "estado.json", estado)
            # aprendizaje: productos nuevos del proveedor (cada día) y fórmulas virales frescas (cada semana)
            from . import productos, referentes
            copias = {x for c in todos for x in (c.get("clones") or [])}  # los canales-traducción no necesitan aprender aparte
            for c in [c for c in todos if c["id"] not in copias]:
                try:
                    if c.get("productos_drive"):
                        productos.sincronizar(c)
                    ult_r = (estado.get("referencias") or {}).get(c["id"], "2000-01-01")
                    if c.get("referencias") and (datetime.date.today() - datetime.date.fromisoformat(ult_r)).days >= 7:
                        from . import referencia
                        referencia.aprender_todas(c, n_formulas=2)
                        estado.setdefault("referencias", {})[c["id"]] = hoy_txt
                        guardar_json(DATA / "estado.json", estado)
                    ult = (estado.get("referentes") or {}).get(c["id"], "2000-01-01")
                    if c.get("buscar_formulas", True) and (datetime.date.today() - datetime.date.fromisoformat(ult)).days >= 7:
                        referentes.buscar_y_aprender(c, n=2)
                        estado.setdefault("referentes", {})[c["id"]] = hoy_txt
                        guardar_json(DATA / "estado.json", estado)
                except Exception as e:
                    log("Aprendizaje de", c["nombre"], "falló:", str(e)[:200])
            git_guardar("🧬 aprendizaje del día")
        try:  # páginas de Facebook de imágenes: sus posts del día, una vez al día
            from . import facebook
            if facebook.paginas():
                n_fb = facebook.diario(estado)
                guardar_json(DATA / "estado.json", estado)
                if n_fb:
                    git_guardar(f"📘 {n_fb} posts de Facebook")
        except Exception as e:
            log("⚠ Facebook:", str(e)[:200])
        hechos_cal = calendario.ejecutar(todos, dias=2)
        con_plan = calendario.canales_con_plan_proximo(todos)
        videos = lambda: leer_json(DATA / "videos.json", {"videos": []})["videos"]
        total = hechos_cal
        intentos = estado.get("intentos") or {}
        if intentos.get("dia") != hoy_txt:
            intentos = {"dia": hoy_txt}
        for c in [c for c in todos if c.get("auto") and c["id"] not in con_plan]:
            falta = faltan_hoy(c, videos())
            cupo = int(c.get("por_dia") or 1) + 2 - int(intentos.get(c["id"], 0))  # si algo falla, no insiste todo el día
            falta = min(falta, cupo)
            if falta > 0 and solo_3d(c):  # cada render tarda ~2 h: uno por corrida, y solo si hay una situación nueva
                n3 = situacion_3d_nueva(c, ideas_de(c["id"]))
                falta = 1 if n3 else 0
                if not n3:
                    log(f"🧊 {c['nombre']}: no quedan situaciones 3D nuevas; no repito ni relleno con otra cosa")
            sale_solo = c.get("meta_auto") or c.get("tt_auto") or (c.get("yt_publicar") == "auto" and c.get("youtube"))
            if falta > 0 and not sale_solo and c.get("estilo_visual") != "clipper":  # los apruebas tú: no amontona borradores
                hace3 = (datetime.datetime.utcnow() - datetime.timedelta(days=3)).isoformat()
                espera = sum(1 for v in videos() if v.get("canal") == c["id"] and str(v.get("fecha", "")) > hace3
                             and not any(isinstance(v.get(r), dict) and v[r].get("url") for r in ("youtube", "facebook", "tiktok"))
                             )
                falta = min(falta, int(c.get("por_dia") or 1) - espera)
                if falta <= 0:
                    log(f"✋ {c['nombre']}: {espera} video(s) esperan tu visto bueno; no hago más hasta que los apruebes")
            if falta > 0 and render_largo(c) and os.environ.get("GITHUB_ACTIONS"):
                falta -= produciendo(c)
                for _ in range(max(0, falta)):
                    log(f"🚚 {c['nombre']}: mando un video a su carril")
                    subprocess.run(["gh", "api", "-X", "POST", f"repos/{REPO}/actions/workflows/fabrica.yml/dispatches", "-f", "ref=main",
                                    "-f", "inputs[accion]=producir", "-f", f"inputs[canal]={c['id']}", "-f", "inputs[idea]=auto", "-f", "inputs[cantidad]=1"])
                    intentos[c["id"]] = int(intentos.get(c["id"], 0)) + 1
                estado["intentos"] = intentos
                guardar_json(DATA / "estado.json", estado)
                continue
            if falta <= 0:
                log(f"✔ {c['nombre']}: al día")
                continue
            log(f"➕ {c['nombre']}: faltan {falta} video(s)")
            intentos[c["id"]] = int(intentos.get(c["id"], 0)) + falta
            estado["intentos"] = intentos
            guardar_json(DATA / "estado.json", estado)
            if c.get("estilo_visual") == "clipper":  # canal clipper: clips de su campaña activa
                from . import clipper
                try:
                    total += len(clipper.hacer(c, "", n=falta))
                except Exception as e:
                    log("⚠ Clipper", c["nombre"], str(e)[:200])
                continue
            total += trabajo_canal(c, "", falta, programar=True)
        git_guardar("🗓 producción del día")
        log(f"Día terminado: {total} video(s)")
        return
    if accion == "subir":
        n = subir_pendientes(idea_arg, cid)
        sys.exit(0 if n else 1)
    if accion == "radar":
        for c in todos:
            if c["id"] == cid or not cid:
                hacer_radar(c)
        git_guardar("💡 radar de ideas")
        return
    elegidos = [c for c in todos if (c["id"] == cid) or (not cid and (accion != "diario" or c.get("auto")))]
    if accion == "diario":
        elegidos = [c for c in todos if c.get("auto")]
    if not elegidos:
        log("No hay canales para producir. Crea uno en el panel.")
        return
    total = 0
    for c in elegidos:
        n = int(c.get("por_dia", 1)) if accion == "diario" else cantidad
        total += trabajo_canal(c, idea_arg if c["id"] == cid else "", n)
    log(f"Terminado: {total} video(s)")
    if total == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
