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


ESCENA_JSON = ('{"texto":"narración (1-3 frases)","visual":{"tipo":"video|foto|ia","busqueda":"inglés","prompt_ia":"inglés, 16:9"},'
               '"tomas":[{"frase":"3-5 palabras EXACTAS del texto donde entra la imagen","busqueda":"inglés, época y lugar correctos","real":"nombre propio para foto de archivo o vacío","prompt_ia":"inglés"}],'
               '"dato":"fecha/lugar/cifra en pantalla o vacío","enfasis":["1-2 palabras del texto"],"sfx":"ninguno|whoosh|boom|riser|suspenso|giro|ding|camara"}')


def guion_largo(canal, idea, minutos=12):
    """Documental en dos pasos: (1) investigación + escaleta con actos y minutos; (2) cada capítulo se escribe aparte,
    continuando donde quedó el anterior, con su cupo exacto de palabras. Así dura lo que debe y tiene hilo."""
    from . import gemini, guion as G
    idioma = canal.get("idioma", "es")
    try:  # con voz acelerada caben más palabras en los mismos minutos
        vel = 1 + int(str(canal.get("velocidad", "+8%")).strip("%+")) / 100
    except ValueError:
        vel = 1.08
    pps = G.PALABRAS_POR_SEG.get(idioma, 2.5) * vel
    palabras = int(minutos * 60 * pps)

    # 1. Investigación y escaleta
    p1 = f"""Eres productor de documentales de YouTube con millones de vistas (estilo misterio/true crime/historia bien investigado).
{G._canal_txt(canal)}
TEMA: {json.dumps(idea, ensure_ascii=False)}
Investiga el caso con búsqueda (fuentes serias) y arma la ESCALETA de un documental de {minutos} minutos en {IDIOMAS.get(idioma)}.
Estructura obligatoria (los minutos deben sumar {minutos}):
1. GANCHO (0:00-0:45): la escena más inquietante del caso, la gran pregunta y la promesa de responderla.
2. CONTEXTO: quién, dónde, cuándo; el mundo de la época.
3-6. CAPÍTULOS de la investigación en orden cronológico, cada uno con un descubrimiento nuevo y un giro.
7. TEORÍAS: las 2-3 explicaciones serias, con lo que las apoya y lo que las contradice.
8. CIERRE: lo que hoy se sabe, la respuesta (o por qué sigue abierta) y una pregunta para comentar.
Responde SOLO JSON:
{{"titulo":"40-70 caracteres, palabra clave al inicio, curiosidad sin mentir","texto_miniatura":"2 a 4 palabras GIGANTES",
"texto_gancho":"máx 5 palabras","musica":"misterio|tension|epica|energia|lofi|divertida",
"descripcion":"línea 1 con palabra clave + gancho; 2-3 frases; pregunta para comentar","hashtags":["3 a 5"],"etiquetas":["10 a 15"],"comentario_fijado":"pregunta",
"hechos":["15-30 hechos verificables: fechas, nombres, lugares, cifras, citas documentadas"],
"pregunta_central":"","respuesta_final":"",
"capitulos":[{{"titulo":"título corto del capítulo","minutos":1.5,"objetivo":"qué cuenta y qué descubre el espectador","hechos":["los hechos que usa"],"cierre":"el mini suspenso con que termina"}}]}}"""
    tut = canal.get("estilo_visual") == "devo" or canal.get("formato_largo") == "tutorial"
    if tut:  # canales de consejos/tutoriales: no es un caso, es un método con pasos
        p1 = f"""Eres productor de videos de YouTube de alta retención que enseñan algo útil (estilo canales de crecimiento y negocios con millones de vistas).
{G._canal_txt(canal)}
TEMA: {json.dumps(idea, ensure_ascii=False)}
Investiga con búsqueda (datos reales y actuales) y arma la ESCALETA de un video de {minutos} minutos en {IDIOMAS.get(idioma)}.
Estructura obligatoria (los minutos deben sumar {minutos}):
1. GANCHO (0:00-0:40): el resultado o la verdad incómoda + la promesa de qué va a saber al final.
2. POR QUÉ IMPORTA: el error que comete casi todo el mundo, con un dato real.
3-7. PASOS o SECRETOS numerados, cada uno con: qué hacer, por qué funciona, un ejemplo real y el error típico.
8. CIERRE: resumen en 3 frases, reto concreto para hoy y una pregunta para comentar.
Responde SOLO JSON:
{{"titulo":"40-70 caracteres, palabra clave al inicio, curiosidad sin mentir","texto_miniatura":"2 a 4 palabras GIGANTES",
"texto_gancho":"máx 5 palabras","musica":"energia|lofi|epica|tension",
"descripcion":"línea 1 con palabra clave + gancho; 2-3 frases; pregunta para comentar","hashtags":["3 a 5"],"etiquetas":["10 a 15"],"comentario_fijado":"pregunta",
"hechos":["15-30 datos verificables: cifras, ejemplos de creadores o casos reales, fuentes"],
"pregunta_central":"","respuesta_final":"",
"capitulos":[{{"titulo":"título corto (ej. Paso 2: ...)","minutos":1.5,"objetivo":"qué aprende el espectador","hechos":["los datos que usa"],"cierre":"el mini gancho hacia el siguiente paso"}}]}}"""
    try:
        esc = gemini.generar(p1, json_mode=True, temperatura=0.6, buscar=True)
    except Exception as e:
        log("Investigación con búsqueda falló, sigo sin búsqueda:", str(e)[:120])
        esc = gemini.generar(p1, json_mode=True, temperatura=0.6)
    if isinstance(esc, list):  # a veces la IA devuelve la lista sola
        esc = next((x for x in esc if isinstance(x, dict) and x.get("capitulos")), {"capitulos": esc})
    caps_plan = [c for c in esc.get("capitulos", []) if isinstance(c, dict)][:10]
    if len(caps_plan) < 4:
        raise RuntimeError("La escaleta del documental vino incompleta")
    suma = sum(float(c.get("minutos") or 1) for c in caps_plan) or 1
    log(f"🎞 Escaleta: {len(caps_plan)} capítulos · " + " | ".join(f"{c['titulo']} ({c.get('minutos')}m)" for c in caps_plan))

    # 2. Cada capítulo por separado, con continuidad
    g = {k: v for k, v in esc.items() if k not in ("capitulos",)}
    escenas, caps, previo = [], [], ""
    for n, c in enumerate(caps_plan):
        cupo = int(palabras * float(c.get("minutos") or 1) / suma)
        p2 = f"""Escribe el CAPÍTULO {n + 1} de {len(caps_plan)} de este {"video explicativo" if tut else "documental"}, narrado en {IDIOMAS.get(idioma)}.
{G._canal_txt(canal)}
ESCALETA COMPLETA (para que todo tenga hilo): {json.dumps([{"titulo": x["titulo"], "objetivo": x.get("objetivo")} for x in caps_plan], ensure_ascii=False)}
HECHOS DEL CASO (usa solo estos o los igual de seguros; si algo es incierto, dilo): {json.dumps(esc.get("hechos", []), ensure_ascii=False)}
ESTE CAPÍTULO: {json.dumps(c, ensure_ascii=False)}
{"VIENE DE (continúa exactamente desde aquí, sin repetir): " + previo if previo else "Es el inicio: arranca directo con la escena más inquietante, sin saludar."}
Largo: {cupo} palabras (±10 %). {"Narración directa de creador que enseña (tú a tú, ejemplos concretos)" if tut else "Narración de documental"}: frases claras, ritmo, imágenes concretas, nada de relleno ni repetir lo ya dicho.
{"Termina con este suspenso: " + str(c.get("cierre")) if n < len(caps_plan) - 1 else "Cierra con la respuesta final y una pregunta para comentar."}
{"A mitad de este capítulo, una sola invitación natural a suscribirse." if n == len(caps_plan) * 2 // 3 else ""}
Divide en escenas de 1-3 frases. En cada escena, "tomas": una imagen nueva cada ~5 segundos que muestre LITERALMENTE lo que se dice,
de la época y el lugar correctos (nada moderno en un caso antiguo); en "real" el nombre propio cuando exista foto de archivo del caso.
"dato" cuando se dice una fecha, lugar o cifra clave.
Responde SOLO JSON: {{"escenas":[{ESCENA_JSON}]}}"""
        try:
            r = gemini.generar(p2, json_mode=True, temperatura=0.8)
        except Exception as e:
            log(f"Capítulo {n + 1} falló, reintento:", str(e)[:120])
            r = gemini.generar(p2, json_mode=True, temperatura=0.7)
        r = r if isinstance(r, dict) else {"escenas": r if isinstance(r, list) else []}
        ec = [e for e in r.get("escenas", []) if isinstance(e, dict) and e.get("texto")]
        if not ec:
            continue
        hechas = sum(len(e["texto"].split()) for e in ec)
        if hechas < cupo * 0.85:  # se quedó corto: se amplía este capítulo sin relleno
            try:
                r2 = gemini.generar(f"""Este capítulo tiene {hechas} palabras y necesita {cupo}. AMPLÍALO con más detalle real del caso
(contexto, datos, testimonios documentados, descripciones concretas), sin repetir ni rellenar. Misma forma JSON, devuélvelo COMPLETO.
{json.dumps({"escenas": ec}, ensure_ascii=False)}""", json_mode=True, temperatura=0.7)
                r2 = r2 if isinstance(r2, dict) else {"escenas": r2 if isinstance(r2, list) else []}
                ec2 = [e for e in r2.get("escenas", []) if isinstance(e, dict) and e.get("texto")]
                if sum(len(e["texto"].split()) for e in ec2) > hechas:
                    ec = ec2
            except Exception as e:
                log("No pude ampliar el capítulo:", str(e)[:100])
        caps.append([c.get("titulo", ""), len(escenas)])
        escenas += ec
        previo = " ".join(e["texto"] for e in ec[-2:])
        log(f"🎞 Capítulo {n + 1}: {sum(len(e['texto'].split()) for e in ec)}/{cupo} palabras")
    if len(escenas) < 10:
        raise RuntimeError("El guion largo vino muy corto")
    g["escenas"], g["_capitulos"] = escenas, caps
    total_p = sum(len(e["texto"].split()) for e in escenas)
    log(f"🎞 Guion largo: {total_p} palabras (~{total_p / pps / 60:.1f} min)")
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
    minutos = max(10, int(canal.get("largo_minutos", 12)))
    g = guion_largo(canal, idea, minutos)
    log(f"🎞 Guion largo: {len(g['escenas'])} escenas, {len(g['_capitulos'])} capítulos")
    c2 = {**canal, "_ritmo_min": 4.5, "bucle": False, "duracion": minutos * 60}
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
            salida, mini, info_p, info = M.producir(canal, idea_s, g_base=s, vis_base=None if canal.get("estilo_visual") == "devo" else vis)
            info["formato"], info["largo"] = "derivado", reg["tag"]
            r2 = M.publicar(canal, salida, mini, info_p, info)
            M.a_tiktok(canal, salida, r2)
            ocupadas = {x["fecha"] for x in K.de_canal(K.cargar(), canal["id"])["plan"] if x.get("hora") == hora}
            dia = base + datetime.timedelta(days=1)
            while dia.isoformat() in ocupadas:  # un short por día a esa hora: busca el siguiente día libre
                dia += datetime.timedelta(days=1)
            fecha = dia.isoformat()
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
