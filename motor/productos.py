"""Productos para UGC: carpeta de Drive (compartida con enlace) donde cada subcarpeta es un producto con sus
fotos, videos e instrucciones del proveedor. La IA lee todo y arma la ficha: qué es, qué hay que mostrar y decir,
qué está prohibido y qué archivo sirve para cada momento del video. Los archivos quedan guardados en GitHub."""
import base64, datetime, hashlib, io, json, os, re, shutil, subprocess
from pathlib import Path
from . import gemini
from .util import DATA, RAIZ, leer_json, guardar_json, log, slug

IMG = {".jpg", ".jpeg", ".png", ".webp"}
VID = {".mp4", ".mov", ".webm", ".m4v"}
DOC = {".txt", ".md", ".pdf", ".docx", ".doc", ".rtf"}
REPO = os.environ.get("GITHUB_REPOSITORY", "talentohumanocnyt-svg/claude")


def ruta(cid):
    return DATA / "productos" / f"{cid}.json"


def cargar(cid):
    return leer_json(ruta(cid), {"productos": []})


def _bajar_drive(url, destino):
    import gdown
    destino.mkdir(parents=True, exist_ok=True)
    try:
        gdown.download_folder(url=url, output=str(destino), quiet=True, use_cookies=False, remaining_ok=True)
    except TypeError:
        gdown.download_folder(url=url, output=str(destino), quiet=True, use_cookies=False)


def _texto_doc(f):
    ext = f.suffix.lower()
    try:
        if ext in (".txt", ".md", ".rtf"):
            return f.read_text(encoding="utf-8", errors="ignore")
        if ext == ".pdf":
            from pypdf import PdfReader
            return "\n".join((p.extract_text() or "") for p in PdfReader(str(f)).pages[:20])
        if ext in (".docx", ".doc"):
            import docx
            return "\n".join(p.text for p in docx.Document(str(f)).paragraphs)
    except Exception as e:
        log("No pude leer", f.name, str(e)[:120])
    return ""


def _jpeg_b64(origen, lado=768):
    from PIL import Image
    im = Image.open(origen).convert("RGB")
    im.thumbnail((lado, lado))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=82)
    return base64.b64encode(b.getvalue()).decode()


def _cuadro_video(v, destino):
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", "1", "-i", str(v), "-frames:v", "1", str(destino)])
    return destino if destino.exists() else None


def _dur(v):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                                    capture_output=True, text=True).stdout.strip())
    except ValueError:
        return 0.0


def _subir_release(cid, archivos):
    """Guarda las fotos/videos en un release fijo del canal para no volver a bajarlos de Drive."""
    tag = f"productos-{cid}"
    if not os.environ.get("GITHUB_ACTIONS"):
        dest = RAIZ / "salidas" / tag
        dest.mkdir(parents=True, exist_ok=True)
        for a in archivos:
            shutil.copy(a, dest)
        return {a.name: str(dest / a.name) for a in archivos}
    if subprocess.run(["gh", "release", "view", tag, "--repo", REPO], capture_output=True).returncode != 0:
        subprocess.run(["gh", "release", "create", tag, "--repo", REPO, "--title", f"Productos · {cid}",
                        "--notes", "Fotos y videos de los productos para UGC (los usa la fábrica).", "--prerelease"], check=True, capture_output=True)
    for i in range(0, len(archivos), 20):
        subprocess.run(["gh", "release", "upload", tag, *map(str, archivos[i:i + 20]), "--clobber", "--repo", REPO], check=True, capture_output=True)
    return {a.name: f"https://github.com/{REPO}/releases/download/{tag}/{a.name}" for a in archivos}


PROMPT = """Eres estratega de contenido UGC (videos de creador que recomienda un producto) para TikTok, Reels y Shorts.
Te paso TODO lo que mandó la marca/proveedor de un producto: sus instrucciones y las fotos/cuadros de video (cada imagen va precedida de su nombre de archivo).
Idioma del canal: {idioma}. Canal: {canal}.

Instrucciones / textos del proveedor:
<<<
{docs}
>>>

Arma la ficha del producto usando SOLO lo que está en el material (no inventes precios, cifras, premios, testimonios ni funciones).
Responde SOLO JSON:
{{"nombre":"nombre comercial","marca":"","que_es":"1 frase","para_quien":"","problema":"qué dolor/deseo resuelve",
"beneficios":["concretos, del material"],"datos":["precio, planes, envío, garantía… solo si aparecen"],
"obligatorio_mostrar":["lo que el proveedor pide mostrar en pantalla"],"obligatorio_decir":["frases/claims que pide decir"],
"prohibido":["lo que pide NO decir/mostrar + lo que no se puede afirmar"],"cta":"llamado a la acción que pide (o uno honesto)",
"enlace":"url si aparece","codigo":"código de descuento si aparece","hashtags_marca":["#..."],
"medios":[{{"archivo":"nombre exacto","que_muestra":"qué se ve","uso":"gancho|demo|detalle|resultado|logo|precio"}}],
"angulos":["6 ideas concretas de video UGC para este producto, variadas (problema→solución, POV, 3 cosas que no sabías, antes/después, review honesta, comparación, tutorial rápido, unboxing)"]}}"""


def _ficha(canal, nombre_carpeta, docs, imgs):
    partes = [{"text": PROMPT.format(idioma=canal.get("idioma", "es"), canal=canal.get("nombre"), docs=(docs or "(no hay texto; deduce solo de las imágenes)")[:30000])}]
    for nombre, ruta_img in imgs[:12]:
        partes.append({"text": f"Archivo: {nombre}"})
        partes.append({"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(ruta_img)}})
    partes.append({"text": f"(Carpeta: {nombre_carpeta})"})
    return gemini.generar(partes, json_mode=True, temperatura=0.3)


def sincronizar(canal):
    """Baja la carpeta de productos, arma/actualiza las fichas y devuelve cuántos productos hay."""
    url = (canal.get("productos_drive") or "").strip()
    datos = cargar(canal["id"])
    if not url:
        log("El canal no tiene carpeta de productos")
        return len(datos["productos"])
    tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "fabrica" / f"prod_{canal['id']}"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        if url.startswith("repo:"):  # carpeta dentro del repositorio (pruebas o subida desde el panel)
            shutil.copytree(RAIZ / url[5:].strip("/"), tmp)
        else:
            _bajar_drive(url, tmp)
    except Exception as e:
        raise RuntimeError(f"No pude abrir la carpeta de Drive. Revisa que esté compartida como «Cualquier persona con el enlace» ({str(e)[:150]})")
    # cada subcarpeta es un producto; si no hay subcarpetas, la carpeta entera es uno
    hijos = [d for d in sorted(tmp.iterdir()) if d.is_dir()]
    sueltos = [f for f in tmp.iterdir() if f.is_file()]
    grupos = [(d.name, [f for f in d.rglob("*") if f.is_file()]) for d in hijos]
    if sueltos:
        grupos.insert(0, ("Producto principal" if not hijos else "General", sueltos))
    previos = {p["id"]: p for p in datos["productos"]}
    nuevos = []
    for nombre, archivos in grupos:
        pid = slug(nombre)[:40] or "producto"
        firma = hashlib.md5(json.dumps(sorted((f.name, f.stat().st_size) for f in archivos)).encode()).hexdigest()[:12]
        if pid in previos and previos[pid].get("firma") == firma:
            nuevos.append(previos[pid])  # sin cambios
            continue
        log(f"🛍 Leyendo producto «{nombre}» ({len(archivos)} archivos)")
        docs, imgs, medios = [], [], []
        listos = tmp / "_listos"
        listos.mkdir(exist_ok=True)
        for f in archivos:
            ext = f.suffix.lower()
            limpio = f"{pid}__{slug(f.stem)[:50]}{'.jpg' if ext in IMG else ext}"
            if ext in DOC:
                t = _texto_doc(f)
                if t.strip():
                    docs.append(f"--- {f.name} ---\n{t.strip()}")
            elif ext in IMG:
                from PIL import Image
                d = listos / limpio
                Image.open(f).convert("RGB").save(d, "JPEG", quality=92)
                imgs.append((limpio, d))
                medios.append({"archivo": limpio, "tipo": "foto", "ruta": d})
            elif ext in VID:
                d = listos / limpio.rsplit(".", 1)[0] + ".mp4"
                subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(f), "-t", "60", "-vf", "scale='min(1920,iw)':-2",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-an", str(d)])
                if d.exists():
                    c = _cuadro_video(d, listos / (d.stem + "_cuadro.jpg"))
                    if c:
                        imgs.append((d.name, c))
                    medios.append({"archivo": d.name, "tipo": "video", "ruta": d, "dur": round(_dur(d), 1)})
        if not medios and not docs:
            continue
        try:
            ficha = _ficha(canal, nombre, "\n\n".join(docs), imgs)
        except Exception as e:
            log("La IA no pudo leer el producto:", str(e)[:200])
            ficha = {"nombre": nombre, "medios": []}
        urls = _subir_release(canal["id"], [m["ruta"] for m in medios]) if medios else {}
        desc = {m.get("archivo"): m for m in ficha.get("medios", []) if isinstance(m, dict)}
        ficha["medios"] = [{"archivo": m["archivo"], "tipo": m["tipo"], "url": urls.get(Path(m["ruta"]).name), **({"dur": m["dur"]} if m.get("dur") else {}),
                            "que_muestra": desc.get(m["archivo"], {}).get("que_muestra", ""), "uso": desc.get(m["archivo"], {}).get("uso", "detalle")}
                           for m in medios]
        ant = previos.get(pid, {})
        nuevos.append({**ficha, "id": pid, "carpeta": nombre, "firma": firma, "activo": ant.get("activo", True), "usos": ant.get("usos", 0),
                       "instrucciones": "\n\n".join(docs)[:6000], "actualizado": datetime.date.today().isoformat()})
    datos["productos"] = nuevos
    guardar_json(ruta(canal["id"]), datos)
    log(f"🛍 {len(nuevos)} productos listos para UGC")
    return len(nuevos)


def elegir(canal, pid=None):
    """El producto pedido o el activo que menos se ha usado."""
    ps = [p for p in cargar(canal["id"])["productos"] if p.get("activo", True)]
    if pid:
        p = next((x for x in ps if x["id"] == pid), None)
        if p:
            return p
    return min(ps, key=lambda p: p.get("usos", 0)) if ps else None


def contar_uso(cid, pid):
    d = cargar(cid)
    for p in d["productos"]:
        if p["id"] == pid:
            p["usos"] = p.get("usos", 0) + 1
    guardar_json(ruta(cid), d)


def bloque_guion(p):
    """Texto para el guionista: la ficha completa y el catálogo de archivos para elegir en cada escena."""
    ficha = {k: p.get(k) for k in ("nombre", "marca", "que_es", "para_quien", "problema", "beneficios", "datos", "obligatorio_mostrar",
                                   "obligatorio_decir", "prohibido", "cta", "enlace", "codigo") if p.get(k)}
    medios = [{"archivo": m["archivo"], "tipo": m["tipo"], "que_muestra": m.get("que_muestra"), "uso": m.get("uso")} for m in p.get("medios", [])]
    return (f"FICHA DEL PRODUCTO (lo único que puedes afirmar):\n{json.dumps(ficha, ensure_ascii=False)}\n"
            f"ARCHIVOS REALES DEL PRODUCTO (fotos/videos del proveedor):\n{json.dumps(medios, ensure_ascii=False)}\n"
            "En las escenas que muestran el producto pon visual.tipo = \"producto\" y visual.archivo = el nombre exacto del archivo que mejor muestra lo que se dice "
            "(gancho → el más llamativo; demo → el que muestra el uso; cierre → logo/precio). Cubre TODO lo de «obligatorio_mostrar» y «obligatorio_decir»; respeta «prohibido».")


def medio(p, archivo):
    ms = p.get("medios", [])
    return next((m for m in ms if m["archivo"] == archivo), None) or next((m for m in ms if archivo and archivo.split(".")[0] in m["archivo"]), None)
