"""Voz: edge-tts (gratis, con tiempos por palabra). Voz natural: Chatterbox (codigo abierto, licencia MIT) con el timbre
de una voz de referencia. Respaldo: Piper (offline)."""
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
    voz, _, tono = voz.partition("|")  # «es-CO-GonzaloNeural|+12Hz» = voz con otro tono (personajes)
    ex = {"pitch": tono} if tono else {}
    try:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, boundary="WordBoundary", **ex)
    except TypeError:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, **ex)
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


_CB = {}


def _chatterbox(texto, idioma, ref, salida, emocion=0.5):
    """Chatterbox Multilingual en CPU. La primera vez instala la libreria y baja el modelo (unos minutos)."""
    if "modelo" not in _CB:
        try:
            import chatterbox  # noqa
        except ImportError:
            log("🎙 Instalando la voz natural (solo la primera vez en esta corrida)…")
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--extra-index-url", "https://download.pytorch.org/whl/cpu", "chatterbox-tts", "setuptools<81", "numpy<2.6"], check=True)
        import torch
        torch.set_num_threads(max(1, os.cpu_count() or 2))
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _CB["modelo"] = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    import torch, wave
    m = _CB["modelo"]
    with torch.inference_mode():
        wav = m.generate(texto, language_id=(idioma or "es")[:2], audio_prompt_path=str(ref), exaggeration=emocion, cfg_weight=0.35)
    a = wav.squeeze().cpu().numpy().astype(np.float32)
    pcm = (np.clip(a, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(salida), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(m.sr)
        wf.writeframes(pcm.tobytes())


FRASE_REF = {"es": "Hola, ¿qué tal? Hoy te voy a contar algo que casi nadie sabe, y te va a cambiar la forma de ver esto. Quédate hasta el final, porque lo mejor viene al último.",
             "en": "Hey, what's up? Today I'm going to tell you something almost nobody knows, and it's going to change how you see this. Stay until the end."}


def referencia_natural(canal, idioma, voz, velocidad, carpeta):
    """El timbre que imita la voz natural: el audio que subio el usuario (voz_ref, con permiso de esa persona) o, si no hay, una frase de la voz normal del canal."""
    carpeta = Path(carpeta)
    ref = carpeta / "voz_ref.wav"
    if ref.exists():
        return ref
    url = (canal or {}).get("voz_ref")
    if url:
        try:
            local = Path(__file__).resolve().parent.parent / url
            if not str(url).startswith("http") and local.exists():  # muestra guardada en el repo (data/voces/…)
                crudo = local
            else:
                from .gameplay import bajar
                crudo = bajar(url, carpeta / "voz_ref_crudo")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(crudo), "-t", "20", "-ac", "1", "-ar", "24000", str(ref)], check=True)
            return ref
        except Exception as e:
            log("⚠ No pude usar el audio de referencia:", str(e)[:150])
    mp3 = carpeta / "voz_ref.mp3"
    asyncio.run(_edge(FRASE_REF.get((idioma or "es")[:2], FRASE_REF["es"]), voz, velocidad, mp3))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "24000", str(ref)], check=True)
    return ref


def _sin_huecos(audio, max_hueco=0.22, deja=0.11):
    """Acorta las pausas largas dentro de una frase (Chatterbox a veces deja silencios de medio segundo)."""
    f = int(0.02 * SR)
    if len(audio) < f * 10:
        return audio
    n = len(audio) // f
    rms = np.sqrt(np.mean(audio[:n * f].reshape(n, f) ** 2, axis=1))
    umbral = max(0.006, float(np.percentile(rms, 95)) * 0.06)
    sil = rms < umbral
    partes, k, fade = [], 0, int(0.005 * SR)
    while k < n:
        j = k
        while j < n and sil[j] == sil[k]:
            j += 1
        trozo = audio[k * f:j * f]
        if sil[k] and (j - k) * 0.02 > max_hueco:
            m = int(deja * SR) // 2
            a, b = trozo[:m].copy(), trozo[-m:].copy()
            if len(a) > fade:
                a[-fade:] *= np.linspace(1, 0, fade)
                b[:fade] *= np.linspace(0, 1, fade)
            trozo = np.concatenate([a, b])
        partes.append(trozo)
        k = j
    partes.append(audio[n * f:])
    return np.concatenate(partes).astype(np.float32)


def _ritmo(audio, texto, objetivo=2.75, maximo=1.2):
    """Si la voz va lenta (pocas palabras por segundo), la acelera sin cambiar el tono."""
    pal = len(texto.split())
    dur = len(audio) / SR
    if pal < 3 or dur <= 0:
        return audio
    k = min(maximo, objetivo / (pal / dur))
    if k <= 1.03:
        return audio
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={k:.3f}",
                            "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=audio.astype(np.float32).tobytes(), capture_output=True, check=True)
        return np.frombuffer(r.stdout, np.float32).copy()
    except Exception:
        return audio


def _tono(audio, semitonos):
    """Cambia el tono (y el cuerpo de la voz) sin cambiar la duración: con una sola persona salen varios personajes."""
    if abs(semitonos) < 0.1:
        return audio
    k = 2 ** (semitonos / 12)
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"asetrate={int(SR * k)},aresample={SR},atempo={1 / k:.4f}",
                        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=audio.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def referencia_de(nombre, carpeta):
    """Muestra de una voz con permiso guardada en data/voces/<nombre>.mp3."""
    ref = Path(carpeta) / f"ref_{nombre}.wav"
    if not ref.exists():
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(Path(__file__).resolve().parent.parent / "data" / "voces" / f"{nombre}.mp3"), "-ac", "1", "-ar", "24000", str(ref)], check=True)
    return ref


def sintetizar_natural(texto, idioma, voz, velocidad, carpeta, n, ref, semitonos=0.0, emocion=0.5, objetivo=2.75):
    """Voz natural con tiempos por palabra: los tiempos salen de edge-tts (mismo texto) escalados a la duracion real."""
    carpeta = Path(carpeta)
    wav = carpeta / f"vozn_{n:02d}.wav"
    pal = max(1, len(texto.split()))
    for intento in range(3):  # a veces el modelo se enreda y alarga o se come la frase: se repite
        _chatterbox(texto, idioma, ref, wav, emocion)
        audio, _ = _recortar(decodificar(wav))
        seg = len(audio) / SR
        if 0.16 * pal + 0.1 < seg < 0.75 * pal + 1.6:
            break
        log(f"🎙 repito la frase {n} ({seg:.1f} s para {pal} palabras)")
    if len(audio) < SR * 0.3:
        raise RuntimeError("voz natural vacía")
    audio = _tono(_ritmo(_sin_huecos(audio), texto, objetivo, 1.25), semitonos)
    pals = None
    try:
        mp3 = carpeta / f"voz_{n:02d}.mp3"
        crudas = asyncio.run(_edge(texto, voz, velocidad, mp3))
        ref_a, ini = _recortar(decodificar(mp3))
        k = (len(audio) / SR) / max(0.3, len(ref_a) / SR)
        if crudas:
            pals = _alinear(texto, [{"w": p["w"], "s": max(0, p["s"] - ini) * k, "e": max(0, p["e"] - ini) * k} for p in crudas])
    except Exception:
        pals = None
    return audio, pals or _proporcional(texto, len(audio) / SR)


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
