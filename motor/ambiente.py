"""Sonido del Barrio 3D: ambiente del lugar (grillos, lluvia, tarde) y efectos puestos donde pasa algo. Todo hecho por código o del banco de Diego."""
import numpy as np
from .util import SR
from .sonido import _bp, _hp, _lp, _norm

EFECTO = {  # lo que elige el guion -> (sonido del banco, volumen)
    "susto": "susto", "golpe": "golpe", "caja": "dinero", "giro": "giro", "pop": "pop", "error": "error", "suspenso": "suspenso", "ding": "ding"}


def _grillos(n, r):
    t = np.arange(n) / SR; x = np.zeros(n)
    for f, v, d in ((4300, 2.1, 0), (4750, 1.7, .4), (3900, 2.6, .9)):
        x += np.sin(2 * np.pi * f * t) * (np.sin(2 * np.pi * 27 * t) > 0) * np.clip(np.sin(2 * np.pi * v * .5 * t + d) - .45, 0, 1)
    return _norm(_lp(x, 6500) + _lp(r.standard_normal(n), 400) * .5, .5)


def _tarde(n, r):
    t = np.arange(n) / SR; x = _lp(r.standard_normal(n), 500) * .8
    for k in range(int(n / SR / 2.3) + 1):  # pajaritos sueltos
        i = int((k * 2.3 + r.uniform(0, 1.5)) * SR); m = int(.09 * SR)
        for j in range(r.integers(2, 5)):
            a = i + j * int(.13 * SR)
            if a + m < n:
                u = np.arange(m) / m; x[a:a + m] += np.sin(2 * np.pi * np.cumsum(2900 + 900 * np.sin(np.pi * u)) / SR) * np.sin(np.pi * u) * .5
    return _norm(x, .45)


def _lluvia(n, r):
    return _norm(_bp(r.standard_normal(n), 900, 7000) * .6 + _lp(r.standard_normal(n), 500), .6)


def _trueno(r):
    n = int(2.6 * SR); t = np.arange(n) / SR
    return _norm(_lp(r.standard_normal(n), 170) * np.exp(-t * 1.3) * (1 + .7 * np.sin(2 * np.pi * 5 * t + 1)), .9)


def _apagon():
    """La luz que se va: clac del breaker y el zumbido de la nevera que se apaga."""
    n = int(1.1 * SR); t = np.arange(n) / SR
    z = np.sin(2 * np.pi * np.cumsum(120 * np.exp(-t * 1.6) + 20) / SR) * np.exp(-t * 2.4)
    return _norm(z * .8 + _hp(np.random.default_rng(1).standard_normal(n), 1500) * np.exp(-t * 90), .9)


def pistas(g, escenas_t, total):
    r = np.random.default_rng(5); n = int((total + .2) * SR); x = np.zeros(n); k = int(.12 * SR)
    for e, (ini, d) in zip(g["escenas"], escenas_t):
        T = e["toma"]; a = int(ini * SR); m = min(int(d * SR) + k, n - a)
        if m <= k * 2: continue
        p = _lluvia(m, r) if T["efecto"] == "lluvia" else (_grillos(m, r) * (.35 if T["set"] in ("sala", "tienda") else .8) if T["hora"] == "noche" else _tarde(m, r) * (.5 if T["set"] in ("sala", "tienda") else .9))
        v = np.ones(m); v[:k] = np.linspace(0, 1, k); v[-k:] = np.linspace(1, 0, k); x[a:a + m] += p * v
    return {"ambiente": x, "trueno": _trueno(r), "apagon": _apagon()}


def eventos(g, escenas_t):
    ev = [(0.0, "ambiente", .1)]; ult = -9
    for i, (e, (ini, d)) in enumerate(zip(g["escenas"], escenas_t)):
        T = e["toma"]
        if T["efecto"] == "lluvia": ev.append((ini, "trueno", .4))
        if T["efecto"] == "apagon": ev.append((ini + d * APAGON, "apagon", .7)); ult = ini + d * APAGON; continue
        s = EFECTO.get(e.get("sonido"))
        if s and ini - ult > 2.2: ev.append((ini + min(.25, d * .1), s, .3)); ult = ini
    return ev


APAGON = .62  # en qué parte de la toma se va la luz
