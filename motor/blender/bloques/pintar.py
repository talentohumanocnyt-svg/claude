"""Pinta las texturas que necesita un video: caras (personaje x emoción x boca), ropa y letreros. Corre con el Python normal (PIL).
Uso: python pintar.py spec.json"""
import json, sys, os, math, random
import texturas as X
from PIL import Image, ImageDraw
T, F = X.T, X.F
N = (28, 20, 24, 255)
ROJO, LENGUA = (110, 20, 35, 255), (235, 95, 105, 255)
EMOCIONES = {  # ceja (+ = pena, - = rabia), altura de ceja, ojos, boca cerrada, boca abierta
    "risa": (3, 0, "abiertos", "sonrisa", "risa"), "sonrisa": (3, 0, "abiertos", "sonrisa", "media"), "triste": (30, 10, "abiertos", "puchero", "llanto"),
    "llanto": (36, 15, "cerrados_t", "puchero", "llanto"), "sorpresa": (10, -50, "grandes", "o", "O"), "miedo": (34, -30, "grandes", "temblor", "llanto"),
    "rabia": (-38, 35, "abiertos", "recta", "grito"), "picaro": (-14, 0, "medio", "lado", "media"), "feliz": (8, -15, "cerrados", "sonrisa", "risa")}


def boca(d, tipo, col):
    if tipo == "risa":
        d.pieslice((330, 500, 694, 860), 0, 180, fill=ROJO, outline=N, width=18); d.rectangle((365, 682, 660, 722), fill=(255,) * 4)
        d.ellipse((420, 770, 604, 850), fill=LENGUA); d.line((326, 680, 698, 680), fill=N, width=20)
    elif tipo == "media":
        d.pieslice((385, 590, 639, 800), 0, 180, fill=ROJO, outline=N, width=16); d.rectangle((412, 697, 612, 722), fill=(255,) * 4); d.line((382, 695, 642, 695), fill=N, width=18)
    elif tipo in ("o", "O"):
        h = 50 if tipo == "o" else 110
        d.ellipse((512 - h * .8, 740 - h, 512 + h * .8, 740 + h), fill=ROJO, outline=N, width=18)
    elif tipo == "llanto":
        d.pieslice((350, 650, 674, 980), 180, 360, fill=ROJO, outline=N, width=18); d.line((346, 815, 678, 815), fill=N, width=18); d.ellipse((430, 755, 594, 810), fill=LENGUA)
    elif tipo == "grito":
        d.rounded_rectangle((350, 660, 674, 850), 50, fill=ROJO, outline=N, width=18); d.rectangle((380, 676, 644, 712), fill=(255,) * 4); d.rectangle((380, 800, 644, 834), fill=(255,) * 4)
    elif tipo == "puchero": d.arc((410, 720, 614, 880), 205, 335, fill=col, width=24)
    elif tipo == "recta": d.line((410, 745, 614, 745), fill=col, width=26)
    elif tipo == "lado": d.arc((400, 560, 680, 770), 20, 110, fill=col, width=26)
    elif tipo == "temblor": d.line([(400 + i * 28, 745 + (16 if i % 2 else -16)) for i in range(9)], fill=col, width=22, joint="curve")
    else: d.arc((380, 540, 644, 760), 25, 155, fill=col, width=26)


def cara(quien, rasgos, emo, estado):
    ruta = f"{T}/k_{quien}_{emo}_{estado}.png"
    im = Image.new("RGBA", (1024, 1024), (0,) * 4); d = ImageDraw.Draw(im)
    ceja, alto, ojos, cerr, abi = EMOCIONES[emo]
    if rasgos.get("espanto"):  # cuencas oscuras
        for sx in (-1, 1): d.ellipse((512 + sx * 190 - 125, 290, 512 + sx * 190 + 125, 590), fill=(60, 66, 84, 255))
    for sx in (-1, 1):
        cx = 512 + sx * 190; g = 1.18 if ojos == "grandes" else 1
        if estado == "p" and not ojos.startswith("cerrados"): d.line((cx - 78, 450, cx + 78, 450), fill=N, width=24)
        elif ojos == "cerrados": d.arc((cx - 85, 390, cx + 85, 540), 195, 345, fill=N, width=28)
        elif ojos == "cerrados_t": d.arc((cx - 85, 340, cx + 85, 490), 15, 165, fill=N, width=28)
        else:
            w, a, b = 78 * g, 435 - 105 * g, 435 + 105 * g
            d.ellipse((cx - w, a, cx + w, b), fill=(255,) * 4, outline=N, width=16); p = .62 if ojos == "grandes" else 1
            d.ellipse((cx - 42 * p + 8, 452 - 68 * p, cx + 42 * p + 8, 452 + 68 * p), fill=N); d.ellipse((cx - 2, 405, cx + 28, 440), fill=(255,) * 4)
            if ojos == "medio": d.chord((cx - w, a, cx + w, b), 196, 344, fill=tuple(int(c * .72) for c in rasgos["piel"]) + (255,), outline=N, width=14)
        y, dy = 265 + alto, ceja * sx
        if not rasgos.get("sincejas"): d.line((cx - 85, y - dy, cx + 85, y + dy), fill=tuple(rasgos.get("pelo", N[:3])) + (255,), width=34)
        if not rasgos.get("espanto"): d.ellipse((cx - 60 + sx * 120, 560, cx + 60 + sx * 120, 630), fill=(240, 110, 110, 110))
    boca(d, abi if estado == "a" else cerr, (200, 40, 70, 255) if rasgos.get("labios") else N)
    if rasgos.get("bigote"):
        for x in (330, 504): d.pieslice((x, 590, x + 190, 730), 180, 360, fill=tuple(rasgos.get("pelo", N[:3])) + (255,))
    if rasgos.get("gafas"):
        for sx in (-1, 1): d.ellipse((512 + sx * 190 - 125, 320, 512 + sx * 190 + 125, 560), outline=(60, 40, 30, 255), width=20)
        d.line((447, 430, 577, 430), fill=(60, 40, 30, 255), width=20)
    if rasgos.get("arrugas"):
        for sx in (-1, 1): d.arc((512 + sx * 300 - 60, 470, 512 + sx * 300 + 60, 560), 200 if sx > 0 else 250, 290 if sx > 0 else 340, fill=(120, 80, 60, 200), width=10)
    im.resize((512, 512), Image.LANCZOS).save(ruta)


def letrero(nombre, txt, estilo):
    W, H = 1400, 520
    fondo, tinta, somb, letra = {"aviso": ((250, 244, 226), (205, 40, 45), (255, 210, 90), "LuckiestGuy-Regular.ttf"), "cuaderno": ((252, 250, 240), (30, 60, 150), (252, 250, 240), "PermanentMarker-Regular.ttf"),
                                 "verde": ((20, 110, 70), (255, 255, 255), (8, 60, 40), "Anton-Regular.ttf"), "fiesta": ((120, 40, 190), (255, 230, 60), (60, 10, 110), "Bangers-Regular.ttf")}.get(estilo, ((250, 244, 226), (205, 40, 45), (255, 210, 90), "LuckiestGuy-Regular.ttf"))
    im = Image.new("RGB", (W, H), fondo); d = ImageDraw.Draw(im)
    if estilo == "cuaderno":
        for y in range(70, H, 62): d.line((0, y, W, y), fill=(170, 200, 235), width=4)
        d.line((120, 0, 120, H), fill=(235, 130, 140), width=6)
    else: d.rounded_rectangle((18, 18, W - 18, H - 18), 30, outline=tinta, width=14)
    pal = txt.split(); mejor = None
    for n in (1, 2, 3):  # reparte en 1-3 renglones y usa el que permita la letra más grande
        if n > len(pal): break
        lar, filas = sum(map(len, pal)) / n, [""]
        for w in pal:
            if len(filas[-1]) >= lar * .85 and len(filas) < n: filas.append("")
            filas[-1] = (filas[-1] + " " + w).strip()
        tam = int((H - 90) / n * .86)
        while tam > 30 and max(F(letra, tam).getlength(f) for f in filas) > W - (230 if estilo == "cuaderno" else 130): tam -= 4
        if not mejor or tam > mejor[0]: mejor = (tam, filas)
    tam, filas = mejor; fo = F(letra, tam)
    for i, f in enumerate(filas):
        y = H / 2 + (i - (len(filas) - 1) / 2) * tam * 1.08
        d.text((W / 2 + 6, y + 6), f, font=fo, fill=somb, anchor="mm"); d.text((W / 2, y), f, font=fo, fill=tinta, anchor="mm", stroke_width=0 if estilo == "cuaderno" else 4, stroke_fill=somb if sum(somb) < 300 else tinta)
    im.save(f"{T}/{nombre}.png")


def liso(nombre, base, boton=True):
    im = Image.new("RGB", (1024, 1024), base); d = ImageDraw.Draw(im); osc = tuple(int(c * .8) for c in base)
    if boton:
        d.rectangle((500, 0, 524, 1024), fill=osc)
        for y in range(150, 1024, 190): d.ellipse((497, y, 527, y + 30), fill=(250, 245, 230))
    im.save(f"{T}/camisa_{nombre}.png")


def delantal(nombre, camisa, tela):
    im = Image.new("RGB", (1024, 1024), camisa); d = ImageDraw.Draw(im)
    d.rectangle((210, 330, 814, 1024), fill=tela); d.line((230, 340, 330, 0), fill=tela, width=50); d.line((794, 340, 694, 0), fill=tela, width=50)
    d.rounded_rectangle((350, 620, 674, 850), 24, outline=tuple(int(c * .75) for c in tela), width=12); im.save(f"{T}/camisa_{nombre}.png")


def policia():
    im = Image.new("RGB", (1024, 1024), (196, 224, 40)); d = ImageDraw.Draw(im)
    d.rectangle((0, 420, 1024, 520), fill=(225, 228, 232)); d.rectangle((0, 760, 1024, 850), fill=(225, 228, 232)); d.rectangle((495, 0, 529, 1024), fill=(40, 60, 40))
    d.rounded_rectangle((620, 190, 850, 350), 20, fill=(40, 60, 40)); d.text((735, 270), "LEY", font=F("Anton-Regular.ttf", 100), fill=(255, 255, 255), anchor="mm"); im.save(f"{T}/camisa_policia.png")


def harapo():
    random.seed(8); im = Image.new("RGB", (1024, 1024), (226, 230, 238)); d = ImageDraw.Draw(im)
    for _ in range(46):
        x, y = random.randint(0, 1024), random.randint(0, 1024); d.line((x, y, x + random.randint(-50, 50), y + random.randint(90, 300)), fill=(188, 196, 212), width=random.randint(8, 22))
    im.save(f"{T}/camisa_harapo.png")


def escamas():
    im = Image.new("RGB", (1024, 1024), (70, 140, 70)); d = ImageDraw.Draw(im)
    for j, y in enumerate(range(-40, 1064, 84)):
        for x in range(-60 + (j % 2) * 60, 1084, 120): d.pieslice((x, y, x + 120, y + 130), 0, 180, fill=(88, 164, 84), outline=(46, 100, 50), width=8)
    d.rounded_rectangle((300, 60, 724, 1100), 190, fill=(214, 220, 150))
    for y in range(170, 1024, 110): d.line((330, y, 694, y), fill=(178, 186, 110), width=12)
    im.save(f"{T}/camisa_caiman.png")


def main():
    spec = json.load(open(sys.argv[1]))
    from elenco import ELENCO
    liso("abuela", (176, 136, 214)); delantal("tendero", (240, 240, 235), (30, 110, 190)); policia(); harapo(); escamas(); X.rayas("vecino", (235, 90, 60), (255, 235, 200), 9); liso("vecina", (255, 190, 60), False); liso("silbon", (44, 40, 52))
    vistos = set()
    for t in spec["tomas"]:
        for p in t["personajes"]:
            for e in {p["emocion"]} | ({p["emocion2"]} if p.get("emocion2") else set()):
                for s in "cap":
                    if (p["quien"], e, s) not in vistos: vistos.add((p["quien"], e, s)); cara(p["quien"], ELENCO[p["quien"]]["rasgos"], e, s)
    for i, t in enumerate(spec["tomas"]):
        if t.get("letrero"): letrero(f"l_{i:02d}", t["letrero"], t.get("letrero_estilo", "aviso"))


if __name__ == "__main__": main()
