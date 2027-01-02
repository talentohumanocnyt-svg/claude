"""Prueba de estilo: dos escenas originales de personajes de bloques.
Uso: blender -b -P escenas.py -- <pueblo|baile> <salida.png> [muestras]  (o python con bpy)"""
import bpy, sys, math, random
from mathutils import Vector
import os
HERE = os.path.dirname(os.path.abspath(__file__))

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

def lin(h):
    def f(c):
        c /= 255
        return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    return (f(int(h[0:2],16)), f(int(h[2:4],16)), f(int(h[4:6],16)), 1)

MATS = {}
def mat(h, rough=.55, emit=0.0, metal=0.0):
    k = (h, rough, emit, metal)
    if k not in MATS:
        m = bpy.data.materials.new(h); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = lin(h)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = lin(h)
            b.inputs["Emission Strength"].default_value = emit
        MATS[k] = m
    return MATS[k]

def obj(name, mesh, m, loc, rot=(0,0,0), parent=None):
    o = bpy.data.objects.new(name, mesh); col.objects.link(o)
    o.location = loc; o.rotation_euler = rot; o.parent = parent
    if m: mesh.materials.append(m)
    return o

def box(size, loc, color, bevel=.04, rot=(0,0,0), parent=None, **kw):
    import bmesh
    me = bpy.data.meshes.new("b"); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size)*.45), segments=3, affect='EDGES', profile=.5)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(45))
    return obj("box", me, mat(color, **kw), loc, rot, parent)

def ball(r, loc, color, scale=(1,1,1), parent=None, **kw):
    import bmesh
    me = bpy.data.meshes.new("s"); bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return obj("s", me, mat(color, **kw), loc, parent=parent)

def empty(loc, parent=None, rot=(0,0,0)):
    o = bpy.data.objects.new("e", None); col.objects.link(o)
    o.location = loc; o.parent = parent; o.rotation_euler = rot
    return o

def text(s, loc, size, color, rot=(math.pi/2,0,0), emit=0.0, extrude=.02, parent=None):
    c = bpy.data.curves.new("t", 'FONT'); c.body = s; c.size = size
    c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.extrude = extrude
    o = bpy.data.objects.new("t", c); col.objects.link(o)
    o.location = loc; o.rotation_euler = rot; o.parent = parent
    c.materials.append(mat(color, emit=emit))
    return o

def calco(img, size, loc, parent=None):
    me = bpy.data.meshes.new("p"); w,h = size[0]/2, size[1]/2
    me.from_pydata([(-w,0,-h),(w,0,-h),(w,0,h),(-w,0,h)], [], [(0,1,2,3)])
    uv = me.uv_layers.new()
    for i,c in enumerate(((0,0),(1,0),(1,1),(0,1))): uv.data[i].uv = c
    k = "calco"+img
    if k not in MATS:
        m = bpy.data.materials.new(k); m.use_nodes = True; nt = m.node_tree
        b = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = .45
        MATS[k] = m
    return obj("calco", me, MATS[k], loc, parent=parent)

def mechones(head, hair, n):
    r = math.radians
    box((.94,.84,.2), (0,.02,.75), hair, .1, parent=head)
    box((.94,.24,.66), (0,.31,.45), hair, .1, parent=head)
    for sx in (-1,1):
        box((.12,.6,.34), (sx*.43,.08,.6), hair, .05, parent=head)
        box((.13,.18,.22), (sx*.43,-.22,.62), hair, .05, (r(sx*12),0,0), head)
    for i in range(n):
        x = random.uniform(-.34,.34); y = random.uniform(-.34,.25)
        box((random.uniform(.2,.32), random.uniform(.28,.44), random.uniform(.13,.2)),
            (x, y, .85+random.uniform(0,.07)+ (.04 if y<-.15 else 0)), hair, .07,
            (r(random.uniform(-22,18)), r(x*60), r(random.uniform(-35,35))), head)
    for i in range(5):
        x = -.32+i*.16
        box((.19,.2,.17), (x,-.34,.78-abs(x)*.12), hair, .065, (r(20),r(28),r(-12)), head)

J = {}
def persona(loc, shirt, pants, hair, skin="F2C29A", mood="feliz", turn=0.0,
            armL=(0,-8), armR=(0,8), legL=(0,0), legR=(0,0), lean=0.0, detail=True, s=1.0, chaqueta=True):
    root = empty(loc, rot=(0,0,math.radians(turn))); root.scale = (s,s,s)
    r = math.radians
    for x, lg in ((-.24, legL), (.24, legR)):
        hip = empty((x,0,.95), root, (r(lg[0]), r(lg[1]), 0))
        box((.45,.47,.84), (0,0,-.42), pants, .055, parent=hip)
        box((.47,.49,.12), (0,0,-.76), pants, .035, parent=hip)
        box((.5,.66,.2), (0,-.08,-.86), "F8F6F0", .075, parent=hip)
        box((.52,.68,.06), (0,-.08,-.95), "2B2B30", .025, parent=hip)
        if detail:
            for k in range(3): box((.22,.025,.025), (0,-.42,-.79-k*.045), "C92A2A", .008, parent=hip)
            box((.015,.02,.6), (x*.62,-.24,-.4), "C9A227", .004, parent=hip)
    body = empty((0,0,.95), root, (0, r(lean), 0))
    box((.98,.54,1.0), (0,0,.52), shirt, .11, parent=body)
    box((1.0,.56,.16), (0,0,.1), shirt, .05, parent=body)
    if detail and chaqueta:
        box((.3,.05,.8), (0,-.265,.55), "C92A2A", .015, parent=body)
        for x in (-.17,.17):
            box((.045,.05,.82), (x,-.285,.55), "D8D4C8", .012, parent=body, metal=.6, rough=.35)
        for x in (-.075,.075):
            box((.035,.035,.42), (x,-.31,.7), "FFFFFF", .015, (0,r(-x*50),0), body)
        for x in (-.33,.33):
            box((.23,.045,.2), (x,-.275,.34), shirt, .018, parent=body)
            box((.25,.06,.07), (x,-.285,.45), shirt, .02, parent=body)
            ball(.022, (x,-.325,.45), "FFD43B", parent=body, metal=.9, rough=.25)
        for sx in (-1,1):
            box((.34,.09,.16), (sx*.26,-.25,.96), shirt, .035, (0,r(sx*-28),0), body)
        box((.99,.57,.09), (0,0,.01), "33261D", .02, parent=body)
        box((.16,.04,.11), (0,-.3,.01), "FFD43B", .015, parent=body, metal=.9, rough=.3)
    box((.34,.34,.12), (0,0,1.05), skin, .05, parent=body)
    for x, a, sg in ((-.67, armL, -1), (.67, armR, 1)):
        sh = empty((x,0,.9), body, (r(a[0]), r(a[1]), 0))
        box((.35,.42,.68), (0,0,-.24), shirt, .1, parent=sh)
        box((.37,.44,.13), (0,0,-.56), shirt, .045, parent=sh)
        box((.29,.34,.28), (0,0,-.74), skin, .095, parent=sh)
        box((.1,.14,.17), (-sg*.15,-.1,-.72), skin, .045, (0,r(sg*25),0), sh)
    head = empty((0,0,1.06), body)
    box((.86,.74,.76), (0,0,.4), skin, .15, parent=head)
    for sx in (-1,1): box((.09,.16,.2), (sx*.45,0,.38), skin, .04, parent=head)
    calco(os.path.join(HERE, "cara_%s.png" % mood), (.82,.82), (0,-.374,.37), head)
    mechones(head, hair, 22 if detail else 6)
    J[root.name] = dict(root=root, body=body, head=head, hips=[c for c in root.children if c != body],
                        arms=[c for c in body.children if c.type == "EMPTY" and abs(c.location.x) > .5])
    return J[root.name]

def nube(loc, llueve, s=1.0):
    c = "6C7689" if llueve else "FFFFFF"
    for dx,dz,rad in ((-.42,0,.3),(0,.12,.43),(.42,0,.3),(.18,-.06,.31),(-.2,-.05,.3)):
        ball(rad*s, (loc[0]+dx*s, loc[1], loc[2]+dz*s), c, (1,.8,.85), rough=.9)
    if llueve:
        for _ in range(38):
            box((.025*s,.025*s,.19*s), (loc[0]+random.uniform(-.6,.6)*s, loc[1]+random.uniform(-.25,.25)*s, loc[2]-random.uniform(.38,1.15)*s), "7FD4FF", .008, emit=.7)

def edificio(x, y, w, d, h, color, luz="BFE3FF", e=.12):
    box((w,d,h), (x,y,h/2), color, .08)
    box((w+.25,d+.25,.22), (x,y,h+.08), "F4F1EA", .05)
    box((w*.5,d*.5,.5), (x,y,h+.4), "8D93A1", .06)
    nz = int((h-2.4)/.8)
    sx = x + (w/2 if x<0 else -w/2); sg = 1 if x<0 else -1
    for k in range(nz):
        z = 2.75+k*.8
        box((w*.9,.06,.54), (x,y-d/2-.02,z), luz, .01, emit=e, rough=.06, metal=.35)
        box((.06,d*.9,.54), (sx+sg*.02,y,z), luz, .01, emit=e, rough=.06, metal=.35)
        box((w+.08,.12,.07), (x,y-d/2-.04,z-.32), "F4F1EA", .015)
        box((.12,d+.08,.07), (sx+sg*.04,y,z-.32), "F4F1EA", .015)
    for i in range(int(w/.7)+1):
        box((.06,.1,nz*.8), (x-w*.45+i*w*.9/max(1,int(w/.7)), y-d/2-.04, 2.35+nz*.4), color, .012)
    for i in range(int(d/.75)+1):
        box((.1,.06,nz*.8), (sx+sg*.04, y-d*.45+i*d*.9/max(1,int(d/.75)), 2.35+nz*.4), color, .012)
    # tienda en planta baja
    toldo = random.choice(["E8590C","2F9E44","1C7ED6","E64980","C92A2A"])
    box((.08,d*.8,1.35), (sx+sg*.03,y,.9), "2B2D42", .02, rough=.1, metal=.4)
    for i in range(int(d*.9/.32)):
        box((.6,.32,.07), (sx+sg*.3, y-d*.44+i*.32, 1.78), toldo if i%2 else "F8F6F0", .015, (0,math.radians(18*sg),0))
    box((.12,d*.6,.34), (sx+sg*.07,y,2.12), "F8F6F0", .03)
    text(random.choice(["CAFÉ","PAN","HELADOS","MERCADO","LIBROS","PIZZA"]), (sx+sg*.15,y,2.12), .27, toldo, (math.pi/2,0,sg*math.pi/2))

def poste(x,y):
    sg = 1 if x<0 else -1
    box((.09,.09,3.4), (x,y,1.7), "2B2D33", .03)
    box((.6,.07,.07), (x+sg*.28,y,3.4), "2B2D33", .02)
    box((.26,.18,.11), (x+sg*.55,y,3.33), "FFF3BF", .04, emit=.8)

def auto(x,y,color):
    box((1.15,2.1,.45), (x,y,.5), color, .16, rough=.25)
    box((1.0,1.15,.42), (x,y+.12,.9), color, .17, rough=.25)
    box((1.02,.9,.25), (x,y+.12,.93), "23304A", .05, rough=.05, metal=.5)
    for dx in (-.55,.55):
        for dy in (-.65,.65): ball(.27, (x+dx,y+dy,.3), "17181C", (.6,1,1))
    for dx in (-.35,.35): box((.22,.05,.12), (x+dx,y-1.05,.55), "FFF3BF", .03, emit=1.2)

def calle():
    box((60,80,.2), (0,20,-.1), "8E949E", 0)
    box((5.4,80,.06), (0,20,.01), "3A3F4B", 0)
    for i in range(9):
        box((.36,1.5,.03), (-2.3+i*.575, 2.3, .05), "F1F3F5", .004)
    for i in range(16):
        for dx in (-.09,.09): box((.07,2.2,.03), (dx,5+i*2.6,.05), "FFD43B", .002)
    for sx in (-1,1):
        box((3.2,80,.14), (sx*4.35,20,.05), "5B5F68", 0)
        for i in range(6):
            for j in range(70):
                box((.5,.5,.06), (sx*(3.05+i*.52), -6+j*.52, .11), random.choice(["CBC5BA","D6D0C4","BFB9AE"]), .018)
        box((.22,80,.2), (sx*2.75,20,.08), "C0533A", .03)

def arbol(x,y,s=1.0, c="51A83A"):
    box((.18*s,.18*s,1.0*s), (x,y,.5*s), "7A4B2A", .04)
    for dx,dy,dz,r in ((0,0,1.35,.55),(-.3,.05,1.1,.37),(.32,-.05,1.15,.4)):
        ball(r*s, (x+dx*s,y+dy*s,dz*s), c, rough=.8)

def cielo(horizonte, cenit, fuerza):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rmp.inputs[0])
    rmp.color_ramp.elements[0].position = .0; rmp.color_ramp.elements[0].color = lin(horizonte)
    rmp.color_ramp.elements[1].position = .6; rmp.color_ramp.elements[1].color = lin(cenit)
    nt.links.new(rmp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = fuerza

def luz_sol(rx, rz, fuerza, color):
    l = bpy.data.lights.new("sun", 'SUN'); l.energy = fuerza; l.color = lin(color)[:3]; l.angle = math.radians(8)
    o = bpy.data.objects.new("sun", l); col.objects.link(o); o.rotation_euler = (math.radians(rx),0,math.radians(rz))

def luz_area(loc, fuerza, color, mira, size=3):
    l = bpy.data.lights.new("a", 'AREA'); l.energy = fuerza; l.color = lin(color)[:3]; l.size = size
    o = bpy.data.objects.new("a", l); col.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(mira)-Vector(loc)).to_track_quat('-Z','Y').to_euler()

def camara(loc, mira, lente, foco=None, f=1.4):
    c = bpy.data.cameras.new("c"); c.lens = lente
    o = bpy.data.objects.new("c", c); col.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(mira)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    if foco:
        c.dof.use_dof = True; c.dof.focus_distance = (Vector(foco)-Vector(loc)).length; c.dof.aperture_fstop = f
    sc.camera = o

