"""Situación «Vas a 50 por el barrio y alguien sale de entre dos carros» — tomas dirigidas a mano.
Cifras: 50 km/h = 13,9 m/s (1 s de reacción = 14 m). A 30 km/h: 8,3 m de reacción + 5 m de frenada (7 m/s²) = 13,3 m: ya paró.
Uso: igual que deslumbre.py
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, mathutils
import escena as E
import deslumbre as D
from plantillas import FRENADO as BEATS
V = mathutils.Vector
suave = D.suave

V50, V30, FRENO = 13.9, 8.33, 7.0
XC = 1.35            # nuestro carro
XP = 3.62            # carros parqueados
Y_CRUCE = 60.0       # por aquí sale la persona
Y_VE = Y_CRUCE - 14.0 - 2.2   # centro del carro cuando la ve (el frente queda a 14 m)


def recorrido(v, t):
    """metros recorridos t segundos después de verla (1 s de reacción y luego frena)."""
    if t <= 1:
        return v * max(0, t)
    tf = min(t - 1, v / FRENO)
    return v + v * tf - FRENO * tf * tf / 2


def apagar(raiz, faros):
    for f in faros:
        f.hide_render = True
    for o in raiz.children_recursive:
        if o.type == 'MESH' and o.name.startswith('Sphere'):
            o.hide_render = True
        elif o.type == 'MESH':
            for i, m in enumerate(o.data.materials):
                if m and (m.name.endswith('_faro') or '_faro.' in m.name):
                    o.data.materials[i] = E.mat_simple('faro_apagado', (0.5, 0.5, 0.52), 0.1)
                elif m and '_stop' in m.name:
                    o.data.materials[i] = E.mat_simple('stop_apagado', (0.15, 0.0, 0.0), 0.2)


class Escena(D.Escena):
    def __init__(self, spec):
        self.spec = spec
        E.limpiar(); E.mundo_noche(); E.construir_calle()
        self.nuestro, self.fn, self.rn = E.importar_carro('nuestro', (0.22, 0.015, 0.015))
        self.otro, self.fo, self.ro = E.importar_carro('otro', (0.02, 0.2, 0.32))   # el que va a 30
        self.vidrio = [o for o in bpy.data.objects if o.name.startswith('glass') and self._raiz(o) == self.nuestro]
        for k, (y, col) in enumerate([(Y_CRUCE - 3.5, (0.5, 0.5, 0.52)), (Y_CRUCE + 3.6, (0.05, 0.06, 0.07)), (Y_CRUCE - 9.3, (0.3, 0.27, 0.2)), (Y_CRUCE + 10.2, (0.25, 0.05, 0.04))]):
            r, f, ru = E.importar_carro(f'parq{k}', col)
            E.poner_carro(r, ru, XP, y, 0, 0.3 * k); apagar(r, f)
        # ropa clara: aquí la persona sí se ve; lo que falta es tiempo
        self.h, self.rig = E.crear_persona(ropa={'buzo': (0.42, 0.42, 0.4), 'pantalon': (0.04, 0.08, 0.2), 'zapatos': (0.5, 0.5, 0.5)})
        self.rig.location = (4, Y_CRUCE, 0)
        self.anim = E.Retarget(self.rig, 'walk')
        self.rig.rotation_euler = (0, 0, -math.pi / 2)
        sc = bpy.context.scene
        self.cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(self.cam); sc.camera = self.cam
        self.cam.data.sensor_fit = 'VERTICAL'
        E.ajustes_render(sc, spec.get('ancho', 540), spec.get('alto', 960), spec.get('muestras', 8))
        self.zona = E.plano('zona', (XC, 0, 0.02), (2.5, 1), E.mat_zona('rosa', (1.0, 0.05, 0.35), 0.55, 0.22))
        self.zona2 = E.plano('zona2', (-XC, 0, 0.02), (2.5, 1), E.mat_zona('azul', (0.05, 0.6, 1.0), 0.6, 0.22))
        self.raya = E.plano('raya', (0, Y_CRUCE - 0.0, 0.03), (6.4, 0.12), E.mat_emision('blanca', (1, 1, 1), 1.2))
        for o in (self.zona, self.zona2, self.raya):
            o.hide_render = True
        sc.view_settings.exposure = 0.75
        self.bulbos = [o for o in self.nuestro.children_recursive if o.name.startswith('Sphere')]
        rel = bpy.data.lights.new('relleno', 'AREA'); rel.energy = 90; rel.size = 4; rel.color = (.7, .8, 1)
        self.rel = bpy.data.objects.new('relleno', rel); sc.collection.objects.link(self.rel); self.rel.parent = self.nuestro
        self.rel.location = (1.5, -6, 3.5); self.rel.rotation_euler = (math.radians(62), 0, math.radians(12))
        luz = bpy.data.lights.new('cruce', 'SPOT'); luz.energy = 900; luz.color = (1, .8, .6); luz.spot_size = 1.5; luz.spot_blend = .8
        lo = bpy.data.objects.new('cruce', luz); sc.collection.objects.link(lo); lo.location = (1.6, Y_CRUCE - 1, 8)

        cl = bpy.data.lights.new('cara', 'AREA'); cl.energy = 55; cl.size = 2.5; cl.color = (1, .85, .7)
        co = bpy.data.objects.new('cara', cl); sc.collection.objects.link(co); co.location = (-1.5, Y_CRUCE + 4.5, 3.2)
        co.rotation_euler = (V((1.6, Y_CRUCE, 1.2)) - V(co.location)).to_track_quat('-Z', 'Y').to_euler()

    def persona(self, x, t):
        self.rig.location = (x, Y_CRUCE, 0); self.anim.aplicar(t)

    def carro(self, y):
        E.poner_carro(self.nuestro, self.rn, XC, y, 0, y)

    def carro30(self, y, ver=True):
        E.poner_carro(self.otro, self.ro, -XC, y if ver else -300, 0, y)


def poner_toma(s, i, u, tl):
    toma = BEATS[i]['toma']
    meta = {'beat': i, 'u': round(u, 3), 'deslumbre': 0.0}
    for o in (s.zona, s.zona2, s.raya):
        o.hide_render = True
    for o in s.vidrio:
        o.hide_render = False
    for o in s.bulbos:
        o.hide_render = toma == 'pov'
    s.rig.rotation_euler = (0, 0, -math.pi / 2)
    s.carro30(0, False)
    if toma == 'calle':
        y = Y_VE - 40 + V50 * 2.2 * u
        s.carro(y); s.persona(4.9, 0)
        s.mirar((XC + 1.5 - 0.5 * u, y - 7.6, 1.5 + 0.5 * u), (XC - 0.5, y + 14, 1.0), 25)
    elif toma == 'sale':
        # cámara lenta: la persona asoma entre los dos carros y el nuestro viene al fondo
        y = Y_VE - 3.5 * (1 - u)
        s.carro(y); s.persona(4.7 - 2.6 * suave(u * 1.05), 0.75 * u * 2)
        s.mirar((-0.9 + 0.2 * u, Y_CRUCE + 5.6 - 0.5 * u, 1.35), (1.45, Y_CRUCE - 1.6, 1.1), 23)
        meta['marca'] = s.proyectar((XC, y + 2.2, 0.9)); meta['deslumbre'] = 0.1
    elif toma == 'pov':
        y = Y_VE + V50 * 0.45 * u
        s.carro(y); s.persona(2.1 - 0.55 * u, 1.5 + 0.5 * u)
        for o in s.vidrio:
            o.hide_render = True
        s.mirar((XC - 0.36, y + 0.05, 1.06), (XC + 0.25, Y_CRUCE, 1.0), 24 + 9 * suave(u))
    elif toma == 'reaccion':
        d = 14.0 * suave(min(1, u * 1.35))
        s.carro(Y_VE + d); s.persona(1.5, 2.0)
        s.zona.hide_render = False; s.zona.scale = (1, max(0.01, d), 1); s.zona.location = (XC, Y_VE + 2.2 + d / 2, 0.02)
        h = 27 - 5 * suave(u)
        s.mirar((0.9, Y_CRUCE - 8.1, h), (0.9, Y_CRUCE - 8, 0), 26)
        meta['marca'] = s.proyectar((XC, Y_VE + 2.2 + max(1, d) * 0.45, 0))
        # el carro termina justo donde estaba la persona: se muestra solo la distancia, nunca el golpe
        if d > 11.3:
            s.rig.location = (1.5, Y_CRUCE + 1.9, -50)
    elif toma == 'compara':
        t = 3.05 * min(1, u * 1.5)
        d3 = recorrido(V30, t); d5 = recorrido(V50, t)   # el de 50 pasa de largo la raya y para a los 28 m
        s.carro(Y_VE + d5); s.carro30(Y_VE + d3)
        s.rig.location = (0, 0, -50)
        for z, x, d in ((s.zona, XC, d5), (s.zona2, -XC, d3)):
            z.hide_render = False; z.scale = (1, max(0.01, d), 1); z.location = (x, Y_VE + 2.2 + d / 2, 0.02)
        s.raya.hide_render = False
        s.mirar((-3.2 - 1.5 * suave(u), Y_CRUCE - 26 + 5 * u, 13.5), (0.3, Y_CRUCE - 2 + 3 * u, 0), 27)
        meta['marca'] = s.proyectar((-XC, Y_VE + 2.2 + max(1, d3) * 0.5, 0))
    elif toma == 'final':
        y = Y_VE + recorrido(V30, 3)
        s.carro(y - 1.2); s.persona(2.0 - 3.0 * u, 2.2 + 1.4 * u)
        s.mirar((-3.0 + 0.5 * u, Y_CRUCE + 5.2, 1.5), (1.4, Y_CRUCE - 2.4, 0.95), 25)
        meta['deslumbre'] = 0.04
    return meta


D.BEATS, D.Escena, D.poner_toma = BEATS, Escena, poner_toma
if __name__ == '__main__':
    D.main()
