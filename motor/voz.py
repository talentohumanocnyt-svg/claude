"""Voz: edge-tts (gratis, con tiempos por palabra). Respaldo: Piper (offline)."""
import asyncio, re, subprocess, sys, os
from pathlib import Path
import numpy as np
from .util import SR, log

PIPER = {"es": "es/es_MX/ald/medium/es_MX-ald-medium", "en": "en/en_US/ryan/high/en_US-ryan-high",
         "pt": "pt/pt_BR/faber/medium/pt_BR-faber-medium", "de": "de/de_DE/thorsten/high/de_DE-thorsten-high",
         "fr": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium", "it": "it/it_IT/riccardo/x_low/it_IT-riccardo-x_low"}


def decodificar(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


async def _edge(texto, voz, velocidad, mp3):
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary")
    except TypeError:
        com = edge_tts.Communicate(texto, voz, rate=velocidad)
    palabras = []
    with open(mp3, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                palabras.append({"w": ch["text"], "s": s, "e": s + ch["duration"] / 1e7})
    return palabras


def _recortar(audio):
    """Quita silencio al inicio y final; devuelve audio y desplazamiento inicial."""
    env = np.abs(audio) > 0.004
    if not env.any():
        return audio, 0.0
    i = max(0, np.argmax(env) - int(0.03 * SR))
    j = min(len(audio), len(audio) - np.argmax(env[::-1]) + int(0.08 * SR))
    return audio[i:j], i / SR


def _alinear(texto, palabras):
    """Edge devuelve las palabras sin signos; recupero la palabra original (con tildes/signos) del texto."""
    toks = texto.split()
    if not palabras:
        return []
    out, k = [], 0
    limpio = lambda x: re.sub(r"[^\w]", "", x.lower())
    for p in palabras:
        objetivo = limpio(p["w"])
        tok = None
        for j in range(k, min(k + 4, len(toks))):
            if objetivo and objetivo in limpio(toks[j]) or limpio(toks[j]) in objetivo and limpio(toks[j]):
                tok = toks[j]
                k = j + 1
                break
        out.append({"w": tok or p["w"], "s": p["s"], "e": p["e"]})
    return out


def _proporcional(texto, dur, ini=0.05):
    toks = texto.split()
    tot = sum(len(t) + 2 for t in toks) or 1
    acc, out = 0, []
    util = max(0.2, dur - ini - 0.1)
    for t in toks:
        s = ini + util * acc / tot
        acc += len(t) + 2
        out.append({"w": t, "s": s, "e": ini + util * acc / tot})
    return out


def _piper(texto, idioma, wav, carpeta):
    try:
        import piper  # noqa
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "piper-tts"], check=True)
    import wave, requests
    from piper import PiperVoice
    ruta = PIPER.get(idioma, PIPER["es"])
    modelo = Path(carpeta) / (ruta.split("/")[-1] + ".onnx")
    if not modelo.exists():
        base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/" + ruta
        for ext in (".onnx", ".onnx.json"):
            r = requests.get(base + ext, timeout=300)
            r.raise_for_status()
            Path(str(modelo).replace(".onnx", ext)).write_bytes(r.content)
    v = PiperVoice.load(str(modelo))
    with wave.open(str(wav), "wb") as wf:
        if hasattr(v, "synthesize_wav"):
            v.synthesize_wav(texto, wf)
        else:
            v.synthesize(texto, wf)


def sintetizar(texto, idioma, voz, velocidad, carpeta, n):
    """Devuelve (audio numpy mono SR, palabras [{w,s,e}] relativas al audio)."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    mp3 = carpeta / f"voz_{n:02d}.mp3"
    for intento in range(3):
        try:
            palabras = asyncio.run(_edge(texto, voz, velocidad, mp3))
            audio = decodificar(mp3)
            if len(audio) < SR * 0.3:
                raise RuntimeError("audio vacío")
            audio, ini = _recortar(audio)
            palabras = [{"w": p["w"], "s": max(0, p["s"] - ini), "e": max(0, p["e"] - ini)} for p in palabras]
            palabras = _alinear(texto, palabras) if palabras else _proporcional(texto, len(audio) / SR)
            return audio, palabras
        except Exception as e:
            log(f"edge-tts falló (intento {intento+1}):", str(e)[:200])
    log("Usando voz de respaldo Piper")
    wav = carpeta / f"voz_{n:02d}.wav"
    _piper(texto, idioma, wav, carpeta)
    audio, _ = _recortar(decodificar(wav))
    return audio, _proporcional(texto, len(audio) / SR)
