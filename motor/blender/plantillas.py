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
