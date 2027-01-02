"""Guiones, ideas virales y estilo creativo con Gemini."""
import json, datetime
from . import gemini
from .util import plantillas, log

IDIOMAS = {"es": "español latino neutro", "en": "English (US)", "pt": "português do Brasil",
           "de": "Deutsch", "fr": "français", "it": "italiano"}
PALABRAS_POR_SEG = {"es": 2.55, "en": 2.6, "pt": 2.5, "de": 2.2, "fr": 2.6, "it": 2.5}


def _canal_txt(c):
    from .main import rendimiento
    from .calendario import lecciones_txt
    extra = "\n\n".join(x for x in (rendimiento(c.get("id", "")), lecciones_txt(c.get("id", ""))) if x)
    return (f"Canal: {c.get('nombre')}\nTema/nicho: {c.get('tema')}\n"
            f"Público: {c.get('publico') or 'general'}\nIdioma de publicación: {IDIOMAS.get(c.get('idioma','es'))}\n"
            f"Estrategia: {'replicar formatos que YA funcionan en otros idiomas/canales' if c.get('estrategia','replicar')=='replicar' else 'ideas novedosas y creativas, ángulos que nadie está haciendo'}\n"
            f"Notas del dueño: {c.get('notas') or '-'}" + (f"\n\n{extra}" if extra else ""))


def _extra_radar(canal):
    from . import productos, referentes
    txt = ""
    if canal.get("estilo_visual") == "ugc":
        ps = [{"id": p["id"], "nombre": p.get("nombre"), "que_es": p.get("que_es"), "angulos": p.get("angulos", [])[:6]}
              for p in productos.cargar(canal["id"])["productos"] if p.get("activo", True)]
        txt += ("\n\nEs un canal UGC (reseñas/recomendaciones de productos). Investiga también qué formatos UGC están pegando AHORA en inglés "
                "(TikTok Made Me Buy It, POV, 'apps que no sabías que existían', antes/después, review honesta, unboxing, 'stop doing X, use Y') "
                "y en especial en el nicho de herramientas y productos de IA. Cada idea es para UNO de estos productos (pon su id en \"producto\"), "
                "y reparte las ideas entre todos:\n" + json.dumps(ps, ensure_ascii=False)) if ps else ""
    fs = [{"id": f["id"], "nombre": f.get("nombre"), "gancho": (f.get("gancho") or {}).get("tipo")} for f in referentes.cargar(canal["id"])["formulas"] if f.get("activo", True)]
    if fs:
        txt += "\n\nFórmulas virales ya aprendidas de videos en inglés (asigna a cada idea la que mejor encaje en \"formula\"):\n" + json.dumps(fs, ensure_ascii=False)
    try:
        from . import referencia
        txt += referencia.bloque_ideas(canal)
    except Exception as e:
        log("Sin bloque de referencias:", str(e)[:100])
    return txt


def radar(canal, existentes, n=8):
    """Busca en internet lo que se está haciendo viral y lo adapta al canal."""
    hoy = datetime.date.today().isoformat()
    prompt = f"""Eres un estratega de contenido viral para YouTube Shorts, TikTok y Reels. Hoy es {hoy}.
{_canal_txt(canal)}

Investiga con la búsqueda de Google qué está funcionando AHORA (últimas semanas) en este nicho en canales de habla inglesa y de otros idiomas (inglés, portugués, hindi, coreano, japonés, alemán…): formatos, ganchos, temas y series que acumulan millones de vistas.
Luego propone {n} ideas concretas de shorts para ESTE canal, adaptadas a su idioma, que se puedan producir solo con narración + imágenes/video de stock o IA (sin grabar personas).
No repitas estas ideas ya existentes: {json.dumps(existentes[:60], ensure_ascii=False)}{_extra_radar(canal)}

Responde SOLO con JSON válido, sin texto extra, con esta forma:
{{"ideas":[{{"titulo":"título del short en el idioma del canal (máx 70 caracteres)",
"gancho":"primera frase exacta que se dice en el segundo 0 (en el idioma del canal)",
"angulo":"de qué trata y cómo se cuenta, 1-2 frases en español",
"referencia":"qué canal/video/tendencia lo inspira y en qué idioma",
"por_que":"por qué va a funcionar, en español, 1 frase",
"formato":"lista|historia|dato curioso|antes y después|misterio|ranking|explicación|reto",
"producto":"id del producto (solo canales UGC)","formula":"id de la fórmula que mejor encaja (si hay)",
"puntaje":0-100}}]}}"""
    res = gemini.generar(prompt, buscar=True, temperatura=1.0)
    ideas = res.get("ideas", res if isinstance(res, list) else [])
    fuentes = res.get("_fuentes", []) if isinstance(res, dict) else []
    return ideas, fuentes


def guion(canal, idea, estilo_creativo=False, repertorio=None):
    idioma = canal.get("idioma", "es")
    dur = int(canal.get("duracion", 45))
    palabras = int(dur * PALABRAS_POR_SEG.get(idioma, 2.5))
    pl = plantillas()
    visual = canal.get("visual", "auto")
    reglas_visual = {
        "auto": "elige para cada escena la mejor fuente: 'video' (stock real), 'foto' (stock real) o 'ia' (imagen generada, ideal para historia, fantasía, cosas que no existen en stock).",
        "stock": "usa solo 'video' o 'foto' (stock real).",
        "ia": "usa solo 'ia' (imágenes generadas).",
        "mixto": "alterna 'video' e 'ia'.",
    }[visual if visual in ("auto", "stock", "ia", "mixto") else "auto"]
    rep = ""
    if repertorio:
        rep = ("\nRepertorio propio disponible (puedes usar tipo 'repertorio' con el nombre exacto del archivo cuando encaje MUY bien):\n"
               + "\n".join(f"- {r}" for r in repertorio[:80]))
    ugc = ""
    if canal.get("estilo_visual") == "ugc":
        if canal.get("_producto"):
            from . import productos
            info_p = productos.bloque_guion(canal["_producto"])
        else:
            info_p = f"Producto: {canal.get('producto_nombre') or idea.get('titulo')}. Información real del producto: {canal.get('producto_desc') or '-'}. Enlace: {canal.get('producto_url') or '-'}."
        ugc = f"""
FORMATO UGC (video de creador que recomienda un producto o servicio, apto para TikTok/Reels):
{info_p}
Estructura: gancho con un problema o deseo (0-3 s) → presento el producto → 2-3 beneficios concretos → demostración/uso → llamado a la acción ("link en mi perfil" o cómo encontrarlo).
Tono cercano en primera persona, frases cortas, energía. PROHIBIDO inventar testimonios, reseñas, cifras, premios o experiencias que no estén en la información del producto.
Las escenas que muestran el producto llevan visual.tipo = "producto"; las demás, video de stock REAL (personas reales, manos, celular, escritorio, reacción) — nada generado."""
    if canal.get("estilo_visual") == "fisica3d":
        from .fisica import GUION
        ugc += "\n" + GUION
    formula = ""
    if canal.get("_formula"):
        from . import referentes
        formula = referentes.bloque_guion(canal["_formula"])
    estilo = ""
    if estilo_creativo:
        o = pl["opciones"]
        estilo = f"""
Además diseña un ESTILO VISUAL ÚNICO para este video según su tema y emoción, en "estilo":
"estilo":{{"subtitulos":{{"modo":uno de {o['modos']},"fuente":una de {o['fuentes']},"tam":60-160,"mayus":true/false,
"color":"#hex","resalte":"#hex","borde":"#hex","grosor":0-12,"sombra":0-8,"palabras":1-7,"anim":uno de {o['anims']},
"pos":0.45-0.72,"caja":true/false,"caja_color":"#hex","caja_opacidad":0-1,"rotar":true/false,"subrayado":true/false,"golpes":true/false}},
"edicion":{{"ritmo":1.5-5,"movimiento":uno de {o['movimientos']},"transicion":una de {o['transiciones']},"trans_dur":0.1-0.6,
"contraste":0.9-1.25,"saturacion":0.5-1.4,"calidez":-0.1-0.12,"grano":0-25,"vineta":true/false,"vhs":true/false,"rec":true/false,
"sfx":uno de {o['sfx']},"sacudida_gancho":true/false,"musica":una de {o['musicas']},"musica_vol":0.1-0.3}},
"nombre":"nombre corto y creativo del estilo","explicacion":"por qué este estilo encaja (español, 1 frase)"}}
Reglas: legible en móvil (contraste alto entre color y borde), coherente con la emoción del tema."""
    prompt = f"""Eres guionista de shorts virales (YouTube Shorts/TikTok/Reels) con millones de vistas.
{_canal_txt(canal)}

IDEA A PRODUCIR:
{json.dumps(idea, ensure_ascii=False)}

Escribe el guion narrado en {IDIOMAS.get(idioma)} de unas {palabras} palabras (~{dur} segundos).
Reglas de retención:
- La primera frase es el gancho: se entiende en 1,5 segundos y abre una pregunta que solo se cierra al final.
- Frases cortas, ritmo hablado, cero relleno, cero "hola amigos", cero "en este video".
- Cada 2-3 frases un giro, dato sorprendente o micro-suspenso.
{"- FINAL EN BUCLE: la última frase queda abierta y empalma de forma natural con la primera, para que al repetirse el video suene continuo (sin despedidas). Si hay cierre, va en la penúltima frase." if canal.get("bucle", True) else "- Final que cierra la historia y empuja a comentar o a ver de nuevo (sin pedir 'suscríbete' de forma genérica)."}{(' Cierre: ' + canal['cta']) if canal.get('cta') else ''}
- Números escritos como se pronuncian si son ambiguos. Sin emojis ni hashtags en la narración.
Divide el guion en escenas (una escena = 1 a 3 frases, un cambio visual). Para los visuales {reglas_visual}
"busqueda" va en INGLÉS, 2-4 palabras concretas y filmables (ej. "ancient roman soldiers", "storm ocean night").
TOMAS (lo más importante para que la gente no deslice): en cada escena, "tomas" es la lista de imágenes en orden, UNA NUEVA CADA ~2 SEGUNDOS
(unas 5-6 palabras de narración). Cada toma muestra LITERALMENTE lo que se está diciendo en ese momento: si la frase dice "encontraron una cámara",
se ve una cámara vieja tirada en el suelo, no un lago; si dice "su madre lloró", una mujer llorando. Respeta la ÉPOCA y el LUGAR
(caso de 1922 en Alemania → "1920s german farmhouse snow black and white", nunca algo moderno). En "real" pon el nombre propio
(persona, lugar, objeto, documento del caso) cuando exista una foto real de archivo que valga más que cualquier stock; si no, vacío.
"dato": etiqueta corta en pantalla cuando la escena dice una fecha, lugar, cifra o nombre clave (máx. 4 palabras, ej. "1922 · BAVIERA", "23 INTOXICADOS"); si no, vacío.
"sfx": el sonido del momento: boom (revelación/impacto), riser (tensión que sube), suspenso, susto, giro (todo cambia), golpe, ding (dato/acierto), dinero, camara (foto), error, whoosh, pop o ninguno.
"prompt_ia" va en INGLÉS, detallado, vertical 9:16, cinematográfico, sin texto en la imagen.{rep}{ugc}{formula}
{estilo}
Responde SOLO JSON:
{{"titulo":"título para publicar: 40-70 caracteres, la palabra clave que la gente buscaría al inicio, genera curiosidad sin mentir, sin hashtags ni emojis","texto_gancho":"texto en pantalla del inicio, máx 5 palabras",
"escenas":[{{"texto":"narración de la escena","visual":{{"tipo":"video|foto|ia|repertorio","busqueda":"...","prompt_ia":"...","archivo":""}},
"tomas":[{{"frase":"las primeras 3-5 palabras EXACTAS del texto donde entra esta imagen","busqueda":"inglés, 2-5 palabras, época y lugar correctos","real":"nombre propio para foto de archivo o vacío","prompt_ia":"inglés, la imagen exacta de esa frase, cinematográfica"}}],
"dato":"","enfasis":["1-2 palabras clave exactas del texto"],"sfx":"ninguno|whoosh|boom|pop|riser|ding|suspenso|susto|giro|golpe|dinero|camara|error"}}],
"musica":"energia|epica|misterio|tension|lofi|divertida (la emoción de la música de fondo)","descripcion":"línea 1: la palabra clave principal + el gancho (es lo que se ve en la vista previa). Luego 1-2 frases de contexto con 2-3 palabras clave naturales. Cierra con una pregunta concreta para comentar. Sin hashtags dentro.","hashtags":["3 a 5 hashtags en el idioma del canal, sin espacios: 1 amplio del nicho, 2 específicos del tema, 1 de formato"],"etiquetas":["8 a 15 palabras o frases de búsqueda, sin #"],"comentario_fijado":"pregunta para fijar en comentarios"{',"estilo":{...}' if estilo_creativo else ''}}}"""
    g = gemini.generar(prompt, json_mode=True, temperatura=0.95)
    if isinstance(g, list):  # a veces Gemini devuelve el guion dentro de una lista
        g = next((x for x in g if isinstance(x, dict) and x.get("escenas")), {})
    if not g.get("escenas"):
        raise RuntimeError("El guion vino vacío")
    return g


def pulir_metadatos(g, idioma="es"):
    """Deja título, descripción y hashtags dentro de las reglas de YouTube/TikTok."""
    import re, unicodedata
    t = re.sub(r"#\w+", "", g.get("titulo") or "").strip()
    g["titulo"] = (t[:97] + "…") if len(t) > 100 else t
    hs, vistos = [], set()
    for h in g.get("hashtags") or []:
        h = re.sub(r"[^\w]", "", unicodedata.normalize("NFC", str(h)).replace(" ", ""), flags=re.UNICODE)
        if h and h.lower() not in vistos and h.lower() != "shorts":
            vistos.add(h.lower())
            hs.append("#" + h)
    g["hashtags"] = hs[:5]
    d = re.sub(r"(\s#\w+)+\s*$", "", (g.get("descripcion") or "").strip())
    g["descripcion"] = d[:4000]
    et = [re.sub(r"[#<>,]", "", str(x)).strip() for x in (g.get("etiquetas") or [])]
    et = [x for x in dict.fromkeys(et) if x][:15]
    while et and sum(len(x) + 1 for x in et) > 450:
        et.pop()
    g["etiquetas"] = et or [h[1:] for h in g["hashtags"]]
    return g


def traducir(g, canal):
    """Adapta (no traduce literal) un guion a otro idioma manteniendo escenas, tomas y estilo."""
    idioma = IDIOMAS.get(canal.get("idioma", "en"))
    base = {"titulo": g.get("titulo"), "texto_gancho": g.get("texto_gancho"), "descripcion": g.get("descripcion"),
            "hashtags": g.get("hashtags"), "etiquetas": g.get("etiquetas"), "comentario_fijado": g.get("comentario_fijado"),
            "escenas": [{"texto": e["texto"], "enfasis": e.get("enfasis", [])} for e in g["escenas"]]}
    prompt = f"""Adapta este guion de short viral al {idioma} para el canal «{canal.get('nombre')}» ({canal.get('tema')}).
No traduzcas palabra por palabra: que suene nativo y con el mismo ritmo, gancho y giros. Mantén EXACTAMENTE {len(g['escenas'])} escenas en el mismo orden y con una duración hablada parecida.
"enfasis" deben ser 1-2 palabras que aparezcan literalmente en el texto adaptado. Hashtags propios de ese idioma.{(' Cierre del canal: ' + canal['cta']) if canal.get('cta') else ''}
Responde SOLO JSON con la misma forma:
{json.dumps(base, ensure_ascii=False)}"""
    t = gemini.generar(prompt, json_mode=True, temperatura=0.6)
    if len(t.get("escenas", [])) != len(g["escenas"]):
        raise RuntimeError("La adaptación cambió el número de escenas")
    nuevo = json.loads(json.dumps(g))
    for k in ("titulo", "texto_gancho", "descripcion", "hashtags", "etiquetas", "comentario_fijado"):
        if t.get(k):
            nuevo[k] = t[k]
    for e, te in zip(nuevo["escenas"], t["escenas"]):
        e["texto"], e["enfasis"] = te.get("texto", e["texto"]), te.get("enfasis", [])
    return nuevo


def estilo_creativo(canal, idea=None):
    """Solo el estilo (lo usa el panel para la vista previa y el motor si el guion no lo trae)."""
    o = plantillas()["opciones"]
    prompt = f"""Diseña un estilo de subtítulos y edición único para shorts de este canal.
{_canal_txt(canal)}
Idea: {json.dumps(idea or {}, ensure_ascii=False)}
Responde SOLO JSON: {{"nombre":"...","explicacion":"...","subtitulos":{{"modo":{o['modos']},"fuente":{o['fuentes']},"tam":60-160,"mayus":bool,"color":"#hex","resalte":"#hex","borde":"#hex","grosor":0-12,"sombra":0-8,"palabras":1-7,"anim":{o['anims']},"pos":0.45-0.72,"caja":bool,"caja_color":"#hex","caja_opacidad":0-1,"rotar":bool,"subrayado":bool,"golpes":bool}},
"edicion":{{"ritmo":1.5-5,"movimiento":{o['movimientos']},"transicion":{o['transiciones']},"trans_dur":0.1-0.6,"contraste":0.9-1.25,"saturacion":0.5-1.4,"calidez":-0.1-0.12,"grano":0-25,"vineta":bool,"vhs":bool,"rec":bool,"sfx":{o['sfx']},"sacudida_gancho":bool,"musica":{o['musicas']},"musica_vol":0.1-0.3}}}}"""
    return gemini.generar(prompt, json_mode=True, temperatura=1.1)


GUION_DEMO = {
    "titulo": "El faro que nadie se atreve a apagar",
    "texto_gancho": "NADIE LO APAGA",
    "escenas": [
        {"texto": "Este faro lleva ciento veinte años encendido… y nadie sabe quién lo prende.",
         "visual": {"tipo": "ia", "busqueda": "lighthouse storm night", "prompt_ia": "old lonely lighthouse on a cliff at night during a storm, beam of light, cinematic, dramatic clouds, vertical"},
         "enfasis": ["faro", "nadie"], "sfx": "boom"},
        {"texto": "El último guardián desapareció en mil novecientos cuatro.",
         "visual": {"tipo": "foto", "busqueda": "old lighthouse keeper", "prompt_ia": "vintage photograph of a lighthouse keeper, 1900s, sepia, mysterious"},
         "enfasis": ["desapareció"], "sfx": "whoosh"},
        {"texto": "Desde entonces la puerta está soldada, pero cada noche, a las ocho en punto, la luz vuelve a girar.",
         "visual": {"tipo": "video", "busqueda": "lighthouse light beam", "prompt_ia": "lighthouse beam rotating in fog at night, cinematic"},
         "enfasis": ["soldada", "ocho"], "sfx": "riser"},
        {"texto": "Los pescadores dicen que si la miras demasiado, la luz te sigue.",
         "visual": {"tipo": "ia", "busqueda": "fishing boat night sea", "prompt_ia": "small fishing boat at night on dark sea, a beam of light pointing at it, eerie, cinematic"},
         "enfasis": ["te", "sigue"], "sfx": "whoosh"},
        {"texto": "¿Tú te quedarías una noche dentro? Te leo en los comentarios.",
         "visual": {"tipo": "video", "busqueda": "waves crashing rocks night", "prompt_ia": "waves crashing at the foot of a lighthouse, night, moody"},
         "enfasis": ["noche"], "sfx": "ding"},
    ],
    "descripcion": "Un faro que se enciende solo desde 1904. ¿Te quedarías una noche dentro?",
    "hashtags": ["#misterio", "#historias", "#faro", "#shorts", "#leyendas"],
    "comentario_fijado": "¿Cuánto pagarían para quedarse una noche ahí?",
}
