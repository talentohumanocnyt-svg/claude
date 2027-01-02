import bpy, sys, math, random, os, time, bmesh
A=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
from base import *
T=os.path.join(HERE,"tex"); r=math.radians; random.seed(11)
def tela(img, rough=.7, rep=1.0):
    k="tela"+img
    if k in MATS: return MATS[k]
    m=bpy.data.materials.new(k); m.use_nodes=True; nt=m.node_tree; b=nt.nodes["Principled BSDF"]
    t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(os.path.join(T,img)); tc=nt.nodes.new("ShaderNodeTexCoord")
    mp=nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value=(r(-90),0,0); mp.inputs["Scale"].default_value=(rep,rep,rep)
    s=nt.nodes.new("ShaderNodeSeparateXYZ"); c=nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Generated"],s.inputs[0]); nt.links.new(s.outputs[0],c.inputs[0]); nt.links.new(s.outputs[2],c.inputs[1])
    nt.links.new(c.outputs[0],t.inputs[0]); nt.links.new(t.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=rough
    MATS[k]=m; return m
def pinta(o,m): o.data.materials.clear(); o.data.materials.append(m); return o
def suave(size,loc,color,b=.14,rot=(0,0,0),parent=None,tex=None,**kw):
    me=bpy.data.meshes.new("b"); bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=size,verts=bm.verts)
    bmesh.ops.bevel(bm,geom=bm.edges[:],offset=min(b,min(size)*.49),segments=7,affect='EDGES',profile=.5); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    return obj("b",me,tex or mat(color,**kw),loc,rot,parent)
def cil(rad,h,loc,color,r2=None,rot=(0,0,0),parent=None,tex=None,seg=40,**kw):
    me=bpy.data.meshes.new("c"); bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=rad,radius2=rad if r2 is None else r2,depth=h)
    bmesh.ops.bevel(bm,geom=[e for e in bm.edges if e.calc_face_angle(0)>.9],offset=min(.03,h*.3),segments=3,affect='EDGES'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    me.set_sharp_from_angle(angle=r(50)); return obj("c",me,tex or mat(color,**kw),loc,rot,parent)
def placa(img,w,h,loc,rot=(0,0,0),parent=None,marco="F4F1EA",g=.08,emit=0):
    e=empty(loc,parent,rot); box((w+.1,g,h+.1),(0,0,0),marco,.03,parent=e)
    k="pl"+img; 
    if k not in MATS:
        m=bpy.data.materials.new(k); m.use_nodes=True; nt=m.node_tree; b=nt.nodes["Principled BSDF"]; t=nt.nodes.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(os.path.join(T,img))
        nt.links.new(t.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=.35; MATS[k]=m
    me=bpy.data.meshes.new("p"); x,z=w/2,h/2; me.from_pydata([(-x,0,-z),(x,0,-z),(x,0,z),(-x,0,z)],[],[(0,1,2,3)]); uv=me.uv_layers.new()
    for i,c in enumerate(((0,0),(1,0),(1,1),(0,1))): uv.data[i].uv=c
    obj("p",me,MATS[k],(0,-g/2-.004,0),parent=e); return e
def cable(a,b,cae=.5,g=.016,color="1A1A1E",n=14):
    c=bpy.data.curves.new("k",'CURVE'); c.dimensions='3D'; c.bevel_depth=g; s=c.splines.new('POLY'); s.points.add(n); pts=[]
    for i in range(n+1):
        u=i/n; p=Vector(a).lerp(Vector(b),u); p.z-=cae*4*u*(1-u); s.points[i].co=(*p,1); pts.append(p)
    c.materials.append(mat(color)); o=bpy.data.objects.new("k",c); col.objects.link(o); return pts
def banderines(a,b,colores,n=18,cae=.5,s=.26):
    p=cable(a,b,cae,.01,"F4F1EA",n)
    d=(Vector(b)-Vector(a)); ang=math.atan2(d.y,d.x)
    for i in range(n):
        q=(p[i]+p[i+1])/2; me=bpy.data.meshes.new("f"); me.from_pydata([(-s/2,0,0),(s/2,0,0),(s/2,0,-s),(0,0,-s*1.35),(-s/2,0,-s)],[],[(0,1,2,3,4)])
        obj("f",me,mat(colores[i%len(colores)],rough=.8),q,(r(random.uniform(-16,16)),0,ang))
def bombillos(a,b,n=16,cae=.5):
    p=cable(a,b,cae,.012,n=n)
    for i,q in enumerate(p): ball(.055,(q.x,q.y,q.z-.07),["FFD166","FF6B6B","4DD4AC","FFF3BF"][i%4],emit=5)
# ---------- personaje
def muneco(loc,turn=0,piel="E8A97A",camisa="camisa_heroe.png",manga="12AAAA",pant="F3E6C8",zap="E03131",cara="heroe",aL=(0,-10),aR=(0,10),pL=(0,0),pR=(0,0),cab=(0,0,0),lean=(0,0),s=1,baja=0,mano=None):
    root=empty(loc,rot=(0,0,r(turn))); root.scale=(s,)*3
    for x,l in((-.245,pL),(.245,pR)):
        h=empty((x,0,.98-baja),root,(r(l[0]),r(l[1]),0)); rod=l[2] if len(l)>2 else 0
        suave((.46,.5,.56),(0,0,-.22),pant,.17,parent=h)
        k=empty((0,0,-.45),h,(r(rod),0,0)); suave((.43,.47,.42),(0,0,-.12),pant if zap!="x" else piel,.15,parent=k)
        suave((.46,.66,.25),(0,-.08,-.41),zap,.11,parent=k); suave((.5,.7,.09),(0,-.08,-.5),"FFFFFF",.04,parent=k); suave((.3,.16,.1),(0,-.33,-.37),"FFFFFF",.05,parent=k)
    b=empty((0,0,.98-baja),root,(r(lean[0]),r(lean[1]),0))
    suave((1.0,.58,1.02),(0,0,.53),manga,.17,parent=b,tex=tela(camisa)); suave((.96,.56,.14),(0,0,.04),pant,.06,parent=b)
    for x,a,sg in((-.66,aL,-1),(.66,aR,1)):
        sh=empty((x,0,.88),b,(r(a[0]),r(a[1]),0)); suave((.4,.46,.52),(0,0,-.13),manga,.18,parent=sh,tex=tela(camisa)); cd=empty((0,0,-.36),sh,(r(a[2] if len(a)>2 else -12),0,0))
        suave((.33,.37,.46),(0,0,-.14),piel,.15,parent=cd); suave((.36,.38,.26),(0,0,-.42),piel,.125,parent=cd)
        if mano and sg==1: mano(cd)
    he=empty((0,0,1.05),b,tuple(r(v) for v in cab)); suave((.3,.3,.14),(0,0,0),piel,.06,parent=he)
    hd=suave((.92,.86,.86),(0,0,.45),piel,.27,parent=he)
    c=calco(os.path.join(T,f"cara_{cara}.png"),(.8,.8),(0,-.436,.44),he)
    return dict(root=root,cuerpo=b,cabeza=he,cara=c,brazos=[o for o in b.children if o.type=="EMPTY" and o is not he],piernas=[o for o in root.children if o is not b])
def capucha_titi(he):
    """Capucha del mono tití cabeciblanco (personaje propio del kit)."""
    caf="8A5A3C"
    o=suave((1.12,1.02,1.1),(0,.06,.47),caf,.34,parent=he,rough=.95); corte=suave((.84,.9,.8),(0,-.5,.43),caf,.26,parent=he)
    m=o.modifiers.new("b",'BOOLEAN'); m.object=corte; m.operation='DIFFERENCE'; corte.hide_render=True; corte.hide_viewport=False
    for s in(-1,1):
        ball(.19,(s*.6,.08,.62),caf,(.6,1,1),parent=he,rough=.95); ball(.12,(s*.66,.0,.62),"F2B8A0",(.5,1,1),parent=he,rough=.9)
        for k in range(4): suave((.1,.2,.2),(s*.5,-.38+k*.05,.2+k*.06),"F5EFE2",.05,(r(20),0,r(s*12)),he,rough=1)
    random.seed(5)
    for i in range(90):
        u=i/89; x=random.uniform(-.3,.3)*(1-.3*u); an=-40+u*155; rad=.6
        y=.06+math.sin(r(an))*rad*.92; z=.47+math.cos(r(an))*rad*.95
        L=random.uniform(.34,.52); cil(.12,L,(x*1.25,y,z+.03),"FFFDF6",.012,(r(-an-8+random.uniform(-12,12)),r(x*110),0),he,seg=10,rough=1)
def sombrero(he):
    cil(.85,.06,(0,0,.86),"EEDEB8",parent=he,tex=tela("vueltiao.png",rep=3)); cil(.5,.36,(0,0,1.05),"EEDEB8",.42,parent=he,tex=tela("vueltiao.png"))
def pelo_mona(he):
    suave((1.0,.92,.5),(0,.06,.75),"3A2118",.22,parent=he); suave((.98,.4,.8),(0,.32,.45),"3A2118",.18,parent=he); ball(.27,(0,.15,1.14),"3A2118",parent=he)
    cil(.19,.07,(0,.15,.96),"FF4D6D",parent=he)
    for s in(-1,1): cil(.09,.03,(s*.48,-.05,.22),"FFD43B",rot=(0,r(90),0),parent=he,metal=.9,rough=.2); suave((.14,.4,.5),(s*.44,-.1,.62),"3A2118",.07,parent=he)
def pelo_nino(he):
    random.seed(9)
    for i in range(70):
        a=random.uniform(0,math.tau); q=random.uniform(0,1)**.5*.44; ball(random.uniform(.1,.15),(math.cos(a)*q,.05+math.sin(a)*q*.9,.84+.1*(1-q*2)),"1F1512",parent=he,rough=.95)
# ---------- barrio
def ventana(x,y,z,w=.7,h=.8,marco="FFFFFF",reja=True):
    box((w+.18,.1,h+.18),(x,y,z),marco,.03); box((w,.06,h),(x,y-.05,z),"27465C",.01,rough=.08,metal=.3)
    if reja:
        for i in range(5): cil(.016,h,(x-w/2+w*(i+.5)/5,y-.12,z),"FFFFFF",seg=8)
        for dz in(-.25,.25): box((w,.025,.025),(x,y-.12,z+dz*h),"FFFFFF",.004)
    suave((w+.3,.26,.08),(x,y-.1,z-h/2-.12),marco,.03)
def casa(x,y,z0,w,h,color,d=3,puerta=True,techo="C4603C",viva=True):
    box((w,d,h),(x,y+d/2,z0+h/2),color,.05,rough=.85); box((w+.02,d+.02,.5),(x,y+d/2,z0+.25),"%02X%02X%02X"%tuple(int(int(color[i:i+2],16)*.68) for i in(0,2,4)),.04,rough=.85)
    box((w+.22,d+.2,.16),(x,y+d/2,z0+h+.05),"F4F1EA",.04)
    if puerta:
        px=x+random.choice([-1,1])*w*.25; box((.86,.1,1.66),(px,y,z0+.83),"FFFFFF",.03); box((.7,.08,1.56),(px,y-.05,z0+.78),random.choice(["2B6CB0","8B3A1E","17705A","B8860B"]),.03); ball(.045,(px+.25,y-.12,z0+.78),"FFD43B",metal=.9,rough=.2); ventana(x-(px-x),y-.02,z0+1.2)
    n=int((h-1.9)/1.5)
    for k in range(n):
        for s in(-1,1): ventana(x+s*w*.25,y-.02,z0+2.75+k*1.5,.62,.7,reja=False)
    if viva:
        t=random.random()
        if t<.4: cil(.34,.6,(x+.3*w,y+1,z0+h+.5),"1C6DD0",.38); cil(.16,.08,(x+.3*w,y+1,z0+h+.84),"1C6DD0")
        elif t<.7: 
            cil(.02,1,(x-.25*w,y+.6,z0+h+.6),"C8CCD2"); cil(.3,.05,(x-.25*w,y+.5,z0+h+1.1),"E8EAED",.12,(r(65),0,r(20)))
def palma(x,y,h=4.5,s=1):
    p=Vector((x,y,0))
    for i in range(12): cil(.15-.004*i,h/12+.03,(x+.25*math.sin(i*.16),y,h*(i+.5)/12),"9A7B55" if i%2 else "86683F",.125-.004*i,seg=14)
    cx=x+.25*math.sin(1.9)
    for k in range(11):
        a=k*math.tau/11+random.uniform(-.15,.15); L=2.1*s; g=random.choice(["2F9E44","37B24D","2B8A3E"]); vs=[];fs=[]; N=9
        for i in range(N+1):
            u=i/N; rr=L*u; z=.5*math.sin(u*2.2)-1.15*u*u; w=.3*math.sin(math.pi*min(1,u*.9+.1))
            for s_ in(-1,0,1): vs.append((rr*math.cos(a)-s_*w*math.sin(a),rr*math.sin(a)+s_*w*math.cos(a),z-(.14 if s_ else 0)))
        for i in range(N):
            for j in(0,1): q=i*3+j; fs.append((q,q+1,q+4,q+3))
        me=bpy.data.meshes.new("h"); me.from_pydata(vs,[],fs); o=obj("h",me,mat(g,rough=.6),(cx,y,h)); o.modifiers.new("s",'SOLIDIFY').thickness=.02
    for k in range(5): a=k*1.25; ball(.15,(cx+.2*math.cos(a),y+.2*math.sin(a),h-.12),"7A5230")
def postedeluz(x,y,sg):
    cil(.14,6.4,(x,y,3.2),"9AA0A6",.1); box((1.7,.1,.12),(x,y,5.9),"6B5138",.02); box((1.2,.1,.1),(x,y,5.45),"6B5138",.02); cil(.3,.72,(x+sg*.36,y-.1,4.85),"7C858E"); 
    for d in(-.7,-.35,.35,.7): cil(.05,.16,(x+d,y,6.03),"5C3A2E")
    random.seed(int(x*9)); 
    for i in range(5): cable((x-.3,y-.1,4.3+i*.1),(x+.35,y-.15,4.25+i*.12),random.uniform(.2,.6),.013)
def lampara(x,y,z): cil(.01,.5,(x,y,z+.35),"1A1A1E",seg=8); cil(.36,.2,(x,y,z),"1E5B4A",.1); ball(.13,(x,y,z-.1),"FFE9B0",emit=7)
def silla(loc,rot,c="E03131"):
    e=empty(loc,rot=(0,0,r(rot))); suave((.8,.76,.08),(0,0,.52),c,.04,parent=e,rough=.3); suave((.8,.09,.85),(0,.36,.98),c,.045,(r(-8),0,0),e,rough=.3)
    for x in(-.34,.34):
        for y in(-.3,.32): cil(.045,.54,(x,y,.26),c,parent=e,rough=.3)
        suave((.09,.7,.07),(x*1.15,.02,.84),c,.03,parent=e,rough=.3); cil(.04,.34,(x*1.15,-.28,.68),c,parent=e,rough=.3)
def barrio():
    box((40,60,.2),(0,15,-.1),"6F7C93",0,rough=.16); 
    for i in range(26):
        for sx in(-1,1):
            box((1.0,1.0,.16),(sx*3.5,-5+i*1.02,.06),["D9C7A5","CDB48C"][i%2],.02,rough=.6); box((1.0,1.0,.16),(sx*4.52,-5+i*1.02,.06),["CDB48C","D9C7A5"][i%2],.02,rough=.6)
        for sx in(-1,1): box((.18,1.0,.2),(sx*2.93,-5+i*1.02,.07),"FFD43B" if i%2 else "2B2B30",.03)
    cols=["FF7A59","FFC93C","2EC4B6","F15BB5","5FA8FF","9BDE5A","FF9F1C","B388EB","FF5D73","43C6AC"]
    for sx in(-1,1):
        for k in range(5): casa(sx*6.9,3.4+k*3.6,0,3.5,random.choice([3.6,4.9,5.2]),cols[(k*2+(sx>0)*3)%10],3.4) if False else None
    for k in range(5):
        for sx in(-1,1):
            h=[4.9,3.7,5.3,4.2,5.2][(k+(sx>0)*2)%5]; c=cols[(k*3+(sx>0)*4)%10]; x=sx*6.6; y=1.4+k*3.5
            box((3.2,3.3,h),(x,y,h/2),c,.05,rough=.85); box((3.24,3.34,.5),(x,y,.25),"%02X%02X%02X"%tuple(int(int(c[i:i+2],16)*.66) for i in(0,2,4)),.04); box((3.45,3.5,.16),(x,y,h+.05),"F4F1EA",.04)
            X=x-sx*1.62
            for dy,zz,ww,hh in((-.85,1.25,.8,.9),(-.85,3.1,.8,.9),(.85,3.1,.8,.9)):
                if zz+.6<h:
                    box((.12,ww+.18,hh+.18),(X,y+dy,zz),"FFFFFF",.03); box((.1,ww,hh),(X-sx*.04,y+dy,zz),"27465C",.01,rough=.08,metal=.3)
                    for i in range(4): cil(.016,hh,(X-sx*.13,y+dy-ww/2+ww*(i+.5)/4,zz),"FFFFFF",seg=8)
            box((.12,1,1.86),(X,y+.85,.93),"FFFFFF",.03); box((.12,.82,1.74),(X-sx*.03,y+.85,.87),["2B6CB0","8B3A1E","17705A"][k%3],.03)
            tc=["E8590C","2F9E44","C92A2A","1C7ED6"][k%4]
            for i in range(9): box((.95,.33,.06),(X-sx*.42,y-1.3+i*.33,2.26),tc if i%2 else "F8F6F0",.02,(0,r(sx*-20),0))
            if k%2==0: cil(.34,.6,(x-sx*.6,y+.3,h+.45),"1C6DD0",.38)
            for p in range(2): cil(.16,.28,(X-sx*.3,y-.2-p*.5,.28),"B5532F",.2); ball(.24,(X-sx*.3,y-.2-p*.5,.6),["2F9E44","F15BB5"][p],rough=.9)
    # loma de casas al fondo con escalera
    random.seed(21)
    for f in range(6):
        for i in range(9):
            x=-10+i*2.5+(f%2)*.9
            if abs(x)<.9: continue
            casa(x,20+f*2.3,f*1.75-.1,2.35,random.uniform(2.5,3.4),cols[(i*3+f*7)%10],2.6)
    for k in range(30): box((1.5,.5,.35),(0,18.6+k*.46,.15+k*.35),"FFD166" if k%2 else "FFB84D",.02)
    for sx in(-1,1): palma(sx*3.9,8.6,5.1); palma(sx*9.3,16,7,1.2); postedeluz(sx*4.35,4.6,-sx); postedeluz(sx*4.35,13,-sx)
    for z,d in((5.95,-.7),(5.95,0),(5.95,.7),(5.45,-.4),(5.45,.4)):
        cable((-4.35+d,4.6,z),(4.35+d,4.6,z),.5); cable((-4.35+d,4.6,z),(-4.35+d,13,z),.6); cable((4.35+d,4.6,z),(4.35+d,13,z),.6); cable((-4.35+d,13,z),(4.35+d,13,z),.6); cable((4.35+d,4.6,z),(5.2+d,-6,z+.4),.5); cable((-4.35+d,4.6,z),(-5.2+d,-6,z+.4),.5)
    R,G,Y,W,B=("F03E3E","2F9E44","FFD43B","FFFFFF","1C7ED6")
    for y,z,c in((1.2,5.6,(R,Y,G,W)),(9.5,5.1,(R,W)),(12.5,5.2,(Y,G,R,B))): banderines((-5,y,z),(5,y,z),c,24,.7,.3)
    bombillos((-5,3,5.3),(5,3,5.3),22,.7); bombillos((-5,8,4.9),(5,8,4.9),22,.7)
    for x in(-1.9,0,1.9): lampara(x,5.6,5.75)
    for sx in(-1,1): cil(.11,5.6,(sx*2.78,7,2.8),"F4F1EA"); ball(.17,(sx*2.78,7,5.7),"FFD43B")
    placa("barrio.png",5.3,1.19,(0,6.9,5.05))
    # tienda y picó
    placa("tienda.png",2.5,.78,(-4.72,1.35,2.95),(0,0,r(90)),g=.12)
    e=empty((3.55,3.0,.14),rot=(0,0,r(-28))); suave((1.55,1.0,2.15),(0,.52,1.08),"15162A",.05,parent=e); placa("pico.png",1.46,2.0,(0,-.02,1.1),parent=e,marco="FFD43B",g=.05)
    for z,rd in((1.5,.4),(.67,.4)):
        cil(rd,.06,(0,-.07,z),"222228",rot=(r(90),0,0),parent=e); cil(rd*.8,.08,(0,-.08,z),"3A3A42",rd*.35,(r(90),0,0),e); ball(.13,(0,-.13,z),"C0C4CC",(1,.5,1),parent=e,metal=1,rough=.2)
def fritera(loc,rot):
    e=empty(loc,rot=(0,0,r(rot))); suave((1.9,.85,.1),(0,0,1.0),"F8F6F0",.04,parent=e); suave((1.8,.76,.88),(0,0,.52),"E03131",.05,parent=e); placa("fritos.png",1.5,.7,(0,-.4,.55),parent=e,g=.04)
    for x in(-.85,.85): cil(.035,2.5,(x,.36,2.2),"F4F1EA",parent=e)
    for i in range(8): box((.26,1.3,.05),(-.91+i*.26,.0,3.5),"FFD43B" if i%2 else "E03131",.02,(r(14),0,0),e)
    cil(.34,.1,(-.5,0,1.1),"C0C4CC",.4,parent=e,metal=.9,rough=.25); random.seed(4)
    for i in range(7): a=i*.9; ball(.13,(-.5+.19*math.cos(a),.19*math.sin(a),1.2+.03*(i%3)),"E8A33D",(1,1,.5),parent=e,rough=.5)
    suave((.7,.5,.04),(.45,0,1.07),"DDE1E6",.02,parent=e,metal=.7,rough=.3)
    for i in range(8): suave((.24,.13,.1),(.22+(i%4)*.15,-.12+(i//4)*.24,1.14),"D9822B",.05,(0,0,r(25)),e,rough=.5)
def arepa(cd): cil(.27,.09,(0,-.12,-.66),"F2B134",rot=(r(75),0,r(10)),parent=cd,rough=.45); ball(.1,(0,-.18,-.64),"FFF3BF",(1,.4,1),parent=cd)
def elenco():
    h=muneco((-.1,-2.0,0),8,aL=(-20,-62,-45),aR=(-155,18,-18),pL=(8,-4,6),pR=(-10,5,14),cab=(-4,7,-6),lean=(0,-3),mano=arepa); capucha_titi(h["cabeza"])
    silla((2.05,.75,0),-25); t=muneco((2.05,.65,0),-25,piel="B97A4E",camisa="camisa_tio.png",manga="FAF6EB",pant="5B6B8C",zap="8B5A2B",cara="tio",pL=(-84,-6,84),pR=(-84,6,84),aL=(-38,-8,-40),aR=(-38,8,-40),baja=.38); sombrero(t["cabeza"])
    fritera((-2.2,.6,0),24); s=muneco((-2.75,1.5,0),24,piel="8F5836",camisa="camisa_seno.png",manga="F05082",pant="FFD43B",zap="FFFFFF",cara="seno",aL=(-50,-10,-30),aR=(-150,24,-20)); pelo_mona(s["cabeza"])
    n=muneco((1.25,2.9,0),-8,piel="A86B42",camisa="camisa_nino.png",manga="FFC428",pant="2B6CB0",zap="E8590C",cara="nino",aL=(-165,-20,-5),aR=(-165,20,-5),s=.78); pelo_nino(n["cabeza"])
    return h,t,s,n
def ambiente():
    cielo("BFE4FF","2F7FE0",.75); luz_sol(48,-38,4.2,"FFE2B0"); luz_area((-3,-6,4),170,"FFF1DC",(0,-1,1.6),4); luz_area((4,3,5),160,"FFB070",(0,-2,2),2)
    for x,y,z,s in((-7,60,24,5),(6,64,29,6),(13,60,20,4)): nube((x,y,z),False,s)
    camara((.5,-8.4,2.15),(.05,0,2.55),27,(-.35,-2.5,2.0),3.2)
def ajustes(w,h,m):
    for o in bpy.data.objects:
        if o.type=="LIGHT" and o.data.type=="AREA": o.visible_glossy=False
    sc.render.engine='CYCLES'; c=sc.cycles; c.samples=m; c.use_denoising=True; c.max_bounces=4; c.diffuse_bounces=2; c.glossy_bounces=2; c.use_adaptive_sampling=True; c.adaptive_threshold=.05; c.caustics_reflective=False; c.caustics_refractive=False
    sc.render.use_persistent_data=True; sc.render.resolution_x=w; sc.render.resolution_y=h; sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.25
if __name__=="__main__":
    w,hh,m=int(A[1]),int(A[2]),int(A[3]); t=time.time(); barrio(); H=elenco(); ambiente(); ajustes(w,hh,m); H=H[0]; print("armado",round(time.time()-t,1),len(bpy.data.objects))
    for f in range(int(A[4]) if len(A)>4 else 1):
        H["cuerpo"].rotation_euler.y=r(-3+f*2); t=time.time(); sc.render.filepath=os.path.abspath(A[0]).replace(".png",f"_{f}.png"); bpy.ops.render.render(write_still=True); print("cuadro",f,round(time.time()-t,1),"s")
