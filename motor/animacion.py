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
Carreteras largas: tam [14,0,300]. Edificios 10-40 m. Escala realista entre objetos. 3-10 objetos nuevos por escena, que muestren lo que dice la narración.
"camara": {"desde":[x,y,z], "hacia":[x,y,z], "orbita": grados que gira durante la escena (5-30)}; y entre 20 y 90, distancia 50-150 del objetivo."""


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


def generar(g, escenas_t, carpeta, tipo, canal):
    escenas = [{"i": i, "texto": e["texto"], "dur": round(escenas_t[i][1], 1)} for i, e in enumerate(g["escenas"])]
    if tipo == "animado2d":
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
Debe haber EXACTAMENTE {len(escenas)} escenas en el mismo orden."""
    spec = gemini.generar(prompt, json_mode=True, temperatura=0.7)
    esc = spec.get("escenas", [])
    if not esc:
        raise RuntimeError("La IA no devolvió escenas para animar")
    while len(esc) < len(escenas):
        esc.append(dict(esc[-1]) if tipo == "maqueta3d" else {"svg": _respaldo_svg(escenas[len(esc)]["texto"])})
    esc = esc[:len(escenas)]
    for i, e in enumerate(esc):
        e["dur"] = round(escenas_t[i][1] + 0.05, 3)
        if tipo == "maqueta3d" and i > 0:
            e["objetos"] = e.get("objetos") or []
        if tipo == "animado2d":
            svg = (e.get("svg") or "").strip()
            if not svg.startswith("<svg") or not _svg_valido(svg):
                log(f"SVG inválido en la escena {i + 1}; uso uno simple")
                svg = _respaldo_svg(escenas[i]["texto"])
            e["svg"] = svg
    spec["escenas"] = esc
    ruta = Path(carpeta) / f"anim_{tipo}.json"
    ruta.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    _asegurar_navegador()
    pagina = AQUI / ("escena2d.html" if tipo == "animado2d" else "maqueta3d.html")
    escala = "1" if tipo == "animado2d" else "1.5"
    log(f"🎨 Animando {len(esc)} escenas ({'2D' if tipo == 'animado2d' else '3D'})…")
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
