"""Elenco y listas cerradas del estilo «Barrio 3D» (sin bpy: también lo usa el guion para validar lo que elige la IA)."""
E = lambda piel, camisa, manga, pant, zap, voz, desc, s=1, **rasgos: dict(piel=piel, camisa=f"camisa_{camisa}.png", manga=manga, pant=pant, zap=zap, voz=voz, desc=desc, s=s,
                                                                        rasgos={"piel": tuple(int(piel[i:i + 2], 16) for i in (0, 2, 4)), **rasgos})
G, S = "es-CO-GonzaloNeural", "es-CO-SalomeNeural"
ELENCO = {  # voz = (voz de Edge, tono, velocidad)
    "heroe": E("E8A97A", "heroe", "12AAAA", "F3E6C8", "E03131", (G, "+12Hz", "+14%"), "Tití, el protagonista y narrador: pelado con capucha de mono tití; metido en todo"),
    "tio": E("B97A4E", "tio", "FAF6EB", "4A5A7B", "8B5A2B", (G, "-22Hz", "+2%"), "el Tío Chepe: sombrero vueltiao y bigote, dueño del picó", bigote=True),
    "seno": E("8F5836", "seno", "F05082", "FFD43B", "FFFFFF", (S, "-14Hz", "+12%"), "la Seño Carmen: vende fritos, no fía ni se asusta de nada", labios=True),
    "nino": E("A86B42", "nino", "FFC428", "2B6CB0", "E8590C", (S, "+48Hz", "+12%"), "Yeison, el niño preguntón", .76),
    "abuela": E("C48A62", "abuela", "B088D6", "6B4C8A", "D9C7E8", (S, "-30Hz", "-6%"), "la Abuela Tomasa: chancleta lista, todo lo cura con VapoRub casero", .88, pelo=(225, 225, 230), gafas=True, arrugas=True),
    "tendero": E("D9A074", "tendero", "F0F0EB", "3B3F4A", "2B2B30", (G, "-8Hz", "+8%"), "el Compadre: dueño de la tienda, lleva el cuaderno de los fiados", bigote=True),
    "policia": E("B97A4E", "policia", "C4E028", "2F4030", "17181C", (G, "-30Hz", "+4%"), "el agente Pacheco: llega cuando ya pasó todo"),
    "vecina": E("E0AC84", "vecina", "FFBE3C", "3C6BC0", "FFFFFF", (S, "+8Hz", "+18%"), "Yurleidis, la vecina chismosa", labios=True),
    "vecino": E("8F5836", "vecino", "EB5A3C", "2B2D42", "FFFFFF", (G, "+2Hz", "+12%"), "un vecino cualquiera"),
    "llorona": E("C9D3E2", "harapo", "E2E6EE", "E2E6EE", "x", (S, "+22Hz", "-12%"), "La Llorona: espanto de vestido blanco y pelo largo, muy sentida", 1.06, espanto=True, sincejas=True),
    "caiman": E("5FA35A", "caiman", "5FA35A", "5FA35A", "4A8A48", (G, "-40Hz", "-4%"), "el Hombre Caimán de Plato: medio caimán, galán y conversador", 1.05),
    "silbon": E("A9A3A0", "silbon", "2C2834", "1E1B24", "17151C", (G, "-45Hz", "-14%"), "el Silbón: flaco, altísimo, sombrero ancho y un saco de huesos", 1.16, espanto=True),
}
EMOCIONES = ["risa", "sonrisa", "feliz", "triste", "llanto", "sorpresa", "miedo", "rabia", "picaro"]
ACCIONES = {"quieto": "de pie, respira", "habla": "gesticula con las manos", "saluda": "levanta la mano", "senala": "señala a otro", "camina": "entra caminando", "corre": "corre en el sitio hacia la cámara", "salta": "brinca de emoción",
            "se_asusta": "brinca y manos arriba", "llora": "manos a la cara, sacude los hombros", "rie": "se dobla de risa", "sentado": "en silla plástica", "baila": "baila champeta", "flota": "flota (espantos)", "brazos_cruzados": "no cede",
            "manos_cintura": "regaña", "piensa": "mano en la barbilla", "muestra": "muestra lo que tiene en la mano", "desmayado": "tirado en el piso", "canta": "canta con micrófono", "cocina": "detrás del puesto"}
POSICIONES = ["centro", "izq", "der", "izq_fondo", "der_fondo", "puesto", "mostrador"]
MIRADAS = ["camara", "izq", "der"]
MANOS = ["nada", "arepa", "cuaderno", "microfono", "billetes", "celular", "chancleta", "escoba"]
SETS = {"calle": "la calle del barrio, con loma de casas", "puesto": "la misma calle junto al puesto de fritos", "pico": "la calle junto al picó", "sala": "sala de una casa", "tienda": "dentro de la tienda, con mostrador y estantes"}
CAMARAS = {"general": "se ve todo", "medio": "de la cintura para arriba", "primer_plano": "la cara", "contrapicado": "desde abajo, heroico", "dos": "dos personas conversando", "lateral": "gira alrededor", "letrero": "el letrero llena la pantalla", "aleja": "empieza cerca y se aleja"}
EFECTOS = ["ninguno", "lluvia", "confeti", "billetes", "lagrimas", "notas", "apagon"]
SONIDOS = ["", "susto", "golpe", "caja", "giro", "pop", "error", "suspenso", "ding"]
# voces reales con permiso: (muestra en data/voces, semitonos, energía)
VOCES = {"heroe": ("diego", 1.2, .62), "tio": ("diego", -3.2, .5), "tendero": ("diego", -1.6, .55), "policia": ("diego", -4.2, .5), "vecino": ("diego", 2.6, .6),
         "caiman": ("diego", -5.2, .5), "silbon": ("diego", -6, .45), "vecina": ("amiga", 0, .65), "seno": ("amiga", -2.2, .6), "abuela": ("amiga", -3.4, .45), "nino": ("amiga", 3.8, .65), "llorona": ("amiga", 1.2, .8)}
ESTILOS_LETRERO = ["aviso", "cuaderno", "verde", "fiesta"]
