"""Estilo «gameplay + gráficos» (tipo canales de crecimiento en YouTube): voz en off sobre gameplay libre de derechos,
con tarjetas animadas encima (títulos con palabras resaltadas, contadores, gráficas tipo analytics, listas, comparaciones,
emojis 3D) y una mascota propia que flota en la esquina. Cada escena sale como un mp4 que el motor monta normal."""
import json, math, os, random, re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from . import gemini, visuales
from .util import log, W, H, FPS, FUENTES, HORIZONTAL, DATA, leer_json

ESC = (W / 1920) * 1.3 if HORIZONTAL else W / 1080  # escala de dibujo (en 16:9 las tarjetas van más grandes)
ARCH = {"Anton": "Anton-Regular.ttf", "Archivo Black": "ArchivoBlack-Regular.ttf", "Montserrat Black": "ArchivoBlack-Regular.ttf", "Bebas Neue": "BebasNeue-Regular.ttf",
        "Poppins ExtraBold": "Poppins-ExtraBold.ttf", "Luckiest Guy": "LuckiestGuy-Regular.ttf"}
TIPOS = ("titulo", "contador", "grafica", "lista", "comparacion", "pasos", "emoji", "imagen", "nada")
POSES = ("hablando", "explicando", "senalando", "pensando", "sorprendido", "celebrando", "negando")
RECURSOS = "https://github.com/talentohumanocnyt-svg/claude/releases/download/recursos"
FONDOS = ["video game gameplay screen", "first person parkour", "racing video game", "neon tunnel loop", "satisfying kinetic", "abstract technology loop"]

PROMPT = """Eres motion designer de un canal de YouTube de alta retención (voz en off sobre gameplay, con tarjetas animadas encima).
Video: «{titulo}». Estilo de edición a imitar: {estilo}
Para CADA escena elige UN gráfico que refuerce lo que se dice (o "nada" en ~20 % de las escenas para respirar). Tipos:
- titulo: frase de 2-7 palabras; pon entre *asteriscos* la palabra a resaltar.
- contador: SOLO si la narración dice un número: {{"valor":12000,"desde":0,"prefijo":"","sufijo":" vistas","etiqueta":"texto corto","subida":"+340%" o ""}}
- grafica: tarjeta tipo analytics con línea que sube (o baja): {{"etiqueta":"Vistas","valor":"1,2 M","tendencia":"sube|baja|explota"}}
- lista: 2-4 puntos cortos {{"titulo":"","items":["",""]}}
- comparacion: {{"mal":"lo que NO hacer","bien":"lo que sí"}}
- pasos: {{"numero":2,"total":5,"titulo":"nombre del paso"}}
- emoji: {{"emoji":"uno de: {emojis}","texto":"2-4 palabras"}}
- imagen: una foto real de lo que se nombra (un celular, una persona editando, dinero, una miniatura…): {{"busqueda":"2-4 palabras EN INGLÉS para buscar la foto","texto":"etiqueta de 1-3 palabras o vacío"}}. Úsala en ~1 de cada 4 escenas.
NUNCA inventes cifras que la narración no dice. Textos en el idioma del video, cortos y potentes.
Si la escena dura más de 5 s, añade "extra": un segundo gráfico (mismo formato) que aparece a la mitad, para que la pantalla cambie cada 2-4 s.
Además "reaccion": un emoji de la lista para el personaje cuando la escena sorprende (o "" casi siempre).
Y "pose": lo que hace el personaje del canal mientras se dice esa frase: hablando | explicando | senalando (señala el gráfico) | pensando (pregunta, duda) | sorprendido (dato fuerte) | celebrando (logro, resultado bueno) | negando (error, lo que NO hay que hacer). Varía: no repitas la misma más de 2 veces seguidas.
Escenas: {escenas}
Responde SOLO JSON: {{"escenas":[{{"tipo":"...","texto":"(para titulo)","datos":{{...}},"reaccion":"","pose":"hablando","extra":{{"tipo":"...","texto":"","datos":{{}}}}}}]}} con EXACTAMENTE {n} escenas (el "extra" es opcional)."""

EMOJIS = ["Exploding head", "Thinking face", "Fire", "Rocket", "Money bag", "Chart increasing", "Chart decreasing", "Eyes", "Check mark button",
          "Cross mark button", "Trophy", "Light bulb", "Warning", "Hundred points", "Party popper", "Bar chart", "Face with open eyes and hand over mouth"]


def _f(nombre, tam):
    try:
        return ImageFont.truetype(str(FUENTES / ARCH.get(nombre, "ArchivoBlack-Regular.ttf")), int(tam))
    except OSError:
        return ImageFont.truetype(str(FUENTES / "Poppins-ExtraBold.ttf"), int(tam))


def _hex(c, d):
    c = str(c or "")
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else d


def _rgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _back(x):
    x = max(0.0, min(1.0, x))
    c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


class Estilo:
    def __init__(self, receta):
        t = (receta or {}).get("texto") or {}
        self.fuente = t.get("fuente") or "Archivo Black"
        self.color = _hex(t.get("color"), "#FFFFFF")
        self.acento = _hex(t.get("acento"), "#FFE600")
        self.verde, self.rojo = "#2BD96B", "#FF4D5E"
        self.tarjeta = (16, 18, 26, 236)


def _sombra(capa, radio=18, alfa=150):
    s = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    s.putalpha(capa.getchannel("A").point(lambda a: min(alfa, a)))
    s = s.filter(ImageFilter.GaussianBlur(radio))
    base = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    base.alpha_composite(s, (0, int(10 * ESC)))
    base.alpha_composite(capa)
    return base


def _tarjeta(w, h, est, borde=None):
    c = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=int(28 * ESC), fill=est.tarjeta, outline=borde or (255, 255, 255, 38), width=int(3 * ESC))
    return c


def _texto_resaltado(d, xy_centro, texto, fuente, est, max_w):
    """Texto centrado en varias líneas; lo que va entre *asteriscos* sale con el color de acento."""
    palabras = []
    for parte in re.split(r"(\*[^*]+\*)", texto):
        if not parte:
            continue
        acento = parte.startswith("*")
        palabras += [(w, acento) for w in parte.strip("*").split()]
    lineas, act = [], []
    for w, a in palabras:
        prueba = " ".join(x for x, _ in act + [(w, a)])
        if act and fuente.getlength(prueba) > max_w:
            lineas.append(act); act = []
        act.append((w, a))
    if act:
        lineas.append(act)
    alto_l = fuente.size * 1.12
    y = xy_centro[1] - alto_l * len(lineas) / 2
    for ln in lineas:
        ancho = fuente.getlength(" ".join(w for w, _ in ln))
        x = xy_centro[0] - ancho / 2
        for w, a in ln:
            d.text((x, y), w, font=fuente, fill=est.acento if a else est.color, stroke_width=max(3, int(fuente.size / 14)), stroke_fill=(0, 0, 0, 255))
            x += fuente.getlength(w + " ")
        y += alto_l
    return len(lineas) * alto_l


def _cabe(texto, nombre, tam, max_w, minimo=0.45):
    """Fuente al tamaño más grande (desde `tam`) con la que el texto cabe en max_w."""
    t = tam
    f = _f(nombre, t)
    while f.getlength(texto) > max_w and t > tam * minimo:
        t *= 0.92
        f = _f(nombre, t)
    return f


def _check(d, x, y, lado, col, bien=True):
    w = max(4, int(lado / 7))
    if bien:
        d.line([(x, y + lado * 0.55), (x + lado * 0.38, y + lado * 0.9), (x + lado, y + lado * 0.12)], fill=col, width=w, joint="curve")
    else:
        d.line([(x, y), (x + lado, y + lado)], fill=col, width=w)
        d.line([(x + lado, y), (x, y + lado)], fill=col, width=w)


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f} M".replace(".0 ", " ").replace(".", ",")
    if v >= 10_000:
        return f"{v / 1000:.0f} mil"
    return f"{int(v):,}".replace(",", ".")


def _cuadro(g, est, t, emoji_img):
    """Dibuja el gráfico `g` en el instante t (s desde que aparece). Devuelve una imagen RGBA del tamaño del video."""
    lienzo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tipo, dt = g.get("tipo"), g.get("datos") or {}
    cx, cy = (W * 0.40, H * 0.42) if HORIZONTAL else (W / 2, H * 0.38)  # en vertical deja abajo sitio para la palabra clave y el personaje
    ancho_max = W * (0.62 if HORIZONTAL else 0.86)
    if tipo == "imagen":
        card = g.get("_card")
        if card is None:
            return lienzo
        _pegar(lienzo, card, cx, cy, t)
        if dt.get("texto") and t > 0.25:
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            _texto_resaltado(ImageDraw.Draw(capa), (cx, cy + card.height / 2 + 40 * ESC), "*" + str(dt["texto"]).strip("*") + "*", _f(est.fuente, 70 * ESC), est, ancho_max)
            lienzo.alpha_composite(_sombra(capa))
        return lienzo
    if tipo == "titulo":
        capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _texto_resaltado(ImageDraw.Draw(capa), (cx, cy), str(g.get("texto") or ""), _f(est.fuente, 96 * ESC), est, ancho_max)
        s = 0.55 + 0.45 * _back(t / 0.32)
        capa = _sombra(capa)
        if s != 1:
            cw, ch = int(W * s), int(H * s)
            capa = capa.resize((max(1, cw), max(1, ch)), Image.LANCZOS)
            lienzo.alpha_composite(capa, (int((W - cw) / 2), int((H - ch) / 2 + (1 - s) * (cy - H / 2))))
            return lienzo
        lienzo.alpha_composite(capa)
        return lienzo
    if tipo == "contador":
        tw, th = 760 * ESC, 370 * ESC
        card = _tarjeta(tw, th, est)
        d = ImageDraw.Draw(card)
        try:
            meta = float(str(dt.get("valor", 0)).replace(",", "").replace(".", "") if isinstance(dt.get("valor"), str) else dt.get("valor", 0))
        except ValueError:
            meta = 0
        desde = float(dt.get("desde") or 0)
        v = desde + (meta - desde) * _ease(t / 0.9)
        d.text((40 * ESC, 34 * ESC), str(dt.get("etiqueta") or "")[:28], font=_cabe(str(dt.get("etiqueta") or "")[:28], "Poppins ExtraBold", 40 * ESC, tw - 80 * ESC), fill=(190, 196, 210, 255))
        cifra = f"{dt.get('prefijo', '')}{_num(v)}"
        suf = str(dt.get("sufijo") or "").strip()[:20]
        if 0 < len(suf) <= 3:  # «%», «K», «M»: van pegados al número
            cifra, suf = cifra + suf, ""
        fc = _cabe(cifra, est.fuente, 120 * ESC, tw - 80 * ESC, 0.4)
        d.text((40 * ESC, 88 * ESC), cifra, font=fc, fill=est.color)
        if suf:
            d.text((44 * ESC, 222 * ESC), suf, font=_cabe(suf, "Poppins ExtraBold", 44 * ESC, tw - 80 * ESC), fill=(230, 232, 240, 255))
        if dt.get("subida") and t > 0.6:
            yb = 292 * ESC
            d.polygon([(44 * ESC, yb + 40 * ESC), (66 * ESC, yb + 6 * ESC), (88 * ESC, yb + 40 * ESC)], fill=est.verde)
            d.text((100 * ESC, yb - 4 * ESC), str(dt["subida"])[:14], font=_f("Poppins ExtraBold", 44 * ESC), fill=est.verde)
        return _pegar(lienzo, card, cx, cy, t)
    if tipo == "grafica":
        tw, th = 900 * ESC, 520 * ESC
        card = _tarjeta(tw, th, est)
        d = ImageDraw.Draw(card)
        d.text((40 * ESC, 30 * ESC), str(dt.get("etiqueta") or "Vistas")[:24], font=_f("Poppins ExtraBold", 38 * ESC), fill=(190, 196, 210, 255))
        d.text((40 * ESC, 78 * ESC), str(dt.get("valor") or "")[:14], font=_f(est.fuente, 84 * ESC), fill=est.color)
        x0, x1, y0, y1 = 40 * ESC, tw - 40 * ESC, th - 50 * ESC, 210 * ESC
        for k in range(4):
            yy = y1 + (y0 - y1) * k / 3
            d.line([(x0, yy), (x1, yy)], fill=(255, 255, 255, 28), width=2)
        rnd = random.Random(len(str(dt)))
        tend = dt.get("tendencia", "sube")
        pts = []
        for k in range(24):
            u = k / 23
            base = (u ** 3 if tend == "explota" else (1 - u) if tend == "baja" else u ** 1.4)
            pts.append((x0 + (x1 - x0) * u, y0 - (y0 - y1) * max(0, min(1, base * 0.9 + rnd.uniform(-0.05, 0.05)))))
        hasta = max(2, int(len(pts) * _ease(t / 1.0)))
        col = est.rojo if tend == "baja" else est.verde
        area = Image.new("RGBA", card.size, (0, 0, 0, 0))
        ImageDraw.Draw(area).polygon(pts[:hasta] + [(pts[hasta - 1][0], y0), (x0, y0)], fill=_rgb(col, 60))
        card.alpha_composite(area)
        d.line(pts[:hasta], fill=col, width=int(7 * ESC), joint="curve")
        d.ellipse([pts[hasta - 1][0] - 10 * ESC, pts[hasta - 1][1] - 10 * ESC, pts[hasta - 1][0] + 10 * ESC, pts[hasta - 1][1] + 10 * ESC], fill=col)
        return _pegar(lienzo, card, cx, cy, t)
    if tipo == "lista":
        items = [str(x)[:40] for x in (dt.get("items") or [])][:4]
        tw, th = 880 * ESC, (150 + 92 * len(items)) * ESC
        card = _tarjeta(tw, th, est)
        d = ImageDraw.Draw(card)
        tl = str(dt.get("titulo") or "")[:40]
        d.text((40 * ESC, 32 * ESC), tl, font=_cabe(tl, est.fuente, 58 * ESC, tw - 80 * ESC), fill=est.acento)
        for k, it in enumerate(items):
            if t < 0.2 + k * 0.28:
                break
            y = (120 + 92 * k) * ESC
            d.ellipse([40 * ESC, y + 8 * ESC, 96 * ESC, y + 64 * ESC], fill=est.verde)
            d.text((56 * ESC, y + 10 * ESC), str(k + 1), font=_f("Poppins ExtraBold", 40 * ESC), fill=(10, 20, 10, 255))
            d.text((120 * ESC, y + 8 * ESC), it, font=_cabe(it, "Poppins ExtraBold", 46 * ESC, tw - 160 * ESC), fill=est.color)
        return _pegar(lienzo, card, cx, cy, t)
    if tipo == "comparacion":
        tw, th = (480 * ESC, 280 * ESC) if HORIZONTAL else (860 * ESC, 330 * ESC)
        for k, (txt, col, signo) in enumerate([(dt.get("mal", ""), est.rojo, False), (dt.get("bien", ""), est.verde, True)]):
            if t < k * 0.35:
                continue
            card = _tarjeta(tw, th, est, borde=_rgb(col, 230))
            d = ImageDraw.Draw(card)
            _check(d, 34 * ESC, 30 * ESC, 60 * ESC, col, signo)
            _texto_resaltado(d, (tw / 2, th * 0.62), str(txt)[:60], _f("Poppins ExtraBold", (44 if HORIZONTAL else 58) * ESC), est, tw - 60 * ESC)
            if HORIZONTAL:
                _pegar(lienzo, card, cx + (k - 0.5) * (tw + 50 * ESC), cy, t - k * 0.35)
            else:
                _pegar(lienzo, card, cx, cy + (k - 0.5) * (th + 40 * ESC), t - k * 0.35)
        return lienzo
    if tipo == "pasos":
        tw, th = 820 * ESC, 300 * ESC
        card = _tarjeta(tw, th, est, borde=_rgb(est.acento, 220))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle([40 * ESC, 34 * ESC, 300 * ESC, 104 * ESC], radius=int(18 * ESC), fill=est.acento)
        d.text((62 * ESC, 40 * ESC), f"PASO {dt.get('numero', 1)}" + (f"/{dt.get('total')}" if dt.get("total") else ""), font=_f("Poppins ExtraBold", 44 * ESC), fill=(15, 15, 15, 255))
        _texto_resaltado(d, (tw / 2, th * 0.66), str(dt.get("titulo") or g.get("texto") or "")[:44], _f(est.fuente, 64 * ESC), est, tw - 80 * ESC)
        return _pegar(lienzo, card, cx, cy, t)
    if tipo == "emoji" and emoji_img is not None:
        lado = int(300 * ESC * (0.4 + 0.6 * _back(t / 0.35)))
        e = emoji_img.resize((max(1, lado), max(1, lado)), Image.LANCZOS)
        lienzo.alpha_composite(e, (int(cx - lado / 2), int(cy - lado / 2 - 60 * ESC)))
        if dt.get("texto") and t > 0.2:
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            _texto_resaltado(ImageDraw.Draw(capa), (cx, cy + 170 * ESC), str(dt["texto"]), _f(est.fuente, 76 * ESC), est, ancho_max)
            lienzo.alpha_composite(_sombra(capa))
        return lienzo
    return lienzo


def _pegar(lienzo, card, cx, cy, t):
    s = 0.7 + 0.3 * _back(t / 0.3)
    card = _sombra(card.resize((max(1, int(card.width * s)), max(1, int(card.height * s))), Image.LANCZOS), radio=int(20 * ESC))
    lienzo.alpha_composite(card, (int(cx - card.width / 2), int(cy - card.height / 2)))
    return lienzo


def _emoji(nombre):
    from .animacion import resolver_icono, AQUI
    web = resolver_icono(nombre, "3d")
    if not web:
        return None
    try:
        return Image.open(AQUI / "cache" / Path(web).name).convert("RGBA")
    except Exception:
        return None


def _bajar(url, destino):
    import requests
    try:
        with requests.get(url, stream=True, timeout=120) as r:
            if r.status_code != 200:
                return None
            with open(destino, "wb") as f:
                for b in r.iter_content(1 << 20):
                    f.write(b)
        return destino if Path(destino).stat().st_size > 50_000 else None
    except Exception as e:
        log("No bajó", url, str(e)[:120])
        return None


def _render(pagina, spec, carpeta, w, h, escala="1", modo=""):
    from .animacion import _asegurar_navegador, AQUI
    _asegurar_navegador()
    ruta = Path(carpeta) / f"spec_{Path(pagina).stem}.json"
    ruta.write_text(json.dumps(spec), encoding="utf-8")
    args = ["node", str(AQUI / "render.js"), str(AQUI / pagina), str(ruta), str(carpeta), str(w), str(h), str(FPS), escala] + ([modo] if modo else [])
    r = subprocess.run(args, cwd=AQUI, capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        raise RuntimeError(f"{pagina} no se renderizó: " + (r.stderr or r.stdout)[-400:])


def _gameplay(carpeta):
    """Gameplay propio (parkour de bloques en primera persona, hecho por código: cero derechos de autor).
    Se renderiza una vez y queda guardado en el release «recursos»; aquí solo se baja."""
    orient = "h" if HORIZONTAL else "v"
    destino = Path(carpeta) / f"parkour_{orient}.mp4"
    if _bajar(f"{RECURSOS}/parkour_{orient}.mp4", destino):
        return destino
    log("🎮 Renderizando el gameplay propio (no estaba guardado)…")
    sub = Path(carpeta) / "parkour"
    sub.mkdir(exist_ok=True)
    _render("parkour.html", {"escenas": [{"dur": 120}], "semilla": 7 if orient == "v" else 11}, sub, W, H, "1.5")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(sub / "anim_000.mp4"), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destino)], check=True)
    if os.environ.get("GITHUB_ACTIONS"):  # lo guardo para las próximas corridas
        repo = os.environ.get("GITHUB_REPOSITORY", "talentohumanocnyt-svg/claude")
        if subprocess.run(["gh", "release", "view", "recursos", "--repo", repo], capture_output=True).returncode != 0:
            subprocess.run(["gh", "release", "create", "recursos", "--repo", repo, "--title", "Recursos de la fábrica", "--prerelease",
                            "--notes", "Recursos propios (gameplay hecho por código, sin derechos de terceros)."], capture_output=True)
        r = subprocess.run(["gh", "release", "upload", "recursos", str(destino), "--clobber", "--repo", repo], capture_output=True, text=True)
        log("🎮 Gameplay guardado para las próximas veces" if r.returncode == 0 else f"⚠ No guardé el gameplay: {r.stderr[-200:]}")
    return destino


def _fondo(carpeta, total, busquedas):
    """La pista de fondo: el gameplay propio en bucle (empieza en un punto al azar); si falla, loops de Pexels; si no, rejilla."""
    salida = carpeta / "devo_fondo.mp4"
    try:
        gp = _gameplay(carpeta)
        from .util import duracion
        largo = duracion(str(gp))
        ini = random.uniform(0, max(0.0, largo - 20))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-ss", f"{ini:.2f}", "-i", str(gp), "-t", f"{total + 2:.2f}", "-an",
                        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(salida)], check=True, capture_output=True)
        return salida, True
    except Exception as e:
        log("⚠ Sin gameplay propio:", str(e)[:200])
    clips, acum = [], 0.0
    for k, q in enumerate(busquedas * 2):
        if acum >= min(total, 240) and len(clips) >= 3:
            break
        v = visuales.pexels_video(q, carpeta / f"devo_bg_{k}.mp4", min_dur=8)
        if not v:
            continue
        norm = carpeta / f"devo_bgn_{k}.mp4"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", v["ruta"], "-t", "40", "-an", "-vf",
                            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(norm)], capture_output=True)
        if r.returncode == 0:
            clips.append(norm)
            acum += min(40, float(v.get("dur") or 10))
    if clips:
        lista = carpeta / "devo_bg.txt"
        lista.write_text("".join(f"file '{c}'\n" for c in clips))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", str(lista), "-t", f"{total + 2:.2f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-an", str(salida)], check=True)
        return salida, True
    # respaldo: rejilla oscura que se desplaza (como los fondos de los canales de tutoriales)
    paso = int(80 * ESC)
    img = Image.new("RGB", (W + paso, H + paso), (12, 14, 20))
    d = ImageDraw.Draw(img)
    for x in range(0, W + paso, paso):
        d.line([(x, 0), (x, H + paso)], fill=(46, 52, 70), width=2)
    for y in range(0, H + paso, paso):
        d.line([(0, y), (W + paso, y)], fill=(46, 52, 70), width=2)
    img.save(carpeta / "devo_rejilla.png")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(carpeta / "devo_rejilla.png"), "-t", f"{total + 2:.2f}", "-vf",
                    f"crop={W}:{H}:x='mod(t*30,{paso})':y='mod(t*30,{paso})',fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(salida)], check=True)
    return salida, False


def _personaje(carpeta):
    """Renderiza el personaje del canal en todas sus poses (bucles de 1 s con fondo transparente). Devuelve {pose: carpeta}."""
    sub = Path(carpeta) / "personaje"
    sub.mkdir(exist_ok=True)
    _render("personaje.html", {"escenas": [{"dur": 1, "pose": p} for p in POSES]}, sub, 820, 840, "1", "png")
    out = {p: sub / f"pose_{k}" for k, p in enumerate(POSES) if (sub / f"pose_{k}" / "f_000.png").exists()}
    if len(out) < 3:
        raise RuntimeError("faltan poses")
    # recorto el espacio vacío (la misma caja para todas las poses, para que no salte de tamaño)
    caja = None
    for d in out.values():
        for f in sorted(d.glob("f_*.png"))[::5]:
            b = Image.open(f).getchannel("A").getbbox()
            if b:
                caja = b if caja is None else (min(caja[0], b[0]), min(caja[1], b[1]), max(caja[2], b[2]), max(caja[3], b[3]))
    if caja:
        caja = (max(0, caja[0] - 6), max(0, caja[1] - 6), min(820, caja[2] + 6), min(840, caja[3] + 6))
        for d in out.values():
            for f in d.glob("f_*.png"):
                Image.open(f).crop(caja).save(f, compress_level=1)
    return out


def _pose_auto(g, previas):
    """Si la IA no eligió pose, una que pegue con el gráfico (y sin repetir 3 veces seguidas)."""
    p = g.get("pose") if g.get("pose") in POSES else {
        "comparacion": "negando", "titulo": "senalando", "lista": "explicando", "pasos": "explicando", "contador": "sorprendido",
        "grafica": "celebrando" if (g.get("datos") or {}).get("tendencia") in ("sube", "explota") else "pensando",
        "emoji": "sorprendido", "imagen": "senalando"}.get(g.get("tipo"), "hablando")
    if len(previas) >= 2 and previas[-1] == previas[-2] == p:
        p = "explicando" if p != "explicando" else "hablando"
    return p


def _marco(ruta):
    """Foto en tarjeta: recorte 4:3, esquinas redondeadas, borde blanco y un poco girada."""
    img = Image.open(ruta).convert("RGB")
    ancho = int((W * 0.46) if HORIZONTAL else W * 0.74)
    alto = int(ancho * 0.75)
    r = max(ancho / img.width, alto / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    img = img.crop(((img.width - ancho) // 2, (img.height - alto) // 2, (img.width - ancho) // 2 + ancho, (img.height - alto) // 2 + alto))
    b = int(14 * ESC)
    card = Image.new("RGBA", (ancho + 2 * b, alto + 2 * b), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=int(30 * ESC), fill=(255, 255, 255, 255))
    masc = Image.new("L", (ancho, alto), 0)
    ImageDraw.Draw(masc).rounded_rectangle([0, 0, ancho - 1, alto - 1], radius=int(20 * ESC), fill=255)
    card.paste(img, (b, b), masc)
    return card.rotate(random.choice([-3, -2, 2, 3]), expand=True, resample=Image.BICUBIC)


PROMPT_MG = """Eres el editor de un canal de alta retención con edición «cargada» (estilo motion design de TikTok: palabras que saltan,
ventanas de programas en 3D con cursor, buscadores que escriben, checklists, contadores, relojes, teclas). Voz en off sobre gameplay.
Video: «{titulo}». Para CADA escena elige UN gráfico que muestre lo que se dice (o "nada" en ~10 % de las escenas). Tipos y sus datos:
(Los ejemplos solo muestran el FORMATO: escribe textos propios sobre lo que dice cada escena, nunca copies «Efectos», «Search» ni «rápido».)
- palabra: frase-golpe de 1-4 palabras con *acento* en la clave {{"texto":"más *rápido*"}}
- ventana: una app/programa con opciones y el cursor elige una {{"titulo":"*Efectos*","app":"nombre corto","items":["3-5 opciones"],"elegido":1}}
- busqueda: buscador que escribe y muestra resultados {{"titulo":"Fx *Search*","consulta":"lo que se teclea","resultados":["2-3"]}}
- lista: checklist que se va marcando {{"titulo":"","items":["2-4 puntos cortos"]}}
- comparacion: {{"mal":"lo que NO","bien":"lo que sí"}}
- contador: SOLO con un número dicho en la narración {{"valor":340,"prefijo":"","sufijo":"%","etiqueta":"texto corto","subida":"+120%" o ""}}
- grafica: curva de analytics {{"etiqueta":"Vistas","valor":"1,2 M","tendencia":"sube|baja|explota"}}
- reloj: cuando se habla de tiempo, rapidez, horas {{"texto":"ahorra *tiempo*"}}
- teclas: atajos o «un clic» {{"teclas":["Ctrl","Alt","S"],"texto":"*Controles*"}}
- pasos: {{"numero":2,"total":4,"titulo":"nombre del paso"}}
- onda: audio, voz, cortes, silencios {{"texto":"Auto*Cut*"}}
- monitor: una palabra en un monitor retro {{"texto":"1 palabra"}}
- emoji: {{"emoji":"uno de: {emojis}","texto":"2-4 palabras"}}
- imagen: foto real de algo concreto {{"busqueda":"2-4 palabras EN INGLÉS","texto":"1-3 palabras"}}
- cierre: SOLO en la última escena si invita a seguir/suscribirse {{"cta":"Suscríbete"}}
Varía mucho los tipos (no repitas el mismo dos veces seguidas). NUNCA inventes cifras. Textos cortos en el idioma del video.
Si la escena dura más de 4 s, añade "extra": un segundo gráfico (mismo formato) que entra a la mitad: la pantalla cambia cada 2-3 s.
Además "reaccion": un emoji de la lista cuando la escena sorprende (o "" casi siempre), y "pose" del personaje:
hablando | explicando | senalando | pensando | sorprendido | celebrando | negando (varía).
Escenas: {escenas}
Responde SOLO JSON: {{"escenas":[{{"tipo":"...","datos":{{...}},"reaccion":"","pose":"hablando","extra":{{"tipo":"...","datos":{{}}}}}}]}} con EXACTAMENTE {n} escenas."""

TIPOS_MG = ("palabra", "titulo", "ventana", "busqueda", "lista", "comparacion", "contador", "grafica", "reloj", "teclas", "pasos", "onda",
            "monitor", "emoji", "imagen", "cierre")
PANELES = ("ventana", "busqueda", "lista", "comparacion", "contador", "grafica", "pasos", "onda", "monitor", "imagen", "cierre", "reloj", "teclas")


def _datos_mg(gp, carpeta, tmp, k, canal):
    """Datos que necesita la página de gráficos (rutas servidas para emojis y fotos)."""
    d = dict(gp.get("datos") or {})
    if gp.get("texto") and not d.get("texto"):
        d["texto"] = gp["texto"]
    tipo = gp.get("tipo")
    if tipo == "emoji":
        from .animacion import resolver_icono
        web = resolver_icono(d.get("emoji") or "Fire", "3d")
        if web:
            d["_img"] = "/motor/anim/" + web
    if tipo == "imagen":
        q = str(d.get("busqueda") or d.get("texto") or "").strip()
        foto = visuales.pexels_foto(q, tmp / f"foto_{k}.jpg") if q else None
        if not foto:
            return None
        d["_img"] = "/motor/anim/_tmp/" + tmp.name + "/" + Path(foto["ruta"]).name
    if tipo == "cierre":
        d.setdefault("nombre", "*" + str(canal.get("nombre") or "") + "*")
        h = (canal.get("youtube") or {}).get("nombre") or canal.get("nombre") or ""
        d.setdefault("handle", "@" + re.sub(r"\s+", "", str(h)))
    if tipo == "titulo":
        d = {"texto": d.get("texto") or gp.get("texto") or ""}
    return d


def _mograf(partes_por_escena, carpeta, canal, est):
    """Renderiza todos los gráficos (videos con transparencia) en dos procesos a la vez. Devuelve {(i, k): ruta_mov}."""
    from .animacion import _asegurar_navegador, AQUI
    _asegurar_navegador()
    tmp = AQUI / "_tmp" / Path(carpeta).name
    tmp.mkdir(parents=True, exist_ok=True)
    escenas, claves = [], []
    for i, partes in enumerate(partes_por_escena):
        for k, (gp, a, b) in enumerate(partes):
            if gp.get("tipo") not in TIPOS_MG or b - a < 0.4:
                continue
            d = _datos_mg(gp, carpeta, tmp, f"{i}_{k}", canal)
            if d is None:
                continue
            escenas.append({"tipo": gp["tipo"], "datos": d, "dur": round(b - a, 3)})
            claves.append((i, k))
    if not escenas:
        return {}
    sub = Path(carpeta) / "mograf"
    sub.mkdir(exist_ok=True)
    spec = {"escenas": escenas, "acento": "#ff3d5a", "acento2": est.acento if hasattr(est, "acento") else "#ffd23a"}
    if isinstance(spec["acento2"], tuple):
        spec["acento2"] = "#%02x%02x%02x" % spec["acento2"][:3]
    ruta = sub / "spec.json"
    ruta.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    n_proc = min(3, max(1, (os.cpu_count() or 2) - 1), len(escenas))
    procs = []
    for p in range(n_proc):
        env = {**os.environ, "SOLO": ",".join(str(j) for j in range(p, len(escenas), n_proc))}
        procs.append(subprocess.Popen(["node", str(AQUI / "render.js"), str(AQUI / "mograf.html"), str(ruta), str(sub), str(W), str(H), str(FPS), "1.5", "alpha"],
                                      cwd=AQUI, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    for pr in procs:
        out, err = pr.communicate(timeout=7200)
        if pr.returncode != 0:
            raise RuntimeError("gráficos: " + (err or out)[-300:])
    return {c: sub / f"mg_{j:03d}.mov" for j, c in enumerate(claves) if (sub / f"mg_{j:03d}.mov").exists()}

def _sonidos(tipo, d, a):
    """Efectos de sonido (del banco del canal) pegados a lo que pasa en cada gráfico: clics del cursor, checks, teclas, conteos."""
    ev = []
    if tipo in ("palabra", "titulo", "emoji"):
        ev.append((a + 0.05, "pop", 0.32))
    elif tipo == "ventana":
        ev += [(a + 0.3, "whoosh", 0.22), (a + 1.25, "pop", 0.4)]
    elif tipo == "busqueda":
        n = len(str(d.get("consulta") or d.get("texto") or "buscar"))
        ev += [(a + 0.35 + k * 0.07, "pop", 0.12) for k in range(0, n, 3)] + [(a + 0.35 + n * 0.07 + 0.8, "pop", 0.4)]
    elif tipo == "lista":
        ev += [(a + 0.45 + k * 0.32, "pop", 0.3) for k in range(min(5, len(d.get("items") or [])))]
    elif tipo == "comparacion":
        ev += [(a + 0.1, "error", 0.35), (a + 0.55, "ding", 0.3)]
    elif tipo == "contador":
        ev += [(a + 1.15, "riser", 0.3)] + ([(a + 1.05, "ding", 0.32)] if d.get("subida") else [])
    elif tipo == "grafica":
        ev.append((a + 1.4, "riser", 0.28))
    elif tipo == "teclas":
        ev += [(a + 0.95 + k * 0.18, "pop", 0.38) for k in range(min(3, len(d.get("teclas") or [1, 2])))]
    elif tipo == "reloj":
        ev.append((a + 0.1, "giro", 0.35))
    elif tipo == "monitor":
        ev.append((a + 0.3, "estatica", 0.35))
    elif tipo == "imagen":
        ev.append((a + 0.05, "camara", 0.4))
    elif tipo == "onda":
        ev.append((a + 0.5, "whoosh", 0.25))
    elif tipo == "cierre":
        ev += [(a + 0.05, "pop", 0.35), (a + 0.55, "ding", 0.35)]
    elif tipo == "pasos":
        ev.append((a + 0.15, "pop", 0.35))
    return ev


def _normalizar(x):
    """La IA a veces anida el gráfico ({"grafico": {...}}) o pone los datos sueltos: lo dejo en {tipo, texto, datos, reaccion, extra}."""
    if not isinstance(x, dict):
        return {"tipo": "nada"}
    for k in ("grafico", "graphic", "grafica_escena"):
        if isinstance(x.get(k), dict):
            x = {**x[k], "reaccion": x.get("reaccion", x[k].get("reaccion", "")), "pose": x.get("pose") or x[k].get("pose", ""), **({"extra": x["extra"]} if x.get("extra") else {})}
    tipo = str(x.get("tipo") or x.get("type") or "").lower().strip()
    tipo = {"title": "titulo", "título": "titulo", "counter": "contador", "chart": "grafica", "gráfica": "grafica", "list": "lista",
            "comparación": "comparacion", "steps": "pasos", "paso": "pasos", "image": "imagen", "foto": "imagen", "photo": "imagen"}.get(tipo, tipo)
    datos = x.get("datos") if isinstance(x.get("datos"), dict) else {k: v for k, v in x.items() if k not in ("tipo", "type", "texto", "reaccion", "extra", "pose")}
    datos = dict(datos)
    texto = str(x.get("texto") or datos.get("texto") or datos.get("titulo") or "")
    if len(texto.split()) > 7:  # un título es un golpe, no la frase entera
        texto = " ".join(texto.split()[:6])
    out = {"tipo": tipo if (tipo in TIPOS or tipo in TIPOS_MG) else ("titulo" if x.get("texto") else "nada"), "texto": texto,
           "datos": datos, "reaccion": x.get("reaccion") or "", "pose": str(x.get("pose") or "").lower().replace("ñ", "n").strip()}
    if isinstance(x.get("extra"), dict):
        out["extra"] = _normalizar(x["extra"])
    return out


def generar(g, escenas_t, carpeta, canal):
    carpeta = Path(carpeta)
    ref = leer_json(DATA / "estilos" / f"{canal.get('estilo_ref', 'crecimiento-yt')}.json", {}).get("receta") or {}
    est = Estilo(ref)
    escenas = [{"i": i, "texto": e["texto"], "dur": round(escenas_t[i][1], 1)} for i, e in enumerate(g["escenas"])]
    spec = {}
    cargado = canal.get("graficos", "cargado") != "simple"  # edición cargada (motion design en 3D) o tarjetas simples
    try:
        if cargado:
            pr = PROMPT_MG.format(titulo=g.get("titulo", ""), emojis=", ".join(EMOJIS), escenas=json.dumps(escenas, ensure_ascii=False), n=len(escenas))
        else:
            pr = PROMPT.format(titulo=g.get("titulo", ""), estilo=json.dumps({k: ref.get(k) for k in ("resumen", "graficos", "gancho")}, ensure_ascii=False),
                               emojis=", ".join(EMOJIS), escenas=json.dumps(escenas, ensure_ascii=False), n=len(escenas))
        spec = gemini.generar(pr, json_mode=True, temperatura=0.6)
    except Exception as e:
        log("Sin gráficos de la IA:", str(e)[:150])
    gs = (spec.get("escenas") if isinstance(spec, dict) else spec if isinstance(spec, list) else None) or []
    gs = [_normalizar(x) for x in gs]
    log("🎨 Gráficos: " + ", ".join(x.get("tipo", "?") for x in gs))
    if gs and all(x.get("tipo") == "nada" for x in gs):
        gs = []
    while len(gs) < len(escenas):
        gs.append({"tipo": "titulo", "texto": " ".join(escenas[len(gs)]["texto"].split()[:5])} if len(gs) % 3 == 0 else {"tipo": "nada"})
    total = sum(d for _, d in escenas_t)
    fondo, real = _fondo(carpeta, total, canal.get("fondo_busquedas") or FONDOS)
    log(f"🎮 Fondo {'de gameplay' if real else 'de rejilla'} · {len(escenas)} escenas con gráficos")
    poses, mascota = {}, None
    try:
        poses = _personaje(carpeta)
        log(f"🧍 Personaje listo ({len(poses)} poses)")
    except Exception as e:
        log("⚠ El personaje no salió; uso la mascota emoji:", str(e)[:200])
        mascota = _emoji(canal.get("mascota") or "Robot")
        if mascota:
            lado = int(190 * ESC)
            mascota.resize((lado, lado), Image.LANCZOS).save(carpeta / "devo_mascota.png")
    # tamaño y lugar del personaje: abajo a la izquierda en vertical (la cara libre de la interfaz de Shorts), abajo a la derecha en horizontal
    asp = 840 / 820
    if poses:
        with Image.open(next(iter(poses.values())) / "f_000.png") as im0:
            asp = im0.height / im0.width
    if HORIZONTAL:
        pj_h = int(H * 0.50); pj_w = int(pj_h / asp); pj_x, pj_y = W - pj_w - int(W * 0.005), H - pj_h + int(H * 0.03)
    else:
        pj_w = int(W * 0.64); pj_h = int(pj_w * asp); pj_x, pj_y = -int(W * 0.05), int(H * 0.605)
    pj_w, pj_h = pj_w // 2 * 2, pj_h // 2 * 2
    previas = []
    caps = {c[1] for c in (g.get("_capitulos") or []) if isinstance(c, (list, tuple)) and len(c) > 1}
    todas = []
    for i, (ini, d) in enumerate(escenas_t):
        gi = gs[i] if i < len(gs) and isinstance(gs[i], dict) else {"tipo": "nada"}
        # el gráfico espera a que se vaya el gancho (primera escena) o la tarjeta de capítulo (videos largos)
        a0 = min(2.4, d * 0.5) if i == 0 else (min(2.8, d * 0.6) if i in caps else 0.0)
        partes = [(gi, a0, d)]
        if gi.get("extra") and gi["extra"].get("tipo") != "nada" and d - a0 > (4.0 if cargado else 4.5):  # segundo gráfico a la mitad
            m = a0 + (d - a0) / 2
            partes = [(gi, a0, m), (gi["extra"], m, d)]
        todas.append((gi, partes))
    mg = {}
    if cargado:
        try:
            mg = _mograf([p for _, p in todas], carpeta, canal, est)
            log(f"✨ Edición cargada: {len(mg)} gráficos en movimiento")
        except Exception as e:
            log("⚠ Los gráficos en movimiento fallaron; uso las tarjetas simples:", str(e)[:250])
            mg = {}
    clips = []
    g["_sfx_devo"] = []
    g["_tramos_devo"] = [(round(ini + a, 3), round(ini + b, 3)) for (ini, _), (_, partes) in zip(escenas_t, todas)
                         for gp, a, b in partes if gp.get("tipo") not in (None, "nada")]
    for i, (ini, d) in enumerate(escenas_t):
        gi, partes = todas[i]
        for gp, a, b in partes:
            if gp.get("tipo") not in (None, "nada"):
                g["_sfx_devo"] += [(round(ini + t, 3), n, v) for t, n, v in _sonidos(gp.get("tipo"), gp.get("datos") or {}, a) if t < b]
        dir_s = carpeta / f"devo_{i:03d}"
        dir_s.mkdir(exist_ok=True)
        capas = []  # (carpeta_seq, n_cuadros, inicio, fin)
        movs = []  # (ruta, inicio, fin, es_panel)
        for k_p, (gp, a, b) in enumerate(partes):
            if (i, k_p) in mg:
                movs.append((mg[(i, k_p)], a, b, gp.get("tipo") in PANELES))
                continue
            if cargado and mg:
                gp = dict(gp, tipo={"palabra": "titulo"}.get(gp.get("tipo"), gp.get("tipo")))
                if gp["tipo"] == "titulo" and not gp.get("texto"):
                    gp["texto"] = (gp.get("datos") or {}).get("texto", "")
            tipo = gp.get("tipo") if gp.get("tipo") in TIPOS else "nada"
            if tipo == "imagen":
                q = str((gp.get("datos") or {}).get("busqueda") or gp.get("texto") or "").strip()
                foto = visuales.pexels_foto(q, dir_s / f"foto_{k_p}.jpg") if q else None
                if foto:
                    try:
                        gp["_card"] = _marco(foto["ruta"])
                    except Exception as e:
                        log("Foto inservible:", str(e)[:100])
                if gp.get("_card") is None:
                    tipo = "titulo" if (gp.get("datos") or {}).get("texto") else "nada"
                    gp["texto"] = (gp.get("datos") or {}).get("texto", "")
            gp["tipo"] = tipo
            if tipo == "nada":
                continue
            dur_anim = min({"contador": 1.0, "grafica": 1.1, "lista": 1.4, "comparacion": 0.8}.get(tipo, 0.45), max(0.2, b - a - 0.1))
            emo = _emoji((gp.get("datos") or {}).get("emoji") or "Fire") if tipo == "emoji" else None
            n = max(1, int(dur_anim * FPS))
            for f in range(n):
                _cuadro(gp, est, f / FPS, emo).save(dir_s / f"p{k_p}_s{f:03d}.png", compress_level=1)
            _cuadro(gp, est, 5.0, emo).save(dir_s / f"p{k_p}_final.png", compress_level=1)
            capas.append((k_p, n, a, b))
        reac = _emoji(gi.get("reaccion")) if gi.get("reaccion") else None
        if reac:
            r = int(110 * ESC)
            reac.resize((r, r), Image.LANCZOS).save(dir_s / "reac.png")
        out = carpeta / f"anim_{i:03d}.mp4"
        cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{ini:.3f}", "-t", f"{d + 0.05:.3f}", "-i", str(fondo)]
        blur = "".join(f",boxblur=7:1:enable='between(t,{a + 0.15:.3f},{b - 0.1:.3f})'" for _, a, b, pan in movs if pan)
        filtros = [f"[0:v]scale=w='iw*(1+0.06*exp(-t*5))':h=-2:eval=frame,crop={W}:{H}{',eq=brightness=-0.05:saturation=0.95' if real else ''}{blur},setsar=1[b0]"]
        ult, k = "b0", 1
        for j, (ruta, a, b, pan) in enumerate(movs):  # gráficos en movimiento (con transparencia) encima del gameplay
            cmd += ["-itsoffset", f"{a:.3f}", "-i", str(ruta)]
            filtros.append(f"[{ult}][{k}:v]overlay=0:0:eof_action=pass[m{j}]")
            ult, k = f"m{j}", k + 1
        for k_p, n, a, b in capas:
            cmd += ["-itsoffset", f"{a:.3f}", "-framerate", str(FPS), "-i", str(dir_s / f"p{k_p}_s%03d.png"),
                    "-loop", "1", "-t", f"{d + 0.05:.3f}", "-i", str(dir_s / f"p{k_p}_final.png")]
            fin = d + 1 if b >= d else b
            filtros += [f"[{ult}][{k}:v]overlay=0:0:eof_action=pass[g{k_p}a]",
                        f"[g{k_p}a][{k + 1}:v]overlay=0:0:enable='between(t,{a + n / FPS:.3f},{fin:.3f})'[g{k_p}b]"]
            ult, k = f"g{k_p}b", k + 2
        if poses:
            # una pose por mitad de escena si hay segundo gráfico; cada cambio de pose entra con un saltito
            tramos = [(gp, 0.0 if k_t == 0 else a, b) for k_t, (gp, a, b) in enumerate(partes)]  # el personaje está desde el inicio
            for k_t, (gp, a, b) in enumerate(tramos):
                pose = _pose_auto(gp if gp.get("pose") or k_t else gi, previas)
                previas.append(pose)
                cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d + 0.05:.3f}", "-i", str(poses.get(pose) or next(iter(poses.values()))) + "/f_%03d.png"]
                fin = d + 1 if b >= d else b
                filtros.append(f"[{k}:v]scale={pj_w}:{pj_h}[pj{k_t}]")
                filtros.append(f"[{ult}][pj{k_t}]overlay=x={pj_x}:y='{pj_y}+{int(40 * ESC)}*exp(-(t-{a:.3f})*14)':enable='between(t,{a:.3f},{fin:.3f})'[pp{k_t}]")
                ult, k = f"pp{k_t}", k + 1
            if reac:
                cmd += ["-loop", "1", "-t", f"{d + 0.05:.3f}", "-i", str(dir_s / "reac.png")]
                rx = pj_x + int(pj_w * (0.02 if HORIZONTAL else 0.72))
                filtros.append(f"[{ult}][{k}:v]overlay=x={rx}:y={pj_y + int(pj_h * 0.08)}:enable='gte(t,0.15)'[b4]")
                ult, k = "b4", k + 1
        elif mascota:
            cmd += ["-loop", "1", "-t", f"{d + 0.05:.3f}", "-i", str(carpeta / "devo_mascota.png")]
            mx = int(40 * ESC)
            my = f"H-h-{int((40 if HORIZONTAL else 210) * ESC)}+{int(10 * ESC)}*sin(2*PI*1.2*t)"
            filtros.append(f"[{ult}][{k}:v]overlay=x={mx}:y='{my}'[b3]")
            ult, k = "b3", k + 1
            if reac:
                cmd += ["-loop", "1", "-t", f"{d + 0.05:.3f}", "-i", str(dir_s / "reac.png")]
                filtros.append(f"[{ult}][{k}:v]overlay=x={int(170 * ESC)}:y='H-h-{int((180 if HORIZONTAL else 350) * ESC)}':enable='gte(t,0.15)'[b4]")
                ult, k = "b4", k + 1
        filtros.append(f"[{ult}]format=yuv420p[v]")
        cmd += ["-filter_complex", ";".join(filtros), "-map", "[v]", "-t", f"{d + 0.05:.3f}", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"Escena {i + 1} no se montó: {r.stderr[-300:]}")
        clips.append({"tipo": "video", "ruta": str(out), "dur": d + 0.05, "credito": "animación propia"})
    return clips
