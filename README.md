# Fábrica de Shorts

Fábrica automática de videos verticales (Shorts, TikTok, Reels) a costo cero.

- **Panel:** https://talentohumanocnyt-svg.github.io/claude/ (canales, radar viral, plantillas animadas, producir con un clic, galería, ajustes).
- **Motor:** `motor/`. Corre en GitHub Actions: guion con Gemini → voz edge-tts con tiempos por palabra → visuales de Pexels o IA → subtítulos animados `.ass` → edición ffmpeg → música y efectos generados → publicación como *release*.
- **Datos:** `data/` (canales, ideas, videos). El panel y el motor leen y escriben aquí.
- **Plantillas:** `plantillas/plantillas.json` (3 de subtítulos, 3 de edición y la creativa IA). El panel y el motor usan los mismos parámetros.
- **Producción diaria:** todos los días a las 7:37 a. m. (hora de Colombia) se producen los videos de los canales marcados como automáticos.
