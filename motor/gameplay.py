"""Edición automática de gameplay: le pasas un video crudo (enlace de Drive o directo) y un tema,
la IA lo mira entero, elige los mejores momentos y sale cada uno como short editado (9:16, zooms, subtítulos, efectos)."""
import json, os, re, subprocess, sys, time, uuid
from pathlib import Path
import numpy as np
import requests
from . import gemini, subtitulos, edicion, sonido
from .util import log, run, duracion, W, H, FPS, SR, plantillas

BASE = "https://generativelanguage.googleapis.com"


def bajar(url, destino):
    m = re.search(r"/d/([\w-]{20,})|id=([\w-]{20,})", url)
    if "drive.google.com" in url and m:
        import gdown
        gdown.download(id=m.group(1) or m.group(2), output=str(destino), quiet=True)
    else:
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(destino, "wb") as f:
                for b in r.iter_content(1 << 20):
                    f.write(b)
    if not Path(destino).exists() or Path(destino).stat().st_size < 100_000:
        raise RuntimeError("No pude bajar el gameplay. En Drive: clic derecho → Compartir → «Cualquier persona con el enlace».")
    return destino


def subir_a_gemini(ruta):
    """File API de Gemini (gratis): sube una copia liviana para que la IA vea el video completo."""
    clave = gemini.clave()
    tam = Path(ruta).stat().st_size
    r = requests.post(f"{BASE}/upload/v1beta/files", params={"key": clave}, timeout=60,
                      headers={"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                               "X-Goog-Upload-Header-Content-Length": str(tam), "X-Goog-Upload-Header-Content-Type": "video/mp4",
                               "Content-Type": "application/json"}, json={"file": {"display_name": "gameplay"}})
    r.raise_for_status()
    url = r.headers["X-Goog-Upload-URL"]
    with open(ruta, "rb") as f:
        r = requests.post(url, data=f, timeout=1800, headers={"X-Goog-Upload-Command": "upload, finalize", "X-Goog-Upload-Offset": "0"})
    r.raise_for_status()
    archivo = r.json()["file"]
    for _ in range(90):
        if archivo.get("state") == "ACTIVE":
            return archivo
        if archivo.get("state") == "FAILED":
            raise RuntimeError("Gemini no pudo procesar el video")
        time.sleep(5)
        archivo = requests.get(f"{BASE}/v1beta/{archivo['name']}", params={"key": clave}, timeout=30).json()
    raise RuntimeError("Gemini tardó demasiado procesando el video")


def momentos(archivo, tema, n, idioma, dur):
    prompt = f"""Eres editor de shorts de gameplay con millones de vistas. Mira y escucha TODO el video ({dur:.0f} s).
Tema/enfoque que pide el dueño: «{tema}». Idioma del canal: {idioma}.
Elige los {n} MEJORES momentos para shorts verticales (15 a 55 s cada uno, que no se pisen): jugadas, risas, gritos, fails, clutch, sustos, bugs, frases graciosas.
Cada clip debe arrancar justo antes de la acción (nada de relleno) y terminar en el remate.
Para cada uno: dónde está la acción en horizontal (foco_x 0=izquierda, 1=derecha) para recortar a vertical, y los segundos exactos (absolutos) de los golpes fuertes para hacer zoom.
Responde SOLO JSON: {{"clips":[{{"inicio":12.5,"fin":44.0,"foco_x":0.5,"golpes":[20.1,31.4],"titulo":"40-70 caracteres en {idioma}","texto_gancho":"máx 5 palabras",
"descripcion":"1-2 frases + pregunta","hashtags":["3-5"],"etiquetas":["8-12"],"por_que":"por qué es bueno"}}]}}"""
    partes = [{"file_data": {"mime_type": "video/mp4", "file_uri": archivo["uri"]}}, {"text": prompt}]
    res = gemini.generar(partes, json_mode=True, temperatura=0.4)
    clips = []
    for c in res.get("clips", []):
        try:
            a, b = float(c["inicio"]), float(c["fin"])
        except (KeyError, TypeError, ValueError):
            continue
        a, b = max(0, a), min(dur, b)
        if b - a < 8:
            continue
        c["inicio"], c["fin"] = a, min(b, a + 59)
        clips.append(c)
    return clips[:n]


def transcribir(audio_wav, idioma):
    """Palabras con tiempos (faster-whisper en la nube de GitHub)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper"], check=True)
        from faster_whisper import WhisperModel
    modelo = WhisperModel("small", device="cpu", compute_type="int8")
    import wave
    with wave.open(str(audio_wav)) as w:  # el audio va directo (16 kHz mono): evita la librería de video que cambió
        datos = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    segs, _ = modelo.transcribe(datos, language=idioma, word_timestamps=True, vad_filter=True)
    out = []
    for s in segs:
        for w in s.words or []:
            t = w.word.strip()
            if t:
                out.append({"w": t, "s": float(w.start), "e": float(w.end), "escena": 0, "enfasis": False})
    return out


def editar_clip(origen, clip, canal, carpeta, k, palabras_todas):
    a, b = clip["inicio"], clip["fin"]
    dur = b - a
    pl = plantillas()
    sub = dict(pl["subtitulos"].get((canal.get("plantilla") or {}).get("subtitulos", "pro"), pl["subtitulos"]["pro"]))
    ed = dict(pl["edicion"]["dinamica"])
    ed.update(contraste=1.06, saturacion=1.15, grano=0, vineta=False)
    # recorte vertical siguiendo la acción + zoom en los golpes
    golpes = [g - a for g in clip.get("golpes", []) if a <= g <= b]
    fx = min(1, max(0, float(clip.get("foco_x", 0.5))))
    zoom = "+".join(f"0.14*max(0,1-abs(t-{g:.2f})/0.35)" for g in golpes) or "0"
    base = Path(carpeta) / f"gp_{k}_base.mp4"
    vf = (f"crop=w='ih*9/16':h=ih:x='(iw-ih*9/16)*{fx:.3f}':y=0,scale={W}:{H},"
          f"scale=w='2*trunc({W}*(1+{zoom})/2)':h='2*trunc({H}*(1+{zoom})/2)':eval=frame,crop={W}:{H},fps={FPS},format=yuv420p")
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{dur:.2f}", "-i", str(origen), "-vf", vf, "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(base)])
    # audio del juego + golpes de sonido
    wav = Path(carpeta) / f"gp_{k}.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{dur:.2f}", "-i", str(origen), "-vn", "-ac", "1", "-ar", str(SR), str(wav)])
    from .voz import decodificar
    juego = decodificar(wav)
    eventos = [(0.0, "boom", 0.4)] + [(g, "golpe", 0.45) for g in golpes]
    mezcla = sonido.mezclar(juego, eventos, None, 0, Path(carpeta) / f"gp_{k}_mix.wav")
    palabras = [{**p, "s": p["s"] - a, "e": p["e"] - a} for p in palabras_todas if a <= p["s"] < b]
    ass = subtitulos.generar(palabras, sub, clip.get("texto_gancho", ""), dur, ed, Path(carpeta) / f"gp_{k}.ass", canal.get("idioma", "es"))
    salida = Path(carpeta) / f"gameplay-{k + 1}.mp4"
    edicion.final(base, mezcla, ass, ed, salida, dur, carpeta, golpes=golpes, zona=0.72)
    mini = edicion.miniatura(salida, Path(carpeta) / f"gp_{k}_mini.jpg", min(1.0, dur / 2))
    return salida, mini


def hacer(canal, url, tema, n=3):
    from . import main as M
    carpeta = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica" / f"gameplay-{uuid.uuid4().hex[:6]}"
    carpeta.mkdir(parents=True, exist_ok=True)
    log(f"🎮 Bajando gameplay…")
    origen = bajar(url, carpeta / "crudo.mp4")
    dur = duracion(origen)
    liviano = carpeta / "liviano.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(origen), "-vf", "scale=-2:360,fps=10", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
         "-c:a", "aac", "-b:a", "64k", "-ac", "1", str(liviano)])
    log(f"🎮 La IA está viendo el gameplay ({dur / 60:.1f} min)…")
    clips = momentos(subir_a_gemini(liviano), tema, n, canal.get("idioma", "es"), dur)
    if not clips:
        raise RuntimeError("La IA no encontró momentos buenos en ese video")
    wav = carpeta / "voz.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(origen), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    try:
        palabras = transcribir(wav, canal.get("idioma", "es"))
    except Exception as e:
        log("Sin subtítulos (no pude transcribir):", str(e)[:150])
        palabras = []
    hechos = []
    for k, c in enumerate(clips):
        try:
            salida, mini = editar_clip(origen, c, canal, carpeta, k, palabras)
            from .guion import pulir_metadatos
            g = pulir_metadatos(dict(c), canal.get("idioma", "es"))
            info = {"titulo": g.get("titulo") or f"Gameplay {k + 1}", "descripcion": g.get("descripcion", ""), "hashtags": g.get("hashtags", []),
                    "etiquetas": g.get("etiquetas", []), "comentario_fijado": "", "estilo": "Gameplay", "duracion": round(c["fin"] - c["inicio"], 1),
                    "formato": "gameplay", "idea": f"gameplay-{k + 1}"}
            info_p = carpeta / f"gp_{k}_info.json"
            info_p.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
            reg = M.publicar(canal, salida, mini, info_p, info)
            M.a_tiktok(canal, salida, reg)
            M.git_guardar(f"🎮 {canal['nombre']}: {info['titulo']}")
            hechos.append(reg)
            log(f"🎮 Clip {k + 1}/{len(clips)} listo: {info['titulo']}")
        except Exception as e:
            log(f"⚠ Clip {k + 1} falló:", str(e)[:200])
    return hechos
