"""Física al Límite v2: situaciones dirigidas a mano y renderizadas en Blender (Cycles) con personas reales (MPFB/MakeHuman),
carros reales y calle procedural. Todo gratis: Blender como módulo de Python (bpy) instalado en el runner.

Flujo: guion() fija la narración de la plantilla (cifras calculadas) -> main.py sintetiza la voz por beat ->
generar() renderiza cada beat con la duración exacta de su voz, le pone resplandor/títulos y devuelve un clip por escena."""
import json, os, subprocess, sys, random, shutil
from pathlib import Path
from .util import log, W, H

AQUI = Path(__file__).resolve().parent / "blender"
RAIZ = Path(__file__).resolve().parent.parent
VENV = Path(os.environ.get("BLENDER_VENV", "/tmp/blvenv"))
PY = VENV / "bin" / "python"
MPFB_COMMIT = "113dd36"

PLANTILLAS = {
    "deslumbre": {
        "modulo": "deslumbre",
        "titulo": "Si un carro te encandila de noche, haz esto",
        "texto_gancho": "TE *ENCANDILA.*",
        "descripcion": "De noche, las luces altas de un carro que viene de frente te dejan casi ciego unos segundos. A 60 km/h recorres 17 metros por segundo. Qué hacer para no atropellar a nadie. #educacion #seguridadvial #fisica",
        "hashtags": ["#seguridadvial", "#fisica", "#manejo", "#noche", "#shorts"],
        "comentario_fijado": "¿A ti te ha pasado? Cuéntame en qué ciudad.",
        "aprobada": True,
    },
    "frenado": {
        "modulo": "frenado",
        "titulo": "Por qué a 50 no alcanzas a frenar (y a 30 sí)",
        "texto_gancho": "NO *ALCANZAS.*",
        "descripcion": "A 50 km/h recorres 14 metros antes de tocar el freno. A 30, en esos mismos 14 metros, ya estás detenido. Cálculo con 1 segundo de reacción y pavimento seco. #educacion #seguridadvial #fisica",
        "hashtags": ["#seguridadvial", "#fisica", "#manejo", "#velocidad", "#shorts"],
        "comentario_fijado": "¿En tu barrio respetan los 30? Dime de dónde eres.",
        "aprobada": False,  # el piloto solo usa las que Diego ya aprobó
    },
}


def _beats(nombre):
    sys.path.insert(0, str(AQUI))
    import plantillas
    return getattr(plantillas, PLANTILLAS[nombre]["modulo"].upper())


def elegir(idea, canal):
    """Situación 3D dirigida a mano que corresponde a la idea, o None si todavía no existe."""
    if idea.get('plantilla_3d') in PLANTILLAS:
        return idea['plantilla_3d']
    if "no alcanzas a frenar" in str(idea.get("titulo", "")).lower():
        return "frenado"
    t = f"{idea.get('titulo', '')} {idea.get('angulo', '')}".lower()
    return "deslumbre" if any(x in t for x in ("encandil", "luces altas", "deslumbr")) else None


def guion(canal, idea):
    nombre = elegir(idea, canal)
    if not nombre:
        raise RuntimeError("Esa situación todavía no existe en 3D; este canal no usa fotos ni imágenes de IA")
    p = PLANTILLAS[nombre]
    beats = _beats(nombre)
    escenas = [{"texto": b["texto"], "enfasis": [], "visual": {"tipo": "base"}} for b in beats]
    return {"titulo": p["titulo"], "texto_gancho": p["texto_gancho"], "escenas": escenas, "descripcion": p["descripcion"],
            "hashtags": p["hashtags"], "comentario_fijado": p["comentario_fijado"], "_plantilla_3d": nombre}


def _correr(cmd, **kw):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd if isinstance(cmd, str) else ' '.join(map(str, cmd))[:120]}: {(r.stderr or r.stdout)[-600:]}")
    return r.stdout


def asegurar_bpy():
    """Blender como módulo de Python (3.11 + bpy 5.0.1). Lo comparten Física al Límite y el Barrio 3D."""
    if PY.exists():
        return
    log("🧱 Instalando Blender (bpy)…")
    _correr("sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libgl1 libegl1 > /dev/null || true")
    _correr([sys.executable, "-m", "pip", "install", "-q", "uv"])
    _correr(["uv", "venv", "-q", "-p", "3.11", str(VENV)])
    _correr(["uv", "pip", "install", "-q", "--python", str(PY), "bpy==5.0.1", "numpy"], timeout=1800)


def _asegurar_blender():
    """Blender + extensión MPFB (personas). Unos 2 minutos la primera vez en el runner."""
    asegurar_bpy()
    if (AQUI / "mpfb.zip").exists():
        return
    tmp = Path("/tmp/mpfb2")
    if not tmp.exists():
        _correr(["git", "clone", "-q", "https://github.com/makehumancommunity/mpfb2", str(tmp)])
        _correr(["git", "-C", str(tmp), "checkout", "-q", MPFB_COMMIT])
    _correr(f"cd {tmp}/src && rm -f {AQUI}/mpfb.zip && zip -qr {AQUI}/mpfb.zip mpfb")


def generar(g, escenas_t, carpeta, canal):
    log("🔑 Sketchfab: " + ("token listo" if os.environ.get("SKETCHFAB_TOKEN") else "sin token"))
    _asegurar_blender()
    nombre = g.get("_plantilla_3d") or "deslumbre"
    sub = Path(carpeta) / "blender"
    cuadros = sub / "cuadros"
    cuadros.mkdir(parents=True, exist_ok=True)
    beats = []
    for i, b in enumerate(_beats(nombre)[:len(escenas_t)]):
        beats.append({**{k: v for k, v in b.items() if k in ("titulo", "etiqueta", "titulo2", "toma")}, "dur": round(escenas_t[i][1] + 0.05, 3)})
    spec = {"beats": beats, "ancho": int(canal.get("render_ancho", 540)), "alto": int(canal.get("render_alto", 960)),
            "muestras": int(canal.get("render_muestras", 8)), "fps": 24}
    ruta_spec = sub / "spec.json"
    ruta_spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    total = sum(max(1, round(b["dur"] * 24)) for b in beats)
    log(f"🎬 Blender: {len(beats)} tomas, {total} cuadros a {spec['ancho']}x{spec['alto']} ({spec['muestras']} muestras)…")
    pr = subprocess.Popen([str(PY), str(AQUI / f"{PLANTILLAS[nombre]['modulo']}.py"), "--", "--spec", str(ruta_spec), "--out", str(cuadros)],
                          cwd=AQUI, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ultimo, cola = 0, []
    for linea in pr.stdout:
        cola = (cola + [linea])[-30:]
        if linea.startswith("cuadro "):
            try:
                n = int(linea.split()[1])
            except ValueError:
                continue
            if n - ultimo >= 60:
                ultimo = n
                log(f"   cuadro {n}/{total}")
    pr.wait()
    if pr.returncode != 0:
        raise RuntimeError("Blender: " + "".join(cola)[-800:])
    fuente = RAIZ / "assets" / "fonts" / "JetBrainsMono-ExtraBold.ttf"
    out = _correr([sys.executable, str(AQUI / "post.py"), str(cuadros), str(ruta_spec), str(fuente), str(sub / "clips"), str(W), str(H)])
    rutas = json.loads(out.strip().splitlines()[-1])
    clips = [{"tipo": "video", "ruta": r, "dur": beats[i]["dur"], "credito": "animación propia"} for i, r in enumerate(rutas)]
    g["_fisica_spec"] = {"plantilla": nombre, "beats": beats}
    shutil.rmtree(cuadros, ignore_errors=True)
    return clips
