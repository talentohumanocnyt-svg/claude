"""Calle nocturna realista para Física al Límite (Blender/bpy, todo procedural + modelos libres)."""
import bpy, math, random, mathutils, sys, importlib, os

AQUI = os.path.dirname(os.path.abspath(__file__))
V = mathutils.Vector


def limpiar():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def nodo_mat(nombre):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out


def mat_simple(nombre, color, rough=0.5, metal=0.0, emis=None, fuerza=0.0):
    m, nt, out = nodo_mat(nombre)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emis:
        b.inputs['Emission Color'].default_value = (*emis, 1)
        b.inputs['Emission Strength'].default_value = fuerza
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


def mat_zona(nombre, color, fuerza, alfa=0.55):
    m, nt, out = nodo_mat(nombre)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = fuerza
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sp.inputs[0])
    # borde: más intenso en los lados (x de UV cerca de 0 o 1)
    a = nt.nodes.new('ShaderNodeMath'); a.operation = 'SUBTRACT'; a.inputs[1].default_value = 0.5
    nt.links.new(sp.outputs['X'], a.inputs[0])
    ab = nt.nodes.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; nt.links.new(a.outputs[0], ab.inputs[0])
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.0
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 8.0
    nt.links.new(ab.outputs[0], m2.inputs[0]); nt.links.new(m2.outputs[0], pw.inputs[0])
    ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'ADD'; ad.inputs[1].default_value = alfa; ad.use_clamp = True
    nt.links.new(pw.outputs[0], ad.inputs[0])
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(ad.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])
    return m


def mat_emision(nombre, color, fuerza):
    m, nt, out = nodo_mat(nombre)
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1)
    e.inputs['Strength'].default_value = fuerza
    nt.links.new(e.outputs[0], out.inputs[0])
    return m


def pos_mundo(nt):
    g = nt.nodes.new('ShaderNodeNewGeometry')
    s = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(g.outputs['Position'], s.inputs[0])
    return s


def comb(nt, a, b, c=None):
    cx = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(a, cx.inputs[0]); nt.links.new(b, cx.inputs[1])
    if c is not None:
        nt.links.new(c, cx.inputs[2])
    return cx.outputs[0]


def mat_asfalto():
    m, nt, out = nodo_mat('asfalto')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.35; n1.inputs['Detail'].default_value = 6
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 60; n2.inputs['Detail'].default_value = 2
    for n in (n1, n2):
        nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    r1 = nt.nodes.new('ShaderNodeValToRGB')
    r1.color_ramp.elements[0].position = 0.35; r1.color_ramp.elements[0].color = (0.018, 0.018, 0.02, 1)
    r1.color_ramp.elements[1].position = 0.75; r1.color_ramp.elements[1].color = (0.05, 0.048, 0.046, 1)
    nt.links.new(n1.outputs['Fac'], r1.inputs[0])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 0.5
    nt.links.new(r1.outputs[0], mix.inputs['A']); nt.links.new(n2.outputs['Color'], mix.inputs['B'])
    nt.links.new(r1.outputs[0], b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.45; rr.inputs['To Max'].default_value = 0.85
    nt.links.new(n1.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs[0], b.inputs['Roughness'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25; bump.inputs['Distance'].default_value = 0.02
    nt.links.new(n2.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


def mat_ladrillo(nombre, c1, c2, mortero=(0.32, 0.3, 0.27), seed=0):
    """Fachada de ladrillo con ventanas procedurales (algunas encendidas)."""
    m, nt, out = nodo_mat(nombre)
    s = pos_mundo(nt)
    # coordenadas de fachada: (y, z) para muros que miran a la calle
    uv = comb(nt, s.outputs['Y'], s.outputs['Z'])
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Color1'].default_value = (*c1, 1); br.inputs['Color2'].default_value = (*c2, 1)
    br.inputs['Mortar'].default_value = (*mortero, 1)
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.012
    br.inputs['Brick Width'].default_value = 0.25; br.inputs['Row Height'].default_value = 0.075
    br.inputs['Bias'].default_value = 0.1
    nt.links.new(uv, br.inputs['Vector'])
    # rejilla de ventanas: celdas de 3.2 m (y) x 3.0 m (z)
    def eje(sock, paso, a, b):
        dv = nt.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = paso
        nt.links.new(sock, dv.inputs[0])
        fr = nt.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; nt.links.new(dv.outputs[0], fr.inputs[0])
        fl = nt.nodes.new('ShaderNodeMath'); fl.operation = 'FLOOR'; nt.links.new(dv.outputs[0], fl.inputs[0])
        g1 = nt.nodes.new('ShaderNodeMath'); g1.operation = 'GREATER_THAN'; g1.inputs[1].default_value = a
        l1 = nt.nodes.new('ShaderNodeMath'); l1.operation = 'LESS_THAN'; l1.inputs[1].default_value = b
        nt.links.new(fr.outputs[0], g1.inputs[0]); nt.links.new(fr.outputs[0], l1.inputs[0])
        mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'
        nt.links.new(g1.outputs[0], mu.inputs[0]); nt.links.new(l1.outputs[0], mu.inputs[1])
        return mu.outputs[0], fl.outputs[0], fr.outputs[0]
    wy, cy, fy = eje(s.outputs['Y'], 3.2, 0.28, 0.72)
    wz, cz, fz = eje(s.outputs['Z'], 3.0, 0.32, 0.82)
    # sin ventanas en planta baja (z<3): local comercial con persiana
    pb = nt.nodes.new('ShaderNodeMath'); pb.operation = 'GREATER_THAN'; pb.inputs[1].default_value = 3.0
    nt.links.new(s.outputs['Z'], pb.inputs[0])
    w = nt.nodes.new('ShaderNodeMath'); w.operation = 'MULTIPLY'; nt.links.new(wy, w.inputs[0]); nt.links.new(wz, w.inputs[1])
    w2 = nt.nodes.new('ShaderNodeMath'); w2.operation = 'MULTIPLY'; nt.links.new(w.outputs[0], w2.inputs[0]); nt.links.new(pb.outputs[0], w2.inputs[1])
    # aleatorio por celda -> encendida?
    celda = comb(nt, cy, cz, s.outputs['X'])
    wn = nt.nodes.new('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '3D'
    nt.links.new(celda, wn.inputs['Vector'])
    on = nt.nodes.new('ShaderNodeMath'); on.operation = 'GREATER_THAN'; on.inputs[1].default_value = 0.72
    nt.links.new(wn.outputs['Value'], on.inputs[0])
    # cortina: gradiente vertical tenue dentro de la ventana
    cal = nt.nodes.new('ShaderNodeMix'); cal.data_type = 'RGBA'
    cal.inputs['A'].default_value = (1.0, 0.42, 0.12, 1); cal.inputs['B'].default_value = (1.0, 0.68, 0.38, 1)
    nt.links.new(wn.outputs['Color'], cal.inputs['Factor'])
    ems = nt.nodes.new('ShaderNodeMath'); ems.operation = 'MULTIPLY'; ems.inputs[1].default_value = 0.5
    em2 = nt.nodes.new('ShaderNodeMath'); em2.operation = 'MULTIPLY'
    nt.links.new(on.outputs[0], em2.inputs[0]); nt.links.new(w2.outputs[0], em2.inputs[1])
    nt.links.new(em2.outputs[0], ems.inputs[0])
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    vid = nt.nodes.new('ShaderNodeMix'); vid.data_type = 'RGBA'
    nt.links.new(w2.outputs[0], vid.inputs['Factor'])
    nt.links.new(br.outputs['Color'], vid.inputs['A']); vid.inputs['B'].default_value = (0.02, 0.025, 0.03, 1)
    nt.links.new(vid.outputs[2], b.inputs['Base Color'])
    rgh = nt.nodes.new('ShaderNodeMapRange'); rgh.inputs['To Min'].default_value = 0.85; rgh.inputs['To Max'].default_value = 0.08
    nt.links.new(w2.outputs[0], rgh.inputs['Value']); nt.links.new(rgh.outputs[0], b.inputs['Roughness'])
    nt.links.new(cal.outputs[2], b.inputs['Emission Color']); nt.links.new(ems.outputs[0], b.inputs['Emission Strength'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35; bump.inputs['Distance'].default_value = 0.01
    nt.links.new(br.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


def mat_andén():
    m, nt, out = nodo_mat('anden')
    s = pos_mundo(nt)
    uv = comb(nt, s.outputs['X'], s.outputs['Y'])
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Color1'].default_value = (0.2, 0.2, 0.19, 1); br.inputs['Color2'].default_value = (0.16, 0.16, 0.155, 1)
    br.inputs['Mortar'].default_value = (0.08, 0.08, 0.08, 1)
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.01
    br.inputs['Brick Width'].default_value = 0.6; br.inputs['Row Height'].default_value = 0.6
    nt.links.new(uv, br.inputs['Vector'])
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Roughness'].default_value = 0.8
    nt.links.new(br.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.3
    nt.links.new(br.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


def caja(nombre, centro, tam, mat, col=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object; o.name = nombre; o.scale = tam
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    return o


def plano(nombre, centro, tam, mat):
    bpy.ops.mesh.primitive_plane_add(size=1, location=centro)
    o = bpy.context.object; o.name = nombre; o.scale = (tam[0], tam[1], 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    return o


ANCHO_CARRIL = 3.5
BORDE = 2 * ANCHO_CARRIL / 2  # línea de borde a x=±3.5
ANDEN = 4.6
FACHADA = 7.6


def construir_calle(largo=(-40, 260), seed=3):
    random.seed(seed)
    y0, y1 = largo; L = y1 - y0; yc = (y0 + y1) / 2
    asf = mat_asfalto()
    plano('via', (0, yc, 0), (2 * ANDEN, L), asf)
    blanco = mat_simple('pintura_blanca', (0.75, 0.75, 0.72), 0.55)
    amarillo = mat_simple('pintura_amarilla', (0.8, 0.55, 0.05), 0.55)
    for sx in (-1, 1):
        plano(f'borde{sx}', (sx * BORDE, yc, 0.004), (0.15, L), blanco)
    # doble línea amarilla central (no adelantar)
    for dx in (-0.09, 0.09):
        plano(f'centro{dx}', (dx, yc, 0.004), (0.1, L), amarillo)
    # andenes y sardineles
    an = mat_andén(); sard = mat_simple('sardinel', (0.2, 0.2, 0.19), 0.75)
    for sx in (-1, 1):
        caja(f'anden{sx}', (sx * (ANDEN + (FACHADA - ANDEN) / 2), yc, 0.09), (FACHADA - ANDEN, L, 0.18), an)
        caja(f'sard{sx}', (sx * (ANDEN + 0.08), yc, 0.1), (0.16, L, 0.2), sard)
    # edificios
    paletas = [((0.32, 0.12, 0.07), (0.24, 0.09, 0.05)), ((0.36, 0.17, 0.1), (0.28, 0.12, 0.07)),
               ((0.26, 0.1, 0.07), (0.2, 0.08, 0.05)), ((0.4, 0.33, 0.25), (0.33, 0.27, 0.2))]
    mats = [mat_ladrillo(f'ladrillo{i}', *p, seed=i) for i, p in enumerate(paletas)]
    concreto = mat_simple('concreto', (0.25, 0.24, 0.22), 0.8)
    persiana = mat_simple('persiana', (0.12, 0.12, 0.13), 0.4, 0.6)
    vitrina = mat_simple('vitrina', (0.05, 0.05, 0.05), 0.1, 0.0, (1.0, 0.7, 0.4), 0.06)
    hierro = mat_simple('hierro', (0.02, 0.02, 0.02), 0.4, 0.8)
    for sx in (-1, 1):
        y = y0
        while y < y1:
            w = random.choice([9.6, 12.8, 16.0]); h = random.choice([9.0, 12.0, 15.0, 18.0])
            prof = 14
            xc = sx * (FACHADA + prof / 2)
            caja(f'edif{sx}_{int(y)}', (xc, y + w / 2, h / 2), (prof, w - 0.2, h), random.choice(mats))
            # cornisa
            caja('cornisa', (sx * (FACHADA - 0.15), y + w / 2, h + 0.15), (0.5, w - 0.2, 0.3), concreto)
            # planta baja: persianas / vitrinas
            for k in range(int(w // 3.2)):
                yy = y + 1.6 + k * 3.2
                caja('local', (sx * (FACHADA - 0.04), yy, 1.3), (0.1, 2.6, 2.4), vitrina if random.random() < 0.25 else persiana)
            # balcones en algunos edificios
            if random.random() < 0.6:
                for piso in range(1, int(h // 3)):
                    for k in range(int(w // 3.2)):
                        if random.random() < 0.5:
                            yy = y + 1.6 + k * 3.2; zz = piso * 3.0 + 0.9
                            caja('balcon', (sx * (FACHADA - 0.55), yy, zz), (1.1, 2.4, 0.12), concreto)
                            caja('baranda', (sx * (FACHADA - 1.08), yy, zz + 0.5), (0.04, 2.4, 0.9), hierro)
            y += w
    # postes de alumbrado (luz cálida tenue, cada 32 m, alternados)
    metal = mat_simple('poste', (0.05, 0.05, 0.055), 0.45, 0.7)
    lamp = mat_emision('lampara', (1.0, 0.7, 0.4), 18)
    k = 0
    for y in range(int(y0) + 10, int(y1), 32):
        sx = 1 if k % 2 == 0 else -1; k += 1
        x = sx * (ANDEN + 0.5)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=8, location=(x, y, 4)); p = bpy.context.object; p.data.materials.append(metal)
        caja('brazo', (x - sx * 0.9, y, 7.9), (1.8, 0.08, 0.08), metal)
        caja('cabeza', (x - sx * 1.7, y, 7.8), (0.6, 0.28, 0.12), metal)
        plano('foco', (x - sx * 1.7, y, 7.73), (0.5, 0.2), lamp).rotation_euler = (math.pi, 0, 0)
        ld = bpy.data.lights.new('farola', 'SPOT'); ld.energy = 700; ld.color = (1.0, 0.72, 0.45)
        ld.spot_size = math.radians(115); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.3
        lo = bpy.data.objects.new('farola', ld); bpy.context.scene.collection.objects.link(lo)
        lo.location = (x - sx * 1.7, y, 7.6)
    return mats


def mundo_noche():
    w = bpy.data.worlds.new('noche'); bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    sky = w.node_tree.nodes.new('ShaderNodeTexGradient')
    tc = w.node_tree.nodes.new('ShaderNodeTexCoord')
    sep = w.node_tree.nodes.new('ShaderNodeSeparateXYZ')
    w.node_tree.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = w.node_tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[0].color = (0.03, 0.035, 0.05, 1)
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (0.004, 0.006, 0.014, 1)
    w.node_tree.links.new(sep.outputs['Z'], ramp.inputs[0])
    lp = w.node_tree.nodes.new('ShaderNodeLightPath')
    mx = w.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    mx.inputs['A'].default_value = (0.002, 0.0025, 0.004, 1)
    w.node_tree.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Factor'])
    w.node_tree.links.new(ramp.outputs[0], mx.inputs['B'])
    w.node_tree.links.new(mx.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0


# ---------------------------------------------------------------- carros
def importar_carro(nombre, color, fuerza_luz=1.0, altas=False):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(AQUI, 'ferrari.glb'))
    nuevos = [o for o in bpy.data.objects if o not in antes]
    raiz = [o for o in nuevos if o.parent is None][0]
    raiz.name = nombre
    # materiales propios por carro
    for o in nuevos:
        if o.type != 'MESH':
            continue
        for i, m in enumerate(o.data.materials):
            if m is None:
                continue
            if m.name.startswith('Body_Color'):
                mm = m.copy(); o.data.materials[i] = mm
                b = [n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
                b.inputs['Base Color'].default_value = (*color, 1)
                b.inputs['Roughness'].default_value = 0.25
                try:
                    b.inputs['Coat Weight'].default_value = 1.0
                except KeyError:
                    pass
            if m.name.startswith('Projector_Glass') or m.name.startswith('Turn_Signal_LED'):
                o.data.materials[i] = mat_emision(nombre + '_faro', (1.0, 0.97, 0.9), 250 if altas else 30)
            if m.name.startswith('Ferrari_Yellow') or m.name.startswith('_0098_DodgerBlue'):
                o.data.materials[i] = mat_simple(nombre + '_sinlogo', (0.03, 0.03, 0.03), 0.5)
            if m.name.startswith('metal_chrome'):  # incluye el emblema de la marca: queda oscuro, sin logo visible
                o.data.materials[i] = mat_simple(nombre + '_sinlogo', (0.03, 0.03, 0.03), 0.5)
            if m.name.startswith('Taillight_Glass'):
                o.data.materials[i] = mat_simple(nombre + '_stop', (0.3, 0.0, 0.0), 0.2, 0, (1, 0.02, 0.01), 3)
    faros = []
    for sx in (-0.6, 0.6):
        ld = bpy.data.lights.new(nombre + '_luz', 'SPOT')
        ld.energy = (9000 if altas else 1800) * fuerza_luz
        ld.color = (1.0, 0.96, 0.88)
        ld.spot_size = math.radians(42 if altas else 55); ld.spot_blend = 0.5; ld.shadow_soft_size = 0.05
        lo = bpy.data.objects.new(nombre + '_luz', ld); bpy.context.scene.collection.objects.link(lo)
        lo.parent = raiz
        lo.location = (sx, 2.1, 0.62)
        # apuntar hacia +Y (adelante) y un poco abajo (bajas) o recto (altas)
        inc = math.radians(1.5 if altas else 5)
        lo.rotation_euler = (math.pi / 2 - inc, 0, 0)
        faros.append(lo)
    # bulbo visible desde cualquier ángulo (lo que encandila)
    bulbo = mat_emision(nombre + '_bulbo', (1.0, 0.97, 0.92), 900 if altas else 120)
    for sx in (-0.62, 0.62):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, segments=12, ring_count=8, location=(sx, 2.12, 0.62))
        b = bpy.context.object; b.data.materials.append(bulbo); b.parent = raiz
        b.visible_shadow = False
    ruedas = [o for o in nuevos if o.name.startswith('wheel_')]
    return raiz, faros, ruedas


def poner_carro(raiz, ruedas, x, y, rumbo, dist):
    """rumbo 0 = hacia +Y; pi = hacia -Y. dist = metros recorridos (gira ruedas)."""
    raiz.location = (x, y, 0)
    raiz.rotation_mode = 'XYZ'
    raiz.rotation_euler = (0, 0, rumbo)
    for r in ruedas:
        r.rotation_mode = 'XYZ'
        r.rotation_euler = (dist / 0.34, 0, 0)


# ---------------------------------------------------------------- persona
def _imp(path, key):
    for m in list(sys.modules):
        if m.endswith(path):
            return getattr(importlib.import_module(m), key)


def instalar_mpfb():
    if not any(m.endswith('mpfb.services.humanservice') for m in sys.modules):
        bpy.ops.extensions.package_install_files(filepath=os.path.join(AQUI, 'mpfb.zip'), repo='user_default', enable_on_install=True)


def crear_persona(macro_extra=None, ropa=None):
    instalar_mpfb()
    HS = _imp('mpfb.services.humanservice', 'HumanService'); TS = _imp('mpfb.services.targetservice', 'TargetService')
    macro = TS.get_default_macro_info_dict(); macro.update({'gender': 1.0, 'muscle': 0.55, 'height': 0.6})
    if macro_extra:
        macro.update(macro_extra)
    h = HS.create_human(macro_detail_dict=macro)
    rig = HS.add_builtin_rig(h, 'mixamo')
    ropa = ropa or {}
    vestir(h, ropa)
    bpy.ops.object.shade_smooth() if False else None
    for p in h.data.polygons:
        p.use_smooth = True
    sub = h.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    # el modificador de armadura debe ir antes del subsurf
    arm_mods = [m for m in h.modifiers if m.type == 'ARMATURE']
    if arm_mods:
        while h.modifiers[0].type != 'ARMATURE':
            bpy.context.view_layer.objects.active = h
            bpy.ops.object.modifier_move_up(modifier=arm_mods[0].name)
    return h, rig


def vestir(h, ropa):
    """Ropa por zonas usando los pesos del esqueleto: pantalón, buzo con capucha, zapatos, piel."""
    piel = mat_simple('piel', ropa.get('piel', (0.3, 0.17, 0.11)), 0.55)
    try:
        b = [n for n in piel.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
        b.inputs['Subsurface Weight'].default_value = 0.15
        b.inputs['Subsurface Radius'].default_value = (0.8, 0.35, 0.2)
    except Exception:
        pass
    pant = mat_tela('pantalon', ropa.get('pantalon', (0.025, 0.03, 0.045)))
    buzo = mat_tela('buzo', ropa.get('buzo', (0.02, 0.025, 0.02)))
    zap = mat_simple('zapatos', ropa.get('zapatos', (0.02, 0.02, 0.02)), 0.4)
    h.data.materials.clear()
    for m in (piel, pant, buzo, zap):
        h.data.materials.append(m)
    grupos = {g.index: g.name for g in h.vertex_groups}
    def zona(nombre):
        n = nombre.replace('mixamorig:', '')
        if any(k in n for k in ('Foot', 'Toe')):
            return 3
        if any(k in n for k in ('UpLeg', 'Leg', 'Hips')):
            return 1
        if 'Hand' in n and 'Thumb' not in n and 'Index' not in n and 'Middle' not in n and 'Ring' not in n and 'Pinky' not in n:
            return 0
        if any(k in n for k in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')):
            return 0
        if 'Head' in n or 'Eye' in n:
            return 0
        return 2  # tronco, brazos, cuello -> buzo
    vz = []
    for v in h.data.vertices:
        if not v.groups:
            vz.append(2); continue
        gs = [g for g in v.groups if grupos.get(g.group, '').startswith('mixamorig:')]
        if not gs:
            vz.append(2); continue
        g = max(gs, key=lambda g: g.weight)
        vz.append(zona(grupos.get(g.group, '')))
    cabeza = set()
    for v in h.data.vertices:
        gs = [g for g in v.groups if grupos.get(g.group, '').startswith('mixamorig:Head')]
        if gs and max(g.weight for g in gs) > 0.5:
            cabeza.add(v.index)
    for p in h.data.polygons:
        zs = [vz[i] for i in p.vertices]
        z = max(set(zs), key=zs.count)
        if z == 0 and all(i in cabeza for i in p.vertices) and p.normal.y > -0.35:
            z = 2  # capucha del buzo: solo queda la cara al aire
        p.material_index = z


def mat_tela(nombre, color):
    m, nt, out = nodo_mat(nombre)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = 0.9
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 400
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.15
    nt.links.new(n.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    nt.links.new(b.outputs[0], out.inputs[0])
    return m


# ---------------------------------------------------------------- animación (Mixamo -> MPFB)
class Retarget:
    def __init__(self, dst, clip='walk'):
        antes = set(bpy.data.objects)
        acts_antes = set(bpy.data.actions)
        bpy.ops.import_scene.gltf(filepath=os.path.join(AQUI, 'Xbot.glb'))
        nuevos = [o for o in bpy.data.objects if o not in antes]
        self.src = [o for o in nuevos if o.type == 'ARMATURE'][0]
        for o in nuevos:
            o.hide_render = True; o.hide_viewport = True
        self.src.location = (0, -500, 0)
        self.dst = dst
        self.acts = {a.name: a for a in bpy.data.actions if a not in acts_antes}
        self.poner_clip(clip)
        self.datos = self._preparar()

    def poner_clip(self, clip):
        a = [x for n, x in self.acts.items() if clip in n.lower()][0].copy()
        for L in getattr(a, 'layers', []):
            for st in L.strips:
                for sl in a.slots:
                    cb = st.channelbag(sl)
                    if cb:
                        for fc in [f for f in cb.fcurves if f.data_path.endswith('location') or f.data_path.endswith('scale')]:
                            cb.fcurves.remove(fc)
        self.src.animation_data_create(); self.src.animation_data.action = a
        if len(a.slots):
            self.src.animation_data.action_slot = a.slots[0]
        self.rango = a.frame_range[:]

    def _preparar(self):
        src, dst = self.src, self.dst
        bpy.context.view_layer.update()
        nombres = {b.name for b in src.data.bones}
        lista = []
        def orden(b):
            lista.append(b)
            for c in b.children:
                orden(c)
        for b in dst.data.bones:
            if b.parent is None:
                orden(b)
        self.orden = [b.name for b in lista]
        self.qobj = dst.matrix_world.to_quaternion().inverted()
        datos = []; cp = {}
        for b in lista:
            if b.name not in nombres:
                continue
            sb = src.data.bones[b.name]
            sq = (src.matrix_world @ sb.matrix_local).to_quaternion()
            dq = (dst.matrix_world @ b.matrix_local).to_quaternion()
            hijos = [c for c in b.children if c.name in nombres]
            if hijos:
                if b.name.endswith('Hips'):
                    c = [c for c in hijos if 'Spine' in c.name][0]
                else:
                    c = max(hijos, key=lambda c: (c.head_local - b.head_local).length)
                ds = (src.matrix_world @ src.data.bones[c.name].head_local) - (src.matrix_world @ sb.head_local)
                dd = (dst.matrix_world @ c.head_local) - (dst.matrix_world @ b.head_local)
                C = dd.rotation_difference(ds)
            else:
                C = cp.get(b.parent.name, mathutils.Quaternion()) if b.parent else mathutils.Quaternion()
            cp[b.name] = C
            datos.append((b.name, sq, dq, C))
        return datos

    def aplicar(self, t_seg, fps=24):
        """Pone la pose del clip en el tiempo t (segundos, en bucle) sobre la persona."""
        a, b = self.rango
        f = a + (t_seg * fps) % (b - a)
        sc = bpy.context.scene
        fi = int(f)
        sc.frame_set(fi, subframe=f - fi)
        src, dst = self.src, self.dst
        qobj = self.qobj
        info = {n: (sq, dq, C) for n, sq, dq, C in self.datos}
        poses = {}
        for n in self.orden:
            b = dst.data.bones[n]; pb = dst.pose.bones[n]
            if b.parent is not None and b.parent.name in poses:
                P = poses[b.parent.name] @ b.parent.matrix_local.inverted() @ b.matrix_local
            else:
                P = b.matrix_local.copy()
            if n in info:
                sq, dq, C = info[n]
                sp = src.matrix_world @ src.pose.bones[n].matrix
                q = qobj @ (sp.to_quaternion() @ sq.inverted() @ C @ dq)
                D = mathutils.Matrix.LocRotScale(P.translation, q, None)
                pb.matrix_basis = P.inverted() @ D
                poses[n] = D
            else:
                pb.matrix_basis = mathutils.Matrix.Identity(4)
                poses[n] = P


def ajustes_render(sc, ancho=540, alto=960, muestras=8):
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = muestras; sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05
    sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 4; sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 1.0
    sc.render.use_persistent_data = True
    sc.render.resolution_x = ancho; sc.render.resolution_y = alto; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in [l for l in []] else 'None'
