"""Videos largos (~10 min, horizontal 16:9) y los shorts que salen de ellos y llevan al largo.

El largo se renderiza en un proceso aparte con FORMATO=16x9 (todo el motor cambia a 1920x1080);
los shorts derivados se hacen en vertical reutilizando las mismas tomas.
"""
import datetime, json, os, subprocess, sys, uuid
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .util import RAIZ, DATA, FUENTES, log, leer_json, guardar_json

IDIOMAS = {"es": "español latino neutro", "en": "English (US)", "pt": "português do Brasil", "de": "Deutsch", "fr": "français", "it": "italiano"}
CTA = {"es": "La historia completa está en el video largo del canal.", "en": "The full story is in the long video on this channel.",
       "pt": "A história completa está no vídeo longo do canal.", "de": "Die ganze Geschichte gibt's im langen Video auf dem Kanal.",
       "fr": "L'histoire complète est dans la longue vidéo de la chaîne.", "it": "La storia completa è nel video lungo del canale."}


def _mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}" if t < 3600 else f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"


def guion_largo(canal, idea, minutos=10):
    from . import gemini, guion as G
    idioma = canal.get("idioma", "es")
    try:  # con voz acelerada caben más palabras en los mismos minutos
        vel = 1 + int(str(canal.get("velocidad", "+8%")).strip("%+")) / 100
    except ValueError:
        vel = 1.08
    palabras = int(minutos * 60 * G.PALABRAS_POR_SEG.get(idioma, 2.5) * vel)
    prompt = f"""Eres guionista de documentales de YouTube con millones de vistas (retención alta de principio a fin).
{G._canal_txt(canal)}

TEMA DEL VIDEO: {json.dumps(idea, ensure_ascii=False)}

Escribe un video LARGO narrado en {IDIOMAS.get(idioma)} de MÍNIMO {palabras} palabras en total (~{minutos} minutos). Es largo: no resumas.
Estructura:
- 0:00-0:30 GANCHO: abre con lo más impactante, plantea la gran pregunta y promete la respuesta (sin "hola", sin "en este video").
- 4 a 6 CAPÍTULOS con título corto. Cada capítulo cierra con un mini suspenso que obliga a seguir viendo.
- Re-enganche cada ~60 s (dato inesperado, giro, pregunta). Datos concretos: fechas, nombres, cifras reales; si algo es incierto, dilo.
- A los 2/3 del video, una sola invitación natural a suscribirse. Final con la respuesta prometida y una pregunta para comentar.
Divide TODO en escenas (1-3 frases, un cambio visual cada una). Para cada escena: "busqueda" en INGLÉS (2-4 palabras filmables),
"tipo" video|foto|ia, "prompt_ia" en inglés (16:9, cinematográfico, sin texto). "enfasis": 1-2 palabras del texto. "sfx": ninguno|whoosh|boom|pop|riser|ding.
Responde SOLO JSON:
{{"titulo":"40-70 caracteres, palabra clave al inicio, curiosidad sin mentir","texto_miniatura":"2 a 4 palabras GIGANTES para la miniatura",
"texto_gancho":"máx 5 palabras en pantalla al inicio","musica":"energia|epica|misterio|tension|lofi|divertida",
"descripcion":"línea 1 con palabra clave + gancho; 2-3 frases de contexto; pregunta para comentar (sin hashtags)",
"hashtags":["3 a 5"],"etiquetas":["10 a 15 búsquedas"],"comentario_fijado":"pregunta",
"capitulos":[{{"titulo":"...","escenas":[{{"texto":"...","visual":{{"tipo":"video","busqueda":"...","prompt_ia":"..."}},"enfasis":["..."],"sfx":"ninguno"}}]}}]}}"""
    g = gemini.generar(prompt, json_mode=True, temperatura=0.9)
    contar = lambda x: sum(len(e.get("texto", "").split()) for c in x.get("capitulos", []) for e in c.get("escenas", []))
    for _ in range(3):  # la IA suele quedarse corta: le pido que amplíe hasta llegar a la duración
        n = contar(g)
        if n >= palabras * 0.95:
            break
        log(f"🎞 Guion de {n} palabras; pido ampliarlo a ~{palabras}")
        try:
            g2 = gemini.generar(f"""Este guion de video largo tiene {n} palabras y necesita unas {palabras} (~{minutos} minutos).
AMPLÍALO sin relleno: agrega escenas nuevas dentro de cada capítulo con más contexto, datos reales, testimonios documentados, giros y re-enganches.
Mantén las escenas existentes, el mismo estilo y la misma forma JSON (mismos campos). Devuelve el JSON COMPLETO.
{json.dumps(g, ensure_ascii=False)}""", json_mode=True, temperatura=0.8)
            if contar(g2) > n:
                g = {**g, **g2}
        except Exception as e:
            log("No pude ampliar el guion:", str(e)[:150])
            break
    escenas, caps = [], []
    for c in g.get("capitulos", []):
        if c.get("escenas"):
            caps.append([c.get("titulo", ""), len(escenas)])
            escenas += c["escenas"]
    if len(escenas) < 10:
        raise RuntimeError("El guion largo vino muy corto")
    g["escenas"], g["_capitulos"] = escenas, caps
    g.pop("capitulos", None)
    return G.pulir_metadatos(g, idioma)


def miniatura_largo(video, texto, destino, t=None):
    """Miniatura 1280x720: un cuadro del video + texto gigante con borde."""
    from .util import run, duracion
    t = t if t is not None else min(8.0, duracion(video) * 0.15)
    cuadro = Path(destino).with_name("cuadro.jpg")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.1f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=1280:720", str(cuadro)])
    im = Image.open(cuadro).convert("RGB")
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for x in range(720):  # oscurece la izquierda para que el texto resalte
        d.line([(x, 0), (x, 720)], fill=(0, 0, 0, int(170 * (1 - x / 720))))
    im = Image.alpha_composite(im.convert("RGBA"), capa)
    d = ImageDraw.Draw(im)
    palabras = (texto or "").upper().split()[:4]
    lineas = [" ".join(palabras[:2]), " ".join(palabras[2:])] if len(palabras) > 2 else [" ".join(palabras)]
    y = 360 - len(lineas) * 85
    for i, l in enumerate(lineas):
        tam = 170
        while tam > 70:
            f = ImageFont.truetype(str(FUENTES / "Anton-Regular.ttf"), tam)
            if d.textlength(l, font=f) <= 760:
                break
            tam -= 8
        d.text((50, y), l, font=f, fill=(255, 225, 77) if i == len(lineas) - 1 else (255, 255, 255), stroke_width=10, stroke_fill=(0, 0, 0))
        y += int(tam * 1.05)
    im.convert("RGB").save(destino, quality=92)
    return destino


def _proceso_largo(canal_id, idea_path, salida_json):
    """Corre DENTRO del proceso horizontal."""
    from . import main as M
    canal = next(c for c in M.canales() if c["id"] == canal_id)
    idea = json.loads(Path(idea_path).read_text(encoding="utf-8"))
    minutos = int(canal.get("largo_minutos", 10))
    g = guion_largo(canal, idea, minutos)
    log(f"🎞 Guion largo: {len(g['escenas'])} escenas, {len(g['_capitulos'])} capítulos")
    c2 = {**canal, "_ritmo_min": 5.0, "bucle": False, "duracion": minutos * 60}
    salida, mini, info_p, info = M.producir(c2, idea, g_base=g)
    tiempos = info["_tiempos"]
    caps = [(t, tiempos[i] if i < len(tiempos) else 0) for t, i in g["_capitulos"]]
    if caps and caps[0][1] > 0.5:
        caps.insert(0, ({"es": "Introducción", "en": "Intro", "pt": "Introdução", "de": "Intro", "fr": "Intro", "it": "Intro"}.get(canal.get("idioma"), "Intro"), 0))
    capitulos = "\n".join(f"{_mmss(t)} {nombre}" for nombre, t in caps)
    info["descripcion"] = f"{info['descripcion']}\n\n{capitulos}".strip()
    info["formato"] = "largo"
    base = Path(salida).with_name("base.mp4")  # sin subtítulos: mejor para la miniatura
    mini = miniatura_largo(base if base.exists() else salida, g.get("texto_miniatura") or g.get("texto_gancho"), Path(salida).with_name("miniatura.jpg"))
    reg = M.publicar(canal, salida, mini, info_p, info)
    Path(salida_json).write_text(json.dumps({"tag": reg["tag"], "video": str(salida), "g": g, "vis": info["_vis"],
                                             "tiempos": tiempos}, ensure_ascii=False), encoding="utf-8")


def derivar(canal, g, n=4):
    """La IA elige los mejores fragmentos del largo y los reescribe como shorts que llevan al video completo."""
    from . import gemini, guion as G
    idioma = canal.get("idioma", "es")
    lista = [{"i": i, "texto": e["texto"]} for i, e in enumerate(g["escenas"])]
    prompt = f"""Del siguiente video largo, crea {n} SHORTS verticales de 30-50 segundos (80-120 palabras cada uno) en {IDIOMAS.get(idioma)}.
Video: «{g.get('titulo')}». Escenas numeradas: {json.dumps(lista, ensure_ascii=False)}
Reglas: cada short usa un fragmento distinto e impactante; arranca con un gancho fuerte que se entienda sin contexto;
termina en suspenso y llevando al video completo (por ejemplo: «{CTA.get(idioma, CTA['es'])}»). No reveles el final del largo.
Cada escena del short indica "origen": el número de la escena del largo cuyas imágenes se reutilizan (del mismo fragmento).
Responde SOLO JSON: {{"shorts":[{{"titulo":"40-70 caracteres","texto_gancho":"máx 5 palabras","escenas":[{{"texto":"...","origen":0,"enfasis":["..."],"sfx":"ninguno"}}],
"descripcion":"línea 1 gancho con palabra clave; 1 frase; invitación al video completo","hashtags":["3-5"],"etiquetas":["8-12"],"comentario_fijado":"pregunta"}}]}}"""
    res = gemini.generar(prompt, json_mode=True, temperatura=0.8)
    out = []
    for s in res.get("shorts", [])[:n]:
        if not s.get("escenas"):
            continue
        s["musica"] = g.get("musica")
        out.append(G.pulir_metadatos(s, idioma))
    return out


def hacer_largo(canal, idea, hueco=None):
    """Produce el largo (proceso horizontal) + sus shorts. Devuelve (registro_largo, [registros_shorts])."""
    from . import main as M, youtube, calendario as K
    tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica"
    tmp.mkdir(parents=True, exist_ok=True)
    k = uuid.uuid4().hex[:6]
    idea_p, res_p = tmp / f"idea_{k}.json", tmp / f"largo_{k}.json"
    idea_p.write_text(json.dumps(idea, ensure_ascii=False), encoding="utf-8")
    log(f"🎞 Video largo para {canal['nombre']}: {idea.get('titulo')}")
    r = subprocess.run([sys.executable, "-m", "motor.largo", canal["id"], str(idea_p), str(res_p)],
                       env={**os.environ, "FORMATO": "16x9"}, cwd=str(RAIZ))
    if r.returncode != 0 or not res_p.exists():
        raise RuntimeError("Falló el video largo (mira el detalle de la corrida)")
    res = json.loads(res_p.read_text(encoding="utf-8"))
    vids = leer_json(DATA / "videos.json", {"videos": []})["videos"]
    reg = next(v for v in vids if v.get("tag") == res["tag"])
    if not hueco:  # creado con el botón: el largo también entra al calendario (mañana a la hora de los largos) para aprobarlo
        hueco = {"id": uuid.uuid4().hex[:7], "fecha": (K.hoy() + datetime.timedelta(days=1)).isoformat(),
                 "hora": canal.get("largo_hora", "17:00"), "idea": idea.get("id"), "titulo": reg["titulo"],
                 "estado": "listo", "tag": reg["tag"], "tipo": "largo"}
        d = K.cargar()
        K.de_canal(d, canal["id"])["plan"].append(hueco)
        K.guardar(d)
    cuando_largo = K.momento(hueco)
    if canal.get("yt_publicar") == "auto" and youtube.conectado(canal):
        yt = M.a_youtube(canal, Path(res["video"]), reg, cuando=cuando_largo)
        if yt:
            K.marcar_subido(canal["id"], reg["tag"], yt)
    M.git_guardar(f"🎞 {canal['nombre']}: {reg['titulo']}")
    # shorts derivados
    hechos = []
    try:
        shorts = derivar(canal, res["g"], int(canal.get("shorts_por_largo", 4)))
    except Exception as e:
        log("No pude sacar los shorts del largo:", str(e)[:200])
        shorts = []
    base = datetime.date.fromisoformat(hueco["fecha"])  # los shorts salen uno por día DESPUÉS del largo
    hora = canal.get("hora_derivados", "15:00")
    for n, s in enumerate(shorts):
        try:
            vis = [res["vis"][min(int(e.get("origen", 0)), len(res["vis"]) - 1)] or [x for v in res["vis"] for x in v] for e in s["escenas"]]
            idea_s = {"id": f"{idea.get('id', 'largo')}-s{n + 1}", "titulo": s.get("titulo")}
            salida, mini, info_p, info = M.producir(canal, idea_s, g_base=s, vis_base=vis)
            info["formato"], info["largo"] = "derivado", reg["tag"]
            r2 = M.publicar(canal, salida, mini, info_p, info)
            M.a_tiktok(canal, salida, r2)
            fecha = (base + datetime.timedelta(days=n + 1)).isoformat()
            h = {"id": uuid.uuid4().hex[:7], "fecha": fecha, "hora": hora, "idea": idea_s["id"], "titulo": info["titulo"],
                 "estado": "listo", "tag": r2["tag"], "tipo": "derivado", "largo": reg["tag"]}
            if canal.get("yt_publicar") == "auto" and youtube.conectado(canal):
                yt = M.a_youtube(canal, salida, r2, cuando=K.momento(h))
                if yt:
                    h.update(estado="programado" if yt.get("estado") == "programado" else "publicado", yt_url=yt.get("url"))
            d = K.cargar()
            K.de_canal(d, canal["id"])["plan"].append(h)
            K.guardar(d)
            M.git_guardar(f"✂ short del largo: {info['titulo']}")
            hechos.append(r2)
        except Exception as e:
            log("⚠ Un short derivado falló:", str(e)[:200])
    log(f"🎞 Largo listo + {len(hechos)} shorts derivados")
    return reg, hechos


if __name__ == "__main__":
    _proceso_largo(sys.argv[1], sys.argv[2], sys.argv[3])
