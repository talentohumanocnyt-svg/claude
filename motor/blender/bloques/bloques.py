"""Render del estilo «Barrio 3D»: lee spec.json (tomas ya validadas, con los tiempos de la voz) y escribe un JPG por cuadro.
Uso: python bloques.py -- --spec spec.json --out carpeta [--desde N --hasta M --paso P]"""
import sys, os, json, math, random, time, argparse
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import barrio as K
from barrio import *
from elenco import ELENCO
S, C = math.sin, math.cos
suav = lambda u: (lambda x: x * x * (3 - 2 * x))(max(0.0, min(1.0, u)))
def rebote(u):  # entra, se pasa un poco y vuelve
    u = max(0.0, min(1.0, u)); return 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2
FPS = 24

# ------------------------------------------------------------------ utilidades
def unir(objs):
    """Junta mallas quietas: miles de piezas sueltas hacen lento cada cuadro."""
    bpy.context.view_layer.update(); bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in objs if o.type in ("MESH", "CURVE") and not o.hide_render]
    if not objs: return None
    for o in objs: o.hide_viewport = False; o.select_set(True)
    act = next((o for o in objs if o.type == "MESH"), objs[0]); bpy.context.view_layer.objects.active = act
    bpy.ops.object.convert(target='MESH')
    if len(objs) > 1: bpy.ops.object.join()
    return bpy.context.view_layer.objects.active

def arbol_de(o): return [o] + [x for h in o.children for x in arbol_de(h)]
def visible(o, v):
    for x in arbol_de(o): x.hide_render = not v

def compactar(root):
    """Une las piezas de cada hueso del muñeco, menos la cara (cambia de dibujo) y las telas (su textura depende de la pieza)."""
    for e in [x for x in arbol_de(root) if x.type == "EMPTY"]:
        hs = [o for o in e.children if o.type == "MESH" and not o.hide_render and not o.get("suelto") and not (o.data.materials and o.data.materials[0].name.startswith(("tela", "calco")))]
        cort = [o for o in e.children if o.type == "MESH" and o.hide_render]
        mods = [o for o in hs if any(m.type == "BOOLEAN" for m in o.modifiers)]
        if len(hs) > 1 or mods: unir(hs)
        for o in cort: bpy.data.objects.remove(o)

# ------------------------------------------------------------------ cabezas y accesorios propios
def pelo_corto(he, c="1F1512"):
    suave((.98, .9, .34), (0, .05, .84), c, .15, parent=he, rough=.9); suave((.96, .36, .6), (0, .33, .6), c, .15, parent=he, rough=.9)
def pelo_abuela(he):
    c = "E4E4EA"; suave((1.0, .92, .42), (0, .07, .78), c, .2, parent=he, rough=.95); suave((.98, .4, .7), (0, .33, .5), c, .18, parent=he, rough=.95); ball(.25, (0, .2, 1.1), c, parent=he, rough=.95)
def gorra(he):
    suave((1.02, .95, .3), (0, .04, .86), "2F4030", .13, parent=he); suave((.9, .5, .07), (0, -.5, .76), "17181C", .03, (r(8), 0, 0), he); ball(.09, (0, -.46, .92), "FFD43B", (1, .5, 1), parent=he, metal=.9, rough=.25)
def pelo_vecina(he):
    c = "5A2E1E"; suave((1.0, .92, .4), (0, .06, .8), c, .19, parent=he); suave((1.0, .42, 1.25), (0, .36, .22), c, .18, parent=he)
    for s in (-1, 1): suave((.2, .5, 1.05), (s * .5, -.06, .28), c, .08, parent=he); cil(.1, .03, (s * .56, -.3, .0), "FF4D6D", rot=(0, r(90), 0), parent=he, rough=.3)
def pelo_llorona(he):
    c = "14141A"; suave((1.02, .94, .36), (0, .05, .82), c, .17, parent=he, rough=.45); suave((1.06, .34, 1.9), (0, .4, -.1), c, .14, parent=he, rough=.45); random.seed(4)
    for s in (-1, 1):
        for k in range(4): suave((.13, .15, 1.15 + .2 * (k % 2)), (s * (.36 + .055 * k), -.4 + .15 * k, .3 - .07 * k), c, .05, (0, r(-s * 3), 0), he, rough=.45)
def vestido(m):
    b = m["cuerpo"]; cil(.78, 1.35, (0, .02, -.45), "DDE2EC", .45, parent=b, seg=24, rough=.95)
    for h in m["piernas"]: visible(h, False); [x.__setitem__("nunca", 1) for x in arbol_de(h)]
def cabeza_caiman(he):
    c = "4F9150"; suave((.8, .8, .3), (0, -.55, .18), c, .13, parent=he, rough=.6); suave((.74, .74, .12), (0, -.55, .02), "D6DC96", .05, parent=he)
    for s in (-1, 1):
        ball(.06, (s * .2, -.9, .34), "2E5A30", parent=he); ball(.2, (s * .25, -.14, .92), c, parent=he)
        for k in range(4): cil(.045, .12, (s * .36, -.3 - k * .17, .06), "FFFFFF", .005, (r(180), 0, 0), he, seg=8)
    for k in range(4): cil(.1, .2, (0, .1 + k * .12, .95 - k * .14), "3E7A40", .01, (r(-20 - k * 18), 0, 0), he, seg=6)
def cola_caiman(b):
    for k in range(7): suave((.5 - k * .06, .36, .42 - k * .05), (S(k * .4) * .16, .4 + k * .27, .0 - k * .1), "5FA35A", .12, parent=b)
def sombrero_silbon(he): cil(1.05, .05, (0, 0, .84), "1B1820", parent=he, rough=.9); cil(.5, .5, (0, 0, 1.08), "1B1820", .38, parent=he, rough=.9); cil(.51, .1, (0, 0, .92), "6B1A22", parent=he)
def saco(b): ball(.5, (.5, .55, .65), "A98B5C", (1, .85, 1.25), parent=b, rough=.95); cil(.16, .2, (.5, .5, 1.3), "8A6F46", .2, parent=b, rough=.95)
CABEZA = {"heroe": capucha_titi, "tio": sombrero, "seno": pelo_mona, "nino": pelo_nino, "abuela": pelo_abuela, "tendero": pelo_corto, "policia": gorra, "vecina": pelo_vecina, "vecino": pelo_corto, "llorona": pelo_llorona, "caiman": cabeza_caiman, "silbon": sombrero_silbon}

# ------------------------------------------------------------------ cosas en la mano
def m_cuaderno(e): suave((.5, .1, .66), (0, -.2, -.6), "1E58B8", .03, parent=e, rough=.4); box((.44, .03, .58), (0, -.26, -.6), "FBFAF0", .01, parent=e); [box((.34, .01, .02), (0, -.28, -.42 - k * .08), "7FA8D8", 0, parent=e) for k in range(5)]
def m_micro(e): cil(.06, .5, (0, -.16, -.5), "22232A", .045, (r(70), 0, 0), e, metal=.5, rough=.3); ball(.13, (0, -.42, -.42), "B8BCC6", parent=e, metal=.9, rough=.35)
def m_billetes(e): [suave((.56, .03, .27), (0, -.18 - .03 * k, -.58), "8CCB7E" if k % 2 else "6FB86A", .01, (r(10), r(-28 + k * 18), 0), e) for k in range(4)]
def m_celular(e): suave((.27, .06, .5), (0, -.22, -.55), "15161C", .03, parent=e, rough=.2); box((.23, .02, .44), (0, -.262, -.55), "9FD8FF", .01, parent=e, emit=1.2)
def m_chancleta(e): suave((.27, .62, .07), (0, -.3, -.55), "F06595", .03, (r(50), 0, 0), e); suave((.3, .08, .12), (0, -.38, -.46), "1C7ED6", .03, (r(50), 0, 0), e)
def m_escoba(e): cil(.035, 2.0, (0, -.1, -.5), "C8893E", rot=(r(90), 0, 0), parent=e); suave((.46, .3, .34), (0, -1.1, -.5), "F2C14E", .05, parent=e, rough=1)
MANO = {"arepa": arepa, "cuaderno": m_cuaderno, "microfono": m_micro, "billetes": m_billetes, "celular": m_celular, "chancleta": m_chancleta, "escoba": m_escoba}

# ------------------------------------------------------------------ interiores
SALA, TIENDA = -200.0, -300.0
def piso(y0, a, b, n=9):
    box((9, 15, .2), (0, y0 - 3, -.11), a, 0, rough=.25)
    for i in range(n):
        for j in range(-6, n):
            if (i + j) % 2: box((.98, .98, .02), (-4 + i, y0 - 4.5 + j, .0), b, .005, rough=.22)
def cuarto(y0, pared, zocalo):
    for x, y, w, d in ((0, y0 + 2.6, 9, .2), (-4.0, y0 - 2, .2, 13), (4.0, y0 - 2, .2, 13)):
        box((w, d, 13), (x, y, 6.5), pared, 0, rough=.9); box((w + .04, d + .04, 1.0), (x, y, .5), zocalo, .01, rough=.5)
    for i in range(16): box((.5, .06, .5), (-3.75 + i * .5, y0 + 2.47, 1.15), "FFFFFF" if i % 2 else zocalo, .01, (0, r(45), 0), rough=.4)
def sala():
    y = SALA; piso(y, "F3E9D2", "D9534F"); cuarto(y, "F2994A", "1FA3A0")
    suave((2.5, 1, .5), (-1.9, y + 1.8, .45), "7B4BB3", .16); suave((2.5, .35, 1.1), (-1.9, y + 2.2, .95), "7B4BB3", .16)
    for s in (-1, 1): suave((.34, 1, .8), (-1.9 + s * 1.25, y + 1.8, .55), "6A3DA0", .14); suave((.6, .2, .55), (-1.9 + s * .6, y + 1.75, .95), ["FFD43B", "FF6B9A"][s > 0], .1, (r(-12), 0, 0))
    ventana(1.9, y + 2.5, 2.5, 1.5, 1.5)
    for s in (-1, 1): suave((.5, .12, 1.9), (1.9 + s * .85, y + 2.3, 2.45), "FF6B6B", .05)
    suave((1.5, .6, .8), (2.4, y + 1.9, .4), "8B5A2B", .05); suave((1.2, .5, .85), (2.4, y + 1.9, 1.24), "2A2B33", .08); box((.95, .03, .62), (2.4, y + 1.63, 1.26), "8FD3FF", .02, emit=1.0)
    for s in (-1, 1): cil(.015, .7, (2.4 + s * .16, y + 1.9, 1.95), "C8CCD2", rot=(0, r(s * 28), 0))
    placa("cuadro.png", 1.1, .9, (-1.9, y + 2.45, 2.9), marco="D4A017") if os.path.exists(os.path.join(T, "cuadro.png")) else None
    cil(.05, 1.5, (-3.4, y + .9, .75), "E8EAED"); cil(.3, .06, (-3.4, y + .9, .04), "E8EAED"); cil(.5, .16, (-3.4, y + .8, 1.75), "4DABF7", rot=(r(90), 0, 0)); ball(.1, (-3.4, y + .7, 1.75), "FFFFFF")
    cil(.01, 1, (0, y - .2, 4.2), "1A1A1E"); ball(.17, (0, y - .2, 3.65), "FFE9B0", emit=5); cil(.28, .5, (3.3, y + .7, .25), "B5532F", .36); [ball(.3, (3.3 + .2 * C(a), y + .7 + .2 * S(a), .8 + .12 * k), "2F9E44", (1, 1, .8)) for k, a in enumerate((0, 2, 4))]
def tienda():
    y = TIENDA; piso(y, "EFEFEA", "2F80C2"); cuarto(y, "FFE08A", "C92A2A"); random.seed(12)
    for z in (1.5, 2.25, 3.0, 3.7):
        box((7.4, .55, .08), (0, y + 2.2, z), "8B5A2B", .02); x = -3.5
        while x < 3.5:
            w = random.choice([.2, .26, .34]); c = random.choice(["E03131", "FFD43B", "2F9E44", "1C7ED6", "F76707", "F8F6F0", "E64980", "12B886"])
            (cil(w * .48, .46, (x, y + 2.05, z + .27), c, w * .4, seg=16, rough=.3) if random.random() < .5 else suave((w, .3, random.choice([.36, .46])), (x, y + 2.05, z + .25), c, .03, rough=.4)); x += w + .08
    suave((5.2, .9, 1.25), (.4, y + .5, .62), "1F8A70", .06); suave((5.5, 1.1, .12), (.4, y + .5, 1.3), "F8F6F0", .05, rough=.25)
    for i in range(6): suave((.72, .05, .8), (-1.7 + i * .84, y + .03, .62), "26A583", .03)
    suave((.7, .5, .4), (2.2, y + .5, 1.55), "C92A2A", .08); cil(.24, .05, (2.2, y + .45, 1.8), "DDE1E6", metal=.8, rough=.25)
    for i in range(3): cil(.17, .5, (-1.9 + i * .42, y + .45, 1.6), "DFF3F8", seg=20, rough=.1); ball(.13, (-1.9 + i * .42, y + .45, 1.5), ["FF6B6B", "FFD43B", "51CF66"][i]); cil(.18, .07, (-1.9 + i * .42, y + .45, 1.88), "E03131")
    for x in (-2, 0, 2): cil(.01, .7, (x, y, 4.3), "1A1A1E"); ball(.13, (x, y, 3.9), "FFE9B0", emit=5); cil(.3, .16, (x, y, 4.02), "C92A2A", .08)
    for i in range(5): cil(.02, .5, (-3.3 + i * .25, y + .9, 3.1), "C8893E"); [ball(.09, (-3.3 + i * .25 + .05 * C(a), y + .85, 2.8 + .1 * a), "FFD43B", (1, 1, 1.6)) for a in range(3)]

# ------------------------------------------------------------------ mundo
class Mundo:
    def __init__(s, spec):
        s.spec = spec; usados = {t["set"] for t in spec["tomas"]}; t0 = time.time(); s.fijos = {}
        if usados & {"calle", "puesto", "pico"}:
            a = set(bpy.data.objects); barrio(); fritera((-2.2, .6, 0), 24); s.fijos["calle"] = unir([o for o in bpy.data.objects if o not in a])
        for n, f in (("sala", sala), ("tienda", tienda)):
            if n in usados: a = set(bpy.data.objects); f(); s.fijos[n] = unir([o for o in bpy.data.objects if o not in a])
        for o in [o for o in bpy.data.objects if o.type == "EMPTY" and not o.children]: bpy.data.objects.remove(o)
        s.sillas = []
        for _ in range(2): a = set(bpy.data.objects); silla((0, 0, 0), 0, ["E03131", "1C7ED6"][_]); n = [o for o in bpy.data.objects if o not in a]; rt = [o for o in n if o.type == "EMPTY"][0]; unir([o for o in n if o.type == "MESH"]); s.sillas.append(rt)
        s.gente, s.items, s.mats = {}, {}, {}
        for t in spec["tomas"]:
            for p in t["personajes"]: s.persona(p["quien"]); p.get("mano", "nada") != "nada" and s.item(p["quien"], p["mano"])
        s.extras = []
        if "calle" in s.fijos:
            for i, (x, y, q) in enumerate(((-1.75, 5.6, "vecino"), (1.7, 5.2, "vecina"), (.55, 7.4, "tendero"), (-.75, 8.3, "nino"))):
                m = s.crear(q, emo="sonrisa"); m["root"].location = (x, y, 0); m["x0"] = (x, y, 0); s.extras.append(m)
        ambiente(); s.cam = sc.camera; s.cam.data.sensor_fit = 'AUTO'
        s.sol = next(o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"); s.areas = [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "AREA"]
        s.luz_int = []
        for y in (SALA, TIENDA):
            luz_area((-2.2, y - 4.5, 4.2), 330, "FFE7C4", (0, y, 1.6), 3.5); luz_area((2.6, y - 2.5, 4.3), 170, "FFD9A8", (0, y + 1, 1.5), 2)
        s.luz_int = [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "AREA" and o not in s.areas]
        for o in s.areas + s.luz_int: o["e0"] = o.data.energy
        s.nubes = [o for o in bpy.data.objects if o.type == "MESH" and o.location.y > 40 and o.parent is None and o not in s.fijos.values()]
        s.letreros = {}
        for i, t in enumerate(spec["tomas"]):
            if t.get("letrero"): e = placa(f"l_{i:02d}.png", 4.1, 1.52, (0, 0, 0), marco="FFD43B" if t.get("letrero_estilo") != "cuaderno" else "1E58B8", g=.1); s.letreros[i] = e
        s.estrellas = []
        random.seed(2)
        if any(t["hora"] == "noche" for t in spec["tomas"]):
            a = [ball(random.uniform(.12, .3), (random.uniform(-45, 45), 90, random.uniform(14, 75)), "FFFFFF", emit=6) for _ in range(90)] + [ball(4.2, (11, 88, 44), "FFF6D8", emit=2.2)]; s.estrellas = [unir(a)]
        s.particulas = s._particulas({t["efecto"] for t in spec["tomas"] if t["efecto"] != "apagon"})
        K.ajustes(spec["ancho"], spec["alto"], spec["muestras"]); sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 95
        for m in bpy.data.materials:  # focos y bombillos se ven encendidos, pero la luz la ponen las lámparas: menos ruido y más rápido
            m.cycles.emission_sampling = "NONE"
        sc.cycles.denoising_prefilter = 'FAST'; sc.cycles.denoising_quality = 'BALANCED'
        for o in s.luz_int: o.visible_glossy = False
        s.hora = None; print("mundo armado", round(time.time() - t0, 1), "s", len(bpy.data.objects), "objetos", flush=True)

    def _particulas(s, tipos):
        random.seed(6); P = {}
        for t in tipos - {"ninguno"}:
            L = []
            n = {"lluvia": 150, "confeti": 110, "billetes": 46, "lagrimas": 120, "notas": 14}[t]
            for i in range(n):
                if t == "lluvia": o = box((.018, .018, .42), (0, 0, 0), "BFE3FF", .004, emit=.5)
                elif t == "confeti": o = box((.1, .012, .07), (0, 0, 0), ["FF4D6D", "FFD43B", "4DD4AC", "5FA8FF", "B388EB"][i % 5], 0)
                elif t == "billetes": o = suave((.5, .015, .24), (0, 0, 0), "7CC576", .005)
                elif t == "lagrimas": o = ball(random.uniform(.03, .058), (0, 0, 0), "8FD3FF", (1, 1, 1.4), emit=.5, rough=.1)
                else:
                    c = ["FFD43B", "FF4D6D", "4DD4AC", "FFFFFF"][i % 4]; a = ball(.13, (0, 0, 0), c, (1.2, .6, .9), emit=.6); b = box((.035, .035, .5), (.13, 0, .25), c, .01, emit=.6); d = box((.2, .035, .08), (.21, 0, .48), c, .01, (0, r(25), 0), emit=.6); o = unir([a, b, d])
                o["r"] = [random.random() for _ in range(5)]; L.append(o)
            P[t] = L
        return P

    def crear(s, q, emo="sonrisa"):
        d = ELENCO[q]; a = set(bpy.data.materials)
        cara0 = {"heroe": "heroe"}.get(q, "heroe")
        m = muneco((0, 0, 0), piel=d["piel"], camisa=d["camisa"], manga=d["manga"], pant=d["pant"], zap=d["zap"] if d["zap"] != "x" else "FFFFFF", cara=cara0, s=d["s"])
        CABEZA[q](m["cabeza"])
        if q == "llorona": vestido(m)
        if q == "caiman": cola_caiman(m["cuerpo"])
        if q == "silbon": saco(m["cuerpo"])
        m["codos"] = [next(c for c in b.children if c.type == "EMPTY") for b in m["brazos"]]; m["rodillas"] = [next(c for c in p.children if c.type == "EMPTY") for p in m["piernas"]]
        compactar(m["root"]); m["q"] = q; m["s"] = d["s"]; m["semilla"] = sum(map(ord, q)) % 97
        m["cara"] = next(o for o in m["cabeza"].children if o.type == "MESH" and o.data.materials[0].name.startswith("calco")); m["cara"].data = m["cara"].data.copy()
        if q == "caiman": m["cara"].location.z += .2; m["cara"].scale = (.8, 1, .8)
        s.cara(m, emo, "c"); return m

    def cara(s, m, emo, est):
        k = f"k_{m['q']}_{emo}_{est}"
        if not os.path.exists(os.path.join(T, k + ".png")): k = f"k_{m['q']}_sonrisa_{est}"
        if not os.path.exists(os.path.join(T, k + ".png")): return
        if k not in s.mats: o = calco(os.path.join(T, k + ".png"), (.01, .01), (0, 50, -5)); s.mats[k] = o.data.materials[0]; bpy.data.objects.remove(o)
        if m["cara"].data.materials[0] is not s.mats[k]: m["cara"].data.materials[0] = s.mats[k]

    def persona(s, q):
        if q not in s.gente: s.gente[q] = s.crear(q)
        return s.gente[q]

    def item(s, q, n):
        if (q, n) not in s.items: e = empty((0, 0, 0), s.gente[q]["codos"][1]); MANO[n](e); unir([o for o in e.children]); s.items[(q, n)] = e
        return s.items[(q, n)]

    def poner_hora(s, noche, interior):
        if s.hora == (noche, interior): return
        s.hora = (noche, interior); nt = sc.world.node_tree; rmp = next(n for n in nt.nodes if n.type == "VALTORGB"); bg = nt.nodes["Background"]
        rmp.color_ramp.elements[0].color = lin("3A3F8F" if noche else "BFE4FF"); rmp.color_ramp.elements[1].color = lin("0B1030" if noche else "2F7FE0")
        bg.inputs["Strength"].default_value = .5 if noche else .75
        s.sol.data.energy = .55 if noche else 4.2; s.sol.data.color = lin("9DB4FF" if noche else "FFE2B0")[:3]
        for o in s.areas: o.data.energy = 0 if interior else o["e0"] * (1.9 if noche else 1); o.hide_render = interior; o.data.color = lin("FFC890" if noche else "FFF1DC")[:3]
        for o in s.luz_int: o.hide_render = not interior
        for o in s.nubes: o.hide_render = noche or interior
        for o in s.estrellas: o.hide_render = not noche or interior
        v = MATS.get(("27465C", .08, 0.0, .3))
        if v: b = v.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = lin("FFC56B"); b.inputs["Emission Strength"].default_value = 1.6 if noche and not interior else 0
        sc.view_settings.exposure = .55 if noche and not interior else .25

# ------------------------------------------------------------------ poses
def brazo(m, lado, adel=0, fuera=8, codo=-14, giro=0):
    """adel: 0 abajo, 90 al frente, 180 arriba. fuera: se abre del cuerpo. lado 0 izquierda de la imagen, 1 derecha."""
    sg = 1 if lado else -1; a = r(adel); m["brazos"][lado].rotation_euler = (-a, -sg * r(fuera) * C(a), sg * r(giro)); m["codos"][lado].rotation_euler.x = r(codo)
def pierna(m, lado, adel=0, rod=0, fuera=0):
    sg = 1 if lado else -1; m["piernas"][lado].rotation_euler = (-r(adel), -sg * r(fuera), 0); m["rodillas"][lado].rotation_euler.x = r(rod)
def tronco(m, x=0, y=0, z=0): m["cuerpo"].rotation_euler = (r(x), r(y), r(z))
def cab(m, x=0, y=0, z=0): m["cabeza"].rotation_euler = (r(x), r(y), r(z))

def actuar(m, acc, t, dur, hab, lado):
    """Pone la pose del muñeco en el segundo t de la toma. Devuelve (dx, dy, dz, giro) de la raíz."""
    f = m["semilla"] * .7; e = rebote(t / .38); dz = dx = dy = gz = 0.0; v = 1 if hab else .25; R = 2 * math.pi
    for l in (0, 1): brazo(m, l, 4 * S(t * 2.2 + f + l), 9, -16); pierna(m, l)
    tronco(m, 1.2 * S(t * 2.4 + f), 1.5 * S(t * 1.7 + f), 2 * S(t * 1.1 + f)); cab(m, 3 * v * S(t * 7.5 + f), 4 * v * S(t * 4.1 + f), 5 * S(t * 1.6 + f))
    if acc == "habla":
        brazo(m, 0, 52 * e + 24 * v * S(t * 6.2 + f), 24, -58 + 22 * v * S(t * 6.2)); brazo(m, 1, 66 * e + 30 * v * S(t * 5.3 + f + 1.4), 26, -52 + 26 * v * S(t * 5.3 + 2)); tronco(m, 4 * v * S(t * 6.2), 6 * v * S(t * 3.1 + f), 10 * v * S(t * 2.3 + f)); dz = .05 * v * abs(S(t * 6.2))
    elif acc == "saluda": brazo(m, 1, 165 * e, 20 + 20 * S(t * 11), -18 - 12 * S(t * 11)); tronco(m, 0, -4 * S(t * 5.5)); dz = .05 * abs(S(t * 5.5))
    elif acc == "senala": brazo(m, 1 if lado <= 0 else 0, 88 * e, 30, -4); tronco(m, 6 * e, 0, -10 * lado); cab(m, 3 * S(t * 6))
    elif acc in ("camina", "corre"):
        w = R * (1.9 if acc == "camina" else 3.0); A = 30 if acc == "camina" else 48
        for l in (0, 1): q = S(t * w + math.pi * l); pierna(m, l, A * q, max(0, -A * 1.3 * C(t * w + math.pi * l))); brazo(m, l, -A * 1.1 * q, 10, -25 if acc == "camina" else -80)
        dz = .07 * abs(C(t * w)); tronco(m, 4 if acc == "camina" else 12, 0, 6 * S(t * w)); k = suav(t / max(.6, dur * .75))
        if acc == "camina": dx = (1 - k) * 2.3 * (lado or -1); dy = (1 - k) * .5; gz = (1 - k) * (-55 * (lado or -1))
        else: dy = (1 - k) * 2.4
        if k >= .999 and acc == "camina": actuar(m, "habla" if hab else "quieto", t, dur, hab, lado); return 0, 0, 0, 0
    elif acc == "salta":
        u = (t * 1.9 + f) % 1; dz = .62 * 4 * u * (1 - u); [brazo(m, l, 170 - 25 * u, 22 + 12 * S(t * 12), -10) for l in (0, 1)]; [pierna(m, l, 14 * (1 - abs(2 * u - 1)), 26 * (1 - abs(2 * u - 1))) for l in (0, 1)]
    elif acc == "se_asusta":
        u = min(1, t / .5); dz = .5 * 4 * u * (1 - u); tem = 2.5 * S(t * 46); [brazo(m, l, 150 * e, 30 + tem, -40) for l in (0, 1)]; tronco(m, -9 * e, tem * .5); cab(m, -6, tem); dy = .25 * e; pierna(m, 0, 10 * e, 10); pierna(m, 1, -6 * e, 4)
    elif acc == "llora": [brazo(m, l, 112 * e + 5 * S(t * 15), -12, -88) for l in (0, 1)]; tronco(m, 12 + 2.5 * S(t * 15), 3 * S(t * 3)); cab(m, 10 + 4 * S(t * 15)); dz = .02 * abs(S(t * 15))
    elif acc == "rie": tronco(m, 10 + 9 * S(t * 9.5), 3 * S(t * 4)); cab(m, -12 + 8 * S(t * 9.5 + 1)); brazo(m, 0, 52, -10, -70); brazo(m, 1, 52 + 30 * abs(S(t * 9.5)), 8, -70); dz = .05 * abs(S(t * 9.5))
    elif acc == "sentado": [pierna(m, l, 84, 84, 6) for l in (0, 1)]; [brazo(m, l, 42 + 8 * v * S(t * 5 + l * 2), 8, -44) for l in (0, 1)]; cab(m, 5 * S(t * 3.2 + f) * (1 + v), 0, 6 * S(t * 1.3)); dz = -.42 * m["s"]
    elif acc == "baila":
        b = R * t * 2.0; g = S(b / 2)  # dos golpes por segundo = 120 BPM
        tronco(m, 5 + 4 * S(b), 11 * g, 14 * S(b / 2 + .6)); cab(m, 8 * S(b), -9 * g); brazo(m, 0, 80 + 60 * S(b / 2), 26, -75); brazo(m, 1, 80 - 60 * S(b / 2), 26, -75)
        pierna(m, 0, 22 * max(0, g), 34 * max(0, g), 10); pierna(m, 1, 22 * max(0, -g), 34 * max(0, -g), 10); dz = .1 * abs(S(b / 2)); dx = .16 * S(b / 2); gz = 16 * S(b / 4)
    elif acc == "flota": [brazo(m, l, 62 * e + 8 * S(t * 2 + l), 20, -22) for l in (0, 1)]; dz = .28 + .13 * S(t * 2.6 + f); tronco(m, 5 * S(t * 1.8), 5 * S(t * 1.3)); cab(m, 4 * S(t * 3), 8 * S(t * 1.4))
    elif acc == "brazos_cruzados": brazo(m, 0, 58, -34, -92); brazo(m, 1, 66, -34, -88); tronco(m, -4, 2 * S(t * 2)); cab(m, 2 * S(t * 2), 7 * S(t * 2.4)); pierna(m, 1, 6 * max(0, S(t * 12)), 0, 6)
    elif acc == "manos_cintura": [brazo(m, l, -18, 50, -70, -40) for l in (0, 1)]; tronco(m, 7 * e + 3 * v * S(t * 7)); cab(m, 4 * v * S(t * 7), 0, 6 * S(t * 3))
    elif acc == "piensa": brazo(m, 1, 84 * e, -22, -104); brazo(m, 0, 52, -30, -80); cab(m, -6, 10, 8 * S(t * 1.4))
    elif acc == "muestra": brazo(m, 1, 96 * e + 4 * S(t * 4), 14, -34); brazo(m, 0, 20, 18, -40); tronco(m, 3, 0, -8); cab(m, 2 * S(t * 5), 5 * S(t * 2))
    elif acc == "canta": brazo(m, 1, 92, -14, -96); brazo(m, 0, 120 + 40 * S(t * 2.6), 34, -20); tronco(m, -6 + 5 * S(t * 2.6), 7 * S(t * 2.6)); cab(m, -14 + 6 * S(t * 5.2)); dz = .04 * abs(S(t * 5.2))
    elif acc == "cocina": brazo(m, 0, 50 + 10 * S(t * 4), 6, -42); brazo(m, 1, 56 + 16 * S(t * 7), 4, -48); tronco(m, 7, 2 * S(t * 3.5)); cab(m, 6 * v * S(t * 7), 0, 7 * S(t * 2))
    elif acc == "desmayado": dz = .32
    return dx, dy, dz, gz

LUG = {"centro": (0, -2.0, 0), "izq": (-1.42, -1.55, 22), "der": (1.42, -1.55, -22), "izq_fondo": (-1.75, .5, 12), "der_fondo": (1.75, .6, -12), "puesto": (-2.75, 1.5, 24), "mostrador": (.5, 1.45, 0)}

def cuadro(w, i, t):
    """Arma la toma i en el segundo t."""
    T_ = w.spec["tomas"][i]; dur = T_["dur"]; st = T_["set"]; inter = st in ("sala", "tienda"); oy = {"sala": SALA, "tienda": TIENDA}.get(st, 0.0); ox = {"puesto": -1.55, "pico": 1.75}.get(st, 0.0) ; w.poner_hora(T_["hora"] == "noche", inter)
    for n, o in w.fijos.items(): o.hide_render = n != (st if inter else "calle")
    nuevo = w.__dict__.get("toma") != i; w.toma = i
    if nuevo:
        for m in w.gente.values(): visible(m["root"], False)
        for e in w.items.values(): visible(e, False)
        for e in w.letreros.values(): visible(e, False)
        for e in w.sillas: visible(e, False)
        for m in w.extras: visible(m["root"], not inter and m["q"] not in [p["quien"] for p in T_["personajes"]])
    hablando = any(a - .02 <= t <= b + .02 for a, b in T_["palabras"]); abre = hablando and (int(t * 9) % 3 != 2)
    foco = None; puntos = []; sil = 0
    for k, p in enumerate(T_["personajes"]):
        m = w.gente[p["quien"]]; x, y, tu = LUG[p["pos"]]; fija = p["pos"] in ("puesto", "mostrador"); lado = 0 if abs(x) < .5 else (1 if x > 0 else -1)
        if p["pos"] == "puesto" and st != "puesto" and st != "calle": x, y, tu, fija = -1.75, .5, 12, False
        if p["pos"] == "mostrador" and st != "tienda": x, y, tu, fija = 0, .4, 0, False
        hab = T_["habla"] == p["quien"]; emo = p["emocion2"] if p.get("emocion2") and t > dur * .5 else p["emocion"]
        dx, dy, dz, gz = actuar(m, p["accion"], t, dur, hab, lado)
        gir = tu + {"camara": 0, "izq": -48, "der": 48}[p.get("mira", "camara")]
        X, Y = x + (0 if fija else ox) + dx, y + dy + oy + (2.1 if st == "pico" else 0); R_ = m["root"]; R_.location = (X, Y, dz); R_.rotation_euler = (0, 0, r(gir + gz))
        if p["accion"] == "desmayado": R_.rotation_euler = (r(-90), 0, r(60)); R_.location = (X + 1.1, Y, .36)
        if nuevo:
            visible(R_, True); [x_.__setattr__("hide_render", True) for x_ in arbol_de(R_) if x_.get("nunca")]
            for (q, n), e in w.items.items():
                if q == p["quien"]: visible(e, n == p.get("mano"))
        if p["accion"] == "sentado" and sil < 2: e = w.sillas[sil]; sil += 1; e.location = (X, Y + .1, 0); e.rotation_euler = (0, 0, r(gir)); nuevo and visible(e, True)
        parp = (t * 1.0 + m["semilla"] * .37) % 3.1 < .11
        w.cara(m, emo, "a" if hab and abre else ("p" if parp else ("a" if emo in ("llanto",) and p["accion"] in ("llora", "canta", "flota") and not hab and int(t * 4) % 4 else "c")))
        puntos.append((X, Y, dz, m["s"], p["quien"]))
        if p["quien"] == T_.get("foco"): foco = puntos[-1]
    foco = foco or (puntos[0] if puntos else (ox, -2 + oy, 0, 1, ""))
    if not inter:
        for n, m in enumerate(w.extras):
            dx, dy, dz, _ = actuar(m, "baila" if any(p["accion"] in ("baila", "canta") for p in T_["personajes"]) else ("se_asusta" if any(p["accion"] == "se_asusta" for p in T_["personajes"]) else ("habla" if n % 2 else "quieto")), t + n * .31, dur, False, 0); m["root"].location = (m["x0"][0] + dx, m["x0"][1] + dy, dz)
    # letrero: pancarta que cae con rebote
    L = w.letreros.get(i); cam_l = T_["camara"] == "letrero"
    lz, ly = (4.5, .75 + oy) if not inter else (3.55, 1.5 + oy)
    if L:
        nuevo and visible(L, True); c = rebote(t / .45); L.location = (ox, ly, lz + (1 - c) * 2.2 if not cam_l else lz); L.rotation_euler = (0, r(2.2 * S(t * 2.4) * math.exp(-t * .5)), 0); L.scale = (1,) * 3 if not inter else (.8,) * 3
    # partículas
    for tp, Ls in w.particulas.items():
        on = tp == T_["efecto"]
        for o in Ls:
            o.hide_render = not on
            if not on: continue
            a, b, c, d, e = o["r"]
            if tp == "lagrimas":  # dos chorros desde los ojos, como manguera
                if o is Ls[0]: bpy.context.view_layer.update(); M = w.gente[foco[4]]["cara"].matrix_world; w.ojos = [M @ Vector((k_ * .15, -.1, .03)) for k_ in (-1, 1)]
                u = (t * 1.3 + a) % 1; k_ = b > .5; q_ = w.ojos[k_]; sg = 1 if k_ else -1; o.location = (q_.x + sg * (1.0 * u + .07 * (c - .5)), q_.y - .75 * u - .06 * d, q_.z + 1.3 * u - 3.9 * u * u + .05 * (e - .5)); continue
            h = 7.5; v = {"lluvia": 9, "confeti": 1.5, "billetes": 1.25, "notas": -.8}[tp]; z = (b * h - v * t) % h
            o.location = (ox + (a - .5) * 7 + (.3 * S(t * 2 + e * 9) if tp != "lluvia" else 0), oy - 4.2 + c * 6.5, z if tp != "notas" else 1.2 + z * .5)
            if tp in ("confeti", "billetes"): o.rotation_euler = (t * 3 * (1 + d) + e * 9, t * 2.2 + a * 9, t * 1.7 * (1 + b))
            elif tp == "notas": o.rotation_euler = (0, .35 * S(t * 4 + a * 9), 0); o.scale = (1.25,) * 3
    # cámara
    fx, fy, fz, fs, _ = foco; cm = T_["camara"]; sg = 1 if i % 2 else -1
    fz *= .45  # la cámara no brinca con el personaje
    tc, dc = t, dur  # las frases largas se parten en dos planos: corte al detalle
    otra = {"general": "medio", "dos": "primer_plano", "medio": "primer_plano", "primer_plano": "medio", "contrapicado": "primer_plano", "letrero": "primer_plano"}.get(cm)
    corte = round((dur * .6 if cm in ("letrero", "general") else dur * .52) * FPS) / FPS
    if dur > 2.7 and otra:
        if t >= corte: cm, tc, dc, sg = otra, t - corte, dur - corte, -sg
        else: dc = corte
        if t >= corte and L and otra == "primer_plano": visible(L, False)  # de cerca el letrero saldría cortado
    u = tc / max(.1, dc); k = .6 * (1 - (1 - min(1, tc / .8)) ** 3) + .4 * u
    alto = fz + 2.35 * fs; xs = [q[0] for q in puntos] or [fx]; mx = (min(xs) + max(xs)) / 2; anc = max(xs) - min(xs)
    if cm == "letrero" and L: pos, mira, len_ = Vector((ox + sg * .5 * (1 - k), ly - (7.5 if not inter else 7.2) + .5 * k, lz - .5)), Vector((ox, ly, lz - .25)), 30
    elif cm == "primer_plano": pos, mira, len_ = Vector((fx + sg * (.75 - .35 * k), fy - 3.75 + .55 * k, alto - .1)), Vector((fx, fy, alto - .12)), 34
    elif cm == "contrapicado": pos, mira, len_ = Vector((fx + sg * (.9 - .5 * k), fy - 4.9 + .5 * k, .55)), Vector((fx, fy, fz + 2.0 * fs)), 27
    elif cm == "lateral": a = r(sg * (38 - 52 * k)); D = 6.0; pos, mira, len_ = Vector((mx + D * S(a), fy - D * C(a), 2.5)), Vector((mx, fy, fz * .5 + 1.85 * fs)), 29
    elif cm == "dos": D = 5.3 + .75 * anc; pos, mira, len_ = Vector((mx + sg * (.55 - .8 * k), fy - D + .5 * k, 2.35)), Vector((mx, fy, 1.85)), 29
    elif cm == "general": pos, mira, len_ = Vector((ox + sg * (1.0 - .9 * k), -9.4 + 1.9 * k + oy, 2.7 - .45 * k)), Vector((ox, oy, 2.75 if L else 2.2)), 28
    elif cm == "aleja": pos, mira, len_ = Vector((fx * (1 - k) + ox * k, fy - 3.7 - 4.6 * k, 2.4 + .6 * k)), Vector((fx * (1 - k) + ox * k, fy + 1.5 * k, alto - .2 - .3 * k)), 29
    else: pos, mira, len_ = Vector((fx + sg * (.7 - .5 * k), fy - 5.15 + .65 * k, 2.45)), Vector((fx, fy, fz + 2.02 * fs)), 30
    if st == "pico" and cm in ("medio", "contrapicado", "dos"): mira.x += .75; pos.x -= .5
    if inter and any(p["pos"] == "mostrador" and p["quien"] == foco[4] for p in T_["personajes"]) and cm in ("medio", "primer_plano"): mira.z += .3; pos.z += .25
    if inter: pos.x = max(-3.5, min(3.5, pos.x))
    golpe = .0
    if any(p["accion"] == "se_asusta" for p in T_["personajes"]): golpe = .09 * math.exp(-t * 5)
    golpe += .03 * math.exp(-tc * 9)  # cada plano entra con un empujoncito
    pos += Vector((golpe * S(t * 70), 0, golpe * S(t * 57 + 1))); w.cam.location = pos; w.cam.rotation_euler = (mira - pos).to_track_quat("-Z", "Y").to_euler(); w.cam.data.lens = len_
    w.cam.data.dof.use_dof = True; w.cam.data.dof.focus_distance = (Vector((fx, fy - .4, 2)) - pos).length if cm != "letrero" else (Vector((ox, ly, lz)) - pos).length; w.cam.data.dof.aperture_fstop = 2.8 if cm in ("primer_plano", "medio") else 4.5
    if not inter:
        q = s_luz = Vector((fx - 2.9, fy - 4, 4)); w.areas[0].location = q; w.areas[0].rotation_euler = (Vector((fx, fy, 1.9)) - q).to_track_quat('-Z', 'Y').to_euler()
        q = Vector((fx + 3.4, fy + 4.2, 4.6)); w.areas[1].location = q; w.areas[1].rotation_euler = (Vector((fx, fy, 2)) - q).to_track_quat('-Z', 'Y').to_euler()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--spec", required=True); ap.add_argument("--out", required=True); ap.add_argument("--desde", type=int, default=0); ap.add_argument("--hasta", type=int, default=10 ** 9); ap.add_argument("--solo", default="")
    a = ap.parse_args(ARGS); spec = json.load(open(a.spec)); os.makedirs(a.out, exist_ok=True); w = Mundo(spec); n = 0; solo = {int(x) for x in a.solo.split(",") if x}
    tot = sum(t["cuadros"] for t in spec["tomas"])
    for i, t in enumerate(spec["tomas"]):
        for c in range(t["cuadros"]):
            if a.desde <= n < a.hasta and (not solo or n in solo):
                t1 = time.time(); cuadro(w, i, c / FPS); sc.cycles.seed = n % 7; sc.render.filepath = os.path.join(os.path.abspath(a.out), f"{n:05d}.jpg"); bpy.ops.render.render(write_still=True); print("cuadro", n, "/", tot, round(time.time() - t1, 1), "s", flush=True)
            n += 1
if __name__ == "__main__": main()
