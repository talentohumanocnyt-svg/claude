"""Estilo de edición aprendido de videos de referencia: la IA ve los videos y saca una receta concreta
(texto en pantalla, zooms, transiciones, gráficos, sonidos, ritmo) que el motor puede aplicar."""
import datetime, json, re
from . import gemini
from .util import DATA, guardar_json, leer_json, log

UNO = """Eres editor de video senior (estilo YouTube de alta retención). Mira este video con lupa y describe EXACTAMENTE cómo está editado,
para que otro editor lo replique con herramientas automáticas (ffmpeg + gráficos generados + bancos de sonidos). Responde SOLO JSON:
{"tipo":"largo|short","formato":"cómo está construido (narrador en off con personaje animado, facecam, screen recording, b-roll…)",
"ritmo":{"segundos_por_plano":0,"cortes_por_minuto":0,"descripcion":""},
"texto_en_pantalla":{"cuando":"","estilo":"fuente (parecida a: Montserrat Black, Bebas, Anton…), colores, caja/sombra, posición","animacion":"pop, escala, máquina de escribir…","ejemplos":[""]},
"zooms_y_movimiento":"zooms de golpe, punch-in, paneo, shake… y cada cuánto",
"transiciones":["whip, glitch, flash blanco…"],
"graficos":["tipos de gráficos que aparecen: capturas de YouTube Studio, flechas, contadores animados, emojis, memes, mapas, tablas…"],
"personaje_o_mascota":"si hay personaje/avatar: cómo se mueve y cuándo aparece (sin nombrarlo)",
"color_y_look":"paleta, contraste, marcos, fondo",
"sonido":{"musica":"","efectos":["whoosh, pop, ding, riser, bass drop…"],"densidad":"cuántos efectos por minuto"},
"gancho_inicio":"qué pasa en los primeros 10 s",
"retencion":["trucos para que no te vayas: preguntas, cuenta regresiva, open loops…"],
"lo_mas_replicable":["5 cosas concretas que un motor automático puede copiar"],"dificil_de_replicar":["lo que requiere animación a mano"]}"""

SINTESIS = """Estos son análisis de {n} videos de referencia que le gustan al dueño:
{datos}
Fúndelos en UNA receta de edición aplicable por un motor automático (ffmpeg, subtítulos ASS, imágenes/gráficos generados, banco de sonidos).
Responde SOLO JSON: {{"nombre":"nombre corto del estilo","resumen":"2 frases","ritmo_s":0,"zoom":"suave|golpes|constante",
"texto":{{"fuente":"Anton|Archivo Black|Bebas Neue|Poppins ExtraBold|Montserrat Black|Luckiest Guy","color":"#hex","acento":"#hex","caja":"#hex o vacío","posicion":"centro|abajo|arriba","animacion":"pop|escala|tecleo","palabras_por_bloque":0}},
"graficos":["de estos que el motor sabe hacer: contador, flecha, emoji, captura_estudio, tabla, lista, meme, mapa, linea_tiempo, comparacion"],
"transiciones":["whoosh|flash|glitch|zoom|corte"],"sfx_por_minuto":0,"musica":"",
"gancho":"cómo abrir","estructura_largo":"cómo armar un video de 8-12 min con este estilo","reels":"cómo adaptar a reels/shorts",
"mascota":"si conviene una mascota propia y cómo animarla de forma simple","efectos_que_faltan":["recursos (overlays, sonidos, animaciones) que el dueño podría pasar para acercarse más"]}}"""


def analizar(urls, nombre):
    from .referentes import _video_parte
    analisis = []
    for u in urls:
        try:
            parte = _video_parte(u, None, 600)  # basta con los primeros minutos para ver el estilo
            r = gemini.generar([parte, {"text": UNO}], json_mode=True, temperatura=0.3)
            r["url"] = u
            analisis.append(r)
            log(f"🎞 {u}: {str(r.get('formato', ''))[:120]}")
        except Exception as e:
            log("⚠ No pude ver", u, str(e)[:200])
    if not analisis:
        raise RuntimeError("No pude analizar ninguno de esos videos")
    receta = gemini.generar(SINTESIS.format(n=len(analisis), datos=json.dumps(analisis, ensure_ascii=False)[:60000]), json_mode=True, temperatura=0.4)
    clave = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-") or "estilo"
    out = {"nombre": nombre, "fecha": datetime.date.today().isoformat(), "urls": urls, "receta": receta, "videos": analisis}
    guardar_json(DATA / "estilos" / f"{clave}.json", out)
    log("🎞 Receta de edición:", json.dumps(receta, ensure_ascii=False)[:600])
    return out
