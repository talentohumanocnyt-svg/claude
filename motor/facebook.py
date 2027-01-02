"""Páginas de Facebook de imágenes: cada día la fábrica hace N posts (imagen con texto + pie) sobre el tema de la
página, con el estilo de páginas famosas que el dueño da como referencia, y los deja PROGRAMADOS en Facebook
repartidos durante el día. Mide reacciones, comentarios y compartidos y aprende qué tipo de post funciona.
No copia posts ajenos: copia el formato (tipo de post, diseño, tono) con textos e imágenes propios."""
import base64, datetime, io, json, os, random, re, shutil, subprocess, textwrap, uuid
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from . import gemini
from .util import DATA, RAIZ, leer_json, guardar_json, log

REPO = os.environ.get("GITHUB_REPOSITORY", "talentohumanocnyt-svg/claude")
TMP = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica" / "fb"
COL = datetime.timezone(datetime.timedelta(hours=-5))
FUENTES = RAIZ / "assets" / "fonts"
ANCHO, ALTO = 1080, 1350
PLANTILLAS = ("sobre", "franja", "frase", "dato", "meme")


def paginas():
    return leer_json(DATA / "facebook" / "paginas.json", {"paginas": []})["paginas"]


def ruta(pid):
    return DATA / "facebook" / f"{pid}.json"


def cargar(pid):
    return leer_json(ruta(pid), {"posts": [], "receta": {}})


def _guardar_pagina(pid, cambios):
    d = leer_json(DATA / "facebook" / "paginas.json", {"paginas": []})
    for p in d["paginas"]:
        if p["id"] == pid:
            p.update(cambios)
    guardar_json(DATA / "facebook" / "paginas.json", d)


# ---------- estudiar las páginas de referencia ----------
RECETA = """Eres experto en páginas virales de Facebook de imágenes (memes, frases, datos curiosos, preguntas, listas).
Página nuestra: «{nombre}». Tema: {tema}. Idioma: {idioma}.
Páginas famosas de referencia del dueño: {refs}
{ejemplos}
Investiga (con la búsqueda de Google) qué publican esas páginas y por qué tienen tanto alcance: tipos de post, cómo son las imágenes,
qué texto llevan, qué tono, qué pie de foto, cuántos posts al día. Si te paso ejemplos (imágenes), míralos con detalle: tipografía,
colores, dónde va el texto, si llevan logo o marca de agua.
Responde SOLO JSON:
{{"resumen":"qué hacen y por qué funciona (2-3 frases)","tipos":[{{"tipo":"nombre corto (ej. dato curioso, pregunta al público, frase, meme, lista, antes/después)",
"como":"cómo es exactamente","peso":1-10,"ejemplo_texto":"un ejemplo NUEVO en {idioma} (no copiado)"}}],
"diseno":{{"plantillas":["de estas: sobre|franja|frase|dato|meme, en orden de preferencia"],"color_texto":"#hex","color_fondo":"#hex","color_acento":"#hex",
"fuente":"Anton|Archivo Black|Bebas Neue|Poppins ExtraBold|Lilita One|Luckiest Guy|Permanent Marker","mayusculas":true,
"estilo_imagen":"cómo son las fotos/ilustraciones (en inglés, para pedirlas a la IA)"}},
"tono":"","largo_texto":"cuántas palabras lleva el texto de la imagen","pie":"cómo escriben el pie de foto (pregunta, CTA, emojis)",
"hashtags":["#..."],"evitar":["lo que NO funciona o está prohibido (spam, clickbait engañoso, contenido ajeno)"]}}"""


def _ejemplos_drive(url, carpeta):
    try:
        import gdown
        carpeta.mkdir(parents=True, exist_ok=True)
        gdown.download_folder(url=url, output=str(carpeta), quiet=True, use_cookies=False)
    except Exception as e:
        log("No pude bajar los ejemplos de Drive:", str(e)[:150])
        return []
    imgs = [f for f in carpeta.rglob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")][:10]
    out = []
    for f in imgs:
        im = Image.open(f).convert("RGB")
        im.thumbnail((900, 900))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=82)
        out.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
    return out


def estudiar(pag):
    refs = ", ".join(pag.get("referencias") or []) or "(ninguna: usa las páginas más famosas de este tema)"
    imgs = _ejemplos_drive(pag["ejemplos"], TMP / f"ej-{pag['id']}") if pag.get("ejemplos") else []
    texto = RECETA.format(nombre=pag["nombre"], tema=pag.get("tema", ""), idioma=pag.get("idioma", "es"), refs=refs,
                          ejemplos=f"Te paso {len(imgs)} posts de ejemplo de esas páginas (capturas)." if imgs else "")
    receta = gemini.generar([{"text": texto}, *imgs] if imgs else texto, json_mode=True, buscar=True, temperatura=0.4)
    if not isinstance(receta, dict) or not receta.get("tipos"):
        raise RuntimeError("La IA no pudo sacar el estilo de esas páginas")
    receta["fecha"] = datetime.date.today().isoformat()
    receta["con_ejemplos"] = len(imgs)
    d = cargar(pag["id"])
    d["receta"] = receta
    guardar_json(ruta(pag["id"]), d)
    log(f"📘 Receta de «{pag['nombre']}»: {receta.get('resumen', '')[:160]}")
    return receta


# ---------- generar posts ----------
POSTS = """Eres el community manager de la página de Facebook «{nombre}» (tema: {tema}). Idioma: {idioma}.
Receta sacada de páginas famosas de referencia (cópiala en FORMATO, nunca copies sus textos):
{receta}
{aprendido}
No repitas estos textos ya publicados: {previos}
Crea {n} posts NUEVOS de imagen para hoy, variados según el peso de cada tipo. Datos reales y verificables (nada inventado ni engañoso).
Responde SOLO JSON: {{"posts":[{{"tipo":"","plantilla":"sobre|franja|frase|dato|meme","titulo":"encabezado corto opcional (ej. ¿SABÍAS QUE…?)",
"texto":"texto que va EN la imagen, corto y potente","arriba":"solo para meme: texto de arriba","abajo":"solo para meme: texto de abajo",
"pie":"pie de foto del post (1-3 líneas + pregunta o llamado a comentar + 2-4 hashtags)",
"imagen":"descripción EN INGLÉS de la imagen de fondo (foto realista o ilustración), sin texto","busqueda":"2-4 palabras en inglés para buscar una foto real"}}]}}"""


def _aprendido(d):
    pub = [p for p in d["posts"] if p.get("stats")]
    if len(pub) < 6:
        return ""
    por = {}
    for p in pub:
        s = p["stats"]
        por.setdefault(p.get("tipo", "?"), []).append(s.get("reacciones", 0) + 2 * s.get("comentarios", 0) + 3 * s.get("compartidos", 0))
    rank = sorted(((t, sum(v) / len(v), len(v)) for t, v in por.items()), key=lambda x: -x[1])
    mejores = sorted(pub, key=lambda p: -(p["stats"].get("reacciones", 0) + 3 * p["stats"].get("compartidos", 0)))[:5]
    return ("RESULTADOS REALES de la página (haz más de lo que funciona, menos de lo que no):\n"
            + "\n".join(f"- {t}: {m:.0f} interacciones promedio ({n} posts)" for t, m, n in rank)
            + "\nLos mejores posts: " + json.dumps([p.get("texto") for p in mejores], ensure_ascii=False))


def _fuente(nombre, tam):
    archivo = {"Anton": "Anton-Regular.ttf", "Archivo Black": "ArchivoBlack-Regular.ttf", "Bebas Neue": "BebasNeue-Regular.ttf",
               "Poppins ExtraBold": "Poppins-ExtraBold.ttf", "Lilita One": "LilitaOne-Regular.ttf", "Luckiest Guy": "LuckiestGuy-Regular.ttf",
               "Permanent Marker": "PermanentMarker-Regular.ttf"}.get(nombre, "Poppins-ExtraBold.ttf")
    try:
        return ImageFont.truetype(str(FUENTES / archivo), tam)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", tam)


def _hex(c, defecto):
    c = str(c or "")
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else defecto


def _encajar(d, texto, fuente_nombre, caja_w, caja_h, max_tam=110, min_tam=34):
    """Devuelve (fuente, líneas) con el tamaño más grande que cabe en la caja."""
    for tam in range(max_tam, min_tam - 1, -4):
        f = _fuente(fuente_nombre, tam)
        prom = max(1, f.getlength("abcdefghijklmnopqrstuvwxyz") / 26)
        ancho_chars = max(6, int(caja_w / prom))
        lineas = [l for par in str(texto).split("\n") for l in (textwrap.wrap(par, ancho_chars) or [""])]
        alto = len(lineas) * tam * 1.18
        if alto <= caja_h and all(f.getlength(l) <= caja_w for l in lineas):
            return f, lineas
    f = _fuente(fuente_nombre, min_tam)
    return f, [l for par in str(texto).split("\n") for l in (textwrap.wrap(par, max(6, int(caja_w / max(1, f.getlength("abcdefghij") / 10)))) or [""])]


def _escribir(d, f, lineas, cx, y0, color, borde=None, sombra=False, alinear="c"):
    tam = f.size
    for k, l in enumerate(lineas):
        w = f.getlength(l)
        x = cx - w / 2 if alinear == "c" else cx
        y = y0 + k * tam * 1.18
        if sombra:
            d.text((x + 4, y + 5), l, font=f, fill=(0, 0, 0, 170))
        d.text((x, y), l, font=f, fill=color, stroke_width=(max(2, tam // 14) if borde else 0), stroke_fill=borde)


def _alto(f, lineas):
    return len(lineas) * f.size * 1.18


def _cf(prompt, destino, semilla):
    cuenta, token = os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip()
    if not cuenta or not token:
        return None
    try:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{cuenta}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                          headers={"Authorization": f"Bearer {token}"}, timeout=120,
                          json={"prompt": prompt[:1800] + f", no text, no letters, no watermark, variation {semilla % 997}", "steps": 6})
        if r.status_code != 200:
            log("Cloudflare:", r.status_code, r.text[:120])
            return None
        img = r.json().get("result", {}).get("image")
        if not img:
            return None
        Path(destino).write_bytes(base64.b64decode(img))
        return destino
    except Exception as e:
        log("Cloudflare falló:", str(e)[:120])
        return None


def _fondo(post, receta, modo, destino, semilla):
    from . import visuales
    estilo = ((receta.get("diseno") or {}).get("estilo_imagen") or "").strip()
    usar_ia = modo == "ia" or (modo == "mixto" and semilla % 3 != 0)  # la IA dibuja justo lo que dice el texto; Pexels a veces no pega
    orden = ["ia", "foto"] if usar_ia else ["foto", "ia"]
    for o in orden:
        if o == "ia" and _cf(f"{post.get('imagen', '')}. {estilo}", destino, semilla):
            return "IA"
        if o == "foto":
            try:
                if visuales.pexels_foto(post.get("busqueda") or post.get("imagen", "")[:40], destino):
                    return "Pexels"
            except Exception as e:
                log("Pexels falló:", str(e)[:100])
    return None


def componer(post, receta, marca, destino, fondo_ruta):
    dis = receta.get("diseno") or {}
    fuente = dis.get("fuente") or "Anton"
    c_txt, c_fondo, c_acento = _hex(dis.get("color_texto"), "#FFFFFF"), _hex(dis.get("color_fondo"), "#111111"), _hex(dis.get("color_acento"), "#FFD400")
    may = dis.get("mayusculas", True)
    T = lambda s: (s or "").upper() if may else (s or "")
    pl = post.get("plantilla") if post.get("plantilla") in PLANTILLAS else "sobre"
    lienzo = Image.new("RGB", (ANCHO, ALTO), c_fondo)
    foto = Image.open(fondo_ruta).convert("RGB") if fondo_ruta else Image.new("RGB", (ANCHO, ALTO), c_fondo)
    d = ImageDraw.Draw(lienzo, "RGBA")
    m = 70
    if pl == "franja":  # franja blanca arriba con el texto (estilo tuit/meme moderno), foto abajo
        f, ls = _encajar(d, post.get("texto", ""), "Poppins ExtraBold" if fuente in ("Anton", "Bebas Neue") else fuente, ANCHO - 2 * m, 420, 72, 34)
        alto_franja = int(_alto(f, ls) + 2 * m)
        d.rectangle([0, 0, ANCHO, alto_franja], fill="#FFFFFF")
        _escribir(d, f, ls, m, m, "#111111", alinear="l")
        lienzo.paste(ImageOps.fit(foto, (ANCHO, ALTO - alto_franja)), (0, alto_franja))
    elif pl == "dato":  # foto arriba, panel de color abajo con encabezado + texto
        alto_foto = int(ALTO * 0.56)
        lienzo.paste(ImageOps.fit(foto, (ANCHO, alto_foto)), (0, 0))
        d.rectangle([0, alto_foto, ANCHO, ALTO], fill=c_fondo)
        y = alto_foto + 50
        if post.get("titulo"):
            ft = _fuente(fuente, 64)
            _escribir(d, ft, [T(post["titulo"])], ANCHO / 2, y, c_acento)
            y += 100
        f, ls = _encajar(d, post.get("texto", ""), "Poppins ExtraBold" if fuente in ("Anton", "Bebas Neue") else fuente, ANCHO - 2 * m, ALTO - y - 110, 64, 30)
        _escribir(d, f, ls, ANCHO / 2, y, c_txt)
    elif pl == "frase":  # foto desenfocada y oscura, frase grande al centro
        lienzo.paste(ImageOps.fit(foto, (ANCHO, ALTO)).filter(ImageFilter.GaussianBlur(6)), (0, 0))
        d.rectangle([0, 0, ANCHO, ALTO], fill=(0, 0, 0, 140))
        f, ls = _encajar(d, "“" + post.get("texto", "").strip("“”\"") + "”", fuente, ANCHO - 2 * m, ALTO * 0.6, 100, 40)
        _escribir(d, f, [T(x) for x in ls], ANCHO / 2, (ALTO - _alto(f, ls)) / 2, c_txt, sombra=True)
        d.rectangle([ANCHO / 2 - 60, (ALTO + _alto(f, ls)) / 2 + 30, ANCHO / 2 + 60, (ALTO + _alto(f, ls)) / 2 + 38], fill=c_acento)
    elif pl == "meme":  # texto arriba y abajo con borde negro
        lienzo.paste(ImageOps.fit(foto, (ANCHO, ALTO)), (0, 0))
        for txt, arriba in ((post.get("arriba") or post.get("texto", ""), True), (post.get("abajo") or "", False)):
            if not txt:
                continue
            f, ls = _encajar(d, T(txt), "Anton", ANCHO - 2 * m, 330, 110, 44)
            y = 50 if arriba else ALTO - 70 - _alto(f, ls)
            _escribir(d, f, ls, ANCHO / 2, y, "#FFFFFF", borde="#000000")
    else:  # "sobre": foto completa, degradado abajo, texto grande
        lienzo.paste(ImageOps.fit(foto, (ANCHO, ALTO)), (0, 0))
        grad = Image.new("L", (1, ALTO))
        for y in range(ALTO):
            grad.putpixel((0, y), int(235 * max(0, (y - ALTO * 0.35) / (ALTO * 0.65)) ** 1.2))
        negro = Image.new("RGB", (ANCHO, ALTO), "#000000")
        lienzo = Image.composite(negro, lienzo, grad.resize((ANCHO, ALTO)))
        d = ImageDraw.Draw(lienzo, "RGBA")
        f, ls = _encajar(d, T(post.get("texto", "")), fuente, ANCHO - 2 * m, ALTO * 0.38, 110, 40)
        y = ALTO - 130 - _alto(f, ls)
        if post.get("titulo"):
            ft = _fuente(fuente, 52)
            _escribir(d, ft, [T(post["titulo"])], ANCHO / 2, y - 80, c_acento)
        _escribir(d, f, ls, ANCHO / 2, y, c_txt, sombra=True)
    if marca:  # marca de agua discreta
        fm = _fuente("Poppins ExtraBold", 30)
        w = fm.getlength(marca)
        d = ImageDraw.Draw(lienzo, "RGBA")
        d.text((ANCHO - w - 34, ALTO - 58), marca, font=fm, fill=(255, 255, 255, 190), stroke_width=2, stroke_fill=(0, 0, 0, 160))
    lienzo.save(destino, "JPEG", quality=90)
    return destino


def _subir(pid, archivos):
    tag = f"fb-{pid}-{datetime.date.today().strftime('%Y%m')}"
    if not os.environ.get("GITHUB_ACTIONS"):
        dest = RAIZ / "salidas" / tag
        dest.mkdir(parents=True, exist_ok=True)
        for a in archivos:
            shutil.copy(a, dest)
        return {a.name: str(dest / a.name) for a in archivos}
    if subprocess.run(["gh", "release", "view", tag, "--repo", REPO], capture_output=True).returncode != 0:
        subprocess.run(["gh", "release", "create", tag, "--repo", REPO, "--title", f"Facebook · {pid} · {tag[-6:]}",
                        "--notes", "Imágenes de los posts de Facebook.", "--prerelease"], check=True, capture_output=True)
    for i in range(0, len(archivos), 20):
        subprocess.run(["gh", "release", "upload", tag, *map(str, archivos[i:i + 20]), "--clobber", "--repo", REPO], check=True, capture_output=True)
    return {a.name: f"https://github.com/{REPO}/releases/download/{tag}/{a.name}" for a in archivos}


def generar(pag, n=None):
    """Hace los posts del día (imagen + pie) y los deja en la página como borradores o programados."""
    n = max(1, min(int(n or pag.get("por_dia") or 10), 40))
    d = cargar(pag["id"])
    receta = d.get("receta") or {}
    if not receta or (datetime.date.today() - datetime.date.fromisoformat(receta.get("fecha", "2000-01-01"))).days > 14:
        receta = estudiar(pag)
        d = cargar(pag["id"])
    previos = [p.get("texto", "")[:80] for p in d["posts"][-120:]]
    ideas = []
    for lote in range(0, n, 15):  # en lotes para que la IA no se canse ni repita
        k = min(15, n - lote)
        r = gemini.generar(POSTS.format(nombre=pag["nombre"], tema=pag.get("tema", ""), idioma=pag.get("idioma", "es"),
                                        receta=json.dumps({x: receta.get(x) for x in ("resumen", "tipos", "tono", "largo_texto", "pie", "hashtags", "evitar")}, ensure_ascii=False),
                                        aprendido=_aprendido(d), previos=json.dumps(previos + [i.get("texto", "")[:80] for i in ideas], ensure_ascii=False)[:6000], n=k),
                           json_mode=True, temperatura=1.0)
        ideas += (r.get("posts") if isinstance(r, dict) else r) or []
    pref = [p for p in ((receta.get("diseno") or {}).get("plantillas") or []) if p in PLANTILLAS] or list(PLANTILLAS)
    TMP.mkdir(parents=True, exist_ok=True)
    nuevos, archivos = [], []
    marca = pag.get("marca") or pag.get("nombre_fb") or pag["nombre"]
    for k, p in enumerate(ideas[:n]):
        if not isinstance(p, dict) or not (p.get("texto") or p.get("arriba")):
            continue
        if p.get("plantilla") not in PLANTILLAS:
            p["plantilla"] = pref[k % len(pref)]
        pid = f"{datetime.date.today().strftime('%y%m%d')}-{uuid.uuid4().hex[:6]}"
        fondo = TMP / f"{pid}-fondo.jpg"
        fuente = _fondo(p, receta, pag.get("imagenes", "mixto"), fondo, random.randint(1, 10**6))
        archivo = TMP / f"{pid}.jpg"
        try:
            componer(p, receta, marca, archivo, fondo if fuente else None)
        except Exception as e:
            log("No pude diseñar el post:", str(e)[:150])
            continue
        archivos.append(archivo)
        nuevos.append({"id": pid, "fecha": datetime.datetime.now(COL).isoformat(timespec="minutes"), "estado": "borrador", "credito": fuente or "",
                       **{x: p.get(x, "") for x in ("tipo", "plantilla", "titulo", "texto", "arriba", "abajo", "pie")}})
        log(f"🖼 {k + 1}/{n} {p.get('tipo', '')}: {(p.get('texto') or p.get('arriba', ''))[:70]}")
    urls = _subir(pag["id"], archivos)
    for p in nuevos:
        p["imagen"] = urls.get(f"{p['id']}.jpg", "")
    d = cargar(pag["id"])
    d["posts"] += nuevos
    d["posts"] = d["posts"][-600:]
    guardar_json(ruta(pag["id"]), d)
    if pag.get("publicar") == "auto" and _conectado(pag):
        programar(pag, [p["id"] for p in nuevos])
    return nuevos


# ---------- publicar en Facebook ----------
def _clave(pag):
    return "fbp-" + pag["id"]


def _conectado(pag):
    from . import meta
    return meta.conectado({"id": _clave(pag)})


def _horas(pag, n):
    """n horas repartidas en la ventana de publicación, desde dentro de 15 min (si ya casi no queda día, mañana)."""
    ini = [int(x) for x in (pag.get("hora_inicio") or "06:00").split(":")]
    fin = [int(x) for x in (pag.get("hora_fin") or "23:00").split(":")]
    ahora = datetime.datetime.now(COL)
    a = ahora.replace(hour=ini[0], minute=ini[1], second=0, microsecond=0)
    b = ahora.replace(hour=fin[0], minute=fin[1], second=0, microsecond=0)
    a = max(a, ahora + datetime.timedelta(minutes=15))
    if (b - a).total_seconds() < 3 * 3600:
        a = (ahora + datetime.timedelta(days=1)).replace(hour=ini[0], minute=ini[1], second=0, microsecond=0)
        b = (ahora + datetime.timedelta(days=1)).replace(hour=fin[0], minute=fin[1], second=0, microsecond=0)
    pesos = pesos_horas(pag)
    if not pesos:  # sin datos todavía: parejo durante el día
        paso = (b - a) / max(1, n)
        return [a + paso * k + datetime.timedelta(minutes=random.randint(0, max(1, int(paso.total_seconds() / 60 / 3)))) for k in range(n)]
    # con datos: más posts en las horas que más interacción dan, sin dejar ninguna hora vacía (sigue probando)
    minutos = int((b - a).total_seconds() // 60)
    acum, total = [], 0.0
    for m in range(minutos):
        total += pesos.get((a + datetime.timedelta(minutes=m)).hour, 1.0)
        acum.append(total)
    horas, j = [], 0
    for k in range(n):
        meta_k = total * (k + 0.5) / n
        while j < minutos - 1 and acum[j] < meta_k:
            j += 1
        horas.append(a + datetime.timedelta(minutes=j))
    # dos posts nunca a menos de 8 minutos
    for k in range(1, len(horas)):
        if (horas[k] - horas[k - 1]).total_seconds() < 480:
            horas[k] = horas[k - 1] + datetime.timedelta(minutes=8)
    return horas


def pesos_horas(pag, minimo=20):
    """Cuánto rinde cada hora del día (1 = normal). Sale de las interacciones reales de la página."""
    d = cargar(pag["id"])
    por_hora, todos = {}, []
    for p in d["posts"]:
        fb, st = p.get("fb") or {}, p.get("stats")
        if not st or not fb.get("publica"):
            continue
        v = st.get("reacciones", 0) + 2 * st.get("comentarios", 0) + 3 * st.get("compartidos", 0)
        por_hora.setdefault(datetime.datetime.fromisoformat(fb["publica"]).hour, []).append(v)
        todos.append(v)
    if len(todos) < minimo:
        return {}
    media = max(0.5, sum(todos) / len(todos))
    # con pocos datos en una hora, se acerca a 1 (no se confía en 1-2 posts)
    return {h: max(0.35, min(2.5, 1 + (sum(v) / len(v) / media - 1) * len(v) / (len(v) + 3))) for h, v in por_hora.items()}


def programar(pag, ids=None):
    """Deja los borradores programados en la página (Facebook los publica solo a su hora)."""
    from . import meta
    datos = meta._datos(_clave(pag))
    if not datos:
        raise RuntimeError("La página no está conectada a Facebook todavía")
    d = cargar(pag["id"])
    pend = [p for p in d["posts"] if p.get("estado") in ("borrador", "error") and (ids is None or p["id"] in ids) and p.get("imagen")]
    if not pend:
        log("No hay borradores para programar")
        return 0
    horas = _horas(pag, len(pend))
    hechos = 0
    for p, h in zip(pend, horas):
        try:
            r = meta._ok(requests.post(f"{meta.G}/{datos['pagina_id']}/photos", timeout=90, data={
                "url": p["imagen"], "caption": p.get("pie", ""), "published": "false", "unpublished_content_type": "SCHEDULED",
                "scheduled_publish_time": int(h.timestamp()), "access_token": datos["token"]}), "el post de Facebook")
            p.update(estado="programado", fb={"id": r.get("post_id") or r.get("id"), "foto": r.get("id"), "publica": h.isoformat(timespec="minutes")})
            p.pop("error", None)
            hechos += 1
        except Exception as e:
            p.update(estado="error", error=str(e)[:200])
            log("⚠", str(e)[:200])
            if "permission" in str(e).lower() or "token" in str(e).lower():
                break
    guardar_json(ruta(pag["id"]), d)
    log(f"📘 {hechos} posts programados en «{datos.get('pagina')}»")
    return hechos


def metricas(pag):
    """Reacciones, comentarios y compartidos de lo ya publicado (para aprender)."""
    from . import meta
    datos = meta._datos(_clave(pag)) if _conectado(pag) else None
    if not datos:
        return 0
    d = cargar(pag["id"])
    ahora = datetime.datetime.now(COL)
    n = 0
    for p in d["posts"]:
        fb = p.get("fb") or {}
        if not fb.get("id") or not fb.get("publica") or datetime.datetime.fromisoformat(fb["publica"]) > ahora:
            continue
        if (ahora - datetime.datetime.fromisoformat(fb["publica"])).days > 10 and p.get("stats"):
            continue
        try:
            base = "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)"
            r = requests.get(f"{meta.G}/{fb['id']}", timeout=30, params={"access_token": datos["token"], "fields": base + ",shares,permalink_url"}).json()
            if "error" in r:  # programados como foto: el id es de la foto (sin «shares»); se pide lo que la foto sí tiene
                r = requests.get(f"{meta.G}/{fb['id']}", timeout=30, params={"access_token": datos["token"], "fields": base + ",link"}).json()
                if "error" in r:
                    if not n:
                        log("Sin reacciones de", pag.get("nombre"), str(r["error"].get("message"))[:160])
                    p["estado"] = "publicado"  # la hora ya pasó: Facebook lo publicó aunque no deje leer sus reacciones
                    continue
                r["permalink_url"] = r.get("link")
            p["estado"] = "publicado"
            p["stats"] = {"reacciones": (r.get("reactions") or {}).get("summary", {}).get("total_count", 0),
                          "comentarios": (r.get("comments") or {}).get("summary", {}).get("total_count", 0),
                          "compartidos": (r.get("shares") or {}).get("count", 0)}
            if r.get("permalink_url"):
                fb["url"] = r["permalink_url"]
            n += 1
        except Exception as e:
            log("Sin datos de", fb.get("id"), str(e)[:80])
    guardar_json(ruta(pag["id"]), d)
    if n:  # horas que más rinden, para mostrarlas en el panel
        d["horas"] = {str(h): round(w, 2) for h, w in sorted(pesos_horas(pag).items())}
        guardar_json(ruta(pag["id"]), d)
    return n


def diario(estado):
    """Lo llama la producción diaria: métricas + posts del día de cada página automática (una vez al día)."""
    hoy = datetime.datetime.now(COL).date().isoformat()
    hechos = 0
    for pag in paginas():
        if not pag.get("auto") or (estado.get("facebook") or {}).get(pag["id"]) == hoy:
            continue
        try:
            metricas(pag)
            hechos += len(generar(pag))
        except Exception as e:
            log("⚠ Facebook", pag.get("nombre"), str(e)[:200])
        if int(pag.get("reels_por_dia") or 0) > 0:  # Reels sin voz (recetas/tips con video real)
            try:
                from . import fb_reels
                fb_reels.revisar(pag)  # marca como publicados los de ayer
                hechos += len(fb_reels.generar(pag))
            except Exception as e:
                log("⚠ Reels de Facebook", pag.get("nombre"), str(e)[:200])
        estado.setdefault("facebook", {})[pag["id"]] = hoy
    return hechos
