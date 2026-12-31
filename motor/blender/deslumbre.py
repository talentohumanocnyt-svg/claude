"""Plantilla «Encandilado de noche» — tomas dirigidas a mano.
Uso: blender-python deslumbre.py --spec spec.json --out carpeta [--desde N --hasta M]
spec = {"beats":[{"dur":5.2}, ...], "ancho":540, "alto":960, "muestras":8, "fps":24}
Escribe PNG por cuadro + meta.json (títulos, etiquetas proyectadas, deslumbre por cuadro).
"""
import sys, os, json, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, mathutils
from bpy_extras.object_utils import world_to_camera_view
import escena as E

V = mathutils.Vector
VEL = 16.7          # 60 km/h en m/s
Y0_OTRO = 150.0
X_NUESTRO, X_OTRO, X_PEATON = 1.75, -1.75, 3.0
Y0_PEATON, V_PEATON = 72.0, 1.3

from plantillas import DESLUMBRE as BEATS


def y_nuestro(T, alterno=False):
    if not alterno or T <= 3.0:
        return VEL * T, 0.0
    dt = T - 3.0
    if dt > 4.0:
        dt = 4.0
    return 50 + VEL * dt - 2.0 * dt * dt, 0.0


def x_nuestro(T, alterno=False):
    if alterno and T > 4.2:
        return X_NUESTRO - 0.8 * suave((T - 4.2) / 1.2)
    return X_NUESTRO


def y_otro(T):
    return Y0_OTRO - VEL * T


def y_peaton(T):
    return Y0_PEATON + V_PEATON * T


class Escena:
    def __init__(self, spec):
        self.spec = spec
        E.limpiar(); E.mundo_noche(); E.construir_calle()
        self.nuestro, self.fn, self.rn = E.importar_carro('nuestro', (0.22, 0.015, 0.015))
        self.otro, self.fo, self.ro = E.importar_carro('otro', (0.55, 0.56, 0.58), altas=True)
        self.vidrio = [o for o in bpy.data.objects if o.name.startswith('glass') and self._raiz(o) == self.nuestro]
        self.h, self.rig = E.crear_persona()
        self.rig.location = (X_PEATON, Y0_PEATON, 0)
        self.anim = None
        self.anim = E.Retarget(self.rig, 'walk')
        self.rig.rotation_euler = (0, 0, math.pi)
        sc = bpy.context.scene
        self.cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(self.cam); sc.camera = self.cam
        self.cam.data.sensor_fit = 'VERTICAL'
        E.ajustes_render(sc, spec.get('ancho', 540), spec.get('alto', 960), spec.get('muestras', 8))
        # zona rosada (distancia a ciegas) y línea azul (solución)
        self.zona = E.plano('zona', (X_NUESTRO, 0, 0.02), (3.2, 1), E.mat_zona('rosa', (1.0, 0.05, 0.35), 0.55, 0.22))
        self.linea = E.plano('linea', (E.BORDE, 0, 0.012), (0.18, 1), E.mat_emision('azul', (0.05, 0.45, 1.0), 1.6))
        self.zona.hide_render = True; self.linea.hide_render = True

    def _raiz(self, o):
        while o.parent:
            o = o.parent
        return o

    def estado(self, T, alterno=False):
        yn, _ = y_nuestro(T, alterno)
        E.poner_carro(self.nuestro, self.rn, x_nuestro(T, alterno), yn, 0, yn)
        yo = y_otro(T)
        E.poner_carro(self.otro, self.ro, X_OTRO, yo, math.pi, Y0_OTRO - yo)
        self.rig.location = (X_PEATON, y_peaton(T), 0)
        self.anim.aplicar(T)
        return yn, yo, y_peaton(T)

    def mirar(self, pos, obj, lente=24):
        self.cam.location = pos
        d = V(obj) - V(pos)
        self.cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens = lente

    def proyectar(self, p):
        sc = bpy.context.scene
        bpy.context.view_layer.update()
        c = world_to_camera_view(sc, self.cam, V(p))
        return [round(c.x, 4), round(1 - c.y, 4), round(c.z, 2)]


def suave(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def plan_cuadros(spec):
    fps = spec.get('fps', 24)
    cuadros = []
    for i, b in enumerate(spec['beats']):
        n = max(1, round(b['dur'] * fps))
        for k in range(n):
            cuadros.append((i, k / max(1, n - 1), k / fps))
    return cuadros


def poner_toma(esc, i, u, tl):
    """Devuelve meta del cuadro. u = 0..1 dentro del beat, tl = segundos dentro del beat."""
    toma = BEATS[i]['toma']
    meta = {'beat': i, 'u': round(u, 3), 'deslumbre': 0.0}
    esc.zona.hide_render = True; esc.linea.hide_render = True
    for o in esc.vidrio:
        o.hide_render = False
    if toma == 'persecucion':
        T = 0.6 + 2.4 * u
        yn, yo, yp = esc.estado(T)
        esc.mirar((X_NUESTRO + 0.9, yn - 9.0 + 1.0 * u, 3.0), (X_NUESTRO - 0.3, yn + 22, 0.6), 26)
        d = yo - yn
        meta['deslumbre'] = 0.15 + 0.35 * suave(1 - (d - 40) / 80)
    elif toma == 'pov_encandilado':
        T = 3.0 + 1.3 * u
        yn, yo, yp = esc.estado(T)
        for o in esc.vidrio:
            o.hide_render = True
        esc.mirar((X_NUESTRO - 0.36, yn + 0.05, 1.04), (X_NUESTRO - 0.6, yn + 40, 0.8), 21)
        meta['deslumbre'] = 0.35 + 0.65 * suave(u * 1.1)
    elif toma == 'peaton':
        T = 3.85 + 0.3 * u
        yn, yo, yp = esc.estado(T)
        # cámara baja delante y a la derecha del peatón, mirando hacia el tráfico
        esc.mirar((X_PEATON + 0.9, yp - 6.5 + 0.8 * u, 1.15), (X_PEATON - 3.2, yp + 12, 1.2), 22)
        meta['deslumbre'] = 0.45
        meta['marca'] = esc.proyectar((X_PEATON, yp, 1.95))
    elif toma == 'cenital':
        T = 3.6
        yn, yo, yp = esc.estado(T)
        esc.zona.hide_render = False
        largo = 33.0 * suave(min(1, u * 1.6))
        esc.zona.scale = (1, max(0.01, largo), 1); esc.zona.data.uv_layers.active
        esc.zona.location = (X_NUESTRO, yn + 2.2 + largo / 2, 0.02)
        h = 44 - 10 * suave(u)
        esc.mirar((0.6, yn + 16 - 0.1, h), (0.6, yn + 16, 0), 26)
        meta['marca'] = esc.proyectar((X_NUESTRO, yn + 2.2 + largo * 0.5, 0))
        meta['peaton'] = esc.proyectar((X_PEATON, yp, 0))
        meta['ini'] = esc.proyectar((X_NUESTRO, yn + 2.2, 0))
        meta['fin'] = esc.proyectar((X_NUESTRO, yn + 2.2 + 33, 0))
    elif toma == 'pov_solucion':
        T = 3.2 + 1.6 * u
        yn, yo, yp = esc.estado(T, alterno=True)
        for o in esc.vidrio:
            o.hide_render = True
        esc.linea.hide_render = False
        esc.linea.scale = (1, 70, 1); esc.linea.location = (E.BORDE, yn + 38, 0.012)
        mirada = suave(min(1, u * 1.8))
        obj = V((X_NUESTRO - 0.6, yn + 40, 0.8)).lerp(V((E.BORDE + 0.2, yn + 30, 0.3)), mirada)
        esc.mirar((x_nuestro(T, True) - 0.36, yn + 0.05, 1.04), obj, 21)
        meta['deslumbre'] = 0.5 * (1 - mirada) + 0.12
    elif toma == 'final':
        T = 4.6 + 1.0 * u
        yn, yo, yp = esc.estado(T, alterno=True)
        xn = x_nuestro(T, True)
        esc.mirar((xn + 1.0, yn - 7.5 + 1.0 * u, 3.4), (2.0, yn + 12, 0.4), 24)
        meta['deslumbre'] = 0.1
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--desde', type=int, default=0); ap.add_argument('--hasta', type=int, default=10 ** 9)
    ap.add_argument('--solo', default='')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    spec = json.load(open(args.spec))
    os.makedirs(args.out, exist_ok=True)
    esc = Escena(spec)
    cuadros = plan_cuadros(spec)
    solo = {int(x) for x in args.solo.split(',') if x}
    metas = {}
    for n, (i, u, tl) in enumerate(cuadros):
        if n < args.desde or n >= args.hasta or (solo and n not in solo):
            continue
        meta = poner_toma(esc, i, u, tl)
        metas[n] = meta
        bpy.context.scene.render.filepath = os.path.join(args.out, f'{n:05d}.png')
        bpy.ops.render.render(write_still=True)
        print('cuadro', n, '/', len(cuadros), flush=True)
    json.dump({'total': len(cuadros), 'cuadros': metas}, open(os.path.join(args.out, f'meta_{args.desde}.json'), 'w'))


if __name__ == '__main__':
    main()
