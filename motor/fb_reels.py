"""Reels de Facebook SIN VOZ, como los de las páginas de recetas: videos reales (manos cocinando, ingredientes, el plato final)
con el paso escrito encima y música de fondo. Se hacen N al día por página y se programan en las horas que más rinden."""
import datetime, json, random, subprocess, uuid
from pathlib import Path
from PIL import Image, ImageDraw
from . import gemini, visuales
from .util import leer_json, guardar_json, log
from . import facebook as F

W, H, FPS = 1080, 1920, 30

IDEAS = """Eres el productor de Reels de la página de Facebook «{nombre}» (tema: {tema}; idioma: {idioma}).
Haz {n} Reels SIN VOZ al estilo de las páginas de recetas más virales: puro video real (manos cocinando, ingredientes, el plato final)
con un texto corto encima en cada paso. Cada Reel es UNA receta o UN tip concreto y útil, nada genérico. Prefiere recetas con ingredientes comunes y pasos MUY visuales que existan en videos de stock (cortar fruta, batir huevos en un bowl, verter en un molde, sacar del horno, servir en un plato); evita ingredientes raros o marcas.
Estilo aprendido de las referencias de la página: {receta}
No repitas estos: {previos}
Para cada Reel:
{{"titulo":"gancho de 3-7 palabras (ej: «Avena horneada en 10 minutos»)",
 "pasos":[{{"texto":"paso corto de máx. 8 palabras, con cantidades si es receta","busqueda":"2-4 palabras EN INGLÉS para un video de stock que muestre EXACTAMENTE ese paso (ej: chopping onions, pouring milk oats, baked oatmeal tray)","alternativa":"otra búsqueda en inglés más general para lo mismo"}}],
 "pie":"texto del post: la receta completa con ingredientes y pasos (o el tip explicado), emojis moderados, termina con una pregunta",
 "hashtags":["#3-6 hashtags"]}}
5 a 7 pasos; el último muestra el plato terminado o el resultado. Responde SOLO JSON: {{"reels":[...]}}"""


def _tarjeta(texto, num, total, marca, titulo=False):
    """Texto del paso (o el título) en una cajita blanca arriba, con el número del paso y la marca de agua abajo."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if titulo:
        f, lineas = F._encajar(d, texto.upper(), "Archivo Black", W - 180, 520, max_tam=120, min_tam=60)
        alto = F._alto(f, lineas)
        y0 = int(H * 0.30 - alto / 2)
        d.rounded_rectangle([60, y0 - 50, W - 60, y0 + alto + 50], radius=40, fill=(0, 0, 0, 150))
        F._escribir(d, f, lineas, W // 2, y0, (255, 255, 255), borde=(0, 0, 0))
    else:
        f, lineas = F._encajar(d, texto, "Poppins ExtraBold", W - 220, 330, max_tam=76, min_tam=44)
        alto = F._alto(f, lineas)
        y0 = 300
        d.rounded_rectangle([80, y0 - 40, W - 80, y0 + alto + 40], radius=34, fill=(255, 255, 255, 238))
        F._escribir(d, f, lineas, W // 2, y0, (25, 25, 30))
        fn = F._fuente("Poppins ExtraBold", 40)
        etiqueta = f"{num}/{total}"
        tw = d.textlength(etiqueta, font=fn)
        d.rounded_rectangle([W // 2 - tw / 2 - 26, y0 - 92, W // 2 + tw / 2 + 26, y0 - 30], radius=30, fill=(255, 122, 40, 255))
        d.text((W // 2, y0 - 61), etiqueta, font=fn, fill=(255, 255, 255), anchor="mm")
    if marca:
        fm = F._fuente("Poppins SemiBold", 38)
        d.text((W // 2, H - 250), marca, font=fm, fill=(255, 255, 255, 200), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 160))
    return img


def _clip(fuente, tarjeta, dur, salida, zoom=True):
    """Un trozo del video de stock recortado a vertical, con zoom suave y el texto encima."""
    from .util import duracion
    largo = duracion(str(fuente))
    ini = random.uniform(0, max(0.0, largo - dur - 0.2)) if largo > dur + 0.5 else 0
    z = f"scale=w='trunc(iw*(1+0.06*t/{dur:.2f})/2)*2':h=-2:eval=frame,crop={W}:{H}," if zoom else ""
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{z}fps={FPS},format=rgba[b];[b][1:v]overlay=0:0,format=yuv420p"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ini:.2f}", "-t", f"{dur:.2f}", "-i", str(fuente), "-loop", "1", "-t", f"{dur:.2f}", "-i", str(tarjeta),
                    "-filter_complex", "[0:v]" + vf, "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(salida)], check=True, capture_output=True)


def _no_coinciden(pasos, videos, carpeta):
    """Una sola consulta a la IA con un cuadro de cada video: devuelve los pasos cuyo video no muestra lo que dice el texto."""
    import base64
    partes, idx = [], []
    for k, v in sorted(videos.items()):
        jpg = carpeta / f"cuadro{k}.jpg"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.5", "-i", str(v["ruta"]), "-frames:v", "1", "-vf", "scale=360:-2", str(jpg)], capture_output=True)
        if r.returncode or not jpg.exists():
            continue
        partes += [{"text": f"Imagen {k}: el paso dice «{pasos[k]['texto']}» (busqué: {pasos[k].get('busqueda')})"},
                   {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpg.read_bytes()).decode()}}]
        idx.append(k)
    if not partes:
        return []
    partes.append({"text": "Son cuadros de videos de stock para un Reel de cocina. ¿Cuáles NO muestran claramente el ingrediente o la acción del paso "
                           "(por ejemplo, el paso habla de garbanzos y la imagen muestra cebolla, o no es comida). Una acción o un plato parecido y creíble cuenta como que SÍ coincide. "
                           "Responde SOLO JSON {\"no\":[números de imagen]}"})
    try:
        r = gemini.generar(partes, json_mode=True, temperatura=0.1)
        return [int(k) for k in (r.get("no") if isinstance(r, dict) else []) or [] if int(k) in idx]
    except Exception as e:
        log("   (no pude revisar los videos:", str(e)[:120] + ")")
        return []


def hacer(pag, idea, carpeta):
    """Arma un Reel (≈15-25 s) a partir de la idea. Devuelve (ruta_mp4, crédito_música) o None si no hubo videos."""
    carpeta.mkdir(parents=True, exist_ok=True)
    pasos = [p for p in (idea.get("pasos") or []) if isinstance(p, dict) and p.get("texto")][:7]
    if len(pasos) < 3:
        return None
    marca = pag.get("marca") or ("@" + (pag.get("nombre_fb") or pag["nombre"]).replace(" ", ""))
    videos = {}
    for k, p in enumerate(pasos):
        v = visuales.pexels_video(str(p.get("busqueda") or p["texto"]), carpeta / f"v{k}.mp4", min_dur=3)
        if v:
            videos[k] = v
        else:
            log(f"   sin video para «{p.get('busqueda')}»")
    # la IA mira un cuadro de cada video: si no muestra el paso, pruebo otro (hasta 2 veces); si ninguno sirve, ese paso se quita
    revisar = dict(videos)
    for ronda in range(3):
        malos = _no_coinciden(pasos, revisar, carpeta)
        if not malos:
            break
        revisar = {}
        for k in malos:
            if ronda == 2:
                videos.pop(k, None)
                log(f"   ✂ quité el paso {k + 1}: no encontré un video que muestre «{pasos[k]['texto']}»")
                continue
            q = pasos[k].get("alternativa") if ronda == 0 else pasos[k].get("busqueda")
            v = visuales.pexels_video(str(q or pasos[k].get("busqueda") or pasos[k]["texto"]), carpeta / f"v{k}_{ronda}.mp4", min_dur=3)
            if v:
                videos[k] = revisar[k] = v
                log(f"   🔁 otro video para el paso {k + 1} («{pasos[k]['texto']}»)")
            else:
                videos.pop(k, None)
    if len(videos) < 3 or (len(pasos) - 1) not in videos:  # sin el plato final no sirve
        return None
    clips, n, num = [], len(videos), 0
    for k, p in enumerate(pasos):
        v = videos.get(k)
        if not v:
            continue
        num += 1
        dur = 3.0 if num == 1 else (3.4 if k == len(pasos) - 1 else 2.6)
        if num == 1:  # el gancho va sobre el primer video
            _tarjeta(str(idea.get("titulo") or p["texto"]), 0, n, marca, titulo=True).save(carpeta / "t0.png")
            _clip(v["ruta"], carpeta / "t0.png", 2.2, carpeta / "c_t.mp4")
            clips.append(carpeta / "c_t.mp4")
        _tarjeta(p["texto"], num, n, marca).save(carpeta / f"t{k + 1}.png")
        _clip(v["ruta"], carpeta / f"t{k + 1}.png", dur, carpeta / f"c{k}.mp4")
        clips.append(carpeta / f"c{k}.mp4")
    if len(clips) < 4:
        return None
    (carpeta / "lista.txt").write_text("".join(f"file '{c}'\n" for c in clips))
    mudo = carpeta / "mudo.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(carpeta / "lista.txt"), "-c", "copy", str(mudo)], check=True, capture_output=True)
    from .util import duracion
    from . import sonido
    total = duracion(str(mudo))
    audio, credito = sonido.musica_libre(random.choice(["lofi", "divertida", "lofi"]), total, carpeta, random.randint(1, 10**6))
    salida = carpeta / "reel.mp4"
    if audio is not None:
        import numpy as np, wave
        pcm = (np.clip(audio * 0.8, -1, 1) * 32767).astype(np.int16)
        with wave.open(str(carpeta / "musica.wav"), "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sonido.SR); wf.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mudo), "-i", str(carpeta / "musica.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(salida)], check=True, capture_output=True)
    else:
        mudo.rename(salida)
    return salida, credito


def generar(pag, n=None, solo_borrador=False):
    """Hace los Reels del día de la página y, si publica sola y está conectada, los programa."""
    n = max(1, min(int(n or pag.get("reels_por_dia") or 1), 6))
    d = F.cargar(pag["id"])
    receta = d.get("receta") or {}
    previos = [r.get("titulo", "") for r in (d.get("reels") or [])[-60:]]
    r = gemini.generar(IDEAS.format(nombre=pag["nombre"], tema=pag.get("tema", ""), idioma=pag.get("idioma", "es"), n=n + 2,
                                    receta=json.dumps({x: receta.get(x) for x in ("resumen", "tono", "hashtags", "evitar")}, ensure_ascii=False),
                                    previos=json.dumps(previos, ensure_ascii=False)), json_mode=True, temperatura=1.0)
    ideas = (r.get("reels") if isinstance(r, dict) else r) or []
    hechos, archivos = [], []
    for k, idea in enumerate(ideas[:n + 2]):  # 2 de reserva por si alguna receta no tiene videos que la muestren
        if len(hechos) >= n:
            break
        if not isinstance(idea, dict):
            continue
        rid = f"{datetime.date.today().strftime('%y%m%d')}-r{uuid.uuid4().hex[:5]}"
        log(f"🎬 Reel {len(hechos) + 1}/{n}: {idea.get('titulo', '')}")
        try:
            res = hacer(pag, idea, F.TMP / rid)
        except Exception as e:
            log("⚠ No pude armar el Reel:", str(e)[:200])
            continue
        if not res:
            log("⚠ No encontré videos suficientes para ese Reel")
            continue
        ruta, credito = res
        final = F.TMP / f"{rid}.mp4"
        Path(ruta).rename(final)
        archivos.append(final)
        pie = str(idea.get("pie") or "") + (f"\n\n{credito}" if credito else "")
        hechos.append({"id": rid, "fecha": datetime.datetime.now(F.COL).isoformat(timespec="minutes"), "estado": "borrador",
                       "titulo": idea.get("titulo", ""), "pie": pie, "hashtags": idea.get("hashtags") or [], "pasos": [p.get("texto") for p in idea.get("pasos") or [] if isinstance(p, dict)]})
    urls = F._subir(pag["id"], archivos)
    for h in hechos:
        h["video"] = urls.get(f"{h['id']}.mp4", "")
    d = F.cargar(pag["id"])
    d["reels"] = (d.get("reels") or []) + hechos
    d["reels"] = d["reels"][-200:]
    guardar_json(F.ruta(pag["id"]), d)
    if pag.get("publicar") == "auto" and F._conectado(pag) and not solo_borrador:
        programar(pag, [h["id"] for h in hechos], archivos)
    return hechos


def programar(pag, ids=None, archivos=None):
    """Programa los Reels en borrador en la página, en las horas que más rinden (corridos unos minutos de los posts)."""
    from . import meta
    d = F.cargar(pag["id"])
    pend = [r for r in d.get("reels") or [] if r.get("estado") in ("borrador", "error") and (ids is None or r["id"] in ids) and r.get("video")]
    if not pend:
        return 0
    locales = {Path(a).stem: a for a in (archivos or [])}
    horas = F._horas(pag, len(pend))
    hechos = 0
    for r, h in zip(pend, horas):
        try:
            ruta = locales.get(r["id"])
            if not ruta:
                import requests
                ruta = F.TMP / f"{r['id']}.mp4"
                ruta.parent.mkdir(parents=True, exist_ok=True)
                ruta.write_bytes(requests.get(r["video"], timeout=600).content)
            info = {"titulo": r.get("titulo", ""), "descripcion": r.get("pie", ""), "hashtags": r.get("hashtags", [])}
            res = meta.subir_facebook({"id": F._clave(pag)}, ruta, info, h + datetime.timedelta(minutes=4))
            r.update(estado="programado", fb=res)
            r.pop("error", None)
            hechos += 1
        except Exception as e:
            r.update(estado="error", error=str(e)[:200])
            log("⚠ Reel:", str(e)[:200])
    guardar_json(F.ruta(pag["id"]), d)
    log(f"🎬 {hechos} Reels programados")
    return hechos


def revisar(pag):
    """Pregunta a Facebook en qué quedó cada Reel programado (publicado, programado, en proceso o con error)."""
    import requests
    from . import meta
    dd = meta._datos(F._clave(pag))
    if not dd:
        log("⚠ La página no está conectada")
        return
    d = F.cargar(pag["id"])
    for r in d.get("reels") or []:
        vid = (r.get("fb") or {}).get("id")
        if not vid:
            continue
        j = requests.get(f"{meta.G}/{vid}", timeout=30, params={"access_token": dd["token"],
                         "fields": "status,published,scheduled_publish_time,permalink_url,created_time"}).json()
        log(f"🔎 Reel «{r.get('titulo', '')}» ({r.get('fb', {}).get('publica', '')}): {json.dumps(j, ensure_ascii=False)[:400]}")
        st = (j.get("status") or {})
        if j.get("published"):
            r["estado"] = "publicado"
        elif st.get("video_status") == "error" or st.get("processing_phase", {}).get("status") == "error":
            r["estado"] = "error"
            r["error"] = json.dumps(st, ensure_ascii=False)[:200]
    guardar_json(F.ruta(pag["id"]), d)
    lst = requests.get(f"{meta.G}/{dd['pagina_id']}/video_reels", timeout=30, params={"access_token": dd["token"], "fields": "id,status,published,scheduled_publish_time,permalink_url"}).json()
    log("📋 Reels en la página:", json.dumps(lst, ensure_ascii=False)[:1500])
