// Renderiza una animación HTML cuadro por cuadro a un mp4 por escena.
// uso: node render.js <pagina.html> <spec.json> <carpeta_salida> <ancho> <alto> <fps> [escala]
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

(async () => {
  const [pagina, specPath, salida, W, H, FPS, ESC, MODO] = process.argv.slice(2);  // MODO=png: cuadros PNG transparentes (personaje)
  const w = +W, h = +H, fps = +FPS, esc = +(ESC || 1);
  const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
  const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--allow-file-access-from-files'] });
  const p = await b.newPage({ viewport: { width: Math.round(w / esc), height: Math.round(h / esc) }, deviceScaleFactor: esc });
  p.on('pageerror', e => console.error('ERROR página:', e.message));
  // servidor local (los módulos JS no cargan desde file://)
  const http = require('http'), dir = path.resolve(path.dirname(path.resolve(pagina)), '..', '..');  // raíz del repo (fuentes en /assets)
  const tipos = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.ttf': 'font/ttf' };
  const srv = http.createServer((q, r) => { const f = path.join(dir, decodeURIComponent(q.url.split('?')[0])); fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': tipos[path.extname(f)] || 'application/octet-stream' }); r.end(d); }); });
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  await p.goto(`http://127.0.0.1:${srv.address().port}/${path.relative(dir, path.resolve(pagina)).split(path.sep).map(encodeURIComponent).join('/')}`);
  await p.waitForFunction(() => window.cargar, null, { timeout: 30000 });
  await p.evaluate(async s => { await window.cargar(s); }, spec);
  const solo = process.env.SOLO ? new Set(process.env.SOLO.split(',').map(Number)) : null;  // para repartir escenas entre varios procesos
  for (let i = 0; i < spec.escenas.length; i++) {
    if (solo && !solo.has(i)) continue;
    const dur = spec.escenas[i].dur, n = Math.max(1, Math.round(dur * fps));
    if (MODO === 'alpha') {  // video con transparencia (gráficos encima del gameplay)
      const out = path.join(salida, `mg_${String(i).padStart(3, '0')}.mov`);
      const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-', '-vf', `scale=${w}:${h}`,
        '-c:v', 'qtrle', '-pix_fmt', 'argb', '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
      for (let f = 0; f < n; f++) {
        await p.evaluate(([i, t]) => window.frame(i, t), [i, f / fps]);
        const img = await p.screenshot({ type: 'png', omitBackground: true });
        if (!ff.stdin.write(img)) await new Promise(r => ff.stdin.once('drain', r));
      }
      ff.stdin.end(); await new Promise(r => ff.on('close', r));
      console.log(`gráfico ${i + 1}/${spec.escenas.length}`); continue;
    }
    if (MODO === 'png') {  // cuadros con transparencia en salida/pose_i/f_000.png
      const dir = path.join(salida, `pose_${i}`); fs.mkdirSync(dir, { recursive: true });
      for (let f = 0; f < n; f++) {
        await p.evaluate(([i, t]) => window.frame(i, t), [i, f / fps]);
        await p.screenshot({ type: 'png', omitBackground: true, path: path.join(dir, `f_${String(f).padStart(3, '0')}.png`) });
      }
      console.log(`pose ${i + 1}/${spec.escenas.length} (${n} cuadros)`); continue;
    }
    const out = path.join(salida, `anim_${String(i).padStart(3, '0')}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-', '-vf', `scale=${w}:${h},format=yuv420p`,
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-r', String(fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = 0; f < n; f++) {
      await p.evaluate(([i, t]) => window.frame(i, t), [i, f / fps]);
      const img = await p.screenshot({ type: 'jpeg', quality: 90 });
      if (!ff.stdin.write(img)) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    await new Promise(r => ff.on('close', r));
    console.log(`escena ${i + 1}/${spec.escenas.length} (${n} cuadros)`);
  }
  await b.close(); srv.close();
})().catch(e => { console.error(e); process.exit(1); });
