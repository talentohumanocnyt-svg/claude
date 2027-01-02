"""Modo Clipper: campañas pagadas (Content Rewards y similares) donde el dueño del video te paga por cada 1.000 vistas.
Le das el enlace del video original de la campaña y sus reglas; la IA lo ve completo, elige los mejores momentos,
los corta en vertical con subtítulos y gancho, y aprende de las vistas de cada clip qué tipo de momento funciona.
Solo se cortan videos de campañas (con permiso del dueño) y no se agrega música: así no hay problemas de derechos."""
import datetime, json, os, re, subprocess, uuid
from pathlib import Path
import requests
from . import gemini, subtitulos, edicion, sonido
from .gameplay import subir_a_gemini, transcribir
from .util import DATA, log, run, duracion, W, H, FPS, SR, plantillas, leer_json, guardar_json

VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def ruta(cid):
    return DATA / "campanas" / f"{cid}.json"


def cargar(cid):
    return leer_json(ruta(cid), {"campanas": [], "usados": {}})


# ---------- bajar el video original ----------
def bajar_fuente(url, carpeta):
    """Drive (archivo o carpeta), YouTube, Twitch, Kick, X… o enlace directo. Devuelve la lista de videos bajados."""
    carpeta.mkdir(parents=True, exist_ok=True)
    if "drive.google.com" in url:
        import gdown
        if "/folders/" in url:
            try:
                gdown.download_folder(url=url, output=str(carpeta), quiet=True, use_cookies=False, remaining_ok=True)
            except TypeError:
                gdown.download_folder(url=url, output=str(carpeta), quiet=True, use_cookies=False)
        else:
            m = re.search(r"/d/([\w-]{20,})|id=([\w-]{20,})", url)
            gdown.download(id=m.group(1) or m.group(2), output=str(carpeta / "fuente.mp4"), quiet=True)
    elif re.search(r"\.(mp4|mov|webm|mkv)(\?|$)", url):
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(carpeta / "fuente.mp4", "wb") as f:
                for b in r.iter_content(1 << 20):
                    f.write(b)
    elif url.startswith("archive:"):  # archive.org (dominio público / Creative Commons): "archive:búsqueda"
        q = url[8:].strip()
        r = requests.get("https://archive.org/advancedsearch.php", timeout=60,
                         params={"q": f"({q}) AND mediatype:movies", "fl[]": "identifier", "rows": 5, "output": "json", "sort[]": "downloads desc"})
        for doc in r.json().get("response", {}).get("docs", []):
            meta = requests.get(f"https://archive.org/metadata/{doc['identifier']}", timeout=60).json()
            mp4 = sorted((f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp4")), key=lambda f: -int(f.get("size") or 0))
            largo = lambda f: sum(float(x) * 60 ** i for i, x in enumerate(reversed(str(f.get("length") or "0").split(":"))))
            cine = [f for f in mp4 if largo(f) > 2400]
            if cine:  # película completa: se trae solo un pedazo de 20 min (bajarla entera desde archive.org tarda más de una hora)
                import random
                ini = random.randrange(120, int(largo(cine[0]) - 1300), 600)
                dest = carpeta / f"{re.sub(r'[^A-Za-z0-9]', '', doc['identifier'])[:40]}-{ini}.mp4"
                u = f"https://archive.org/download/{doc['identifier']}/{requests.utils.quote(cine[0]['name'])}"
                log(f"🎞 {doc['identifier']}: minutos {ini // 60} a {ini // 60 + 20}")
                r2 = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(ini), "-t", "1200", "-i", u, "-c:v", "copy", "-c:a", "aac", "-avoid_negative_ts", "make_zero", str(dest)], capture_output=True, text=True, timeout=1500)
                if r2.returncode == 0 and dest.exists() and dest.stat().st_size > 5_000_000:
                    return [dest]
                log("⚠ no bajó ese pedazo:", r2.stderr[-200:]); dest.unlink(missing_ok=True)
                continue
            if mp4 and int(mp4[0].get("size") or 0) < 1_500_000_000:
                return bajar_fuente(f"https://archive.org/download/{doc['identifier']}/{requests.utils.quote(mp4[0]['name'])}", carpeta)
        raise RuntimeError("No encontré un video en archive.org con esa búsqueda")
    else:
        r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "--no-playlist", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]/b",
                            "--merge-output-format", "mp4", "-o", str(carpeta / "fuente.%(ext)s"), url], capture_output=True, text=True, timeout=1800)
        if r.returncode:
            raise RuntimeError("No pude bajar ese video. YouTube no deja bajar desde los servidores de GitHub: usa el enlace de Drive que da la campaña "
                               "(«Reference materials») o baja el video y súbelo a tu Drive.")
    vids = sorted((f for f in carpeta.rglob("*") if f.suffix.lower() in VIDEO and f.stat().st_size > 200_000), key=lambda f: -f.stat().st_size)
    if not vids:
        raise RuntimeError("No encontré videos en ese enlace. En Drive: clic derecho → Compartir → «Cualquier persona con el enlace».")
    return vids


# ---------- aprendizaje ----------
def _vistas(v):
    """Vistas totales del clip sumando cada red donde salió."""
    return sum(int(((v.get(r) or {}).get("stats") or {}).get("vistas") or 0) for r in ("youtube", "instagram", "facebook", "tiktok"))


def aprendizaje(cid, camp_id=None):
    vids = [v for v in leer_json(DATA / "videos.json", {"videos": []})["videos"] if v.get("canal") == cid and v.get("formato") == "clip"
            and any((v.get(r) or {}).get("stats") for r in ("youtube", "instagram", "facebook"))]
    if len(vids) < 3:
        return ""
    vids.sort(key=_vistas, reverse=True)
    linea = lambda v: (f'- {_vistas(v)} vistas · {v.get("duracion")} s · tipo «{v.get("tipo_momento", "?")}» · gancho «{v.get("gancho", "")}»'
                       + (" · esta campaña" if v.get("campana") == camp_id else ""))
    tipos = {}
    for v in vids:
        tipos.setdefault(v.get("tipo_momento", "?"), []).append(_vistas(v))
    prom = sorted(((t, sum(x) // len(x), len(x)) for t, x in tipos.items()), key=lambda t: -t[1])
    return ("LO QUE YA APRENDIMOS CON LOS CLIPS PUBLICADOS (repite lo que funciona, evita lo que no):\n"
            + "Promedio de vistas por tipo de momento: " + "; ".join(f"{t}: {p} ({n} clips)" for t, p, n in prom) + "\n"
            + "Mejores:\n" + "\n".join(map(linea, vids[:5])) + "\nPeores:\n" + "\n".join(map(linea, vids[-3:])))


# ---------- español encima de un video en inglés ----------
def traducir(palabras, a, b):
    """Subtítulos en español: junta lo que dicen en frases, las traduce con sentido y reparte las palabras en el mismo tiempo."""
    ps = [p for p in palabras if a <= p["s"] < b]
    frases, cur = [], []
    for p in ps:
        if cur and (p["s"] - cur[-1]["e"] > .55 or re.search(r"[.!?]$", cur[-1]["w"]) or len(cur) >= 11):
            frases.append(cur); cur = []
        cur.append(p)
    if cur:
        frases.append(cur)
    if not frases:
        return []
    r = gemini.generar("Traduce al español latino neutro estos subtítulos de una escena de película, en orden. Natural y corto, como lo diría un doblaje; corrige lo que el reconocimiento de voz oyó mal por contexto. "
                       "Responde SOLO JSON {\"t\": [una traducción por cada frase, misma cantidad]}\n" + json.dumps([" ".join(p["w"] for p in f) for f in frases], ensure_ascii=False), temperatura=.3)
    t = r if isinstance(r, list) else r.get("t", [])
    if len(t) != len(frases):
        raise RuntimeError("la traducción no calzó con las frases")
    out = []
    for f, x in zip(frases, t):
        w = str(x).split(); ini, fin = f[0]["s"], max(f[-1]["e"], f[0]["s"] + .22 * len(w))
        for k, q in enumerate(w):
            out.append({"w": q, "s": ini + (fin - ini) * k / len(w), "e": ini + (fin - ini) * (k + 1) / len(w), "escena": 0, "enfasis": False})
    for p, q in zip(out, out[1:]):
        p["e"] = min(p["e"], max(p["s"] + .05, q["s"]))
    return out


def narrar(clip, carpeta, k):
    """La voz de Diego abre la escena (contexto) y la cierra (comentario): lo que la hace nuestra y no una copia."""
    from . import voz
    ref = voz.referencia_de("diego", carpeta); out = []
    for j, campo in enumerate(("narracion", "cierre")):
        txt = str(clip.get(campo) or "").strip()
        if txt:
            audio, pals = voz.sintetizar_natural(txt, "es", "es-CO-GonzaloNeural", "+0%", carpeta, 900 + k * 10 + j, ref, 0, .55, 3.0)
            out.append((audio, pals))
        else:
            out.append(None)
    return out


def brillo(origen, a, b):
    """Qué tan clara se ve la escena (0-255) y qué parte del tiempo está casi negra."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(origen), "-vf", "fps=2,scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"], capture_output=True, text=True)
    v = [float(x) for x in re.findall(r"YAVG=([\d.]+)", r.stdout)]
    return (sum(v) / len(v), sum(x < 42 for x in v) / len(v)) if v else (90.0, 0.0)


# ---------- elegir momentos ----------
EXTRA = """ESTE CANAL CUENTA ESCENAS DE PELÍCULAS EN ESPAÑOL. Además:
- narracion: lo que dice el narrador al empezar, encima de la escena: 10 a 18 palabras que ponen el contexto y la tensión (quiénes son, qué está en juego), sin contar el final.
- cierre: 6 a 14 palabras al terminar: una reacción corta a lo que se acaba de ver, con una pregunta al público («¿Tú te habrías quedado en esa casa?»). Prohibido dar datos de la película o decir que revolucionó, inspiró o fue la primera en algo.
- elige escenas BIEN ILUMINADAS donde se vean las caras y pase algo: un susto, una pelea, un giro, una persecución, una respuesta graciosa. Prohibidas las escenas casi negras, de siluetas, o donde la gente está quieta sin que pase nada. Nada de gore ni desnudos ni acoso.
- empieza cuando la acción ya arrancó y termina justo en el golpe de la escena.
- el gancho dice lo concreto que pasa en la escena («La lámpara casi le cae encima»), no frases vagas («el terror que se avecina»), y nunca promete algo falso («en vivo», «real»).
- evita escenas de presentaciones o de gente sentada conversando: tiene que PASAR algo que se vea.
- el gancho, título y descripción en español latino. En la descripción di el nombre de la película y el año."""


def momentos(archivo, camp, n, dur, ya_usados, aprendido):
    idioma = camp.get("idioma") or "es"
    prompt = f"""Eres el mejor clipper de TikTok/Reels/Shorts: cortas momentos de streams, podcasts y entrevistas que hacen millones de vistas.
Mira y escucha TODO este video ({dur:.0f} s). Es material de una campaña pagada: «{camp.get('nombre', '')}».
REGLAS DE LA CAMPAÑA (cúmplelas al pie de la letra): {camp.get('brief') or 'sin reglas extra'}
{aprendido}
No uses estos tramos (ya se cortaron antes): {json.dumps(ya_usados[-40:])}
Elige los {n} MEJORES momentos (que no se pisen), de {camp.get('min_seg', 15)} a {camp.get('max_seg', 59)} s cada uno:
historias que enganchan, opiniones polémicas, frases que se vuelven meme, risas, reacciones, datos que sorprenden, consejos concretos.
Cada clip se entiende SOLO (sin contexto), arranca en la frase más fuerte (nada de "bueno, entonces…") y termina en el remate.
Para cada uno indica:
- foco_x: dónde está la cara/acción principal en horizontal (0=izquierda, 1=derecha) para recortar a vertical;
- encuadre: "recorte" si hay una sola persona o acción clara, "marco" si hay varias personas lejos entre sí o pantalla con texto (se ve el video completo con fondo desenfocado);
- gancho: título fijo arriba del video, en {idioma}, máx 8 palabras, que dé curiosidad sin mentir;
- tipo_momento: una palabra (historia, polémica, humor, reacción, consejo, dato, emoción, pelea);
- golpes: segundos absolutos de las frases o reacciones más fuertes (para zoom);
- subtitulos_quemados: true si el video original YA trae subtítulos o texto escrito en pantalla (así no se ponen dos subtítulos encima).
{EXTRA if camp.get("espanol") else ""}
Responde SOLO JSON: {{"clips":[{{{'"narracion":"","cierre":"",' if camp.get("espanol") else ""}"inicio":12.5,"fin":44.0,"foco_x":0.5,"encuadre":"recorte","gancho":"","tipo_momento":"","golpes":[20.1],
"subtitulos_quemados":false,"titulo":"40-70 caracteres en {idioma}","descripcion":"1-2 frases + pregunta","hashtags":["3-5"],"por_que":"por qué va a funcionar"}}]}}"""
    res = gemini.generar([{"file_data": {"mime_type": "video/mp4", "file_uri": archivo["uri"]}}, {"text": prompt}], json_mode=True, temperatura=0.4)
    out = []
    # Gemini a veces responde la lista sola en vez de {"clips": [...]}
    lista = res if isinstance(res, list) else (res or {}).get("clips", [])
    for c in lista:
        if not isinstance(c, dict):
            continue
        try:
            a, b = max(0.0, float(c["inicio"])), min(dur, float(c["fin"]))
        except (KeyError, TypeError, ValueError):
            continue
        if b - a < 8 or any(a < u[1] and b > u[0] for u in ya_usados):
            continue
        c["inicio"], c["fin"] = a, min(b, a + float(camp.get("max_seg", 59)))
        out.append(c)
    return out[:n]


# ---------- edición ----------
def _logo(url, carpeta):
    if not url:
        return None
    try:
        if "drive.google.com" in url:
            import gdown
            m = re.search(r"/d/([\w-]{20,})|id=([\w-]{20,})", url)
            gdown.download(id=m.group(1) or m.group(2), output=str(carpeta / "logo_crudo"), quiet=True)
        else:
            (carpeta / "logo_crudo").write_bytes(requests.get(url, timeout=60).content)
        from PIL import Image
        im = Image.open(carpeta / "logo_crudo").convert("RGBA")
        im.thumbnail((int(W * 0.22), int(W * 0.22)))
        im.save(carpeta / "logo.png")
        return carpeta / "logo.png"
    except Exception as e:
        log("No pude usar el logo de la campaña:", str(e)[:120])
        return None


def editar(origen, clip, canal, camp, carpeta, k, palabras_todas, logo):
    a, b = clip["inicio"], clip["fin"]
    voces = narrar(clip, carpeta, k) if camp.get("espanol") else [None, None]
    if voces[1]:  # deja espacio para el comentario final sobre los últimos segundos de la escena
        b = min(b + len(voces[1][0]) / SR * .6, duracion(origen)); clip["fin"] = b
    dur = b - a
    pl = plantillas()
    sub = dict(pl["subtitulos"].get((canal.get("plantilla") or {}).get("subtitulos", "pro"), pl["subtitulos"]["pro"]))
    ed = dict(pl["edicion"]["dinamica"])
    ed.update(contraste=1.04, saturacion=1.08, grano=0, vineta=False, vhs=False)
    quemados = bool(clip.get("subtitulos_quemados"))
    if quemados:  # el original ya trae subtítulos: se ve completo y no se ponen otros encima
        clip["encuadre"] = "marco"
    golpes = [g - a for g in clip.get("golpes", []) if a <= g <= b]
    zoom = "+".join(f"0.10*max(0,1-abs(t-{g:.2f})/0.35)" for g in golpes) or "0"
    base = Path(carpeta) / f"cl_{k}_base.mp4"
    if clip.get("encuadre") == "marco" and not camp.get("espanol"):  # video completo al centro sobre su propio fondo desenfocado
        vf = (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.12[f];"
              f"[b]scale={W}:-2[v];[f][v]overlay=0:(H-h)/2-{int(H * 0.04)},"
              f"scale=w='2*trunc({W}*(1+{zoom})/2)':h='2*trunc({H}*(1+{zoom})/2)':eval=frame,crop={W}:{H},fps={FPS},format=yuv420p")
        sub["pos"] = 0.74
    elif camp.get("espanol"):  # cine: cuadro grande y completo (no se cortan cabezas), letrero arriba y subtítulos abajo, con la luz levantada
        luz, _ = brillo(origen, a, b)
        g = min(1.75, max(1.0, 1 + (98 - luz) / 75))
        fx = min(1, max(0, float(clip.get("foco_x", 0.5)))); alto = 1120
        vf = (f"eq=gamma={g:.2f}:contrast=1.06,split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.10[f];"
              f"[b]scale=-2:{alto},crop='min(iw,{W})':{alto}:'(iw-min(iw,{W}))*{fx:.3f}':0,unsharp=5:5:0.5[v];[f][v]overlay=(W-w)/2:{int(H * .205)},"
              f"scale=w='2*trunc({W}*(1+{zoom})/2)':h='2*trunc({H}*(1+{zoom})/2)':eval=frame,crop={W}:{H},fps={FPS},format=yuv420p")
        sub["pos"] = 0.76
    else:  # recorte vertical siguiendo la cara/acción
        fx = min(1, max(0, float(clip.get("foco_x", 0.5))))
        vf = (f"crop=w='min(iw,ih*9/16)':h=ih:x='(iw-min(iw,ih*9/16))*{fx:.3f}':y=0,scale={W}:{H},"
              f"scale=w='2*trunc({W}*(1+{zoom})/2)':h='2*trunc({H}*(1+{zoom})/2)':eval=frame,crop={W}:{H},fps={FPS},format=yuv420p")
    entradas, fc = ["-ss", f"{a:.2f}", "-t", f"{dur:.2f}", "-i", str(origen)], f"[0:v]{vf}" + ("[vb]" if logo else "[v0]")
    if logo:  # logo de la campaña arriba a la derecha (muchas campañas lo exigen)
        entradas += ["-i", str(logo)]
        fc += f";[vb][1:v]overlay=W-w-{int(W * 0.04)}:{int(H * 0.04)}[v0]"
    run(["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", fc, "-map", "[v0]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(base)])
    wav = Path(carpeta) / f"cl_{k}.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{dur:.2f}", "-i", str(origen), "-vn", "-ac", "1", "-ar", str(SR), str(wav)])
    from .voz import decodificar
    audio = decodificar(wav)
    if camp.get("espanol"):
        import numpy as np
        pico = max(1e-3, float(np.sqrt((audio ** 2).mean()))); audio = np.array(audio * min(4, .11 / pico), dtype=np.float32)  # películas viejas: volumen parejo
        nar = []
        for v, t0 in ((voces[0], .15), (voces[1], dur - (len(voces[1][0]) / SR if voces[1] else 0) - .15)):
            if not v:
                continue
            i0, n_ = int(max(0, t0) * SR), len(v[0]); n_ = min(n_, len(audio) - i0)
            m = np.ones(len(audio), np.float32); r_ = int(.15 * SR); m[i0:i0 + n_] = .16
            m = np.convolve(m, np.ones(r_, np.float32) / r_, "same")
            audio = audio * m; audio[i0:i0 + n_] += v[0][:n_] * (.17 / max(1e-3, float(np.sqrt((v[0] ** 2).mean()))))
            nar.append((t0, t0 + n_ / SR, v[1]))
        audio = np.clip(audio, -.97, .97)
    eventos = [(0.0, "boom", 0.35)] + [(g, "golpe" if q % 2 == 0 else "pop", 0.4) for q, g in enumerate(golpes)]
    mezcla = sonido.mezclar(audio, eventos, None, 0, Path(carpeta) / f"cl_{k}_mix.wav", tono="serio", semilla=k + 7)  # sin música: cero problemas de derechos
    palabras = [] if quemados else [{**p, "s": p["s"] - a, "e": p["e"] - a} for p in palabras_todas if a <= p["s"] < b]
    if camp.get("espanol"):
        esp = [{**p, "s": p["s"] - a, "e": p["e"] - a} for p in traducir(palabras_todas, a, b)] if not quemados else []
        for t0, t1, pals in nar:  # mientras habla el narrador se lee al narrador
            esp = [p for p in esp if p["e"] <= t0 or p["s"] >= t1] + [{"w": p["w"], "s": p["s"] + t0, "e": p["e"] + t0, "escena": 1, "enfasis": False} for p in pals]
        palabras = sorted(esp, key=lambda p: p["s"])
    ed["titulo_fijo"] = clip.get("gancho", "")
    ass = subtitulos.generar(palabras, sub, "", dur, ed, Path(carpeta) / f"cl_{k}.ass", "es" if camp.get("espanol") else camp.get("idioma") or canal.get("idioma", "es"))
    salida = Path(carpeta) / f"clip-{k + 1}.mp4"
    edicion.final(base, mezcla, ass, ed, salida, dur, carpeta, golpes=golpes, zona=0.72)
    mini = edicion.miniatura(salida, Path(carpeta) / f"cl_{k}_mini.jpg", min(1.0, dur / 2))
    return salida, mini


# ---------- todo junto ----------
def hacer(canal, camp_id, n=5):
    from . import main as M
    datos = cargar(canal["id"])
    camp = next((c for c in datos["campanas"] if c["id"] == camp_id), None) or next((c for c in datos["campanas"] if c.get("activa", True)), None)
    if not camp:
        raise RuntimeError("El canal no tiene campañas: agrega una en la página Clipper")
    fuentes = [f for f in camp.get("fuentes", []) if f.strip()]
    if camp.get("espanol"):  # cada vez empieza por otra película
        import random
        random.shuffle(fuentes)
    if not fuentes:
        raise RuntimeError("La campaña no tiene enlace del video original")
    carpeta = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica" / f"clips-{uuid.uuid4().hex[:6]}"
    aprendido = aprendizaje(canal["id"], camp["id"])
    logo = _logo(camp.get("logo"), carpeta.parent)
    hechos = []
    for fu in fuentes:
        if len(hechos) >= n:
            break
        try:
            videos = bajar_fuente(fu, carpeta / f"f{len(hechos)}")
        except Exception as e:
            log("⚠", str(e)[:250])
            continue
        for origen in videos[:3]:
            if len(hechos) >= n:
                break
            clave = f"{fu}#{origen.name}"
            usados = datos["usados"].get(clave, [])
            dur = duracion(origen)
            liviano = origen.with_name("liviano.mp4")
            corte = 0.0
            if dur > 1700:
                import random
                zonas = [z for z in range(90, int(dur) - 900, 1100) if sum(1 for u in usados if z <= u[0] < z + 1300) < 4] or [90]
                corte = float(random.choice(zonas))
            tramo = min(1320.0, dur - corte) if corte else dur
            run(["ffmpeg", "-y", "-v", "error", "-ss", str(corte), "-t", str(tramo), "-i", str(origen), "-vf", "scale=-2:360,fps=8", "-c:v", "libx264", "-preset", "veryfast", "-crf", "31",
                 "-c:a", "aac", "-b:a", "48k", "-ac", "1", str(liviano)])
            log(f"✂ La IA está viendo «{origen.name}» ({dur / 60:.1f} min)…")
            clips = momentos(subir_a_gemini(liviano), camp, (n - len(hechos)) + (4 if camp.get("espanol") else 0), tramo, [[u[0] - corte, u[1] - corte] for u in usados if u[1] > corte], aprendido)
            for c in clips:
                c["inicio"] += corte; c["fin"] += corte; c["golpes"] = [float(g) + corte for g in c.get("golpes", []) if isinstance(g, (int, float))]
            if camp.get("espanol"):  # de los candidatos, fuera los que casi no se ven
                luces = [(brillo(origen, c["inicio"], c["fin"]), c) for c in clips]
                for (l, neg), c in luces:
                    log(f"💡 {c.get('titulo', '')[:60]}: luz {l:.0f}, a oscuras {neg:.0%}")
                clips = [c for (l, neg), c in luces if l >= 58 and neg <= .15][:n - len(hechos)]
            if not clips:
                log("No encontré momentos nuevos en", origen.name)
                continue
            wav = origen.with_name("voz.wav")
            run(["ffmpeg", "-y", "-v", "error", "-ss", str(corte), "-t", str(tramo), "-i", str(origen), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
            try:
                palabras = transcribir(wav, camp.get("idioma") or canal.get("idioma", "es"))
                palabras = [{**p, "s": p["s"] + corte, "e": p["e"] + corte} for p in palabras]
            except Exception as e:
                log("Sin subtítulos:", str(e)[:150])
                palabras = []
            for c in clips:
                k = len(hechos)
                try:
                    salida, mini = editar(origen, c, canal, camp, carpeta, k, palabras, logo)
                    tags = list(dict.fromkeys((c.get("hashtags") or [])[:4] + [h if h.startswith("#") else "#" + h for h in camp.get("hashtags", [])]))
                    desc = (c.get("descripcion", "") + (f"\n\n{camp['mencion']}" if camp.get("mencion") else "")).strip()
                    info = {"titulo": c.get("titulo") or c.get("gancho") or f"Clip {k + 1}", "descripcion": desc, "hashtags": tags, "etiquetas": [],
                            "comentario_fijado": "", "estilo": "Clipper", "duracion": round(c["fin"] - c["inicio"], 1), "formato": "clip",
                            "idea": f"clip-{camp['id']}-{k + 1}"}
                    info_p = carpeta / f"cl_{k}_info.json"
                    info_p.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
                    reg = M.publicar(canal, salida, mini, info_p, info)
                    M.actualizar_video(reg["tag"], {"campana": camp["id"], "tipo_momento": c.get("tipo_momento", ""), "gancho": c.get("gancho", ""),
                                                    "tramo": [round(c["inicio"], 1), round(c["fin"], 1)], "por_que": c.get("por_que", "")})
                    usados.append([round(c["inicio"], 1), round(c["fin"], 1)])
                    datos = cargar(canal["id"])
                    datos["usados"][clave] = usados
                    guardar_json(ruta(canal["id"]), datos)
                    if canal.get("clip_auto"):  # publicar solo apenas sale (si el dueño lo pidió)
                        publicar_ya(canal, reg, salida, canal.get("clip_redes") or ["youtube", "instagram", "facebook", "tiktok"])
                    M.git_guardar(f"✂ {canal['nombre']}: {info['titulo']}")
                    hechos.append(reg)
                    log(f"✂ Clip {k + 1}/{n} listo: {info['titulo']} ({c.get('tipo_momento')})")
                except Exception as e:
                    log(f"⚠ Clip {k + 1} falló:", str(e)[:250])
    return hechos


def publicar_ya(canal, reg, video, redes, cuando=None):
    """Publica el clip AHORA en las redes elegidas y guarda los enlaces (para mandarlos a la campaña en menos de 30 min)."""
    from . import main as M, youtube, meta, tiktok, buffer
    info = {"titulo": reg["titulo"], "descripcion": reg.get("descripcion", ""), "hashtags": reg.get("hashtags", [])}
    hechos = {}
    for red in redes:
        try:
            if red == "youtube" and youtube.conectado(canal):
                hechos["youtube"] = youtube.subir(canal, video, reg, set(), cuando=cuando or datetime.datetime.now(youtube.COLOMBIA))
            elif red == "instagram" and meta.conectado(canal):
                hechos["instagram"] = meta.subir_instagram(canal, video, info)
            elif red == "facebook" and meta.conectado(canal):
                hechos["facebook"] = meta.subir_facebook(canal, video, info, cuando)
            elif red == "tiktok" and buffer.conectado(canal):
                hechos["tiktok"] = buffer.publicar(canal, reg, cuando, youtube.realista_ia(canal, reg))
            elif red == "tiktok" and tiktok.conectado(canal):
                M.cola_tiktok(canal, forzar=True)
                if M._hueco_tiktok(canal) <= 0:  # máx. 5 borradores sin publicar en 24 h: queda en espera y sale después
                    log("⏸ TikTok: tu bandeja ya tiene 5 borradores sin publicar; este clip queda en espera")
                    hechos["tiktok"] = {"estado": "en espera: publica o descarta los borradores de tu bandeja de TikTok", "en_cola": True}
                else:
                    hechos["tiktok"] = tiktok.subir(canal, video)
        except Exception as e:
            log(f"⚠ {red}:", str(e)[:250])
            hechos[red] = {"error": str(e)[:300]}
    hechos["publicado_en"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    M.actualizar_video(reg["tag"], hechos)
    return hechos
