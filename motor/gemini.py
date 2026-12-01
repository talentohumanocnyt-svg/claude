"""Cliente mínimo de Gemini (gratis con la clave de AI Studio).
Elige solo el mejor modelo 'flash' disponible y cambia de modelo si uno se queda sin cupo."""
import json, os, re, time
import requests
from .util import log

BASE = "https://generativelanguage.googleapis.com/v1beta"
_modelos = None


def clave():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def modelos():
    global _modelos
    if _modelos:
        return _modelos
    lista = []
    try:
        r = requests.get(f"{BASE}/models", params={"key": clave(), "pageSize": 200}, timeout=30)
        r.raise_for_status()
        for m in r.json().get("models", []):
            n = m["name"].split("/")[-1]
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            if "flash" not in n or any(x in n for x in ["image", "tts", "live", "audio", "exp", "thinking", "8b", "embed", "omni", "computer", "robotics"]):
                continue
            lista.append(n)
    except Exception as e:
        log("No pude listar modelos de Gemini:", e)

    def orden(n):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        v = float(m.group(1)) if m else 0.0
        return (v, "preview" not in n, "latest" in n)

    lista.sort(key=orden, reverse=True)
    estables = [n for n in lista if "preview" not in n and orden(n)[0] > 0 and "lite" not in n]
    prueba = [n for n in lista if "preview" in n and "lite" not in n]
    lite = [n for n in lista if "lite" in n]
    _modelos = list(dict.fromkeys(["gemini-2.5-flash"] + estables + ["gemini-flash-latest"] + lite + prueba))
    log("Modelos Gemini:", _modelos[:4])
    return _modelos


def extraer_json(txt):
    txt = txt.strip()
    txt = re.sub(r"^```(?:json)?", "", txt).strip()
    txt = re.sub(r"```$", "", txt).strip()
    try:
        return json.loads(txt)
    except Exception:
        pass
    for a, b in (("{", "}"), ("[", "]")):
        i, j = txt.find(a), txt.rfind(b)
        if i != -1 and j > i:
            try:
                return json.loads(txt[i:j + 1])
            except Exception:
                continue
    raise ValueError("Gemini no devolvió JSON válido:\n" + txt[:800])


_muertos = set()


_ultima = [0.0]


def generar(prompt, json_mode=True, buscar=False, temperatura=0.9, intentos=3):
    """prompt puede ser texto o una lista de partes (texto + imágenes)."""
    if buscar:
        try:
            return _generar(prompt, json_mode, True, temperatura, 2)
        except RuntimeError as e:
            log("Sin cupo de búsqueda; uso el conocimiento de la IA:", str(e)[:200])
            return _generar(prompt + "\n(Usa tu conocimiento más reciente.)" if isinstance(prompt, str) else prompt, True, False, temperatura, intentos)
    return _generar(prompt, json_mode, False, temperatura, intentos)


def _generar(prompt, json_mode, buscar, temperatura, intentos):
    if not clave():
        raise RuntimeError("Falta la clave de Gemini (GEMINI_API_KEY). Ponla en Ajustes del panel.")
    cuerpo = {
        "contents": [{"role": "user", "parts": [{"text": prompt}] if isinstance(prompt, str) else prompt}],
        "generationConfig": {"temperature": temperatura},
    }
    if buscar:
        cuerpo["tools"] = [{"google_search": {}}]
    elif json_mode:
        cuerpo["generationConfig"]["responseMimeType"] = "application/json"
    ultimo = None
    for modelo in modelos():
        if (modelo, buscar) in _muertos:
            continue
        for k in range(intentos):
            try:
                espera = 6.5 - (time.time() - _ultima[0])  # cupo gratis: ~10 peticiones por minuto
                if espera > 0:
                    time.sleep(espera)
                _ultima[0] = time.time()
                r = requests.post(f"{BASE}/models/{modelo}:generateContent", params={"key": clave()},
                                  json=cuerpo, timeout=180)
                if r.status_code == 429:
                    t = r.text
                    if "limit: 0" in t or "PerDay" in t or "per day" in t.lower():
                        _muertos.add((modelo, buscar))  # cupo del día agotado en este modelo: paso al siguiente
                        ultimo = f"{modelo}: cupo diario agotado"
                        break
                    m = re.search(r'"retryDelay":\s*"(\d+)', t)
                    espera = min(35, int(m.group(1)) + 1) if m else 10
                    ultimo = f"{modelo}: 429 por minuto"
                    if k == 0:
                        time.sleep(espera)
                        continue
                    break
                if r.status_code in (500, 503):
                    ultimo = f"{modelo}: {r.status_code} {r.text[:200]}"
                    time.sleep(6 * (k + 1))
                    continue
                if r.status_code in (400, 403, 404):
                    ultimo = f"{modelo}: {r.status_code} {r.text[:300]}"
                    break
                r.raise_for_status()
                d = r.json()
                partes = d["candidates"][0]["content"]["parts"]
                texto = "".join(p.get("text", "") for p in partes)
                fuentes = []
                gm = d["candidates"][0].get("groundingMetadata", {})
                for c in gm.get("groundingChunks", []):
                    w = c.get("web", {})
                    if w.get("uri"):
                        fuentes.append({"titulo": w.get("title", ""), "url": w["uri"]})
                res = extraer_json(texto) if (json_mode or buscar) else texto
                if buscar and isinstance(res, dict):
                    res.setdefault("_fuentes", fuentes)
                return res
            except (ValueError, KeyError) as e:
                ultimo = f"{modelo}: {e}"
                time.sleep(3)
            except requests.RequestException as e:
                ultimo = f"{modelo}: {e}"
                time.sleep(5)
    raise RuntimeError("Gemini falló en todos los modelos. Último error: " + str(ultimo))
