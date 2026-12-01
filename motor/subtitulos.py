"""Genera subtítulos .ass animados a partir de los tiempos de cada palabra.
Un mismo diccionario de estilo sirve para las 3 plantillas y para la creativa de la IA."""
import datetime, re
from functools import lru_cache
from PIL import ImageFont
from .util import hex_ass, W, H, FUENTES

# libass mide la fuente por (ascenso+descenso); esto la iguala a "px" de CSS (lo mismo que ve el panel)
FUENTE = {"Anton": ("Anton-Regular.ttf", 1.733), "Archivo Black": ("ArchivoBlack-Regular.ttf", 1.347),
          "Bangers": ("Bangers-Regular.ttf", 1.757), "Bebas Neue": ("BebasNeue-Regular.ttf", 1.300),
          "Lilita One": ("LilitaOne-Regular.ttf", 1.143), "Luckiest Guy": ("LuckiestGuy-Regular.ttf", 1.226),
          "Permanent Marker": ("PermanentMarker-Regular.ttf", 1.427), "Poppins ExtraBold": ("Poppins-ExtraBold.ttf", 1.762),
          "Poppins SemiBold": ("Poppins-SemiBold.ttf", 1.762), "Rubik Mono One": ("RubikMonoOne-Regular.ttf", 1.238),
          "Special Elite": ("SpecialElite-Regular.ttf", 1.000), "VT323": ("VT323-Regular.ttf", 1.280)}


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


def generar(palabras, estilo, gancho, dur_total, edicion, salida, idioma="es"):
    e = estilo
    may = e.get("mayus", True)
    txt = (lambda w: _limpia(w).upper()) if may else _limpia
    tam = int(e.get("tam", 110))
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
    y = int(H * float(e.get("pos", 0.62)))
    x = W // 2
    marg = 70
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{fuente},{fs_ass(fuente, tam)},{col},{res},{outcol},&H64000000,0,0,0,0,100,100,1,0,{estilo_borde},{outline},{sombra},5,{marg},{marg},0,1
Style: Gancho,{fuente},{fs_ass(fuente, tam_g)},{res},{col},{borde},&H50000000,0,0,0,0,100,100,1,0,1,{max(8, outline if not caja else 10)},{max(4, sombra)},5,60,60,0,1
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
            t_css = ajustar(txt(p["w"]), fuente, tam * (1.18 if enf(p) else 1))
            fs = r"\fs%d" % fs_ass(fuente, t_css) if t_css != tam else ""
            ev.append((1, ini, fin, "Sub", rf"{{{_pos(e, x, y)}{rot}{fs}\c{c}}}{txt(p['w'])}"))
    elif modo == "bloque":
        grupos = _grupos(palabras, int(e.get("palabras", 7)), 38,
                         lambda t: ancho(txt(t), fuente, tam) / 1800)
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
    else:  # karaoke y maquina
        grupos = _grupos(palabras, int(e.get("palabras", 3)), 20,
                         lambda t: ancho(txt(t), fuente, tam) / (900 if tam >= 95 else 1700))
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

    # Gancho (texto grande al inicio)
    if gancho:
        g = gancho_txt
        if ancho(g, fuente, tam_g) > 930 and " " in g:
            ws = g.split()
            mitad = max(1, len(ws) // 2)
            g = " ".join(ws[:mitad]) + r"\N" + " ".join(ws[mitad:])
        fin_g = min(2.4, dur_total)
        ev.append((2, 0.0, fin_g, "Gancho", rf"{{\pos({x},{int(H * 0.2)})\fscx60\fscy60\t(0,110,\fscx112\fscy112)\t(110,200,\fscx100\fscy100)\fad(0,220)}}{g}"))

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
