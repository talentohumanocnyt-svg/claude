"""Videos animados hechos por código (como los explicadores 2D y las maquetas 3D que se hacen virales).
La IA describe cada escena (SVG o maqueta 3D en JSON) y un navegador sin pantalla la renderiza cuadro por cuadro."""
import json, os, re, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path
from . import gemini
from .util import log, W, H, FPS

AQUI = Path(__file__).resolve().parent / "anim"

REGLAS_2D = """Para CADA escena dibuja una ilustración SVG (viewBox="0 0 1080 1920") estilo "explicador" viral de TikTok:
- Ilustración vectorial limpia, objetos GRANDES y centrados entre y=420 y y=1300 (abajo van los subtítulos), degradados lineales/radiales,
  brillos, contorno oscuro (#14182a, 5-8px), sombra con <filter><feDropShadow/></filter>. Colores saturados y coherentes en todo el video.
- Fondo transparente (el fondo oscuro lo pongo yo). Sin <text> salvo números o etiquetas de 1-2 palabras en recuadros.
- Dibuja de verdad el objeto del que se habla (latas, engranajes, animales, planetas, órganos, máquinas, mapas…) con varias formas, no un solo círculo.
- Animación: pon data-a en los grupos para que aparezcan: "pop" (salta), "draw" (trazo que se dibuja, en <path> con stroke), "slide-up", "slide-left", "slide-right", "fade", "zoom";
  data-t = segundo en que aparece (escalonado: 0.1, 0.5, 0.9…). Movimiento continuo opcional data-m: "float", "spin" (engranajes, ruedas), "pulse", "shake", "spray" (chorro de partículas desde el elemento).
- Máximo ~3500 caracteres por SVG. Comillas simples dentro del SVG."""

REGLAS_3D = """Construye una MAQUETA 3D low-poly que se va armando escena por escena (estilo dron sobre una ciudad de juguete).
Los objetos de escenas anteriores se quedan. Unidades en metros; el mundo mide ~300x300 centrado en 0,0. Cada objeto:
{"tipo": "edificio|tienda|casa|arbol|carro|camion|carretera|estacionamiento|plano|agua|cancha|persona|cilindro|torre|esfera|cono|montana|letrero|bandera|caja",
 "pos":[x,z], "tam":[ancho,alto,fondo], "color":"#hex", "techo":"#hex", "rot":grados, "texto":"letrero corto", "t":segundo en que aparece dentro de la escena,
 "mov":[vx,vz] (opcional, m/s para carros que avanzan)}
Además puedes poner {"tipo":"icono","nombre":"NOMBRE EXACTO de la lista de íconos 3D","pos":[x,z],"tam":[alto_en_metros],"t":..} para cosas que no son edificios (comida, animales, dinero, herramientas, vehículos especiales…): aparecen como objetos 3D flotando en la maqueta.
Usa la maqueta SOLO para lo que pasa en un lugar; lo demás muéstralo con íconos grandes cerca de la cámara. Nada de objetos que no tengan que ver con la narración.
Carreteras largas: tam [14,0,300]. Edificios 10-40 m. Escala realista entre objetos. 3-10 objetos nuevos por escena, que muestren lo que dice la narración.
"camara": {"desde":[x,y,z], "hacia":[x,y,z], "orbita": grados que gira durante la escena (5-30)}; y entre 20 y 90, distancia 50-150 del objetivo."""


ICONOS = None
CACHE = AQUI / "cache"
RAW = "https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/"


def iconos():
    global ICONOS
    if ICONOS is None:
        ICONOS = json.loads((AQUI / "iconos.json").read_text(encoding="utf-8"))
    return ICONOS


def resolver_icono(nombre, variante="3d"):
    """Nombre → archivo local (Fluent Emoji de Microsoft, licencia MIT). Acepta nombres aproximados."""
    import difflib, urllib.parse, requests
    idx = iconos()
    if not nombre:
        return None
    clave = next((k for k in idx if k.lower() == str(nombre).lower().strip()), None)
    if not clave:
        m = difflib.get_close_matches(str(nombre).strip().capitalize(), list(idx), n=1, cutoff=0.72)
        clave = m[0] if m else None
    if not clave:
        return None
    ruta = idx[clave]["3d" if variante == "3d" else "flat"]
    CACHE.mkdir(exist_ok=True)
    destino = CACHE / Path(ruta).name.replace(" ", "_")
    if not destino.exists():
        try:
            r = requests.get(RAW + urllib.parse.quote(ruta), timeout=60)
            r.raise_for_status()
            destino.write_bytes(r.content)
        except Exception as e:
            log("No bajó el ícono", clave, str(e)[:80])
            return None
    return "/motor/anim/cache/" + destino.name


def _svg_valido(svg):
    try:
        ET.fromstring(svg)
        return True
    except ET.ParseError:
        return False


def _respaldo_svg(texto):
    pal = re.sub(r"[^\w ]", "", texto).split()[:2]
    pal = " ".join(pal).upper()[:16]
    return (f"<svg viewBox='0 0 1080 1920' xmlns='http://www.w3.org/2000/svg'><g data-a='pop' data-t='0.1' data-m='pulse'>"
            f"<circle cx='540' cy='860' r='300' fill='#3f8cff' stroke='#14182a' stroke-width='10'/>"
            f"<text x='540' y='890' font-size='90' font-family='Arial Black' text-anchor='middle' fill='#fff'>{pal}</text></g></svg>")


def _asegurar_navegador():
    ok = subprocess.run(["node", "-e", "require('playwright')"], cwd=AQUI, capture_output=True).returncode == 0
    if not ok:
        log("Instalando el navegador para animar (solo la primera vez)…")
        subprocess.run(["npm", "install", "--silent", "--no-audit", "--no-fund", "playwright@1.49.1"], cwd=AQUI, check=True)
        subprocess.run(["npx", "playwright", "install", "--with-deps", "chromium"], cwd=AQUI, check=True, capture_output=True)


REGLAS_MG = """Eres director de motion graphics de shorts virales tipo «datos curiosos». Para CADA escena compón de 3 a 6 elementos que muestren LITERALMENTE lo que se narra en ese momento:
- 1 ícono principal grande (tam 460-650) en x 0.5, y 0.30-0.40: el sujeto de la frase.
- íconos secundarios (tam 170-320) para los objetos que se mencionan, alrededor del principal.
- "texto": 1-3 palabras clave o una cifra (tam 90-130); con "fondo":"#color" si es etiqueta.
- "contador" cuando se dice un número: {"tipo":"contador","de":0,"a":200,"prefijo":"$","sufijo":" M"}.
- "flecha" (x1,y1,x2,y2) para causa→efecto o movimiento; "barras" (valores, etiquetas) para comparar cantidades; "progreso" (valor 0-100) para porcentajes;
  "check"/"cruz" para verdadero/falso o mito/realidad; "burbuja" (texto corto) para lo que diría un personaje.
- Comparaciones: dos íconos a los lados (x 0.27 y 0.73) y un "texto" "VS" al centro.
Zona útil: x 0.08-0.92, y 0.08-0.64 (abajo van los subtítulos). Que nada se tape entre sí. "t" escalonado (0.1, 0.5, 0.9…) en el orden en que se dice.
"anim": pop|rebote|slide-up|slide-left|slide-right|caer|zoom|fade. "mov": flotar|girar|latir|temblar|balancear|avanzar.
Cada escena: "fondo": {"tipo":"degradado" o "rayos","colores":["#..","#.."]} (paleta coherente; "rayos" solo en momentos de impacto) y "camara": {"z0":1,"z1":1.05-1.12}.
Los íconos: {"tipo":"icono","nombre":"NOMBRE EXACTO de la lista","x":0.5,"y":0.35,"tam":520,"anim":"pop","t":0.1,"mov":"flotar"}."""


def _elementos_validos(esc_ia, texto, variante):
    out = []
    for el in esc_ia.get("elementos") or []:
        if not isinstance(el, dict):
            continue
        if el.get("tipo") == "icono":
            src = resolver_icono(el.get("nombre"), variante)
            if not src:
                continue
            el["src"] = src
        for k in ("x", "y", "x1", "x2", "y1", "y2"):
            if k in el:
                try:
                    el[k] = max(0.04, min(0.96 if "x" in k else 0.68, float(el[k])))
                except (TypeError, ValueError):
                    el.pop(k)
        out.append(el)
    if not any(e.get("tipo") in ("icono", "texto", "contador") for e in out):
        pal = " ".join(re.sub(r"[^\w ]", "", texto).split()[:2]).upper()
        out.append({"tipo": "texto", "texto": pal, "x": 0.5, "y": 0.36, "tam": 120, "fondo": "#3f8cff", "t": 0.1})
    return out


def generar(g, escenas_t, carpeta, tipo, canal):
    escenas = [{"i": i, "texto": e["texto"], "dur": round(escenas_t[i][1], 1)} for i, e in enumerate(g["escenas"])]
    if tipo in ("animado2d", "animado3d"):
        nombres = ", ".join(sorted(iconos()))
        prompt = f"""{REGLAS_MG}
Tema del video: «{g.get('titulo')}» ({canal.get('tema')}).
Escenas (con lo que se narra y cuánto dura): {json.dumps(escenas, ensure_ascii=False)}
Responde SOLO JSON: {{"escenas":[{{"fondo":{{...}},"camara":{{...}},"elementos":[...]}}]}} con EXACTAMENTE {len(escenas)} escenas en el mismo orden.
ÍCONOS DISPONIBLES (usa el nombre exacto): {nombres}"""
    elif tipo == "animado_svg":
        prompt = f"""Eres ilustrador y animador de videos explicativos virales. Tema del video: «{g.get('titulo')}» ({canal.get('tema')}).
{REGLAS_2D}
Escenas (con lo que se narra y cuánto dura): {json.dumps(escenas, ensure_ascii=False)}
Responde SOLO JSON: {{"fondo":["#color centro","#color borde"],"escenas":[{{"svg":"<svg ...>...</svg>","camara":{{"z0":1,"z1":1.1,"x0":0,"y0":0,"x1":0,"y1":-30}},"fondo":["#..","#.."]}}]}}
Debe haber EXACTAMENTE {len(escenas)} escenas en el mismo orden."""
    else:
        prompt = f"""Eres director de animación 3D de videos virales. Tema: «{g.get('titulo')}» ({canal.get('tema')}).
{REGLAS_3D}
Escenas (con lo que se narra y cuánto dura): {json.dumps(escenas, ensure_ascii=False)}
Responde SOLO JSON: {{"mundo":{{"suelo":"#8bc34a","cielo":"#a8d8ff"}},"escenas":[{{"objetos":[...],"camara":{{...}}}}]}}
Debe haber EXACTAMENTE {len(escenas)} escenas en el mismo orden.
ÍCONOS 3D DISPONIBLES: {", ".join(sorted(iconos()))}"""
    spec = gemini.generar(prompt, json_mode=True, temperatura=0.6)
    esc = spec.get("escenas", [])
    if not esc:
        raise RuntimeError("La IA no devolvió escenas para animar")
    while len(esc) < len(escenas):
        esc.append(dict(esc[-1]) if tipo == "maqueta3d" else {"elementos": []} if tipo in ("animado2d", "animado3d") else {"svg": _respaldo_svg(escenas[len(esc)]["texto"])})
    esc = esc[:len(escenas)]
    for i, e in enumerate(esc):
        e["dur"] = round(escenas_t[i][1] + 0.05, 3)
        if tipo == "maqueta3d" and i > 0:
            e["objetos"] = e.get("objetos") or []
        if tipo in ("animado2d", "animado3d"):
            e["elementos"] = _elementos_validos(e, escenas[i]["texto"], "3d" if tipo == "animado3d" else "flat")
        if tipo == "maqueta3d":
            for o in e.get("objetos") or []:
                if o.get("tipo") == "icono":
                    o["src"] = resolver_icono(o.get("nombre"), "3d")
        if tipo == "animado_svg":
            svg = (e.get("svg") or "").strip()
            if not svg.startswith("<svg") or not _svg_valido(svg):
                log(f"SVG inválido en la escena {i + 1}; uso uno simple")
                svg = _respaldo_svg(escenas[i]["texto"])
            e["svg"] = svg
    spec["escenas"] = esc
    ruta = Path(carpeta) / f"anim_{tipo}.json"
    ruta.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    _asegurar_navegador()
    pagina = AQUI / {"animado2d": "escena.html", "animado3d": "escena.html", "animado_svg": "escena2d.html"}.get(tipo, "maqueta3d.html")
    escala = "1.5" if tipo == "maqueta3d" else "1"
    log(f"🎨 Animando {len(esc)} escenas ({tipo})…")
    r = subprocess.run(["node", str(AQUI / "render.js"), str(pagina), str(ruta), str(carpeta), str(W), str(H), str(FPS), escala],
                       cwd=AQUI, capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        raise RuntimeError("El render de la animación falló: " + (r.stderr or r.stdout)[-500:])
    clips = []
    for i in range(len(esc)):
        c = Path(carpeta) / f"anim_{i:03d}.mp4"
        if not c.exists():
            raise RuntimeError(f"Falta la escena animada {i + 1}")
        clips.append({"tipo": "video", "ruta": str(c), "dur": esc[i]["dur"], "credito": "animación propia"})
    return clips
