"""Estilo «mitologia»: el formato propio de El archivo de Guss (sus Shorts de 19 k, 15 k y 7 k vistas).
Lista numerada («1. TESEO Y ARIADNA»), una imagen épica por frase con movimiento lento, brasas flotando, corte con raya de luz
y subtítulos de neón que alternan color. Solo imágenes de IA hechas para cada frase: nada de archivo."""
import json, math, random, re, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from .util import log, W, H, FPS

LOOK = ("Epic cinematic fantasy painting, photorealistic digital art, ancient Greek mythology, dramatic volumetric light, rich deep contrast, "
        "teal and orange color grade, highly detailed faces and fabric, storm clouds, full-bleed vertical composition, main subject centered in the upper two thirds. ")


def E(texto, img, cab="", enf=()):
    return {"texto": texto, "cabecera": cab, "enfasis": list(enf), "visual": {"tipo": "ia", "prompt_ia": img}}


MODELO = {"titulo": "Top 3 traiciones por amor más crueles de la mitología griega", "musica": "epica",
  "descripcion": "Ariadna, Medea y Clitemnestra: tres traiciones de la mitología griega que terminaron muy mal. ¿Cuál te parece la peor?",
  "hashtags": ["#mitologíagriega", "#medea", "#ariadna", "#agamenon", "#historia"],
  "etiquetas": ["mitologia griega", "traiciones mitologia griega", "medea y jason", "teseo y ariadna", "clitemnestra y agamenon", "mitos griegos", "top 3 mitologia"],
  "comentario_fijado": "¿Cuál fue la peor: Teseo, Jasón o Agamenón?", "texto_gancho": "",
  "escenas": [
    E("Top tres traiciones por amor más crueles de la mitología griega.", "a beautiful Greek princess in a dark palace holding a bloodied crown, tears in her eyes, a warrior king walking away behind her into fog, candles, cold blue light"),
    E("Ariadna traicionó a su propio padre para salvar a Teseo del laberinto.", "Greek princess Ariadne giving a glowing golden ball of thread to the young hero Theseus at the torchlit stone entrance of a giant labyrinth", "1. TESEO Y ARIADNA"),
    E("Le dio el hilo con el que pudo escapar del Minotauro.", "young hero Theseus with a sword following a glowing golden thread through a dark stone labyrinth, the huge shadow of the Minotaur with horns behind him"),
    E("Y él la abandonó dormida en la isla de Naxos.", "a Greek princess waking alone on a rocky beach at dawn, in the distance an ancient Greek ship with black sails leaving over the sea, wide melancholic shot"),
    E("Medea engañó a su familia y le entregó a Jasón el vellocino de oro.", "sorceress Medea with dark hair and green glowing magic handing a radiant golden fleece to the warrior Jason, a sleeping giant serpent coiled around an oak tree at night", "2. JASÓN Y MEDEA"),
    E("Años después, él la dejó para casarse con una princesa.", "Jason in a white royal tunic at a luminous wedding with a blonde princess, in the dark foreground Medea watches from behind a column, face full of rage"),
    E("Medea le mandó un vestido de regalo. Estaba envenenado.", "a cursed golden wedding dress laid on a marble altar, wisps of green poison smoke and embers rising from the fabric, dark temple, ominous light"),
    E("Agamenón sacrificó a su hija para que el viento lo llevara a Troya.", "Greek king Agamemnon in bronze armor standing grim before a stone altar by the stormy sea, a girl in a white dress with flower crown facing him, a thousand ships waiting behind", "3. CLITEMNESTRA Y AGAMENÓN"),
    E("Diez años después volvió como un héroe.", "king Agamemnon returning victorious on a chariot, walking on a long crimson carpet toward a colossal Mycenaean palace at sunset, crowd cheering"),
    E("Su esposa lo recibió con una sonrisa, y esa misma noche se vengó.", "queen Clytemnestra with a cold smile on a dark palace staircase, hiding a dagger behind her back, red light, torches, long shadow on the wall"),
    E("¿Cuál de las tres te parece la peor?", "three ancient Greek women side by side, a princess with golden thread, a dark sorceress with green fire, a queen with a crown, staring at the viewer, thunderstorm sky")]}


def guion(canal, idea):
    from . import gemini
    if re.search(r"traiciones por amor", idea.get("titulo", ""), re.I):
        return json.loads(json.dumps(MODELO))
    ej = json.dumps(MODELO, ensure_ascii=False)
    p = f"""Eres guionista del canal de Shorts «El archivo de Guss», de mitología. Escribe UN Short nuevo con EXACTAMENTE el formato del ejemplo.
TEMA: {idea.get('titulo')} — {idea.get('angulo', '')}
EJEMPLO (formato y nivel, no lo copies): {ej}

REGLAS
- Empieza directo con el título de la lista («Top tres…», «Las diosas más temidas…»). Luego 3 puntos numerados; «cabecera» solo en la primera escena de cada punto: «1. NOMBRE».
- 10 a 12 escenas de 7 a 15 palabras. Total 95-120 palabras. Cada punto es una historia completa: qué hizo, qué pasó, y el golpe final.
- Fiel a las fuentes clásicas (Homero, Hesíodo, Ovidio, los trágicos). Si hay versiones distintas usa la más conocida. No inventes datos.
- Sin relleno («prepárate», «increíble», «lo que pasó después te sorprenderá»). Frases cortas que se entienden de oído. La última escena es una pregunta concreta para comentar.
- prompt_ia en inglés: UNA escena concreta que muestra literalmente lo que se dice, con personaje, acción, lugar y luz. Nombra rasgos del personaje y repítelos igual en sus escenas. Sin desnudos, sin sangre explícita, sin texto en la imagen.
- titulo: 40-65 caracteres. hashtags: #mitologíagriega (o la mitología que sea) y los nombres de los personajes.
Responde SOLO el JSON con las mismas claves del ejemplo."""
    g = gemini.generar(p, json_mode=True, temperatura=0.8)
    if isinstance(g, list):
        g = next((x for x in g if isinstance(x, dict) and x.get("escenas")), {})
    esc = [e for e in g.get("escenas") or [] if e.get("texto") and (e.get("visual") or {}).get("prompt_ia")]
    if not 8 <= len(esc) <= 14 or sum(1 for e in esc if e.get("cabecera")) < 3:
        raise RuntimeError("El guion de mitología no salió con el formato del canal")
    g["escenas"], g["texto_gancho"], g["musica"] = esc, "", "epica"
    return g


def imagenes(g, carpeta):
    """Una pintura por frase. Primero el cupo gratis de Cloudflare; si se acabó, el generador propio (sin límite)."""
    from . import visuales, imagen
    out, faltan, hay_cupo = [], [], True
    for i, e in enumerate(g["escenas"]):
        dest = Path(carpeta) / f"mito_{i:02d}.jpg"; pr = e["visual"]["prompt_ia"]
        r = visuales._cloudflare(LOOK + pr, dest, 100 + i) if hay_cupo else None
        if not r:
            hay_cupo = False
            # SDXL lee ~75 palabras: primero lo que pasa, después el look
            faltan.append({"prompt": pr + ", epic cinematic fantasy painting, ancient Greek mythology, dramatic volumetric light, teal and orange, highly detailed, masterpiece", "salida": dest, "semilla": 4100 + i * 13})
        out.append(dest)
    if faltan:
        if len(faltan) < len(out):  # todas con el mismo pincel
            faltan = [{"prompt": e["visual"]["prompt_ia"] + ", epic cinematic fantasy painting, ancient Greek mythology, dramatic volumetric light, teal and orange, highly detailed, masterpiece", "salida": out[i], "semilla": 4100 + i * 13} for i, e in enumerate(g["escenas"])]
        imagen.pintar(faltan, carpeta)
    log(f"🏛 {len(out)} pinturas listas")
    return out


def _lienzo(ruta, k=1.22):
    im = Image.open(ruta).convert("RGB")
    w, h = int(W * k), int(H * k)
    e = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * e), math.ceil(im.height * e)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h)).filter(ImageFilter.UnsharpMask(3, 70, 2))
    return im


class Brasas:
    def __init__(self, semilla, n=46):
        r = random.Random(semilla)
        self.p = [(r.random(), r.random(), r.uniform(.03, .11), r.uniform(2, 6.5), r.uniform(0, 6.28), r.uniform(.3, 1)) for _ in range(n)]

    def pintar(self, im, t):
        capa = Image.new("RGB", (W // 2, H // 2)); d = ImageDraw.Draw(capa)
        for x, y, v, r, f, b in self.p:
            yy = (y - v * t) % 1.08 - .04; xx = x + .025 * math.sin(t * 1.3 + f); rr = r / 2
            a = b * (.55 + .45 * math.sin(t * 3 + f))
            d.ellipse((xx * W / 2 - rr, yy * H / 2 - rr, xx * W / 2 + rr, yy * H / 2 + rr), fill=(int(255 * a), int(150 * a), int(60 * a)))
        capa = np.asarray(Image.blend(capa.filter(ImageFilter.GaussianBlur(5)), capa.filter(ImageFilter.GaussianBlur(1)), .5).resize((W, H), Image.BILINEAR), np.float32)
        a = np.asarray(im, np.float32)
        return Image.fromarray((255 - (255 - a) * (255 - np.minimum(capa * 1.6, 255)) / 255).astype(np.uint8))


def _cuadro(im, u, modo):
    """Movimiento lento y continuo de cámara sobre la pintura."""
    w, h = im.size
    s = u * .9 + .05
    z = {0: 1 + .17 * s, 1: 1.19 - .17 * s, 2: 1.1, 3: 1.1}[modo]
    cw, ch = w / (1.02 * z), h / (1.02 * z)
    cx, cy = w / 2, h / 2
    if modo == 2:
        cx += (w - cw) * (.5 - s) * .9
    if modo == 3:
        cy += (h - ch) * (.5 - s) * .9
    return im.transform((W, H), Image.AFFINE, (cw / W, 0, cx - cw / 2, 0, ch / H, cy - ch / 2), Image.BICUBIC)


def generar(g, escenas_t, carpeta, canal, rutas=None):
    rutas = rutas or imagenes(g, carpeta)
    import shutil
    galeria = Path('/tmp/pinturas'); galeria.mkdir(exist_ok=True)
    for r in rutas:
        shutil.copy(r, galeria)
    ims = [_lienzo(r) for r in rutas]
    brasas = Brasas(7)
    clips, prev, t_abs = [], None, 0.0
    for i, im in enumerate(ims):
        dur = escenas_t[i][1] + .05
        n = max(1, math.ceil(dur * FPS)); modo = [0, 1, 0, 2, 1, 3][i % 6]
        sal = Path(carpeta) / f"mito_clip_{i:02d}.mp4"
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(sal)], stdin=subprocess.PIPE)
        corte = int(.34 * FPS) if prev is not None else 0
        for k in range(n):
            c = _cuadro(im, k / n, modo)
            if prev is None and k < 9:  # entra desenfocado y se aclara, como sus videos
                c = c.filter(ImageFilter.GaussianBlur(22 * (1 - k / 9)))
            if k < corte:  # raya de luz en diagonal que destapa la imagen nueva
                p = ((k + 1) / corte) ** 1.4; y0 = -140 + (H + 280) * p
                m = Image.new("L", (W, H)); ImageDraw.Draw(m).polygon([(0, 0), (W, 0), (W, y0 - 70), (0, y0 + 70)], fill=255)
                c = Image.composite(c, prev, m)
                luz = Image.new("RGB", (W, H)); ld = ImageDraw.Draw(luz)
                ld.line([(0, y0 + 70), (W, y0 - 70)], fill=(255, 190, 110), width=26); luz = luz.filter(ImageFilter.GaussianBlur(16))
                ImageDraw.Draw(luz).line([(0, y0 + 70), (W, y0 - 70)], fill=(255, 250, 235), width=7)
                c = Image.fromarray(np.minimum(np.asarray(c, np.uint16) + np.asarray(luz, np.uint16), 255).astype(np.uint8))
            ff.stdin.write(brasas.pintar(c, t_abs + k / FPS).tobytes())
        prev = _cuadro(im, 1, modo)
        ff.stdin.close(); ff.wait(); t_abs += n / FPS
        clips.append({"tipo": "video", "ruta": str(sal), "dur": dur, "credito": "IA (FLUX)"})
    return clips


NEON = ["#19FF3C", "#FF2A2A", "#22E6FF", "#FFE81A"]


def eventos_neon(palabras, fuente, tam, y, maxw, ancho, hex_ass, limpia, fs_ass):
    """Subtítulo de 2 líneas en mayúsculas: se enciende la línea que se está diciendo; el color cambia en cada frase."""
    ev, grupos, cur = [], [], []
    for p in palabras:
        corte = cur and (p.get("escena") != cur[-1].get("escena") or re.search(r"[.,;:!?…]$", cur[-1]["w"]) or len(cur) >= 5)
        if corte:
            grupos.append(cur); cur = []
        cur.append(p)
    grupos.append(cur)
    un = []  # no dejar palabras sueltas
    for g in grupos:
        if un and len(g) == 1 and un[-1][-1].get("escena") == g[0].get("escena") and len(un[-1]) <= 5:
            un[-1] = un[-1] + g
        else:
            un.append(g)
    for gi, g in enumerate(un):
        col = hex_ass(NEON[gi % len(NEON)]); txt = lambda q: " ".join(re.sub(r"[.,;:]+$", "", limpia(p["w"])).upper() for p in q)
        corte = len(g) if len(txt(g)) <= 13 else min(range(1, len(g)), key=lambda k: abs(len(txt(g[:k])) - len(txt(g[k:]))) + (.5 if len(g[k - 1]["w"]) <= 3 else 0)) if len(g) > 1 else 1
        lineas = [l for l in (g[:corte], g[corte:]) if l]
        t_css = min(min(tam, int(tam * maxw / max(1, ancho(txt(l), fuente, tam)))) for l in lineas)
        fin_g = un[gi + 1][0]["s"] - .05 if gi + 1 < len(un) and un[gi + 1][0]["s"] - g[-1]["e"] < .7 else g[-1]["e"] + .35
        for li, l in enumerate(lineas):
            ini = l[0]["s"] - (.04 if li == 0 else 0); fin = lineas[li + 1][0]["s"] if li + 1 < len(lineas) else fin_g
            if fin <= ini:
                continue
            ent = r"\fscx82\fscy82\t(0,110,\fscx103\fscy103)\t(110,170,\fscx100\fscy100)" if li == 0 else ""
            for j, q in enumerate(lineas):
                yy = int(y + (j - (len(lineas) - 1) / 2) * t_css * 1.08); c = col if j == li else "&H00FFFFFF"
                base = rf"\q2\an5\pos(540,{yy})\fs{fs_ass(fuente, t_css)}{ent}\shad0"
                ev.append((1, ini, fin, "Sub", rf"{{{base}\1a&HFF&\3c{c}\3a&H30&\bord16\blur18}}{txt(q)}"))
                ev.append((2, ini, fin, "Sub", rf"{{{base}\1c{c}\3c&H00101010&\bord5\blur1}}{txt(q)}"))
    return ev
