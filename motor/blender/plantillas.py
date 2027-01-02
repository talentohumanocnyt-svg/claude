"""Guiones fijos de las plantillas 3D (sin bpy: los lee también el motor normal)."""

# guion fijo de la plantilla (el LLM puede reescribir los textos, no las tomas)
DESLUMBRE = [
    dict(toma='persecucion', texto='De noche vas a sesenta y un carro viene de frente con las luces altas.'),
    dict(toma='pov_encandilado', texto='Te encandila. Por un par de segundos casi no ves nada.', titulo='NO VES NADA'),
    dict(toma='peaton', texto='Y justo ahí, al borde de tu carril, va caminando alguien con ropa oscura.', etiqueta='ESTÁ AQUÍ'),
    dict(toma='cenital', texto='A sesenta recorres diecisiete metros cada segundo. Dos segundos a ciegas son treinta y tres metros.',
         etiqueta='17 m CADA SEGUNDO', titulo2='2 s A CIEGAS|= 33 m'),
    dict(toma='pov_solucion', texto='No mires las luces. Mira la línea blanca de la derecha y suelta el acelerador.', titulo='MIRA LA LÍNEA DERECHA'),
    dict(toma='final', texto='Si no ves, frena.', titulo='SI NO VES, FRENA.'),
]

# 50 km/h = 13,9 m/s · 30 km/h: 8,3 m (reacción de 1 s) + 5 m (frenada) = 13,3 m
FRENADO = [
    dict(toma='calle', texto='Vas a cincuenta por una calle de barrio. Nada raro.'),
    dict(toma='sale', texto='De pronto, alguien sale de entre dos carros parqueados.', etiqueta='TÚ, A 14 METROS'),
    dict(toma='pov', texto='Tu cerebro tarda un segundo en mandar el pie al freno.', titulo='1 SEGUNDO'),
    dict(toma='reaccion', texto='En ese segundo ya recorriste catorce metros. Y todavía no has frenado.', etiqueta='14 m SIN FRENAR'),
    dict(toma='compara', texto='Pero a treinta, en esos mismos catorce metros, ya estarías detenido.', etiqueta='A 30: YA PARÓ', titulo2='A 30 = 13 m|A 50 = 28 m'),
    dict(toma='final', texto='Por eso en el barrio se va a treinta.', titulo='EN EL BARRIO, A 30.'),
]
