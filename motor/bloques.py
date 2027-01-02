"""Estilo «Barrio 3D» (bloques3d): historias costeñas de humor absurdo con personajes propios, animadas en Blender.
guion() -> la IA escribe y dirige eligiendo SOLO de listas cerradas; validar() corrige lo demás; generar() renderiza y devuelve un clip por escena."""
import json, os, re, subprocess, sys, shutil
from pathlib import Path
from .util import log, W, H

AQUI = Path(__file__).resolve().parent / "blender" / "bloques"
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
import elenco as EL  # noqa: E402

FPS = 24


def P(quien, pos, accion, emocion, mira="camara", mano="nada", emocion2=""):
    return {"quien": quien, "pos": pos, "accion": accion, "emocion": emocion, "mira": mira, "mano": mano, "emocion2": emocion2}


def X(texto, habla, set_, hora, camara, personajes, foco="", letrero="", estilo="aviso", efecto="ninguno", enfasis=()):
    return {"texto": texto, "habla": habla, "enfasis": list(enfasis), "toma": {"set": set_, "hora": hora, "camara": camara, "personajes": personajes, "foco": foco, "letrero": letrero, "letrero_estilo": estilo, "efecto": efecto}}


# Historia modelo: enseña el nivel a la IA y es el primer video del canal
MODELO = {"titulo": "En este barrio hasta La Llorona debe en la tienda", "texto_gancho": "", "descripcion": "La Llorona se apareció a las tres de la mañana… y salió debiendo. Historias del Barrio La Bendición.",
  "hashtags": ["#costeño", "#humor", "#lallorona", "#historias", "#animacion"], "comentario_fijado": "¿Y tú a quién le debes? Cuenta aquí sin pena.",
  "escenas": [
    X("En este barrio, hasta los muertos deben en la tienda.", "heroe", "calle", "noche", "general", [P("heroe", "centro", "camina", "picaro"), P("tio", "der", "sentado", "feliz"), P("vecina", "izq", "brazos_cruzados", "rabia")], "heroe", "HOY NO FÍO, MAÑANA TAMPOCO", enfasis=["muertos"]),
    X("Anoche, a las tres de la mañana, se apareció La Llorona.", "heroe", "calle", "noche", "contrapicado", [P("llorona", "centro", "flota", "llanto")], "llorona", efecto="lluvia", enfasis=["Llorona"]),
    X("¡Ay, mis hijos!", "llorona", "calle", "noche", "primer_plano", [P("llorona", "centro", "flota", "llanto")], "llorona", efecto="lagrimas", enfasis=["hijos"]),
    X("Y la Seño de los fritos ni se volteó.", "heroe", "puesto", "noche", "medio", [P("seno", "puesto", "cocina", "sonrisa")], "seno", enfasis=["ni"]),
    X("Mija, ¿va a llorar, o va a comprar?", "seno", "puesto", "noche", "primer_plano", [P("seno", "puesto", "cocina", "picaro")], "seno", enfasis=["comprar"]),
    X("La Llorona pidió cuatro empanadas. Pero fiadas.", "heroe", "puesto", "noche", "dos", [P("llorona", "centro", "flota", "triste", "izq"), P("seno", "puesto", "cocina", "sonrisa", emocion2="rabia")], "llorona", enfasis=["fiadas"]),
    X("Ahí sí se asustó todo el barrio.", "heroe", "calle", "noche", "dos", [P("heroe", "centro", "se_asusta", "miedo"), P("nino", "izq", "se_asusta", "sorpresa"), P("tio", "der", "se_asusta", "miedo")], "heroe", enfasis=["asustó"]),
    X("El Compadre sacó el cuaderno.", "heroe", "tienda", "noche", "medio", [P("tendero", "mostrador", "muestra", "rabia", mano="cuaderno")], "tendero", enfasis=["cuaderno"]),
    X("Y resulta que la señora debía desde mil novecientos ochenta y dos.", "heroe", "tienda", "noche", "letrero", [P("tendero", "mostrador", "senala", "rabia")], "tendero", "LLORONA DEBE: $4.800.000", "cuaderno", enfasis=["ochenta", "dos"]),
    X("Le dio tanta pena, que lloró más duro.", "heroe", "calle", "noche", "medio", [P("llorona", "centro", "llora", "llanto")], "llorona", efecto="lagrimas", enfasis=["duro"]),
    X("El Tío Chepe prendió el picó para no oírla.", "heroe", "pico", "noche", "medio", [P("tio", "centro", "senala", "rabia", "der", emocion2="feliz")], "tio", enfasis=["picó"]),
    X("Y el llanto cayó justo en la champeta.", "heroe", "calle", "noche", "lateral", [P("llorona", "centro", "canta", "llanto", mano="microfono"), P("heroe", "izq", "baila", "risa"), P("tio", "der", "baila", "feliz")], "llorona", efecto="notas", enfasis=["champeta"]),
    X("Ahora canta todos los viernes, y la fila llega hasta la esquina.", "heroe", "calle", "noche", "aleja", [P("llorona", "centro", "canta", "feliz", mano="microfono"), P("vecina", "izq", "baila", "risa"), P("policia", "der", "baila", "feliz")], "llorona", "VIERNES DE LLANTO", "fiesta", "confeti", enfasis=["viernes"]),
    X("Con eso pagó la deuda completica.", "heroe", "tienda", "noche", "dos", [P("llorona", "izq", "muestra", "sonrisa", "der", "billetes"), P("tendero", "mostrador", "quieto", "feliz")], "llorona", efecto="billetes", enfasis=["pagó"]),
    X("Pero el Compadre no le borró el nombre. ¡Oiga! ¿Y por qué?", "heroe", "tienda", "noche", "dos", [P("heroe", "izq", "senala", "sorpresa", "der"), P("tendero", "mostrador", "brazos_cruzados", "picaro")], "heroe", enfasis=["borró"]),
    X("Porque el que paga, no vuelve.", "tendero", "tienda", "noche", "primer_plano", [P("tendero", "mostrador", "piensa", "picaro")], "tendero", enfasis=["vuelve"]),
    X("¿Y tú, a quién le debes?", "heroe", "calle", "noche", "primer_plano", [P("heroe", "centro", "senala", "picaro")], "heroe", enfasis=["debes"])]}


def _prompt(canal, idea):
    dic = lambda d: "; ".join(f"{k} ({v})" for k, v in d.items())
    ej = json.dumps({"titulo": MODELO["titulo"], "escenas": MODELO["escenas"][:9] + MODELO["escenas"][-3:]}, ensure_ascii=False)
    return f"""Eres guionista y director de una serie animada corta del Caribe colombiano: el «Barrio La Bendición». Humor absurdo contado en serio, en costeño de verdad pero que se entienda en toda Latinoamérica.
IDEA: {idea.get('titulo')} — {idea.get('angulo', '')}
CANAL: {canal.get('tema')}. {canal.get('notas', '')}

CÓMO ES UNA HISTORIA QUE FUNCIONA
- Primera frase, máximo 11 palabras, «En este barrio…» con UNA regla absurda (o un espanto de leyenda con un problema de gente común).
- Cada escena empeora la anterior por culpa de la solución: problema → alguien lo arregla → el arreglo sale peor. Cero relleno, cero explicaciones.
- Una frase o situación que se repite 2-3 veces y cada vez cae más duro. Alguien importante llega (policía, alcalde, espanto) y también cae.
- Remate en la penúltima escena: una frase corta que le da la vuelta a todo. Última escena: pregunta de 4-7 palabras para comentar.
- 14 a 18 escenas, cada una de 4 a 13 palabras. Total 120-155 palabras. Mínimo 3 escenas las dice un personaje en primera persona (campo habla); el resto las narra "heroe".
- Lo que se dice pasa LITERALMENTE en pantalla. Detalles locales concretos (fritos, picó, abanico, fiado, se fue la luz, chancleta). Números exactos dan risa.
- Sin groserías, sin marcas, sin personas reales ni equipos, sin burlas por raza, pobreza, cuerpo o acento. Sin armas ni sangre. Nada copiado de otros creadores.

DIRECCIÓN: elige SOLO de estas listas, con la palabra exacta.
personajes.quien: {dic({k: v['desc'] for k, v in EL.ELENCO.items()})}
personajes.accion: {dic(EL.ACCIONES)}
personajes.emocion y emocion2 (cambia a mitad de la toma; "" si no): {', '.join(EL.EMOCIONES)}
personajes.pos: centro, izq, der, izq_fondo, der_fondo, puesto (detrás de los fritos; solo set puesto o calle), mostrador (solo set tienda)
personajes.mira: camara, izq, der. personajes.mano: {', '.join(EL.MANOS)}
set: {dic(EL.SETS)}. hora: dia, noche
camara: {dic(EL.CAMARAS)}
efecto: {', '.join(EL.EFECTOS)}. letrero_estilo: {', '.join(EL.ESTILOS_LETRERO)}
- 1 a 3 personajes por toma, cada uno en una pos distinta. foco = el quien más importante. El que habla tiene que salir en la toma (menos el narrador).
- No repitas la misma camara en dos escenas seguidas. letrero: máximo 5 palabras, en 2-4 escenas; "" en las demás. camara letrero solo si hay letrero.

EJEMPLO DEL NIVEL Y DEL FORMATO (no lo copies, inventa otra historia):
{ej}

Responde SOLO JSON: {{"titulo": "máx 60 caracteres, da curiosidad", "descripcion": "1-2 frases", "hashtags": ["5"], "comentario_fijado": "pregunta", "escenas": [{{"texto","habla","enfasis":["1 palabra"],"toma":{{"set","hora","camara","personajes":[{{"quien","pos","accion","emocion","emocion2","mira","mano"}}],"foco","letrero","letrero_estilo","efecto"}}}}]}}"""


def validar(g):
    """Cambia todo lo desconocido por algo seguro: el render nunca recibe algo que no exista."""
    de = lambda v, lista, d: v if v in lista else d
    g["escenas"] = [e for e in g.get("escenas", []) if str(e.get("texto", "")).strip()][:20]
    if len(g["escenas"]) < 8:
        raise RuntimeError("El guion del Barrio 3D salió muy corto")
    ult = ""
    for e in g["escenas"]:
        t = e.get("toma") or {}
        ps, usados, quienes = [], set(), set()
        set_ = de(t.get("set"), EL.SETS, "calle")
        for p in (t.get("personajes") or [])[:4]:
            q = p.get("quien")
            if q not in EL.ELENCO or q in quienes: continue
            pos = de(p.get("pos"), EL.POSICIONES, "centro")
            if (pos == "mostrador" and set_ != "tienda") or (pos == "puesto" and set_ not in ("puesto", "calle")): pos = "centro"
            if pos in usados: pos = next(x for x in ("centro", "izq", "der", "izq_fondo", "der_fondo") if x not in usados)
            usados.add(pos); quienes.add(q)
            e2 = p.get("emocion2") if p.get("emocion2") in EL.EMOCIONES else ""
            ps.append(P(q, pos, de(p.get("accion"), EL.ACCIONES, "habla"), de(p.get("emocion"), EL.EMOCIONES, "sonrisa"), de(p.get("mira"), EL.MIRADAS, "camara"), de(p.get("mano"), EL.MANOS, "nada"), e2))
        e["habla"] = de(e.get("habla"), EL.ELENCO, "heroe")
        if e["habla"] != "heroe" and e["habla"] not in quienes: ps = ps[:2] + [P(e["habla"], next(x for x in ("centro", "izq", "der") if x not in {q["pos"] for q in ps[:2]}), "habla", "sonrisa")]
        if not ps: ps = [P("heroe", "centro", "habla", "sonrisa")]
        let = re.sub(r"\s+", " ", str(t.get("letrero") or "")).strip()[:44]
        cam = de(t.get("camara"), EL.CAMARAS, "medio")
        if cam == "letrero" and not let: cam = "medio"
        if cam == ult and cam != "letrero": cam = {"medio": "contrapicado", "primer_plano": "medio", "dos": "lateral", "general": "aleja"}.get(cam, "medio")
        if len(ps) > 1 and cam in ("medio",): cam = "dos"
        ult = cam
        e["toma"] = {"set": set_, "hora": de(t.get("hora"), ("dia", "noche"), "dia"), "camara": cam, "personajes": ps, "foco": t.get("foco") if t.get("foco") in {p["quien"] for p in ps} else ps[0]["quien"],
                     "letrero": let, "letrero_estilo": de(t.get("letrero_estilo"), EL.ESTILOS_LETRERO, "aviso"), "efecto": de(t.get("efecto"), EL.EFECTOS, "ninguno")}
        e["_voz"] = EL.ELENCO[e["habla"]]["voz"]; e["visual"] = {"tipo": "base"}; e["sfx"] = "ninguno"
    g["texto_gancho"] = ""
    return g


def guion(canal, idea):
    if re.search(r"llorona.*(debe|tienda|f[ií]a)", str(idea.get("titulo", "")).lower()):
        return validar(json.loads(json.dumps(MODELO)))
    from . import gemini
    p = _prompt(canal, idea)
    g = gemini.generar(p, temperatura=1.0)
    try:  # segunda pasada: un editor exigente aprieta los chistes antes de gastar horas de render
        g2 = gemini.texto_json(p + "\n\nBORRADOR:\n" + json.dumps(g, ensure_ascii=False) + "\n\nEres el editor más exigente de comedia. Reescribe el borrador completo: quita lo predecible, sube la apuesta en cada escena, afila el remate y revisa que la imagen muestre literalmente lo que se dice. Devuelve el JSON completo en el mismo formato.", temperatura=.8)
        if len(g2.get("escenas", [])) >= 10: g = g2
    except Exception as e:
        log("Sin segunda pasada del guion:", str(e)[:120])
    return validar(g)


def spec_de(g, escenas_t, palabras, canal):
    tomas = []
    fin = 0
    for i, e in enumerate(g["escenas"]):
        ini, d = escenas_t[i]
        n = max(1, round((ini + d) * FPS) - fin); fin += n  # redondeo acumulado: la imagen no se corre de la voz
        tomas.append({**e["toma"], "habla": e["habla"], "dur": round(n / FPS, 3), "cuadros": n, "palabras": [[round(p["s"] - ini, 3), round(p["e"] - ini, 3)] for p in palabras if p["escena"] == i]})
    return {"tomas": tomas, "ancho": int(canal.get("render_ancho", 540)), "alto": int(canal.get("render_alto", 960)), "muestras": int(canal.get("render_muestras", 10))}


def generar(g, escenas_t, palabras, carpeta, canal):
    from . import fisica_blender as FB
    FB.asegurar_bpy()
    sub = Path(carpeta) / "bloques"; cuadros = sub / "cuadros"; cuadros.mkdir(parents=True, exist_ok=True)
    spec = spec_de(g, escenas_t, palabras, canal); ruta = sub / "spec.json"; ruta.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    FB._correr([sys.executable, str(AQUI / "pintar.py"), str(ruta)], cwd=AQUI)
    total = sum(t["cuadros"] for t in spec["tomas"])
    log(f"🧱 Barrio 3D: {len(spec['tomas'])} tomas, {total} cuadros a {spec['ancho']}x{spec['alto']}…")
    pr = subprocess.Popen([str(FB.PY), str(AQUI / "bloques.py"), "--", "--spec", str(ruta), "--out", str(cuadros)], cwd=AQUI, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    cola = []
    for linea in pr.stdout:
        cola = (cola + [linea])[-30:]
        if linea.startswith("mundo") or re.match(r"cuadro \d*[05]0 ", linea): log("   " + linea.strip())
    if pr.wait() != 0 or len(list(cuadros.glob("*.jpg"))) < total:
        raise RuntimeError("Blender (Barrio 3D): " + "".join(cola)[-900:])
    clips, n = [], 0
    for i, t in enumerate(spec["tomas"]):
        r = sub / f"clip_{i:02d}.mp4"
        FB._correr(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(n), "-i", str(cuadros / "%05d.jpg"), "-frames:v", str(t["cuadros"]), "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5,tpad=stop_mode=clone:stop_duration=0.3", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", str(r)])
        clips.append({"tipo": "video", "ruta": str(r), "dur": t["dur"] + .3, "credito": "animación propia"}); n += t["cuadros"]
    shutil.rmtree(cuadros, ignore_errors=True)
    return clips
