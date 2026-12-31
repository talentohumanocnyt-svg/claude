"""Estilo «fisica3d»: explicadores 3D low-poly de física de supervivencia y del cuerpo humano (formato tipo Segundo estirado).
La IA convierte cada escena narrada en una toma 3D (mundo, actores, movimiento, cámara lenta, efectos y textos)
y la página anim/fisica.html la renderiza cuadro por cuadro."""
import json, os, subprocess
from pathlib import Path
from . import gemini
from .util import log, W, H, FPS

AQUI = Path(__file__).resolve().parent / "anim"

GUION = """FORMATO «FÍSICA DE SUPERVIVENCIA 3D» (como los explicadores virales en 3D y cámara lenta):
- Narración en SEGUNDA PERSONA y presente, como si le pasara al espectador: «Vas en moto, de noche, a 60.» / «Estás en la playa y el agua te jala.» / «No duermes en tres días.»
- Gancho: una situación concreta y cotidiana con un peligro que casi nadie ve. Frase 1 de máximo 8 palabras.
- Luego la FÍSICA o la BIOLOGÍA real explicada con UN número concreto y correcto (metros que recorres a ciegas, segundos de reacción, grados, litros, latidos), calculado bien.
- Momento en cámara lenta: «en ese segundo…», «mira lo que pasa…».
- Cierre: lo que te salva (acción concreta y correcta) en una frase corta. Sin consejos médicos peligrosos ni inventados: solo lo que dicen las guías oficiales.
- Frases MUY cortas (3 a 9 palabras). Cada escena = UNA sola frase (2 a 3 segundos), así cambia la toma 3D a cada rato. Entre 12 y 18 escenas.
- Temas válidos: peligros de la calle (moto, carro, peatón, bus, camión, lluvia, noche), del agua (playa, corriente de resaca, piscina), de la naturaleza (rayos, tormenta, calor, frío), de la casa (cocina, electricidad, escaleras) y «¿qué pasa en tu cuerpo si…?» (no dormir, no tomar agua, aguantar la respiración, frío extremo, calor extremo, corazón, cerebro, pulmones).
- "texto_gancho": el título en pantalla, 2 a 5 palabras en MAYÚSCULAS terminadas en punto o signo, con UNA palabra clave entre asteriscos (ej. "AHÍ HAY *UNA PERSONA.*", "EL AGUA *TE JALA.*").
- Todo debe ser verdad y verificable: usa solo cifras de guías oficiales (OMS, CDC, NOAA, Cruz Roja, agencias de tránsito) o calculadas (velocidad × tiempo). Si no estás seguro de una cifra, no la pongas. Cero miedo exagerado: educativo."""

REGLAS = """Eres director de animación 3D de explicadores virales tipo «física de lo que te puede matar, en 3D y cámara lenta».
Estilo: 3D low-poly limpio, tomas cortas y cinematográficas, cámara lenta en el momento clave, zonas y trayectorias brillantes que muestran la física.
Para CADA escena narrada diseña UNA toma 3D que muestre LITERALMENTE lo que se dice en esa frase.

MUNDOS (uno por toma; repite el mismo en las tomas de la misma situación):
- "calle_dia" | "calle_noche" | "calle_lluvia" | "calle_atardecer" | "ciudad_noche": vía recta a lo largo del eje Z (ancho 12 m). Carril derecho x=+2.8 (sentido rot 0, hacia -Z), carril contrario x=-2.8 (rot 180). Andenes en |x|>6.2. Casas a los lados.
- "campo_dia" | "campo_tormenta" | "campo_noche": pradera abierta con árboles.
- "playa": arena en z>0, mar en z<0 (la orilla está en z=0). Nadadores en z entre -10 y -60.
- "casa": habitación de 16x14 m, piso en y=0, paredes en z=-7 y x=-8.
- "cuerpo": fondo oscuro tipo escáner con un cuerpo humano translúcido y sus órganos.
- "micro": dentro de una vena (glóbulos rojos flotando), para virus, células y sangre.

ACTORES: {"id":"nombre único","tipo":...,"pos":[x,z],"rot":grados (0 = mira hacia -Z, 90 = hacia +X, 180 = hacia +Z),"vel":m/s (constante salvo acciones),"color":"#hex o nombre",
  "luces":true (faros encendidos, de noche), "ruta":[[x,z],...] (opcional, recorre esos puntos), "acciones":[{"t":segundo de la acción,"tipo":...}]}
tipos: moto (con piloto), carro, taxi, camioneta, camion, bus, bici, persona, nino, perro, pelota, cono, bache, charco, semaforo ("estado":"rojo|amarillo|verde"), arbol, caja ("tam":[w,h,d]),
  estufa, olla, mesa, escalera, enchufe, nube, cuerpo ("organos":["corazon","pulmones","cerebro","estomago","higado","rinones","intestinos","venas","esqueleto"], "resaltar":["corazon"], "escala":1.5-2.5, "pulso":latidos por minuto, "respiracion":por minuto),
  virus, celula, globulo, ojo (ojo humano gigante en primer plano, "pupila":0-1, acciones "contrae" / "dilata"; mira hacia la cámara en órbita con "angulo":0).
acciones (con su "t"): contrae / dilata (solo el ojo), frena {"fuerza":m/s²}, acelera {"fuerza":m/s²,"hasta":m/s}, para, velocidad {"valor":m/s}, gira {"grados":g,"dur":s}, cae / resbala (se va al suelo), choca (golpe y rebote), salta {"altura":m}, nada (persona nadando), auxilio (persona agitando los brazos).
Velocidades reales: 60 km/h = 16.7 m/s, 30 km/h = 8.3 m/s, caminar 1.4 m/s, correr 4 m/s. Personas: "vel":0 si están quietas.

EFECTOS (lo que hace entender la física; "t" = segundo en que aparece, "hasta" opcional):
- {"tipo":"zona","pos":[x,z],"tam":[ancho,largo],"forma":"rect|circulo","color":"rosa|cian|amarillo|verde|rojo"}: área brillante en el piso (carril de peligro, distancia de frenado, punto de impacto).
- {"tipo":"trayectoria","puntos":[[x,z],...],"color":"cian","dibujar":0.8}: línea brillante con flecha que se dibuja (hacia dónde va algo, por dónde esquivar).
- {"tipo":"distancia","desde":[x,z],"hasta":[x,z],"texto":"17 m","color":"amarillo"}: regla con la medida.
- {"tipo":"encandilar","actor":"id con luces","fuerza":1}: los faros te deslumbran (pantalla blanca).
- {"tipo":"impacto","actor":"id" o "pos":[x,z]}: destello y onda del golpe.
- {"tipo":"rayo","pos":[x,z]}, {"tipo":"ola","pos":[x,z],"vel":m/s}, {"tipo":"flujo","puntos":[[x,z,y],...],"color":"cian","forma":"globulo|punto","vel":0.25} (corriente de agua, sangre por una vena),
  {"tipo":"humo"|"fuego"|"chispas"|"particulas","pos":[x,z] o "actor":"id","radio":m,"color":"..."}, {"tipo":"punto_ciego","actor":"id del camión/bus","largo":9}, {"tipo":"flecha","pos":[x,z],"rot":g,"color":"amarillo"},
  {"tipo":"marcador","actor":"id","texto":"1"} (número o letra flotando sobre algo), {"tipo":"temperatura","valor":"calor|frio"} (borde de pantalla rojo o azul).

CÁMARA (una por toma, variada entre tomas como en una película):
- {"modo":"seguir","objetivo":"id","offset":[lado,altura,atrás],"offset_fin":[...]}: detrás/al lado del actor (ej. [1.2,2.2,6]); se puede acercar con offset_fin.
- {"modo":"pov","objetivo":"id"}: lo que ve el actor (primera persona; ideal para «tú no lo ves»).
- {"modo":"orbita","objetivo":"id","radio":m,"angulo":g,"giro":g,"altura":m,"radio_fin":m}: gira alrededor (ideal para cámara lenta y para el cuerpo).
- {"modo":"fija","desde":[x,y,z],"hacia":[x,y,z]} o con "hasta":[x,y,z] para que la cámara se desplace. En la calle la cámara va entre x=-11 y x=11 (más afuera están los edificios).
- {"modo":"cenital","objetivo":"id","altura":m}: desde arriba (ideal para distancias y trayectorias).
- En "cuerpo": "organo":"corazon" hace que la cámara mire ese órgano (radio 0.8-1.6 para acercarse).
- "temblor":1 y "temblor_t":segundo para sacudir en un golpe.

"tiempo": velocidad de la acción: 1 normal; 0.25-0.4 = CÁMARA LENTA en el momento clave (máximo 3 tomas en cámara lenta).
TEXTOS en pantalla (pocos, cortos, solo lo esencial):
- {"tipo":"titulo","texto":"TE ENTRA|*AL OJO.*","t":0.1,"color":"rosa|amarillo|cian"}: frase grande arriba en mayúsculas ("|" = salto de línea, *palabra* en color). En la PRIMERA toma va el título del video con "t":0 y "escribir":0. Después, como mucho 2 títulos más en las revelaciones.
- {"tipo":"etiqueta","texto":"Luces bajas","t":0.3,"actor":"id opcional"}: nombre corto de algo (2-3 palabras).
- {"tipo":"numero","valor":17,"unidad":"metros","t":0.3}: cifra grande que cuenta (solo cifras dichas en la narración).
Abajo de la pantalla van los subtítulos: deja libre el tercio inferior (no pongas títulos con "abajo").

Encuadre: en "seguir" usa offsets que dejen ver el vehículo completo con su entorno (moto [1.5,2.2,6]; carro [2,2.6,8]; camión o bus [3,4,16]); en "orbita" radio ≥ 1.3 veces el largo del actor. Para hablar de los ojos o la vista usa el actor "ojo" (mundo "cuerpo") con cámara "orbita" "angulo":0 "radio":4.
El "encandilar" siempre sobre un vehículo QUE VIENE DE FRENTE (no sobre el propio).
Nunca pongas etiquetas como «cámara lenta»: eso se nota solo. Etiquetas y marcadores de máximo 14 caracteres.
En "cuerpo" y "micro" no uses humo, fuego ni chispas. En la playa, las personas dentro del agua nadan ("nada") o flotan pidiendo auxilio.
Reglas: coherencia entre tomas (mismos actores, colores y mundo mientras dure la situación). Que el actor principal se vea grande y claro.
Posiciones dentro de ±60 m del origen. Cada toma arranca la acción desde t=0 (las posiciones son las del inicio de esa toma).
No inventes tipos ni campos."""

TIPOS_ACT = {"moto", "carro", "taxi", "camioneta", "camion", "bus", "bici", "persona", "nino", "perro", "pelota", "cono", "bache", "charco", "semaforo", "arbol",
             "caja", "estufa", "olla", "mesa", "escalera", "enchufe", "nube", "cuerpo", "virus", "celula", "globulo", "ojo"}
TIPOS_EF = {"zona", "trayectoria", "distancia", "encandilar", "impacto", "rayo", "ola", "flujo", "humo", "fuego", "chispas", "particulas", "punto_ciego",
            "flecha", "marcador", "temperatura"}
MUNDOS = {"calle_dia", "calle_noche", "calle_lluvia", "calle_atardecer", "ciudad_noche", "ciudad_dia", "campo_dia", "campo_tormenta", "campo_noche", "playa", "casa", "cuerpo", "micro"}


def _num(v, a, b, d):
    try:
        return max(a, min(b, float(v)))
    except (TypeError, ValueError):
        return d


def _limpiar(esc, dur, mundo_previo, titulo=None):
    e = {"dur": round(dur, 3)}
    m = str(esc.get("mundo") or mundo_previo or "calle_dia")
    e["mundo"] = m if m in MUNDOS else (mundo_previo or "calle_dia")
    e["tiempo"] = _num(esc.get("tiempo", 1), 0.15, 1.5, 1)
    acts, ids = [], set()
    for o in (esc.get("actores") or [])[:14]:
        if not isinstance(o, dict) or o.get("tipo") not in TIPOS_ACT:
            continue
        o = dict(o)
        o["id"] = str(o.get("id") or f"{o['tipo']}{len(acts)}")
        p = o.get("pos") or [0, 0]
        o["pos"] = [_num(p[0] if len(p) > 0 else 0, -80, 80, 0), _num(p[1] if len(p) > 1 else 0, -120, 120, 0)]
        o["vel"] = _num(o.get("vel", 0), -40, 45, 0)
        o["acciones"] = [a for a in (o.get("acciones") or []) if isinstance(a, dict) and a.get("tipo")][:6]
        if o.get("ruta"):
            try:
                o["ruta"] = [[float(q[0]), float(q[1])] for q in o["ruta"]][:12]
            except (TypeError, ValueError, IndexError):
                o.pop("ruta")
        acts.append(o)
        ids.add(o["id"])
    if not acts:  # siempre hay algo que mirar
        acts.append({"id": "yo", "tipo": "cuerpo" if e["mundo"] == "cuerpo" else "persona", "pos": [0, 0], "escala": 2 if e["mundo"] == "cuerpo" else 1})
        ids.add("yo")
    e["actores"] = acts
    e["efectos"] = [f for f in (esc.get("efectos") or []) if isinstance(f, dict) and f.get("tipo") in TIPOS_EF
                    and (not f.get("actor") or f["actor"] in ids)
                    and not (e["mundo"] in ("cuerpo", "micro") and f.get("tipo") in ("humo", "fuego", "chispas"))][:8]
    for f in e["efectos"]:
        if f.get("tipo") == "marcador":
            f["texto"] = str(f.get("texto") or "")[:14]
    c = esc.get("camara") if isinstance(esc.get("camara"), dict) else {}
    if c.get("objetivo") not in ids:
        c["objetivo"] = acts[0]["id"]
    if c.get("modo") not in ("seguir", "pov", "orbita", "fija", "cenital"):
        c["modo"] = "orbita" if e["mundo"] in ("cuerpo", "micro") else "seguir"
    if c["modo"] == "fija" and not c.get("desde"):
        c["modo"] = "orbita"
    if e["mundo"] == "cuerpo" and c["modo"] in ("fija", "seguir", "pov", "cenital"):
        c["modo"] = "orbita"
    if c["modo"] == "orbita" and acts[0]["tipo"] == "cuerpo":
        c.setdefault("radio", 3.2 * _num(acts[0].get("escala", 2), 1, 3, 2) / 2)
        c.setdefault("altura", 0.4)
    e["camara"] = c
    txt = []
    for t in (esc.get("textos") or [])[:3]:
        if isinstance(t, dict) and t.get("tipo") in ("titulo", "etiqueta", "numero") and (t.get("texto") or t.get("valor") is not None):
            t = dict(t)
            t.pop("abajo", None)
            if t["tipo"] == "etiqueta" and "lenta" in str(t.get("texto", "")).lower():
                continue
            txt.append(t)
    if titulo:
        txt = [t for t in txt if t.get("tipo") != "titulo"]
        txt.insert(0, {"tipo": "titulo", "texto": titulo, "t": 0, "escribir": 0, "color": "rosa"})
    e["textos"] = txt
    return e


def _titulo(g):
    t = (g.get("texto_gancho") or "").strip().upper()
    if not t:
        return None
    if "*" not in t:
        ws = t.split()
        t = " ".join(ws[:-2] + ["*" + " ".join(ws[-2:]) + "*"]) if len(ws) > 2 else "*" + t + "*"
    if "|" not in t and len(t.replace("*", "")) > 11:
        ws = t.split()
        mitad = max(1, len(ws) // 2)
        t = " ".join(ws[:mitad]) + "|" + " ".join(ws[mitad:])
    return t


def _cortar(dur):
    """Cuántas tomas lleva una escena: una nueva cada ~2.6 s, como los virales."""
    return max(1, min(4, round(dur / 2.6)))


def generar(g, escenas_t, carpeta, canal):
    escenas = [{"i": i, "texto": e["texto"], "tomas": _cortar(escenas_t[i][1]), "dur_toma": round(escenas_t[i][1] / _cortar(escenas_t[i][1]), 1)}
               for i, e in enumerate(g["escenas"])]
    prompt = f"""{REGLAS}

Video: «{g.get('titulo')}». Título en pantalla: «{g.get('texto_gancho')}». Tema del canal: {canal.get('tema')}.
Escenas narradas con cuántas tomas lleva cada una y cuánto dura cada toma (segundos): {json.dumps(escenas, ensure_ascii=False)}
Si una escena lleva varias tomas, cuéntala como en una película: plano general → detalle → cámara lenta o reacción (cada toma con otra cámara).
Responde SOLO JSON: {{"escenas":[{{"tomas":[{{"mundo":"...","tiempo":1,"actores":[...],"efectos":[...],"camara":{{...}},"textos":[...]}}]}}]}} con EXACTAMENTE {len(escenas)} escenas en el mismo orden y en cada una EXACTAMENTE el número de tomas pedido."""
    spec = gemini.generar(prompt, json_mode=True, temperatura=0.55)
    bruto = spec.get("escenas") or []
    if not bruto:
        raise RuntimeError("La IA no devolvió tomas 3D")
    titulo, previo, limpias, mapa = _titulo(g), None, [], []
    for i, esc in enumerate(escenas):
        b = bruto[i] if i < len(bruto) and isinstance(bruto[i], dict) else (bruto[-1] if isinstance(bruto[-1], dict) else {})
        tomas = b.get("tomas") if isinstance(b.get("tomas"), list) else [b]
        tomas = [t for t in tomas if isinstance(t, dict)] or [{}]
        n = esc["tomas"]
        while len(tomas) < n:
            tomas.append(dict(tomas[-1]))
        d_total = escenas_t[i][1] + 0.05
        for k in range(n):
            d = round(d_total / n, 3)
            e = _limpiar(tomas[k], d, previo, titulo if (i == 0 and k == 0) else None)
            previo = e["mundo"]
            limpias.append(e)
            mapa.append(i)
    sub = Path(carpeta) / "fisica"
    sub.mkdir(exist_ok=True)
    ruta = sub / "spec.json"
    ruta.write_text(json.dumps({"escenas": limpias}, ensure_ascii=False), encoding="utf-8")
    from .animacion import _asegurar_navegador
    _asegurar_navegador()
    n = len(limpias)
    n_proc = min(3, max(1, (os.cpu_count() or 2) - 1), n)
    log(f"🎬 Renderizando {n} tomas 3D ({len(escenas)} escenas) en {n_proc} procesos…")
    procs = []
    for p in range(n_proc):
        env = {**os.environ, "SOLO": ",".join(str(j) for j in range(p, n, n_proc))}
        procs.append(subprocess.Popen(["node", str(AQUI / "render.js"), str(AQUI / "fisica.html"), str(ruta), str(sub), str(W), str(H), str(FPS), "1.5"],
                                      cwd=AQUI, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    for pr in procs:
        out, err = pr.communicate(timeout=7200)
        if pr.returncode != 0:
            raise RuntimeError("render 3D: " + (err or out)[-400:])
        if "ERROR página" in (err or ""):
            log("⚠ " + err[-300:])
    clips = []
    for i in range(len(escenas)):  # las tomas de cada escena se pegan en un solo clip
        partes = [sub / f"anim_{j:03d}.mp4" for j, m in enumerate(mapa) if m == i]
        for c in partes:
            if not c.exists():
                raise RuntimeError(f"Falta una toma 3D de la escena {i + 1}")
        if len(partes) == 1:
            ruta_c = partes[0]
        else:
            lista = sub / f"lista_{i:03d}.txt"
            lista.write_text("".join(f"file '{c}'\n" for c in partes))
            ruta_c = sub / f"escena_{i:03d}.mp4"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(ruta_c)], check=True)
        clips.append({"tipo": "video", "ruta": str(ruta_c), "dur": round(escenas_t[i][1] + 0.05, 3), "credito": "animación propia"})
    g["_fisica_spec"] = limpias
    return clips

