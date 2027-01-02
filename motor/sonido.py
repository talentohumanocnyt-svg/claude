"""Efectos de sonido y música de fondo generados por código (gratis, sin derechos de autor),
más mezcla final con la voz (la música baja sola cuando hay voz)."""
import io, json, os, random, tarfile, wave
from pathlib import Path
import numpy as np
from scipy import signal
from .util import SR, RAIZ, log

# ---------- banco de sonidos del dueño (efectos de edición estilo TikTok, guardados cifrados) ----------
SFX_DIR = RAIZ / "assets" / "sfx"
_banco_cat, _banco_cache = None, {}
# volumen de cada tipo de efecto respecto a la voz
GANANCIA = {"whoosh": 0.32, "pop": 0.34, "golpe": 0.5, "boom": 0.6, "riser": 0.38, "ding": 0.36, "suspenso": 0.32, "susto": 0.45,
            "giro": 0.45, "dinero": 0.42, "camara": 0.5, "error": 0.45, "gracioso": 0.45}


def _catalogo():
    global _banco_cat
    if _banco_cat is not None:
        return _banco_cat
    _banco_cat = {}
    if not (SFX_DIR / "catalogo.json").exists():
        clave, cif = os.environ.get("SFX_CLAVE", "").strip(), RAIZ / "assets" / "sfx.cifrado"
        if clave and cif.exists():
            try:
                from cryptography.fernet import Fernet
                datos = Fernet(clave.encode()).decrypt(cif.read_bytes())
                with tarfile.open(fileobj=io.BytesIO(datos), mode="r:gz") as t:
                    t.extractall(SFX_DIR.parent, filter="data")
            except Exception as e:
                log("No pude abrir tus sonidos (¿clave correcta en Ajustes?):", str(e)[:100])
    if (SFX_DIR / "catalogo.json").exists():
        _banco_cat = {k: v for k, v in json.loads((SFX_DIR / "catalogo.json").read_text()).items() if not k.startswith("_")}
        log(f"🔊 Banco de sonidos: {sum(len(v) for v in _banco_cat.values())} efectos")
    return _banco_cat


def banco(cat, azar, tono="serio", max_dur=None):
    """Un efecto de la categoría (variado), o None si no hay banco."""
    items = [x for x in _catalogo().get(cat, []) if (tono == "chiste" or x.get("tono") == "serio") and (not max_dur or x["dur"] <= max_dur)]
    if not items:
        return None
    x = azar.choice(items)
    if x["archivo"] not in _banco_cache:
        from .voz import decodificar
        try:
            _banco_cache[x["archivo"]] = decodificar(SFX_DIR / x["archivo"])
        except Exception:
            return None
    return _banco_cache[x["archivo"]]

rng = np.random.default_rng(7)


def _env(n, ataque, caida):
    a = max(1, int(ataque * SR))
    e = np.ones(n)
    e[:a] = np.linspace(0, 1, a)
    t = np.arange(n - a) / SR
    e[a:] = np.exp(-t / max(caida, 1e-3))
    return e


def _bp(x, lo, hi):
    sos = signal.butter(2, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _lp(x, f, orden=2):
    sos = signal.butter(orden, f, btype="low", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _hp(x, f):
    sos = signal.butter(2, f, btype="high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _norm(x, pico=0.9):
    m = np.max(np.abs(x)) or 1
    return x / m * pico


def whoosh(d=0.5, suave=False):
    n = int(d * SR)
    ruido = rng.standard_normal(n)
    # barrido: filtro paso banda que sube y baja, por bloques
    out = np.zeros(n)
    bloques = 24
    for b in range(bloques):
        i, j = n * b // bloques, n * (b + 1) // bloques
        t = (b + 0.5) / bloques
        fc = 300 + 3500 * np.sin(np.pi * t) ** 2
        out[i:j] = _bp(ruido[max(0, i - 400):j], fc * 0.6, min(fc * 1.6, SR / 2 - 100))[-(j - i):]
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** (1.6 if not suave else 1.0)
    out = out * env
    if suave:
        out = _lp(out, 1800)
    return _norm(out, 0.8 if not suave else 0.5)


def boom(d=1.4):
    n = int(d * SR)
    t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t * 9)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6)
    s += _lp(rng.standard_normal(n), 900) * np.exp(-t * 14) * 0.6
    return _norm(np.tanh(s * 1.8), 0.95)


def pop(d=0.12):
    n = int(d * SR)
    t = np.arange(n) / SR
    f = 1300 * np.exp(-t * 25) + 350
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 40), 0.7)


def riser(d=1.3):
    n = int(d * SR)
    t = np.arange(n) / SR
    f = 200 * (8 ** (t / d))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    s += _hp(rng.standard_normal(n), 2000) * (t / d) ** 2 * 0.5
    return _norm(s * (t / d) ** 1.5, 0.6)


def ding(d=1.2):
    n = int(d * SR)
    t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1320, 1), (2640, .4), (3960, .15)))
    return _norm(s * np.exp(-t * 4), 0.55)


def estatica(d=0.22):
    n = int(d * SR)
    s = _bp(rng.standard_normal(n), 900, 7000)
    s *= (rng.random(n) > 0.35)
    return _norm(s * np.hanning(n) ** 0.3, 0.55)


def golpe(d=1.1):
    """Impacto para las palabras clave: subgrave + chasquido + cola con reverb."""
    n = int(d * SR)
    t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-t * 18)) / SR) * np.exp(-t * 4.5)
    chasq = _hp(rng.standard_normal(n), 2500) * np.exp(-t * 60) * 0.8
    cuerpo = _bp(rng.standard_normal(n), 150, 1200) * np.exp(-t * 12) * 0.5
    x = np.tanh((sub + chasq + cuerpo) * 1.6)
    return _norm(_reverb(x, 1.2, 0.22), 0.95)


def whoosh_doble(d=0.55):
    a = whoosh(d)
    b = whoosh(d * 0.8, True)
    out = np.zeros(len(a))
    out[: len(b)] += b * 0.6
    return _norm(out + a, 0.8)


def sfx(nombre):
    return {"whoosh": lambda: whoosh_doble(), "suave": lambda: whoosh(0.8, True), "boom": boom, "pop": pop,
            "riser": riser, "ding": ding, "estatica": estatica, "golpe": golpe}.get(nombre, lambda: None)()


def musica_libre(estilo, dur, carpeta, semilla=1, bucle=False):
    """Música real con licencia libre (Kevin MacLeod, CC BY 4.0). Devuelve (audio, crédito) o (None, None)."""
    import json, random, urllib.parse, requests
    from .util import RAIZ
    lista = json.loads((RAIZ / "motor" / "musica.json").read_text(encoding="utf-8")).get(estilo) or []
    rr = random.Random(semilla)
    rr.shuffle(lista)
    for titulo in lista[:7]:
        try:
            url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(titulo) + ".mp3"
            destino = Path(carpeta) / "musica.mp3"
            r = requests.get(url, timeout=120)
            r.raise_for_status()
            destino.write_bytes(r.content)
            from .voz import decodificar
            a = decodificar(destino)
            n = int(dur * SR)
            ini = int(min(max(0, len(a) - n), rr.uniform(0, 0.25) * len(a))) if len(a) > n else 0
            a = a[ini:]
            if len(a) < n:
                a = np.tile(a, n // max(1, len(a)) + 1)
            a = a[:n]
            fi = int((0.08 if bucle else 0.4) * SR)
            a[:fi] *= np.linspace(0, 1, fi)
            fo = int((0.12 if bucle else 1.5) * SR)  # en bucle la música no se apaga: el video vuelve a empezar
            a[-fo:] *= np.linspace(1, 0, fo)
            credito = f'Música: "{titulo}" de Kevin MacLeod (incompetech.com) · Licencia CC BY 4.0'
            log("Música:", titulo)
            return _norm(a, 0.9), credito
        except Exception as e:
            log("No bajó la música", titulo, str(e)[:100])
    return None, None


# ---------------- música ----------------
NOTAS = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}


def hz(nota, oct_):
    return 440 * 2 ** ((NOTAS[nota] + 12 * (oct_ + 1) - 69) / 12)


def acorde(raiz, menor=True):
    r = NOTAS[raiz]
    return [r, r + (3 if menor else 4), r + 7]


def _saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k in range(1, 12):
        if f * k > SR / 2.5:
            break
        s += np.sin(2 * np.pi * f * (1 + detune) * k * t) / k
    return s


def _kick(n_total=None):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def _hat(abierto=False):
    n = int((0.18 if abierto else 0.05) * SR)
    t = np.arange(n) / SR
    return _hp(rng.standard_normal(n), 7000) * np.exp(-t * (18 if abierto else 70)) * 0.35


def _snare():
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    return (_bp(rng.standard_normal(n), 1500, 6000) * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.4) * np.exp(-t * 18)


def _poner(pista, x, i, g=1.0):
    if i >= len(pista):
        return
    j = min(len(pista), i + len(x))
    pista[i:j] += x[: j - i] * g


def _reverb(x, seg=1.8, mezcla=0.25):
    n = int(seg * SR)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * 3.5)
    ir = _lp(ir, 5000)
    w = signal.fftconvolve(x, ir)[: len(x)]
    return x * (1 - mezcla) + _norm(w, np.max(np.abs(x)) or 1) * mezcla


ESTILOS = {
    "energia": dict(bpm=122, prog=["A", "F", "C", "G"], menor=[1, 0, 0, 0], kick="4x4", hats="8", bajo="8", pad=0.25, pluck=True, tono=0),
    "epica": dict(bpm=90, prog=["D", "Bb", "F", "C"], menor=[1, 0, 0, 0], kick="epico", hats="", bajo="1", pad=0.55, pluck=False, tono=0),
    "misterio": dict(bpm=70, prog=["D", "D", "Bb", "A"], menor=[1, 1, 0, 0], kick="latido", hats="", bajo="1", pad=0.5, pluck=False, campana=True, tono=0),
    "tension": dict(bpm=100, prog=["E", "E", "F", "E"], menor=[1, 1, 0, 1], kick="2", hats="16", bajo="16", pad=0.3, pluck=False, tono=0),
    "lofi": dict(bpm=80, prog=["F", "E", "D", "C"], menor=[0, 1, 1, 0], kick="lofi", hats="8", bajo="1", pad=0.45, pluck=False, crepitar=True, tono=0),
}


def musica(estilo, dur, semilla=1):
    if estilo not in ESTILOS:
        return None
    global rng
    rng = np.random.default_rng(semilla)
    e = ESTILOS[estilo]
    n = int((dur + 1) * SR)
    beat = 60 / e["bpm"]
    barra = beat * 4
    pista = {k: np.zeros(n) for k in ("drums", "bajo", "pad", "lead")}
    nb = int(dur / barra) + 2
    for b in range(nb):
        raiz = e["prog"][b % 4]
        notas = acorde(raiz, e["menor"][b % 4])
        t0 = int(b * barra * SR)
        largo = int(barra * SR)
        # pad
        pad = np.zeros(largo)
        for m in notas:
            f = 440 * 2 ** ((m + 48 - 69) / 12) * 2
            pad += _saw(f, largo, 0.003) + _saw(f, largo, -0.004)
        env = np.minimum(1, np.minimum(np.arange(largo) / (0.25 * SR), (largo - np.arange(largo)) / (0.2 * SR)))
        _poner(pista["pad"], _lp(pad, 1400) * env, t0, e["pad"] * 0.12)
        # bajo
        fb = 440 * 2 ** ((NOTAS[raiz] + 36 - 69) / 12)
        pasos = {"8": 8, "16": 16, "1": 1}.get(e["bajo"], 1)
        for p in range(pasos):
            ln = int(barra / pasos * SR * (0.85 if pasos > 1 else 1))
            tt = np.arange(ln) / SR
            nota = np.sin(2 * np.pi * fb * tt) + 0.3 * np.sin(2 * np.pi * fb * 2 * tt)
            nota *= np.minimum(1, (ln - np.arange(ln)) / (0.03 * SR)) * (np.exp(-tt * 3) if pasos == 1 else 1)
            _poner(pista["bajo"], nota, t0 + int(p * barra / pasos * SR), 0.35)
        # batería
        for q in range(16):
            ti = t0 + int(q * beat / 4 * SR)
            k = e["kick"]
            if (k == "4x4" and q % 4 == 0) or (k == "2" and q in (0, 8)) or (k == "lofi" and q in (0, 7, 10)):
                _poner(pista["drums"], _kick(), ti, 0.9)
            if k == "epico" and q in (0, 6, 8):
                _poner(pista["drums"], _lp(_kick(), 400) * 1.3, ti, 1.0)
            if k == "latido" and q in (0, 2):
                _poner(pista["drums"], _lp(_kick(), 200), ti, 0.8 if q == 0 else 0.5)
            if k in ("4x4", "lofi") and q in (4, 12):
                _poner(pista["drums"], _snare(), ti, 0.55 if k == "4x4" else 0.35)
            if e["hats"] == "8" and q % 2 == 0:
                _poner(pista["drums"], _hat(q % 4 == 2), ti, 0.5)
            if e["hats"] == "16":
                _poner(pista["drums"], _hat(), ti, 0.35 + 0.2 * (q % 4 == 0))
        # pluck / campana
        if e.get("pluck"):
            for q in range(8):
                m = notas[(q * 2 + b) % 3] + 60
                f = 440 * 2 ** ((m - 69) / 12)
                ln = int(beat / 2 * SR)
                tt = np.arange(ln) / SR
                _poner(pista["lead"], _lp(_saw(f, ln), 3000) * np.exp(-tt * 10), t0 + q * ln, 0.12)
        if e.get("campana") and b % 2 == 1:
            for q in range(2):
                m = notas[rng.integers(0, 3)] + 72
                f = 440 * 2 ** ((m - 69) / 12)
                ln = int(2.0 * SR)
                tt = np.arange(ln) / SR
                _poner(pista["lead"], (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2.76 * tt)) * np.exp(-tt * 2.2),
                       t0 + int((q * 2 + rng.random()) * beat * SR), 0.12)
    mezcla = pista["drums"] + pista["bajo"] + _reverb(pista["pad"] + pista["lead"], 2.2, 0.35)
    if e.get("crepitar"):
        mezcla += (rng.random(n) > 0.9995) * rng.standard_normal(n) * 0.3 + _lp(rng.standard_normal(n), 3000) * 0.006
        mezcla = _lp(mezcla, 6000)
    mezcla = np.tanh(_norm(mezcla, 1.0) * 1.2)
    fade = int(1.2 * SR)
    mezcla[-fade:] *= np.linspace(1, 0, fade)
    mezcla[: int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))
    return _norm(mezcla[: int(dur * SR)], 0.9)


def cargar_audio(ruta, dur):
    from .voz import decodificar
    a = decodificar(ruta)
    n = int(dur * SR)
    if len(a) < n:
        a = np.tile(a, int(n / max(1, len(a))) + 1)
    a = a[:n]
    fade = int(1.2 * SR)
    a[-fade:] *= np.linspace(1, 0, fade)
    return _norm(a, 0.9)


def mezclar(voz, eventos_sfx, musica_arr, vol_musica, salida, propios=None, tono="serio", semilla=1):
    """voz: numpy; eventos_sfx: [(t, nombre, ganancia)]; musica_arr: numpy o None.
    Cada efecto sale del banco del dueño si lo hay (variado), si no, de los sintetizados."""
    azar = random.Random(semilla)
    n = len(voz) + int(0.2 * SR)
    mix = np.zeros(n)
    mix[: len(voz)] += _norm(voz, 0.9)
    if musica_arr is not None:
        m = np.zeros(n)
        m[: min(n, len(musica_arr))] = musica_arr[:n]
        # envolvente de la voz para "ducking"
        env = np.abs(np.pad(voz, (0, n - len(voz))))
        env = signal.sosfilt(signal.butter(1, 6, fs=SR, output="sos"), env)
        env = env / (np.percentile(env, 95) or 1)
        duck = 1 - 0.6 * np.clip(env, 0, 1)
        mix += m * vol_musica * duck * 1.6
    for t, nombre, g in sorted(eventos_sfx):
        x = (propios or {}).get(nombre)
        if x is None:
            cat = {"suave": "whoosh", "estatica": "whoosh"}.get(nombre, nombre)
            x = banco(cat, azar, tono, max_dur=4.5 if cat == "riser" else None)
            if x is not None:
                g = GANANCIA.get(cat, g) * (0.8 if nombre == "suave" else 1)
        x = _norm(x, 0.8) if x is not None else sfx(nombre)
        if x is None:
            continue
        i = int(max(0, t) * SR)
        if nombre == "riser":  # la subida termina justo en el momento marcado
            i = max(0, i - len(x))
        _poner(mix, x, i, g)
    mix = np.tanh(mix * 1.1) * 0.95
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(salida), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return salida
