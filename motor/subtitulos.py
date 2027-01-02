"""Genera subtítulos .ass animados a partir de los tiempos de cada palabra.
Un mismo diccionario de estilo sirve para las 3 plantillas y para la creativa de la IA."""
import datetime, re
from functools import lru_cache
from PIL import ImageFont
from .util import hex_ass, W, H, FUENTES, HORIZONTAL

# libass mide la fuente por (ascenso+descenso); esto la iguala a "px" de CSS (lo mismo que ve el panel)
FUENTE = {"Anton": ("Anton-Regular.ttf", 1.733), "Archivo Black": ("ArchivoBlack-Regular.ttf", 1.347),
          "Bangers": ("Bangers-Regular.ttf", 1.757), "Bebas Neue": ("BebasNeue-Regular.ttf", 1.300),
          "Lilita One": ("LilitaOne-Regular.ttf", 1.143), "Luckiest Guy": ("LuckiestGuy-Regular.ttf", 1.226),
          "Permanent Marker": ("PermanentMarker-Regular.ttf", 1.427), "Poppins ExtraBold": ("Poppins-ExtraBold.ttf", 1.762),
          "Poppins SemiBold": ("Poppins-SemiBold.ttf", 1.762), "Rubik Mono One": ("RubikMonoOne-Regular.ttf", 1.238),
          "Special Elite": ("SpecialElite-Regular.ttf", 1.000), "VT323": ("VT323-Regular.ttf", 1.280),
          "JetBrains Mono ExtraBold": ("JetBrainsMono-ExtraBold.ttf", 1.320)}


@lru_cache(maxsize=64)
def _pil(nombre, tam):
    return ImageFont.truetype(str(FUENTES / FUENTE.get(nombre, FUENTE["Anton"])[0]), tam)


def ancho(texto, nombre, tam):
    return _pil(nombre, int(tam)).getlength(texto)


def fs_ass(nombre, tam_css):
    return int(round(tam_css * FUENTE.get(nombre, FUENTE["Anton"])[1]))


def ajustar(texto, nombre, tam, maximo=930):
    """Tamaño CSS que hace caber el texto en una línea."""
    a = ancho(texto, nombre, tam)
    return tam if a <= maximo else max(40, int(tam * maximo / a))


def _t(s):
    s = max(0.0, s)
    h = int(s // 3600)
    m = int(s % 3600 // 60)
    return f"{h}:{m:02d}:{s % 60:05.2f}"


def _limpia(w):
    return re.sub(r"[{}\\]", "", w)


ANIM = {
    "pop": r"\fscx75\fscy75\t(0,90,\fscx107\fscy107)\t(90,170,\fscx100\fscy100)",
    "rebote": r"\fscx145\fscy145\t(0,90,\fscx92\fscy92)\t(90,170,\fscx100\fscy100)",
    "fade": r"\fad(140,100)",
    "slide": "",
}


def _pos(estilo, x, y, inicio=True):
    if inicio and estilo.get("anim") == "slide":
        return _anim(estilo, x, y)
    return rf"\pos({x},{y})" + (_anim(estilo, x, y) if inicio else "")


def _anim(estilo, x, y):
    a = estilo.get("anim", "pop")
    if a == "slide":
        return rf"\move({x},{y + 70},{x},{y},0,160)\fad(120,60)"
    return ANIM.get(a, ANIM["pop"])


def _grupos(palabras, max_pal, max_chars=22, medir=None):
    grupos, cur = [], []
    for i, p in enumerate(palabras):
        largo = sum(len(x["w"]) + 1 for x in cur) + len(p["w"])
        if medir and cur:
            largo = 0 if medir(" ".join(x["w"] for x in cur + [p])) <= 1 else max_chars + 1
        corte_escena = cur and p.get("escena") != cur[-1].get("escena")
        pausa = cur and p["s"] - cur[-1]["e"] > 0.35
        if cur and (len(cur) >= max_pal or largo > max_chars or corte_escena or pausa or
                    (re.search(r"[.,;:!?…]$", cur[-1]["w"]) and len(cur) >= 2)):
            grupos.append(cur)
            cur = []
        cur.append(p)
    if cur:
        grupos.append(cur)
    return grupos


def _fin_grupo(grupos, gi):
    g = grupos[gi]
    fin = g[-1]["e"] + 0.25
    if gi + 1 < len(grupos):
        sig = grupos[gi + 1][0]["s"] - 0.04
        fin = sig if sig - g[-1]["e"] < 0.6 else min(fin, sig)
    return fin


def _trazo(x0, y0, largo, semilla):
    """Subrayado dibujado a mano que se traza de izquierda a derecha."""
    import random
    r = random.Random(semilla)
    largo = largo * 1.06
    n = max(4, int(largo / 45))
    arriba = [(x0 - largo * 0.03 + largo * k / n, y0 + r.uniform(-5, 5) + 6 * (k / n) ** 2) for k in range(n + 1)]
    grosor = [3 + 6 * (1 - abs(2 * k / n - 1)) ** 0.5 for k in range(n + 1)]
    abajo = [(px + r.uniform(-2, 2), py + g) for (px, py), g in zip(arriba, grosor)][::-1]
    pts = arriba + abajo
    camino = f"m {pts[0][0]:.0f} {pts[0][1]:.0f} " + " ".join(f"l {px:.0f} {py:.0f}" for px, py in pts[1:])
    x1, x2 = int(x0 - largo * 0.05), int(x0 + largo * 1.02)
    return (rf"{{\an7\pos(0,0)\clip({x1},{int(y0 - 40)},{x1},{int(y0 + 40)})\t(0,260,\clip({x1},{int(y0 - 40)},{x2},{int(y0 + 40)}))\p1}}"
            + camino + r"{\p0}")


def tiempos_golpe(palabras, minimo=2.8, separacion=None):
    separacion = separacion or (22.0 if HORIZONTAL else 3.2)
    """Una palabra clave por escena (la primera con énfasis), separadas al menos 3 s."""
    out, ult, vistas = [], -10.0, set()
    for p in palabras:
        if p.get("enfasis") and p.get("escena") not in vistas and p["s"] >= minimo and p["s"] - ult >= separacion:
            out.append((p["s"], p["w"]))
            vistas.add(p.get("escena"))
            ult = p["s"]
    return out


def generar(palabras, estilo, gancho, dur_total, edicion, salida, idioma="es"):
    e = estilo
    may = e.get("mayus", True)
    txt = (lambda w: _limpia(w).upper()) if may else _limpia
    tam = int(e.get("tam", 110))
    if HORIZONTAL:
        tam = int(tam * 0.8)
    col, res = hex_ass(e.get("color")), hex_ass(e.get("resalte", "#FFE14D"))
    borde = hex_ass(e.get("borde", "#000000"))
    fuente = e.get("fuente", "Anton")
    caja = bool(e.get("caja"))
    if caja:
        estilo_borde, outline, outcol = 3, 18, hex_ass(e.get("caja_color", "#000000"), 1 - float(e.get("caja_opacidad", 0.55)))
    else:
        estilo_borde, outline, outcol = 1, float(e.get("grosor", 8)), borde
    sombra = float(e.get("sombra", 4))
    gancho_txt = _limpia(gancho or "").upper()
    tam_g = max(110, min(170, int(tam * 1.25)))
    y = int(H * (0.84 if HORIZONTAL else min(0.72, float(e.get("pos", 0.62)))))
    x = W // 2 if HORIZONTAL else 500  # zona segura: en Shorts los botones tapan el borde derecho
    marg = 70
    MAXW = 1500 if HORIZONTAL else 820
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{fuente},{fs_ass(fuente, tam)},{col},{res},{outcol},&H64000000,0,0,0,0,100,100,1,0,{estilo_borde},{outline},{sombra},5,{marg},{70 if HORIZONTAL else 150},0,1
Style: Golpe,{fuente},{fs_ass(fuente, int(tam * 1.8))},{res},{col},{borde},&H50000000,0,0,0,0,100,100,1,0,1,{max(10, outline + 3 if not caja else 12)},{max(5, sombra)},5,60,60,0,1
Style: Trazo,Arial,20,{res},{res},{borde},&H00000000,0,0,0,0,100,100,0,0,1,2,0,7,0,0,0,1
Style: Gancho,{fuente},{fs_ass(fuente, tam_g)},{res},{col},{'&H30101018' if edicion.get('gancho_caja') else borde},&H50000000,0,0,0,0,100,100,1,0,{3 if edicion.get('gancho_caja') else 1},{22 if edicion.get('gancho_caja') else max(8, outline if not caja else 10)},{0 if edicion.get('gancho_caja') else max(4, sombra)},5,60,60,0,1
Style: Dato,{fuente},{fs_ass(fuente, int(tam_g * 0.74))},&H00101010,&H00101010,&H0019E1FF,&H00000000,0,0,0,0,100,100,1,0,3,16,0,5,60,60,0,1
Style: TituloFijo,{fuente},{fs_ass(fuente, int(tam_g * 0.7))},&H00101010,&H00101010,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,3,18,0,5,60,60,0,1
Style: Capitulo,{fuente},{fs_ass(fuente, int(tam_g * 0.95))},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,6,0,5,80,80,0,1
Style: CapNum,{fuente},{fs_ass(fuente, int(tam_g * 0.55))},&H0019E1FF,&H0019E1FF,&H00000000,&H00000000,0,0,0,0,100,100,6,0,1,4,0,5,80,80,0,1
Style: Rec,VT323,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,3,0,1,3,2,7,60,60,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    enf = lambda p: p.get("enfasis", False)
    modo = e.get("modo", "karaoke")

    if modo == "palabra":
        for i, p in enumerate(palabras):
            ini = p["s"]
            fin = palabras[i + 1]["s"] if i + 1 < len(palabras) else p["e"] + 0.3
            fin = min(fin, ini + 1.1)
            if fin - ini < 0.1:
                fin = ini + 0.1
            c = res if (enf(p) or i % 5 == 3) else col
            rot = (r"\frz%d" % (4 if i % 2 else -4)) if e.get("rotar") else ""
            t_css = ajustar(txt(p["w"]), fuente, tam * (1.18 if enf(p) else 1), MAXW)
            fs = r"\fs%d" % fs_ass(fuente, t_css) if t_css != tam else ""
            ev.append((1, ini, fin, "Sub", rf"{{{_pos(e, x, y)}{rot}{fs}\c{c}}}{txt(p['w'])}"))
    elif modo == "neon":
        from . import mitologia
        ev += mitologia.eventos_neon(palabras, fuente, tam, y, 900, ancho, hex_ass, _limpia, fs_ass)
    elif modo == "bloque":
        grupos = _grupos(palabras, int(e.get("palabras", 7)), 38,
                         lambda t: ancho(txt(t), fuente, tam) / 1640)
        for gi, g in enumerate(grupos):
            partes, n = [], 0
            total = sum(len(p["w"]) + 1 for p in g)
            for p in g:
                w = txt(p["w"])
                if total > 22 and n >= total / 2 and r"\N" not in "".join(partes):
                    partes.append(r"\N")
                n += len(p["w"]) + 1
                partes.append(rf"{{\c{res}}}{w}{{\c{col}}}" if enf(p) else w)
            texto = " ".join(partes).replace(r" \N ", r"\N")
            ev.append((1, g[0]["s"] - 0.04, _fin_grupo(grupos, gi), "Sub", rf"{{{_pos(e, x, y)}}}{texto}"))
    elif modo == "clave":
        # solo palabras clave (énfasis, cifras o palabras largas), una a la vez y saltando: el resto lo cuentan los gráficos
        ult, xx = -9.0, (W // 2 if HORIZONTAL else 540)
        for i, p in enumerate(palabras):
            w = _limpia(p["w"])
            if not w or not (enf(p) or any(ch.isdigit() for ch in w) or (len(w) >= 8 and i % 3 == 0)):
                continue
            if p["s"] - ult < 1.3:
                continue
            if any(a0 - 0.2 <= p["s"] <= b0 for a0, b0 in (e.get("evitar") or [])):  # ya hay un gráfico con texto en pantalla
                continue
            fin = min(p["s"] + 0.95, palabras[i + 1]["e"] + 0.5 if i + 1 < len(palabras) else p["e"] + 0.6)
            pal = re.sub(r"^[^\wáéíóúñü%$#@]+|[^\wáéíóúñü%$#@]+$", "", p["w"], flags=re.I) or p["w"]
            t_css = ajustar(txt(pal), fuente, int(tam * 1.3), MAXW)
            rot = -4 if (i % 2) else 3
            ev.append((1, p["s"] - 0.03, fin, "Sub", rf"{{\pos({xx},{y})\fs{fs_ass(fuente, t_css)}\c{res}\frz{rot}\fscx60\fscy60\t(0,90,\fscx115\fscy115)\t(90,170,\fscx100\fscy100)\fad(0,120)}}{txt(pal)}"))
            ult = p["s"]
    else:  # karaoke y maquina
        grupos = _grupos(palabras, int(e.get("palabras", 3)), 20,
                         lambda t: ancho(txt(t), fuente, tam) / (MAXW - 90 if tam >= 95 else 1560))
        for gi, g in enumerate(grupos):
            fin_g = _fin_grupo(grupos, gi)
            for a, pa in enumerate(g):
                ini = pa["s"] - (0.04 if a == 0 else 0)
                fin = g[a + 1]["s"] if a + 1 < len(g) else fin_g
                if fin <= ini:
                    continue
                trozos = []
                for i, p in enumerate(g):
                    w = txt(p["w"])
                    if modo == "maquina" and i > a:
                        trozos.append(rf"{{\alpha&HFF&}}{w}{{\alpha&H00&}}")
                    elif i == a:
                        bump = "" if a == 0 else r"\fscx116\fscy116\t(0,100,\fscx106\fscy106)"
                        trozos.append(rf"{{\c{res}{bump}}}{w}{{\c{col}\fscx100\fscy100}}")
                    elif enf(p):
                        trozos.append(rf"{{\c{res}}}{w}{{\c{col}}}")
                    else:
                        trozos.append(w)
                cab_l = _pos(e, x, y, a == 0)
                ev.append((1, ini, fin, "Sub", "{" + cab_l + "}" + " ".join(trozos)))
            if e.get("subrayado"):
                linea = " ".join(txt(p["w"]) for p in g)
                ancho_l = ancho(linea, fuente, tam)
                if ancho_l <= MAXW:
                    for i, p in enumerate(g):
                        if not enf(p):
                            continue
                        pre = ancho(" ".join(txt(q["w"]) for q in g[:i]) + (" " if i else ""), fuente, tam)
                        wx = x - ancho_l / 2 + pre
                        ev.append((0, p["s"], fin_g, "Trazo", _trazo(wx, y + tam * 0.5, ancho(txt(p["w"]), fuente, tam), int(p["s"] * 100))))

    # Golpes: palabra clave gigante + destello (como en las ediciones a mano)
    if e.get("golpes") and modo != "palabra":
        ventanas = []
        for t0, w in tiempos_golpe(palabras):
            pal = re.sub(r"[.,;:!?…¡¿\"]+", "", txt(w))
            t_css = ajustar(pal, fuente, min(210, tam * 1.8), int(W * 0.68))  # margen para la sacudida y el giro
            ventanas.append((t0, t0 + 0.75))
            # como en TikTok: la palabra clave REEMPLAZA al subtítulo en su mismo lugar (no dos textos a la vez)
            ev.append((4, t0, t0 + 0.75, "Golpe", rf"{{\pos({x if not HORIZONTAL else W // 2},{int(y - tam * 0.05)})\fs{fs_ass(fuente, t_css)}\frz-3\fscx140\fscy140\t(0,100,\fscx94\fscy94)\t(100,180,\fscx100\fscy100)\fad(0,160)}}{pal}"))
            ev.append((5, t0, t0 + 0.18, "Trazo", rf"{{\an7\pos(0,0)\bord0\1c&HFFFFFF&\alpha&H70&\t(0,200,\alpha&HFF&)\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}{{\p0}}"))

        nuevo = []
        for item in ev:  # el subtítulo normal se aparta mientras dura la palabra golpe
            l, a, b, est, t_ = item
            if est not in ("Sub",) and not (est == "Trazo" and l == 0):
                nuevo.append(item)
                continue
            for v0, v1 in ventanas:
                if a < v1 and b > v0:
                    if a < v0:
                        b = min(b, v0)
                    else:
                        a = v1
            if b - a >= 0.06:
                nuevo.append((l, a, b, est, t_))
        ev = nuevo

    # Gancho (texto grande al inicio)
    if gancho:
        g = gancho_txt
        if ancho(g, fuente, tam_g) > 900 and " " in g:
            ws = g.split()
            mitad = max(1, len(ws) // 2)
            g = " ".join(ws[:mitad]) + r"\N" + " ".join(ws[mitad:])
        fin_g = min(2.4, dur_total)
        tam_l = min(ajustar(l, fuente, tam_g, 880) for l in g.split(r"\N"))  # cada línea cabe a lo ancho
        fs_g = rf"\fs{fs_ass(fuente, tam_l)}" if tam_l < tam_g else ""
        ev.append((2, 0.0, fin_g, "Gancho", rf"{{\pos({x},{int(H * (0.15 if edicion.get("gancho_caja") else 0.2))}){fs_g}\fscx60\fscy60\t(0,110,\fscx112\fscy112)\t(110,200,\fscx100\fscy100)\fad(0,220)}}{g}"))

    # Datos en pantalla (fecha, lugar, cifra): etiqueta amarilla que entra de golpe arriba
    for t0, dur, dato in edicion.get("datos", []):
        tam_d = ajustar(dato.upper(), fuente, int(tam_g * 0.74), 820)
        fsd = rf"\fs{fs_ass(fuente, tam_d)}" if tam_d < int(tam_g * 0.74) else ""
        yd = int(H * (0.2 if HORIZONTAL else 0.17))
        ev.append((3, t0, min(dur_total, t0 + dur), "Dato", rf"{{\pos({x},{yd}){fsd}\frz-2\fscx40\fscy40\t(0,120,\fscx108\fscy108)\t(120,200,\fscx100\fscy100)\fad(0,180)}}{_limpia(dato).upper()}"))

    # Encabezado de cada punto de la lista («1. CRONOS») sobre un resplandor rojo
    for t0, dur, cab_ in edicion.get("cabeceras", []):
        ct = _limpia(cab_).upper()
        tam_c = ajustar(ct, fuente, 84, 880)
        b_ = rf"\q2\an5\pos({W // 2},{int(H * 0.085)})\fs{fs_ass(fuente, tam_c)}\fscx60\fscy60\t(0,140,\fscx104\fscy104)\t(140,210,\fscx100\fscy100)\fad(0,200)\shad0"
        ev.append((3, t0, t0 + dur, "Sub", rf"{{{b_}\1a&HFF&\3c&H0000E0&\3a&H20&\bord24\blur20}}{ct}"))
        ev.append((4, t0, t0 + dur, "Sub", rf"{{{b_}\1c&H00FFFFFF&\3c&H00101010&\bord6\blur1}}{ct}"))

    # Título fijo arriba durante todo el video (clips: el gancho no se va)
    if edicion.get("titulo_fijo"):
        tf = _limpia(edicion["titulo_fijo"]).upper()
        partes = tf.split()
        if len(partes) > 3 and ancho(tf, fuente, int(tam_g * 0.7)) > 860:
            mitad = len(partes) // 2
            tf = " ".join(partes[:mitad]) + r"\N" + " ".join(partes[mitad:])
        tam_t = min(ajustar(l, fuente, int(tam_g * 0.7), 860) for l in tf.split(r"\N"))
        ev.append((3, 0.0, dur_total, "TituloFijo", rf"{{\pos({W // 2},{int(H * 0.13)})\fs{fs_ass(fuente, tam_t)}\fscx70\fscy70\t(0,160,\fscx100\fscy100)}}{tf}"))

    # Tarjeta de capítulo (videos largos): pantalla oscurecida + número + título
    for t0, num, titulo in edicion.get("capitulos_txt", []):
        t1 = min(dur_total, t0 + 2.6)
        ev.append((6, t0, t1, "Trazo", rf"{{\an7\pos(0,0)\bord0\shad0\1c&H000000&\alpha&HFF&\t(0,250,\alpha&H50&)\t(2300,2600,\alpha&HFF&)\p1}}m 0 0 l {W} 0 l {W} {H} l 0 {H}{{\p0}}"))
        tam_c = ajustar(_limpia(titulo).upper(), fuente, int(tam_g * 0.95), int(W * 0.8))
        ev.append((7, t0 + 0.1, t1, "CapNum", rf"{{\pos({W // 2},{int(H * 0.4)})\fad(150,250)}}{'CAPÍTULO' if idioma == 'es' else 'KAPITEL' if idioma == 'de' else 'CHAPTER'} {num}"))
        ev.append((7, t0 + 0.2, t1, "Capitulo", rf"{{\pos({W // 2},{int(H * 0.52)})\fs{fs_ass(fuente, tam_c)}\fscx85\fscy85\t(0,250,\fscx100\fscy100)\fad(150,250)}}{_limpia(titulo).upper()}"))

    # Overlay de cámara VHS
    if edicion.get("rec"):
        t = 0.0
        on = True
        while t < dur_total:
            if on:
                ev.append((3, t, min(t + 0.7, dur_total), "Rec", r"{\pos(70,90)\c&H3B3BFF&}● {\c&HFFFFFF&}REC"))
            t += 0.7
            on = not on
        base = datetime.datetime(2026, 11, 30, 3, 12, 7)
        meses = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"] if idioma == "es" else \
                ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
        for s in range(int(dur_total) + 1):
            hora = base + datetime.timedelta(seconds=s)
            ev.append((3, s, min(s + 1, dur_total), "Rec",
                       rf"{{\an1\pos(70,{H - 120})}}AM {hora:%H:%M:%S}\N{meses[hora.month - 1]}. {hora.day:02d} {hora.year}"))
        ev.append((3, 0, dur_total, "Rec", rf"{{\an9\pos({W - 70},90)}}PLAY ▶"))

    lineas = [f"Dialogue: {l},{_t(a)},{_t(b)},{s},,0,0,0,,{t}" for l, a, b, s, t in sorted(ev, key=lambda z: (z[1], z[0]))]
    open(salida, "w", encoding="utf-8").write(cab + "\n".join(lineas) + "\n")
    return salida
