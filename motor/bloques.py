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
    X("Y La Llorona volvió esa misma noche. Porque ya usted sabe:", "heroe", "calle", "noche", "general", [P("heroe", "centro", "camina", "picaro"), P("tio", "der", "sentado", "feliz"), P("vecina", "izq", "brazos_cruzados", "rabia")], "heroe", "HOY NO FÍO, MAÑANA TAMPOCO", enfasis=["volvió"])]}


_F = lambda e, a="quieto", x="centro", **k: P("heroe", x, a, e, **k)
_A = lambda e, a="sentado", x="izq", **k: P("abuela", x, a, e, **k)
# Formato «regla» (segundo video del día): cuento en primera persona con una regla mágica. Empieza dando risa y termina doliendo.
MODELO_REGLA = {"titulo": "SI DIGO UNA MENTIRA SE VA LA LUZ 😭", "texto_gancho": "", "musica": "emotiva", "descripcion": "En el Barrio La Bendición todos saben cuándo miente Tití. Menos esta vez.",
  "hashtags": ["#historias", "#animacion", "#costeño", "#abuela", "#cuentos"], "comentario_fijado": "¿Qué le habrías dicho tú a la abuela?",
  "escenas": [
    X("En este barrio, cada vez que yo digo una mentira, se va la luz.", "heroe", "calle", "noche", "general", [_F("triste", "habla"), P("tio", "der", "brazos_cruzados", "rabia"), P("vecina", "izq", "manos_cintura", "rabia")], "heroe", enfasis=["mentira"]),
    X("Mijo, ¿tú te comiste mi arepa?", "abuela", "sala", "noche", "medio", [_A("rabia", "manos_cintura", "centro", mano="chancleta")], "abuela", enfasis=["arepa"]),
    X("No, abuela.", "heroe", "sala", "noche", "primer_plano", [_F("miedo", mano="arepa")], "heroe", efecto="apagon"),
    X("¡Tití!", "tio", "calle", "noche", "dos", [P("tio", "centro", "senala", "rabia"), P("vecina", "izq", "manos_cintura", "rabia"), P("nino", "der", "se_asusta", "miedo")], "tio"),
    X("Una vez la Seño me preguntó si sus fritos estaban buenos.", "heroe", "puesto", "dia", "dos", [P("seno", "puesto", "cocina", "sonrisa"), _F("miedo", "piensa", "der", mira="izq")], "seno", enfasis=["fritos"]),
    X("Buenísimos, Seño.", "heroe", "puesto", "dia", "primer_plano", [_F("miedo", "habla", mano="arepa")], "heroe", efecto="apagon"),
    X("Duramos tres días a oscuras.", "heroe", "calle", "noche", "contrapicado", [P("seno", "centro", "brazos_cruzados", "rabia"), P("policia", "der", "brazos_cruzados", "rabia")], "seno", enfasis=["tres"]),
    X("El Compadre hasta puso un letrero.", "heroe", "tienda", "dia", "letrero", [P("tendero", "mostrador", "senala", "rabia")], "tendero", "NO LE PREGUNTEN NADA A TITÍ", enfasis=["letrero"]),
    X("Y nadie volvió a preguntarme nada. Solo mi abuela.", "heroe", "sala", "noche", "aleja", [_A("sonrisa"), _F("sonrisa", "sentado", "der")], "abuela", enfasis=["abuela"]),
    X("¿Tú me vas a extrañar cuando yo no esté?", "abuela", "sala", "noche", "primer_plano", [_A("picaro", x="centro")], "abuela", enfasis=["extrañar"]),
    X("Ay, abuela, si tú no te vas a ir nunca.", "heroe", "sala", "noche", "medio", [_F("risa", "rie")], "heroe", enfasis=["nunca"]),
    X("Y la luz no se fue. Porque yo me lo creía.", "heroe", "sala", "noche", "dos", [_A("feliz"), _F("sonrisa", "sentado", "der")], "heroe", enfasis=["creía"]),
    X("Hasta que un día mi abuela ya no se pudo parar.", "heroe", "sala", "dia", "aleja", [_A("triste"), _F("sorpresa", "quieto", "der", mira="izq")], "abuela", enfasis=["parar"]),
    X("Yo ya sabía lo que había dicho el médico.", "heroe", "calle", "noche", "primer_plano", [_F("triste")], "heroe", efecto="lluvia", enfasis=["médico"]),
    X("Mijo, ¿yo me voy a poner bien?", "abuela", "sala", "noche", "primer_plano", [_A("triste", x="centro")], "abuela", enfasis=["bien"]),
    X("Sí, abuela. Te vas a poner bien.", "heroe", "sala", "noche", "medio", [_F("sonrisa", emocion2="llanto")], "heroe", efecto="apagon", enfasis=["Sí"]),
    X("Ella se quedó callada un ratico. Y me agarró la mano.", "heroe", "sala", "noche", "dos", [_A("triste", emocion2="sonrisa"), _F("llanto", "sentado", "der", mira="izq")], "abuela", enfasis=["mano"]),
    X("Tranquilo, mijo. Eso fue que no pagamos el recibo.", "abuela", "sala", "noche", "primer_plano", [_A("sonrisa", x="centro")], "abuela", enfasis=["recibo"]),
    X("Esa noche, por primera vez, nadie en el barrio gritó mi nombre.", "heroe", "calle", "noche", "lateral", [P("tio", "centro", "quieto", "triste"), P("vecina", "izq", "quieto", "llanto"), P("seno", "der", "quieto", "triste")], "tio", enfasis=["nadie"]),
    X("Hoy me preguntaron si ya estoy bien. Y yo dije que sí.", "heroe", "calle", "noche", "general", [_F("sonrisa", "habla", emocion2="triste"), P("tio", "der", "brazos_cruzados", "triste"), P("vecina", "izq", "manos_cintura", "triste")], "heroe", efecto="apagon", enfasis=["sí"])]}


MODELO_SILBON = {"titulo": "En este barrio el mototaxi de la noche es El Silbón", "texto_gancho": "", "musica": "divertida", "descripcion": "El espanto más temido de los Llanos consiguió trabajo en el Barrio La Bendición. Y le pusieron una multa.",
  "hashtags": ["#elsilbon", "#leyendas", "#humorcolombiano", "#animacion", "#mototaxi"], "comentario_fijado": "¿Tú te montarías con El Silbón por mil pesos?",
  "escenas": [
    X("En este barrio, el único mototaxi que trabaja de noche es El Silbón.", "heroe", "calle", "noche", "general", [P("silbon", "der", "saluda", "sonrisa"), P("heroe", "izq", "habla", "sonrisa")], "silbon", "MOTOTAXI EL SILBÓN", enfasis=["Silbón"]),
    X("Al principio la gente corría.", "heroe", "calle", "noche", "dos", [P("vecina", "izq", "se_asusta", "miedo"), P("nino", "der", "corre", "miedo")], "vecina", enfasis=["corría"]),
    X("Hasta que preguntaron cuánto cobraba.", "heroe", "calle", "noche", "medio", [P("vecina", "centro", "piensa", "picaro")], "vecina", enfasis=["cobraba"]),
    X("Mil pesos. Y el saco de huesos va en las piernas.", "silbon", "calle", "noche", "contrapicado", [P("silbon", "centro", "habla", "sonrisa")], "silbon", enfasis=["huesos"]),
    X("El problema es el silbido. Si se oye cerquita, es que está lejos.", "heroe", "calle", "noche", "primer_plano", [P("heroe", "centro", "habla", "sonrisa")], "heroe", enfasis=["lejos"]),
    X("Y si se oye lejos, ya está en la puerta.", "heroe", "sala", "noche", "dos", [P("tio", "izq", "sentado", "feliz", "sorpresa"), P("silbon", "der", "saluda", "sonrisa", mira="izq")], "silbon", enfasis=["puerta"]),
    X("¡Yo lo oí lejísimos y me metí a bañar!", "tio", "calle", "dia", "medio", [P("tio", "centro", "se_asusta", "rabia")], "tio", enfasis=["bañar"]),
    X("Una noche lo paró la policía.", "heroe", "calle", "noche", "dos", [P("policia", "izq", "senala", "rabia", mira="der"), P("silbon", "der", "quieto", "miedo", mira="izq")], "policia", enfasis=["policía"]),
    X("Papeles, caballero.", "policia", "calle", "noche", "contrapicado", [P("policia", "centro", "manos_cintura", "rabia")], "policia", enfasis=["Papeles"]),
    X("Señor agente, yo estoy muerto hace doscientos años.", "silbon", "calle", "noche", "primer_plano", [P("silbon", "centro", "habla", "miedo")], "silbon", enfasis=["muerto"]),
    X("Entonces tiene la licencia vencida.", "policia", "calle", "noche", "primer_plano", [P("policia", "centro", "brazos_cruzados", "picaro")], "policia", enfasis=["vencida"]),
    X("Le pusieron la multa. Y el espanto se puso a llorar.", "heroe", "calle", "noche", "aleja", [P("silbon", "der", "llora", "llanto"), P("nino", "izq", "quieto", "triste")], "silbon", "MULTA: 200 AÑOS SIN LICENCIA", efecto="lagrimas", enfasis=["multa"]),
    X("A mi abuela le dio lástima y lo sentó a comer.", "heroe", "sala", "noche", "dos", [P("abuela", "izq", "muestra", "sonrisa", mano="arepa", mira="der"), P("silbon", "der", "sentado", "triste", mira="izq")], "abuela", enfasis=["lástima"]),
    X("Come, mijo, que estás en los huesos.", "abuela", "sala", "noche", "primer_plano", [P("abuela", "centro", "habla", "sonrisa")], "abuela", enfasis=["huesos"]),
    X("Y del susto de esa multa, los demás mototaxis ya no salen. Por eso,", "heroe", "calle", "noche", "general", [P("silbon", "der", "saluda", "sonrisa"), P("heroe", "izq", "habla", "sonrisa")], "silbon", "MOTOTAXI EL SILBÓN", enfasis=["susto"])]}
for _i, _s in ((1, "susto"), (5, "ding"), (8, "suspenso"), (11, "caja")):
    MODELO_SILBON["escenas"][_i]["sonido"] = _s


REGLAS = {"barrio": """CÓMO ES UNA HISTORIA QUE FUNCIONA (formato BARRIO, comedia)
- Primera frase, máximo 11 palabras, «En este barrio…» con UNA regla absurda (o un espanto de leyenda con un problema de gente común).
- Cada escena empeora la anterior por culpa de la solución: problema → alguien lo arregla → el arreglo sale peor. Cero relleno, cero explicaciones.
- Una frase o situación que se repite 2-3 veces y cada vez cae más duro. Alguien importante llega (policía, alcalde, espanto) y también cae.
- Remate en la penúltima escena: una frase corta que le da la vuelta a todo.
- 14 a 18 escenas, cada una de 4 a 13 palabras. Total 120-155 palabras. Mínimo 3 escenas las dice un personaje en primera persona (campo habla); el resto las narra "heroe". musica: "divertida".""",
"regla": """CÓMO ES UNA HISTORIA QUE FUNCIONA (formato REGLA, cuento en primera persona)
- El narrador ({narra}) cuenta en PRIMERA persona («yo»). Primera frase: «En este barrio…» + una regla mágica simple que le pasa a él o ella, que se entiende en 3 segundos y que un niño puede repetir.
- Primera mitad: la regla da risa. 2-3 consecuencias tontas y concretas, con gente respondiéndole en diálogos cortos.
- Mitad: alguien a quien quiere (la abuela, el tío, un amigo) entra en la regla. Ahí se planta una frase o un objeto.
- Segunda mitad: la misma regla que daba risa lo obliga a escoger entre lo que quiere y la persona que quiere. Nada de villanos de caricatura.
- Golpe: la frase plantada vuelve con otro significado. Se entiende sin explicarla. Nunca digas la moraleja.
- 17 a 22 escenas de 2 a 14 palabras. Total 150-190 palabras. Mínimo 6 escenas son diálogo de personajes (campo habla). musica: "emotiva".
- titulo: TODO EN MAYÚSCULAS, en primera persona, 3 a 7 palabras, termina en 😭 (ej. «NO PUEDO PEDIR PERDÓN 😭»)."""}


# dónde empieza (y cierra) cada video: rota para que no salgan todos en la calle de noche
SITIOS = [("tienda", "dia"), ("pico", "noche"), ("sala", "dia"), ("puesto", "dia"), ("calle", "dia"), ("sala", "noche"), ("tienda", "noche")]


def _prompt(canal, idea):
    formato = idea.get("formato") or "barrio"; narra = idea.get("narra") or "heroe"
    dic = lambda d: "; ".join(f"{k} ({v})" for k, v in d.items())
    m = MODELO_REGLA if formato == "regla" else MODELO_SILBON
    ej = json.dumps({"titulo": m["titulo"], "musica": m.get("musica", "divertida"), "escenas": m["escenas"]}, ensure_ascii=False)
    estructura = REGLAS[formato].replace("{narra}", f'"{narra}": {EL.ELENCO[narra]["desc"]}')
    hechas = "; ".join(canal.get("_hechas") or [])
    sitio, hora = SITIOS[len(canal.get("_hechas") or []) % len(SITIOS)]
    return f"""Eres guionista y director de una serie animada corta del Caribe colombiano: el «Barrio La Bendición». Contado en serio, en costeño de verdad pero que se entienda en toda Latinoamérica.
IDEA: {idea.get('titulo')} — {idea.get('angulo', '')}
CANAL: {canal.get('tema')}. {canal.get('notas', '')}
YA SE HICIERON (no repitas ni la idea ni el remate): {hechas}

{estructura}
- FINAL EN BUCLE, OBLIGATORIO: el video se repite solo. La última escena queda en el mismo set, hora, cámara y personajes de la primera, y su última frase empalma con la primera frase como si siguiera la conversación (o la regla se vuelve a cumplir). Sin despedidas, sin «sígueme», sin preguntarle nada al público: la pregunta va en comentario_fijado.
- ESCENARIOS: la primera y la última escena son en set "{sitio}", hora "{hora}" (ajusta la idea a ese lugar; el ejemplo de abajo pasa en otro, no lo imites en eso). En el video salen mínimo 3 sets distintos, con cambios de día y noche, y nunca más de 3 escenas seguidas en el mismo lugar.
- narra = {narra}: en las escenas narradas, habla = "{narra}".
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
efecto: {', '.join(EL.EFECTOS)} (apagon = se va la luz a mitad de la toma). sonido (solo en 3-6 escenas, donde pasa algo de verdad; "" en las demás): {', '.join(x for x in EL.SONIDOS if x)}. letrero_estilo: {', '.join(EL.ESTILOS_LETRERO)}
- 1 a 3 personajes por toma, cada uno en una pos distinta. foco = el quien más importante. El que habla tiene que salir en la toma (menos el narrador).
- No repitas la misma camara en dos escenas seguidas. letrero: máximo 5 palabras, en 2-4 escenas; "" en las demás. camara letrero solo si hay letrero.

EJEMPLO DEL NIVEL Y DEL FORMATO (no lo copies, inventa otra historia):
{ej}

Responde SOLO JSON: {{"titulo": "máx 60 caracteres, da curiosidad", "descripcion": "1-2 frases", "hashtags": ["5"], "comentario_fijado": "pregunta", "musica": "divertida|emotiva", "escenas": [{{"texto","habla","sonido","enfasis":["1 palabra"],"toma":{{"set","hora","camara","personajes":[{{"quien","pos","accion","emocion","emocion2","mira","mano"}}],"foco","letrero","letrero_estilo","efecto"}}}}]}}"""


def validar(g, narra="heroe"):
    """Cambia todo lo desconocido por algo seguro: el render nunca recibe algo que no exista."""
    de = lambda v, lista, d: v if v in lista else d
    g["escenas"] = [e for e in g.get("escenas", []) if str(e.get("texto", "")).strip()][:23]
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
        e["habla"] = de(e.get("habla"), EL.ELENCO, narra)
        if e["habla"] != narra and e["habla"] not in quienes: ps = ps[:2] + [P(e["habla"], next(x for x in ("centro", "izq", "der") if x not in {q["pos"] for q in ps[:2]}), "habla", "sonrisa")]
        if not ps: ps = [P(narra, "centro", "habla", "sonrisa")]
        let = re.sub(r"\s+", " ", str(t.get("letrero") or "")).strip()[:44]
        cam = de(t.get("camara"), EL.CAMARAS, "medio")
        if cam == "letrero" and not let: cam = "medio"
        if cam == ult and cam != "letrero": cam = {"medio": "contrapicado", "primer_plano": "medio", "dos": "lateral", "general": "aleja"}.get(cam, "medio")
        if len(ps) > 1 and cam in ("medio",): cam = "dos"
        ult = cam
        e["toma"] = {"set": set_, "hora": de(t.get("hora"), ("dia", "noche"), "dia"), "camara": cam, "personajes": ps, "foco": t.get("foco") if t.get("foco") in {p["quien"] for p in ps} else ps[0]["quien"],
                     "letrero": let, "letrero_estilo": de(t.get("letrero_estilo"), EL.ESTILOS_LETRERO, "aviso"), "efecto": de(t.get("efecto"), EL.EFECTOS, "ninguno")}
        v = EL.VOCES[e["habla"]]; emo = next((p["emocion"] for p in ps if p["quien"] == e["habla"]), "sonrisa")
        e["_natural"] = (v[0], v[1], round(min(.9, v[2] + {"rabia": .15, "llanto": .15, "miedo": .12, "sorpresa": .12, "risa": .1, "triste": -.08}.get(emo, 0)), 2))
        e["sonido"] = e.get("sonido") if e.get("sonido") in EL.SONIDOS else ""
        e["_voz"] = EL.ELENCO[e["habla"]]["voz"]; e["visual"] = {"tipo": "base"}; e["sfx"] = "ninguno"
    a, z = g["escenas"][0]["toma"], g["escenas"][-1]["toma"]  # bucle: el último plano calza con el primero
    z.update(set=a["set"], hora=a["hora"], camara=a["camara"])
    ya = {p["quien"]: p for p in z["personajes"]}
    z["personajes"] = [{**p, **({k: ya[p["quien"]][k] for k in ("emocion", "emocion2", "accion")} if p["quien"] in ya else {})} for p in a["personajes"]]; z["foco"] = a["foco"]
    if g.get("musica") not in ("divertida", "emotiva"): g["musica"] = "divertida"
    g["texto_gancho"] = ""; g["_narra"] = narra
    return g


def guion(canal, idea):
    if re.search(r"llorona.*(debe|tienda|f[ií]a)", str(idea.get("titulo", "")).lower()):
        return validar(json.loads(json.dumps(MODELO)))
    if re.search(r"mentira.*se va la luz", str(idea.get("titulo", "")).lower()):
        return validar(json.loads(json.dumps(MODELO_REGLA)))
    if re.search(r"silb[oó]n.*mototax|mototax.*silb[oó]n", str(idea.get("titulo", "")).lower()):
        return validar(json.loads(json.dumps(MODELO_SILBON)))
    from . import gemini
    from .util import DATA, leer_json
    canal = {**canal, "_hechas": [i["titulo"] for i in (leer_json(DATA / "ideas" / f"{canal['id']}.json", {"ideas": []}) or {"ideas": []})["ideas"] if i.get("estado") == "hecho"][-40:]}
    narra = idea.get("narra") if idea.get("narra") in EL.ELENCO else "heroe"
    p = _prompt(canal, idea)
    dic1 = lambda r: next((x for x in r if isinstance(x, dict) and x.get("escenas")), {}) if isinstance(r, list) else (r or {})
    leer = lambda g: "\n".join(f"{k + 1}. [{(e.get('habla') or narra)}] {e.get('texto')}" + (f" (letrero: {e['toma'].get('letrero')})" if (e.get("toma") or {}).get("letrero") else "") for k, e in enumerate(g.get("escenas") or []))
    mejor, nota_m = None, -1
    for intento in range(4):  # render de 2 horas: antes, un editor corrige y un jurado que solo lee la historia le pone nota
        g = dic1(gemini.generar(p, temperatura=1.0))
        if len(g.get("escenas") or []) < 8:
            continue
        try:
            g2 = dic1(gemini.generar(p + "\n\nBORRADOR:\n" + json.dumps(g, ensure_ascii=False) + "\n\nEres el editor más exigente de la serie. Reescribe el borrador completo: que cada escena sea consecuencia de la anterior, que cada personaje hable según su oficio, quita lo que no se entienda o no dé risa, afila el remate, comprueba que la última frase empalme con la primera (léelas seguidas) y que la imagen muestre literalmente lo que se dice. Los letreros solo dicen algo que existiría en ese barrio. Devuelve el JSON completo en el mismo formato.", temperatura=.8))
            if len(g2.get("escenas") or []) >= 10: g = g2
        except Exception as e:
            log("Sin segunda pasada del guion:", str(e)[:120])
        try:
            r = gemini.generar("Eres un espectador latinoamericano que ve este Short por primera vez, y eres difícil de impresionar. EJEMPLO QUE MERECE 9:\n" + leer(MODELO_REGLA if idea.get("formato") == "regla" else MODELO_SILBON)
                               + "\n\nHISTORIA A CALIFICAR:\n" + leer(g) + "\n\nPon nota de 0 a 10: ¿se entiende la regla de una?, ¿cada escena es consecuencia de la anterior?, ¿las frases tienen gramática y sentido?, ¿el remate sorprende?, ¿el final empalma con el principio? Si una sola frase no tiene sentido, máximo 5. Responde SOLO JSON {\"nota\": número, \"falla\": \"lo peor, en una frase\"}", temperatura=.2)
            r = r[0] if isinstance(r, list) else r
            nota = float(r.get("nota") or 0); log(f"📝 guion {intento + 1}: nota {nota} · {str(r.get('falla'))[:140]}")
        except Exception as e:
            log("Sin jurado del guion:", str(e)[:120]); nota = 0
        if nota > nota_m: mejor, nota_m = g, nota
        if nota >= 8: break
    if nota_m < 7:
        raise RuntimeError(f"Ningún guion del Barrio pasó el filtro de calidad (mejor nota {nota_m}); no gasto el render")
    g = mejor
    return validar(g, narra)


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
    from . import ambiente
    clips, n = [], 0
    for i, t in enumerate(spec["tomas"]):
        r = sub / f"clip_{i:02d}.mp4"
        FB._correr(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(n), "-i", str(cuadros / "%05d.jpg"), "-frames:v", str(t["cuadros"]), "-vf", f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5" + (f",eq=brightness=-0.24:contrast=0.72:saturation=0.45:enable='gte(t,{t['dur'] * ambiente.APAGON:.2f})'" if t["efecto"] == "apagon" else "") + ",tpad=stop_mode=clone:stop_duration=0.3", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", str(r)])
        clips.append({"tipo": "video", "ruta": str(r), "dur": t["dur"] + .3, "credito": "animación propia"}); n += t["cuadros"]
    shutil.rmtree(cuadros, ignore_errors=True)
    return clips


IDEAS = """Eres creador de una serie animada del Caribe colombiano («Barrio La Bendición»). Propón {n} ideas nuevas para el formato {formato}.
{que}
Ya existen (no repitas ni te parezcas): {hay}
Cada idea debe caber en una frase que dé ganas de ver el video, poderse mostrar con: {elenco}; lugares: {sets}. Sin marcas, sin personas reales, sin groserías, sin muertes violentas. Ideas propias: no uses historias de otros canales.
Responde SOLO JSON: {{"ideas": [{{"titulo": "...", "angulo": "cómo arranca, cómo empeora, qué frase se planta y cómo es el remate (2-3 frases)", "puntaje": 0-100}}]}}"""
QUE = {"barrio": "Comedia absurda contada en serio: «En este barrio…» + una regla absurda que se sale de control, o un espanto de leyenda (La Llorona, el Silbón, el Hombre Caimán, la Patasola) con problemas de gente común (fiado, recibos, filas, calor).",
       "regla": "Cuento en primera persona: al narrador le toca una regla mágica simple («cada vez que miento se va la luz», «solo puedo decir cada palabra una vez»). Primero da risa, después lo obliga a escoger por alguien que quiere. Título TODO EN MAYÚSCULAS en primera persona, 3-7 palabras, con 😭."}


def siguiente_idea(canal, d):
    """Un video de cada formato por día: se alterna según el último hecho. En el formato «regla» a veces narra Yurleidis (voz de la amiga)."""
    import datetime, uuid
    from . import gemini
    hechas = [i for i in d["ideas"] if i.get("estado") in ("hecho", "en_produccion")]
    ult = max(hechas, key=lambda i: str(i.get("hecha") or ""), default={})
    formato = "regla" if (ult.get("formato") or "barrio") == "barrio" else "barrio"
    pend = lambda: [i for i in d["ideas"] if i.get("estado", "pendiente") == "pendiente" and (i.get("formato") or "barrio") == formato]
    if not pend():
        r = gemini.generar(IDEAS.format(n=8, formato=formato.upper(), que=QUE[formato], hay="; ".join(i["titulo"] for i in d["ideas"])[-3500:], elenco=", ".join(EL.ELENCO), sets=", ".join(EL.SETS)), temperatura=1.1)
        for x in (r.get("ideas") if isinstance(r, dict) else r) or []:
            d["ideas"].append({"id": f"{formato}-{uuid.uuid4().hex[:6]}", "titulo": str(x.get("titulo", ""))[:90], "angulo": str(x.get("angulo", "")), "puntaje": x.get("puntaje", 50), "formato": formato, "estado": "pendiente", "creada": datetime.datetime.utcnow().isoformat() + "Z"})
    i = max(pend(), key=lambda i: float(i.get("puntaje") or 0))
    if formato == "regla" and not i.get("narra"):
        i["narra"] = "vecina" if sum(1 for x in hechas if x.get("formato") == "regla") % 2 else "heroe"
    i["formato"] = formato; i["hecha"] = datetime.datetime.utcnow().isoformat() + "Z"
    return i, d
