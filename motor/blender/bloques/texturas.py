"""Texturas pintadas del kit (PIL): caras, ropa, letreros. Todo original."""
from PIL import Image, ImageDraw, ImageFont
import math, random, os
H=os.path.dirname(os.path.abspath(__file__)); T=os.path.join(H,"tex"); os.makedirs(T,exist_ok=True)
F=lambda n,s: ImageFont.truetype(os.path.join(H,"..","..","..","assets","fonts",n),s)
S=1024
def cara(nombre, boca="risa", ceja=0, ojos="abiertos", bigote=False, labios=False):
    im=Image.new("RGBA",(S,S),(0,0,0,0)); d=ImageDraw.Draw(im); N=(28,20,24,255)
    for sx in(-1,1):
        cx=512+sx*190
        if ojos=="abiertos":
            d.ellipse((cx-78,330,cx+78,540),fill=(255,255,255,255),outline=N,width=16)
            d.ellipse((cx-42+14,385,cx+42+14,520),fill=N); d.ellipse((cx-4,400,cx+32,440),fill=(255,255,255,255))
        else:
            d.arc((cx-85,390,cx+85,540),195,345,fill=N,width=28)
        y=265; dy=ceja*sx
        d.line((cx-85,y+dy*-1,cx+85,y+dy),fill=N,width=32)
        d.ellipse((cx-60+sx*120,560,cx+60+sx*120,630),fill=(240,110,110,110))
    if boca=="risa":
        d.pieslice((330,500,694,860),0,180,fill=(110,20,35,255),outline=N,width=18)
        d.rectangle((365,682,660,722),fill=(255,255,255,255)); d.ellipse((420,770,604,850),fill=(235,95,105,255))
        d.line((326,680,698,680),fill=N,width=20)
    elif boca=="asombro":
        d.ellipse((430,640,594,840),fill=(110,20,35,255),outline=N,width=18)
    else:
        d.arc((380,540,644,760),25,155,fill=(200,40,70,255) if labios else N,width=34 if labios else 24)
    if bigote:
        d.pieslice((330,590,520,730),180,360,fill=N); d.pieslice((504,590,694,730),180,360,fill=N)
    im.save(f"{T}/cara_{nombre}.png")
def flor(d,x,y,r,c):
    for k in range(5):
        a=k*math.tau/5; px,py=x+math.cos(a)*r*.62,y+math.sin(a)*r*.62
        d.ellipse((px-r*.5,py-r*.5,px+r*.5,py+r*.5),fill=c)
    d.ellipse((x-r*.28,y-r*.28,x+r*.28,y+r*.28),fill=(255,214,60))
def camisa(nombre,base,flores,hoja,abierta=True):
    random.seed(nombre); im=Image.new("RGB",(S,S),base); d=ImageDraw.Draw(im)
    for i in range(30):
        x,y=(i%5)*220+random.randint(-40,60),(i//5)*190+random.randint(-30,50)
        for s in(-1,1): d.polygon([(x,y),(x+s*95,y-35),(x+s*130,y+25)],fill=hoja)
        flor(d,x,y,random.randint(48,70),random.choice(flores))
    if abierta:
        d.rectangle((492,0,532,S),fill=tuple(int(c*.82) for c in base))
        for y in range(120,S,190): d.ellipse((498,y,526,y+28),fill=(250,245,230))
        d.polygon([(330,0),(694,0),(512,230)],fill=(255,255,255)); d.polygon([(290,0),(390,0),(512,240),(450,270)],fill=tuple(int(c*.9) for c in base)); d.polygon([(734,0),(634,0),(512,240),(574,270)],fill=tuple(int(c*.9) for c in base))
        d.rounded_rectangle((640,360,840,560),18,outline=tuple(int(c*.7) for c in base),width=10)
    im.save(f"{T}/camisa_{nombre}.png")
def rayas(nombre,a,b,n=7):
    im=Image.new("RGB",(S,S),a); d=ImageDraw.Draw(im); w=S/n
    for i in range(0,n,2): d.rectangle((0,i*w,S,(i+1)*w),fill=b)
    im.save(f"{T}/camisa_{nombre}.png")
def vueltiao():
    im=Image.new("RGB",(S,S),(238,222,184)); d=ImageDraw.Draw(im)
    for k,y in enumerate(range(0,S,110)):
        if k%2: 
            d.rectangle((0,y,S,y+80),fill=(38,26,20))
            for x in range(0,S,64): d.polygon([(x,y+40),(x+24,y+12),(x+48,y+40),(x+24,y+68)],fill=(238,222,184))
        else: d.line((0,y+50,S,y+50),fill=(38,26,20),width=10)
    im.save(f"{T}/vueltiao.png")
def letrero(nombre,w,h,fondo,borde,lineas):
    im=Image.new("RGB",(w,h),fondo); d=ImageDraw.Draw(im); d.rounded_rectangle((16,16,w-16,h-16),30,outline=borde,width=14)
    for txt,f,tam,y,c,s in lineas:
        fo=F(f,tam)
        while fo.getlength(txt)>w-90: tam-=4; fo=F(f,tam)
        d.text((w/2+8,y+8),txt,font=fo,fill=s,anchor="mm"); d.text((w/2,y),txt,font=fo,fill=c,anchor="mm",stroke_width=5,stroke_fill=s)
    im.save(f"{T}/{nombre}.png")
def pico():
    im=Image.new("RGB",(1024,1400),(18,20,40)); d=ImageDraw.Draw(im); random.seed(3)
    for i in range(40):
        a=i*math.tau/40; d.polygon([(512,700),(512+1200*math.cos(a),700+1200*math.sin(a)),(512+1200*math.cos(a+.08),700+1200*math.sin(a+.08))],fill=random.choice([(255,60,90),(255,170,0),(0,200,190),(120,60,230)]))
    for y in(420,1000):
        d.ellipse((182,y-330+0,842,y+330),fill=(255,220,50)); d.ellipse((212,y-300,812,y+300),fill=(20,20,26))
    d.rectangle((0,0,1024,150),fill=(18,20,40)); d.text((512,78),"EL TUMBATECHO",font=F("Bangers-Regular.ttf",138),fill=(255,230,60),anchor="mm",stroke_width=8,stroke_fill=(230,40,80))
    im.save(f"{T}/pico.png")
cara("heroe","risa",3); cara("heroe_b","sonrisa",3); cara("heroe_c","asombro",5); cara("tio","sonrisa",12,"cerrados",True); cara("seno","risa",4,"abiertos",False,True); cara("nino","asombro",22)
camisa("heroe",(18,170,170),[(255,92,80),(255,240,225),(255,160,40)],(10,105,110)); camisa("seno",(240,80,130),[(255,240,120),(255,255,255)],(170,30,90),False)
rayas("nino",(255,196,40),(40,90,200)); camisa("tio",(250,246,235),[(250,246,235)],(236,230,214))
vueltiao(); pico()
letrero("barrio",1600,360,(20,110,70),(255,255,255),[("BARRIO LA BENDICIÓN","Anton-Regular.ttf",190,180,(255,255,255),(8,60,40))])
letrero("tienda",1400,420,(205,40,45),(255,220,90),[("TIENDA","LilitaOne-Regular.ttf",120,115,(255,255,255),(110,10,20)),("El Compadre","PermanentMarker-Regular.ttf",170,270,(255,222,70),(110,10,20))])
letrero("fritos",900,420,(255,205,50),(200,40,40),[("FRITOS","LuckiestGuy-Regular.ttf",170,150,(215,40,45),(255,245,200)),("CALIENTICOS","LuckiestGuy-Regular.ttf",100,310,(30,90,170),(255,245,200))])
