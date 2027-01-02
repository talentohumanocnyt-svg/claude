/* Fábrica de Shorts — panel. Todo corre en tu navegador; los datos viven en tu repositorio de GitHub. */
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---------- repositorio ----------
const REPO = (() => {
  const h = location.hostname.match(/^([\w-]+)\.github\.io$/);
  const seg = location.pathname.split('/').filter(Boolean)[0];
  return h ? { o: h[1], r: seg || `${h[1]}.github.io` } : { o: 'talentohumanocnyt-svg', r: 'claude' };
})();
const LS = {
  get: k => { try { return localStorage.getItem('fabrica.' + k) || ''; } catch { return ''; } },
  set: (k, v) => { try { localStorage.setItem('fabrica.' + k, v); } catch { } },
};
let BUFFER = [];
const cfg = { token: LS.get('token'), gemini: LS.get('gemini'), pexels: LS.get('pexels'), ytId: LS.get('ytId'), ytSecret: LS.get('ytSecret'), cfId: LS.get('cfId'), cfTok: LS.get('cfTok'), ttKey: LS.get('ttKey'), ttSec: LS.get('ttSec'), buffer: LS.get('buffer'), sfx: LS.get('sfx'), metaId: LS.get('metaId'), metaSec: LS.get('metaSec'), metaCfg: LS.get('metaCfg'), sketch: LS.get('sketch') };
const REDIRECT = location.origin + location.pathname.replace(/index\.html$/, '');

let PL = null, CANALES = [], VIDEOS = [], CONFIG = {}, RUNS = [], activo = LS.get('canal');

function toast(msg, ms = 3200) {
  const t = $('#toast'); t.innerHTML = msg; t.classList.add('ver');
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('ver'), ms);
}

async function gh(path, { method = 'GET', body } = {}) {
  const r = await fetch(`https://api.github.com${path}`, {
    method, body: body ? JSON.stringify(body) : undefined,
    headers: { Accept: 'application/vnd.github+json', ...(cfg.token ? { Authorization: `Bearer ${cfg.token}` } : {}), 'X-GitHub-Api-Version': '2022-11-28' },
  });
  if (!r.ok) { const e = new Error(`GitHub ${r.status}: ${(await r.text()).slice(0, 200)}`); e.status = r.status; throw e; }
  return r.status === 204 ? null : r.json();
}
const b64d = s => new TextDecoder().decode(Uint8Array.from(atob(s.replace(/\n/g, '')), c => c.charCodeAt(0)));
const b64e = s => { const b = new TextEncoder().encode(s); let x = ''; b.forEach(c => x += String.fromCharCode(c)); return btoa(x); };

async function leer(path, defecto) {
  try {
    if (cfg.token) {
      const d = await gh(`/repos/${REPO.o}/${REPO.r}/contents/${path}?ref=main&t=${Date.now()}`);
      return { data: JSON.parse(b64d(d.content)), sha: d.sha };
    }
    const r = await fetch(`https://raw.githubusercontent.com/${REPO.o}/${REPO.r}/main/${path}?t=${Date.now()}`);
    if (!r.ok) throw new Error(r.status);
    return { data: await r.json(), sha: null };
  } catch (e) { return { data: defecto, sha: null }; }
}

// lee lo último, aplica el cambio y guarda (reintenta si el motor escribió al mismo tiempo)
async function cambiar(path, defecto, fn, msg) {
  if (!cfg.token) { irA('ajustes'); throw new Error('Primero conecta tu GitHub en Ajustes'); }
  for (let k = 0; k < 4; k++) {
    let sha = null, data = defecto;
    try { const d = await gh(`/repos/${REPO.o}/${REPO.r}/contents/${path}?ref=main&t=${Date.now()}`); sha = d.sha; data = JSON.parse(b64d(d.content)); } catch (e) { if (e.status !== 404) throw e; }
    const nuevo = fn(structuredClone(data)) ?? data;
    try {
      await gh(`/repos/${REPO.o}/${REPO.r}/contents/${path}`, { method: 'PUT', body: { message: msg, content: b64e(JSON.stringify(nuevo, null, 2)), sha: sha || undefined, branch: 'main' } });
      return nuevo;
    } catch (e) { if (![409, 422].includes(e.status)) throw e; await sleep(800 * (k + 1)); }
  }
  throw new Error('No pude guardar (conflicto). Intenta de nuevo.');
}

async function lanzar(inputs) {
  if (!cfg.token) { irA('ajustes'); throw new Error('Conecta tu GitHub en Ajustes'); }
  await gh(`/repos/${REPO.o}/${REPO.r}/actions/workflows/fabrica.yml/dispatches`, { method: 'POST', body: { ref: 'main', inputs } });
  setTimeout(cargarRuns, 2500); setTimeout(cargarRuns, 7000);
}

async function guardarSecreto(nombre, valor) {
  const pk = await gh(`/repos/${REPO.o}/${REPO.r}/actions/secrets/public-key`);
  const llave = Uint8Array.from(atob(pk.key), c => c.charCodeAt(0));
  const cif = cajaSellada(new TextEncoder().encode(valor), llave);
  let b = ''; cif.forEach(x => b += String.fromCharCode(x));
  await gh(`/repos/${REPO.o}/${REPO.r}/actions/secrets/${nombre}`, { method: 'PUT', body: { encrypted_value: btoa(b), key_id: pk.key_id } });
}

// ---------- YouTube ----------
function conectarYouTube(cid) {
  if (!cfg.ytId || !cfg.ytSecret) { irA('ajustes'); throw new Error('Primero pon el ID y el secreto de Google en Ajustes → YouTube'); }
  const p = new URLSearchParams({ client_id: cfg.ytId, redirect_uri: REDIRECT, response_type: 'code', access_type: 'offline', prompt: 'consent select_account',
    scope: 'https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly', state: 'yt:' + cid });
  location.href = 'https://accounts.google.com/o/oauth2/v2/auth?' + p;
}
function conectarTikTok(cid) {
  if (!cfg.ttKey) { irA('ajustes'); throw new Error('Primero pon el Client Key de TikTok en Ajustes'); }
  const p = new URLSearchParams({ client_key: cfg.ttKey, scope: 'user.info.basic,video.upload', response_type: 'code', redirect_uri: REDIRECT, state: 'tt:' + cid, disable_auto_auth: '1' });
  location.href = 'https://www.tiktok.com/v2/auth/authorize/?' + p;
}
async function terminarOAuth() {
  const q = new URLSearchParams(location.search), code = q.get('code'), st = q.get('state') || '', err = q.get('error');
  if (st.startsWith('mt:')) {
    history.replaceState(null, '', REDIRECT);
    if (err || !code) { toast('⚠ No se conectó Instagram/Facebook (' + esc(q.get('error_description') || err || 'cancelado') + ')', 7000); return; }
    try { await lanzar({ accion: 'meta_conectar', canal: st.slice(3), idea: JSON.stringify({ code, redirect: REDIRECT }), cantidad: '1' }); toast('📸 Conectando Instagram y Facebook… en 1 minuto aparece en la página Clipper.', 9000); }
    catch (e) { toast('⚠ ' + esc(e.message), 8000); }
    return;
  }
  if (st.startsWith('fb:')) {
    history.replaceState(null, '', REDIRECT);
    if (err || !code) { toast('⚠ No se conectó la página (' + esc(q.get('error_description') || err || 'cancelado') + ')', 7000); return; }
    const pid = st.slice(3), pag = (await leer('data/facebook/paginas.json', { paginas: [] })).data.paginas.find(x => x.id === pid);
    try { await lanzar({ accion: 'meta_conectar', canal: 'fbp-' + pid, idea: JSON.stringify({ code, redirect: REDIRECT, pagina: pag?.nombre_fb || pag?.nombre || '' }), cantidad: '1' }); toast('📘 Conectando tu página de Facebook… en 1 minuto aparece conectada.', 9000); }
    catch (e) { toast('⚠ ' + esc(e.message), 8000); }
    setTimeout(() => irA('facebook'), 400);
    return;
  }
  if (st.startsWith('tt:')) {
    history.replaceState(null, '', REDIRECT);
    if (err || !code) { toast('⚠ No se conectó TikTok (' + esc(err || 'cancelado') + ')', 6000); return; }
    try { await lanzar({ accion: 'tiktok_conectar', canal: st.slice(3), idea: JSON.stringify({ code, redirect: REDIRECT }), cantidad: '1' }); toast('📲 Conectando TikTok… en 1 minuto aparece conectado en el canal.', 8000); }
    catch (e) { toast('⚠ ' + esc(e.message), 8000); }
    return;
  }
  if (!st.startsWith('yt:')) return;
  history.replaceState(null, '', REDIRECT);
  if (err || !code) { toast('⚠ No se conectó YouTube (' + esc(err || 'cancelado') + ')', 6000); return; }
  const cid = st.slice(3);
  toast('🔗 Conectando YouTube…', 20000);
  try {
    const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ code, client_id: cfg.ytId, client_secret: cfg.ytSecret, redirect_uri: REDIRECT, grant_type: 'authorization_code' }) });
    const d = await r.json();
    if (!d.refresh_token) throw new Error(d.error_description || d.error || 'Google no entregó el permiso permanente; intenta de nuevo');
    const ch = await (await fetch('https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true', { headers: { Authorization: 'Bearer ' + d.access_token } })).json();
    const info = ch.items?.[0];
    if (!info) throw new Error('Esa cuenta no tiene canal de YouTube');
    const actual = CANALES.find(c => c.id === cid);
    const usados = CANALES.filter(c => c.id !== cid).map(c => c.yt_slot).filter(Boolean);
    const slot = actual?.yt_slot || [1, 2, 3, 4, 5, 6, 7, 8, 9, 10].find(n => !usados.includes(n));
    if (!slot) throw new Error('Ya tienes 10 canales conectados a YouTube (es el máximo)');
    await guardarSecreto('YT_' + slot, d.refresh_token);
    const dd = await cambiar('data/canales.json', { canales: [] }, x => {
      const c = x.canales.find(c => c.id === cid);
      if (c) { delete c.yt_caido; c.yt_slot = slot; c.youtube = { id: info.id, nombre: info.snippet.title, foto: info.snippet.thumbnails?.default?.url || '' }; c.yt_publicar ||= 'manual'; c.yt_visibilidad ||= 'public'; c.yt_hora ||= '18:00'; }
      return x;
    }, 'YouTube conectado');
    CANALES = dd.canales;
    toast(`✅ YouTube conectado: <b>${esc(info.snippet.title)}</b>`, 6000);
  } catch (e) { toast('⚠ ' + esc(e.message), 9000); }
}

// ---------- Gemini ----------
let MODELOS = null;
const MUERTOS = new Set();
async function modelos() {
  if (MODELOS) return MODELOS;
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=${cfg.gemini}`);
  if (!r.ok) throw new Error('La clave de Gemini no funciona (' + r.status + ')');
  const d = await r.json();
  const ver = n => { const m = n.match(/gemini-(\d+(?:\.\d+)?)/); return m ? +m[1] : 0; };
  const todos = (d.models || []).filter(m => (m.supportedGenerationMethods || []).includes('generateContent')).map(m => m.name.split('/').pop())
    .filter(n => n.includes('flash') && !/lite|image|tts|live|audio|exp|thinking|8b|embed|omni|computer|robotics/.test(n));
  // primero los estables (tienen cupo gratis), luego los de prueba
  const estables = todos.filter(n => !n.includes('preview') && ver(n) > 0).sort((a, b) => ver(b) - ver(a));
  const prueba = todos.filter(n => n.includes('preview')).sort((a, b) => ver(b) - ver(a));
  MODELOS = [...new Set(['gemini-2.5-flash', ...estables, 'gemini-flash-latest', ...prueba].filter(n => todos.includes(n) || n === 'gemini-flash-latest'))];
  return MODELOS;
}
function sacarJSON(t) {
  t = t.trim().replace(/^```(?:json)?/, '').replace(/```$/, '').trim();
  try { return JSON.parse(t); } catch { }
  for (const [a, b] of [['{', '}'], ['[', ']']]) { const i = t.indexOf(a), j = t.lastIndexOf(b); if (i >= 0 && j > i) try { return JSON.parse(t.slice(i, j + 1)); } catch { } }
  throw new Error('La IA no devolvió datos válidos, intenta otra vez');
}
async function gemini(prompt, { buscar = false, temp = 0.9 } = {}) {
  if (!cfg.gemini) { irA('ajustes'); throw new Error('Falta tu clave de Gemini en Ajustes'); }
  const errores = [];
  // 1º con búsqueda en Google (si se pidió); si no hay cupo, 2º con el conocimiento de la IA
  for (const conBusqueda of buscar ? [true, false] : [false]) {
    const cuerpo = { contents: [{ role: 'user', parts: [{ text: conBusqueda ? prompt : prompt + '\n(Usa tu conocimiento más reciente.)' }] }], generationConfig: { temperature: temp } };
    if (conBusqueda) cuerpo.tools = [{ google_search: {} }]; else cuerpo.generationConfig.responseMimeType = 'application/json';
    for (const m of await modelos()) {
      if (MUERTOS.has(m + conBusqueda)) continue;
      for (let k = 0; k < 2; k++) {
        let r;
        try { r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${m}:generateContent?key=${cfg.gemini}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) }); }
        catch (e) { errores.push(`${m}: sin conexión`); break; }
        if (r.ok) {
          const d = await r.json();
          try {
            const c = d.candidates[0];
            const res = sacarJSON(c.content.parts.map(p => p.text || '').join(''));
            const fuentes = (c.groundingMetadata?.groundingChunks || []).map(x => x.web).filter(Boolean).map(w => ({ titulo: w.title, url: w.uri }));
            if (buscar && !conBusqueda) toast('ℹ Hoy no queda cupo de búsqueda en Google; la IA usó su propio conocimiento.', 6000);
            return { res, fuentes };
          } catch (e) { errores.push(`${m}: respuesta incompleta`); continue; }
        }
        const txt = await r.text();
        errores.push(`${m}: ${r.status}`);
        if (r.status === 429 && /limit: 0|limit":0|free_tier/i.test(txt)) { MUERTOS.add(m + conBusqueda); break; }
        if (r.status === 429 || r.status >= 500) { if (k === 0) { await sleep(5000); continue; } break; }
        break;
      }
    }
  }
  console.warn('Gemini:', errores);
  throw new Error('Gemini sin cupo ahora mismo (' + errores.slice(-3).join(' · ') + '). Espera un minuto y vuelve a intentar.');
}
const IDIOMA_TXT = { es: 'español latino neutro', en: 'English (US)', pt: 'português do Brasil', de: 'Deutsch', fr: 'français', it: 'italiano' };
const canalTxt = c => `Canal: ${c.nombre}\nTema/nicho: ${c.tema}\nPúblico: ${c.publico || 'general'}\nIdioma de publicación: ${IDIOMA_TXT[c.idioma] || c.idioma}\nEstrategia: ${c.estrategia === 'creativa' ? 'ideas novedosas y creativas, ángulos que nadie está haciendo' : 'replicar formatos que YA funcionan en otros idiomas/canales'}\nNotas del dueño: ${c.notas || '-'}`;

// ---------- imágenes para vistas previas ----------
const IMG_CACHE = {};
async function imagenes(tema = 'cinematic') {
  const k = tema.toLowerCase();
  if (IMG_CACHE[k]) return IMG_CACHE[k];
  let urls = [];
  if (cfg.pexels) {
    try {
      const r = await fetch(`https://api.pexels.com/v1/search?query=${encodeURIComponent(tema)}&orientation=portrait&per_page=8`, { headers: { Authorization: cfg.pexels } });
      if (r.ok) urls = (await r.json()).photos.map(p => p.src.portrait);
    } catch { }
  }
  if (!urls.length) urls = [0, 1, 2, 3, 4, 5].map(i => `https://picsum.photos/seed/${encodeURIComponent(k)}${i}/540/960`);
  return IMG_CACHE[k] = urls;
}

// ---------- datos ----------
const canal = () => CANALES.find(c => c.id === activo) || CANALES[0];
async function cargarTodo() {
  const pl = await fetch('plantillas.json?t=' + Date.now()).catch(() => null);
  PL = pl && pl.ok ? await pl.json() : (await leer('plantillas/plantillas.json', {})).data;
  CANALES = (await leer('data/canales.json', { canales: [] })).data.canales || [];
  VIDEOS = (await leer('data/videos.json', { videos: [] })).data.videos || [];
  try { BUFFER = (await leer('data/buffer.json', { cuentas: [] })).data.cuentas || []; } catch { }
  CONFIG = (await leer('data/config.json', {})).data || {};
  if (!CANALES.find(c => c.id === activo) && CANALES[0]) activo = CANALES[0].id;
  pintarSelector();
  arrancarDia();
  cargarIdentidades().then(n => { pintarSelector(); if (n && ['canales', 'producir'].includes(vistaActual) && !$('.capa-modal')) irA(vistaActual); });
}
// el reloj de GitHub a veces se duerme horas: al abrir el panel, si hoy no ha arrancado la producción, se arranca
async function arrancarDia() {
  try {
    const hoy = new Date(Date.now() - 5 * 3600e3).toISOString().slice(0, 10);
    if (!cfg.token || !CANALES.some(c => c.auto) || LS.get('dia-arrancado') === hoy) return;
    if ((await leer('data/estado.json', {})).data.ult_diario !== hoy) { await lanzar({ accion: 'diario', canal: '', idea: '', cantidad: '1' }); toast('🗓 Arranqué la producción de hoy.', 6000); }
    LS.set('dia-arrancado', hoy);
  } catch (e) { /* la próxima vez */ }
}
// cada canal con su color, para no confundirlos en ninguna pantalla
function colorHash(id) { let h = 0; for (const ch of String(id || '')) h = (h * 31 + ch.charCodeAt(0)) % 360; return `hsl(${h} 75% 58%)`; }
function colorCanal(id) { return COLORES[id] || colorHash(id); }
// ---------- identidad de cada canal: su foto (de YouTube, TikTok o la página de Facebook) y su color ----------
const COLORES = {};
const enfoque = c => c?.enfoque || (c?.meta && !c?.youtube && !c?.tiktok ? 'facebook' : 'video');
function fotoCanal(c) {
  if (!c) return '';
  const abs = u => u && !/^https?:/.test(u) ? `https://raw.githubusercontent.com/${REPO.o}/${REPO.r}/main/${u}` : u;
  if (c.foto) return abs(c.foto);
  const fb = abs(c.meta?.foto) || (c.meta?.pagina_id ? `https://graph.facebook.com/${c.meta.pagina_id}/picture?type=large` : '');
  return enfoque(c) === 'facebook' ? (fb || c.youtube?.foto || '') : (c.youtube?.foto || fb || c.tiktok?.foto || '');
}
function iniciales(n) { return String(n || '?').split(/\s+/).filter(w => w.length > 2 || /^[A-ZÁÉÍÓÚ]/.test(w)).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '?'; }
function avatarCanal(c, tam = 40) {
  const f = fotoCanal(c), col = colorCanal(c?.id);
  return `<span class="avatar" style="width:${tam}px;height:${tam}px;font-size:${Math.round(tam * .38)}px;--c:${col};background-color:${col}">${esc(iniciales(c?.nombre))}${f ? `<img src="${esc(f)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
}
function leerColor(url) {  // color dominante (el más vivo) de la foto del canal
  return new Promise(res => {
    const img = new Image(); img.crossOrigin = 'anonymous'; img.referrerPolicy = 'no-referrer';
    img.onload = () => { try {
      const cv = document.createElement('canvas'); cv.width = cv.height = 28; const x = cv.getContext('2d'); x.drawImage(img, 0, 0, 28, 28);
      const d = x.getImageData(0, 0, 28, 28).data; let mejor = null, pm = -1;
      const cubos = {};
      for (let i = 0; i < d.length; i += 4) { const [r, g, b] = [d[i], d[i + 1], d[i + 2]]; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), sat = mx ? (mx - mn) / mx : 0;
        if (mx < 45 || sat < .28) continue; const k = `${r >> 5}-${g >> 5}-${b >> 5}`; (cubos[k] ||= { n: 0, r: 0, g: 0, b: 0, s: 0 }); const q = cubos[k]; q.n++; q.r += r; q.g += g; q.b += b; q.s += sat; }
      for (const q of Object.values(cubos)) { const p = q.n * (q.s / q.n) ** 2; if (p > pm) { pm = p; mejor = q; } }
      if (!mejor) return res(null);
      let [r, g, b] = [mejor.r / mejor.n, mejor.g / mejor.n, mejor.b / mejor.n]; const mx = Math.max(r, g, b); if (mx < 170) { const f = 170 / mx; r *= f; g *= f; b *= f; }
      res(`rgb(${Math.min(255, r | 0)} ${Math.min(255, g | 0)} ${Math.min(255, b | 0)})`);
    } catch { res(null); } };
    img.onerror = () => res(null); img.src = url;
  });
}
async function cargarIdentidades() {
  let nuevos = 0;
  await Promise.all(CANALES.map(async c => {
    const f = fotoCanal(c); if (c.color) { COLORES[c.id] = c.color; return; } if (!f) return;
    const k = 'col:' + c.id + ':' + f.slice(-40), guardado = LS.get(k);
    if (guardado) { COLORES[c.id] = guardado; return; }
    const col = await leerColor(f); if (col) { COLORES[c.id] = col; LS.set(k, col); nuevos++; }
  }));
  return nuevos;
}
function textoSobre(col) {  // negro o blanco según qué tan claro sea el color
  const m = String(col).match(/\d+(\.\d+)?/g); if (!m) return '#07080c';
  let [r, g, b] = m.map(Number); if (/hsl/.test(col)) return '#07080c';
  return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? '#07080c' : '#ffffff';
}
function aplicarTema() {
  const c = canal(), col = c ? colorCanal(c.id) : '#7CFF4F', R = document.documentElement.style;
  R.setProperty('--canal', col); R.setProperty('--canal-txt', textoSobre(col)); R.setProperty('--canal-suave', `color-mix(in srgb, ${col} 16%, transparent)`);
}
function redesMini(c) {
  return `<span class="redes-mini"><span class="red yt ${c.youtube ? 'on' : ''}" title="YouTube${c.youtube ? ': ' + esc(c.youtube.nombre) : ' sin conectar'}">▶</span><span class="red tt ${c.tiktok ? 'on' : ''}" title="TikTok${c.tiktok ? ': @' + esc(c.tiktok.nombre) : ' sin conectar'}">♪</span><span class="red ig ${c.meta?.instagram ? 'on' : ''}" title="Instagram${c.meta?.instagram ? ': @' + esc(c.meta.instagram) : ' sin conectar'}">◎</span><span class="red fb ${c.meta ? 'on' : ''}" title="Facebook${c.meta ? ': ' + esc(c.meta.pagina) : ' sin conectar'}">f</span></span>`;
}
function menuCanales(ancla) {
  $('.menu-canales')?.remove();
  const m = document.createElement('div'); m.className = 'menu-canales';
  const item = c => `<button data-c="${c.id}" class="${c.id === activo ? 'sel' : ''}">${avatarCanal(c, 34)}<span><b>${esc(c.nombre)}</b><small>${esc(PL.idiomas[c.idioma] || c.idioma)} · ${esc((c.tema || '').slice(0, 34))}</small></span></button>`;
  const v = CANALES.filter(c => enfoque(c) !== 'facebook'), f = CANALES.filter(c => enfoque(c) === 'facebook');
  m.innerHTML = `${v.length ? `<h4>▶ YouTube y TikTok</h4>${v.map(item).join('')}` : ''}${f.length ? `<h4>📘 Páginas de Facebook</h4>${f.map(item).join('')}` : ''}
    <button data-todos style="margin-top:6px;color:var(--suave)"><span class="avatar" style="width:34px;height:34px;--c:#555;background:var(--panel2);color:var(--texto)">＋</span><span><b>Ver todos los canales</b></span></button>`;
  document.body.appendChild(m);
  const r = ancla.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = (r.bottom + 6) + 'px';
  if (r.bottom + m.offsetHeight > innerHeight) m.style.top = Math.max(8, r.top - m.offsetHeight - 6) + 'px';
  $$('[data-c]', m).forEach(b => b.onclick = () => { activo = b.dataset.c; LS.set('canal', activo); m.remove(); pintarSelector(); irA(vistaActual === 'canales' ? 'producir' : vistaActual); });
  $('[data-todos]', m).onclick = () => { m.remove(); irA('canales'); };
  setTimeout(() => document.addEventListener('click', function fuera(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener('click', fuera); } }), 0);
}
function marcaCanal(c, tam = 12) { return c ? `<span class="punto-canal" style="width:${tam}px;height:${tam}px;background:${colorCanal(c.id)}"></span>` : ''; }
// la misma cuenta de YouTube/TikTok/Facebook conectada en otro canal
function cuentaRepetida(c, red) {
  const clave = x => red === 'youtube' ? x.youtube?.id : red === 'tiktok' ? x.tiktok?.nombre : x.meta?.pagina;
  const v = clave(c); if (!v) return null;
  return CANALES.find(x => x.id !== c.id && clave(x) === v) || null;
}
function avisoRepetida(c, red) {
  const otro = cuentaRepetida(c, red); if (!otro) return '';
  const como = red === 'tiktok' ? 'En la app o web de TikTok cambia a la otra cuenta (o cierra sesión) y toca «Reconectar». En el sandbox, esa cuenta debe estar en «Target users».'
    : red === 'youtube' ? 'Toca «Reconectar» y, cuando Google pregunte, elige el otro canal o cuenta de marca.' : 'En Facebook entra con quien administra la otra página, o escribe su nombre exacto en el canal.';
  return `<div class="aviso" style="margin:10px 0 0">⚠ Esta misma cuenta ya está conectada en ${marcaCanal(otro)} <b>${esc(otro.nombre)}</b>: los dos canales publicarían en el mismo lugar. ${como}</div>`;
}

function pintarSelector() {
  aplicarTema();
  const bc = $('#cambiar-canal'), cc = canal();
  if (bc) { bc.innerHTML = cc ? `${avatarCanal(cc, 38)}<span class="nom"><b>${esc(cc.nombre)}</b><small>${enfoque(cc) === 'facebook' ? '📘 Página de Facebook' : '▶ YouTube · TikTok'}</small></span>` : '<span class="nom"><b>Sin canales</b></span>'; bc.onclick = e => { e.stopPropagation(); if (CANALES.length) menuCanales(bc); }; }
  const s = $('#selcanal');
  const ca = CANALES.find(x => x.id === activo);
  s.style.borderLeft = ca ? `6px solid ${colorCanal(ca.id)}` : '';
  s.innerHTML = CANALES.length ? CANALES.map(c => `<option value="${c.id}" ${c.id === activo ? 'selected' : ''}>${esc(c.nombre)}</option>`).join('') : '<option>Sin canales</option>';
  s.disabled = !CANALES.length;
}

async function cargarRuns() {
  if (!cfg.token) return;
  try {
    const d = await gh(`/repos/${REPO.o}/${REPO.r}/actions/workflows/fabrica.yml/runs?per_page=60`);
    const antes = RUNS.filter(r => r.status !== 'completed').map(r => r.id);
    RUNS = d.workflow_runs || [];
    const terminados = RUNS.filter(r => antes.includes(r.id) && r.status === 'completed');
    if (terminados.length) {
      VIDEOS = (await leer('data/videos.json', { videos: [] })).data.videos || [];
      if (vistaActual === 'videos') verVideos(); else if (vistaActual === 'producir' && $('#historial')) listaVideos($('#historial'), () => VIDEOS.filter(v => v.canal === activo), true);
      terminados.forEach(r => toast(r.conclusion === 'success' ? '🎬 ¡Video listo! Míralo en <b>Videos</b>' : '⚠ Una producción falló. Revisa el detalle.', 6000));
    }
    pintarPill();
    if (vistaActual === 'producir') pintarCola();
  } catch (e) { console.warn(e); }
}
function pintarPill() {
  const p = $('#pill'), vivos = RUNS.filter(r => r.status !== 'completed');
  if (!cfg.token) { p.className = 'pill mal'; p.innerHTML = '<span class="pt"></span>Sin conectar'; return; }
  if (vivos.length) { p.className = 'pill vivo'; p.innerHTML = `<span class="pt"></span>Produciendo ${vivos.length}`; }
  else { p.className = 'pill ok'; p.innerHTML = '<span class="pt"></span>Listo'; }
}
setInterval(() => { if (RUNS.some(r => r.status !== 'completed') || vistaActual === 'producir') cargarRuns(); }, 9000);

// ---------- navegación ----------
let vistaActual = 'producir', VISTAS_VIVAS = [];
const VISTAS = { producir: verProducir, calendario: () => verCalendario(), ideas: verIdeas, canales: verCanales, plantillas: verPlantillas, videos: verVideos, ajustes: verAjustes };
function irA(v) {
  vistaActual = v;
  $$('nav button').forEach(b => b.classList.toggle('activo', b.dataset.v === (v === 'plantillas' ? 'estudio' : v === 'facebook' ? 'canales' : v)));
  VISTAS_VIVAS.forEach(x => x.destruir()); VISTAS_VIVAS = [];
  VISTAS[v]();
  window.scrollTo(0, 0);
}
function vista(el, opts) { const v = crearVista(el, opts); VISTAS_VIVAS.push(v); return v; }
async function conCarga(btn, fn) {
  const txt = btn.innerHTML; btn.disabled = true; btn.classList.add('girando');
  try { return await fn(); } catch (e) { toast('⚠ ' + esc(e.message), 7000); console.error(e); } finally { btn.disabled = false; btn.classList.remove('girando'); btn.innerHTML = txt; }
}
const nombreSub = c => c.plantilla?.creativa ? 'Creativa IA' : (c.plantilla?.usar_guardado && c.plantilla?.estilo_ia ? (c.plantilla.estilo_ia.nombre || 'Estilo fijo') : (PL.subtitulos[c.plantilla?.subtitulos]?.nombre || 'Karaoke Viral'));
const nombreEd = c => c.plantilla?.creativa || (c.plantilla?.usar_guardado && c.plantilla?.estilo_ia) ? '' : (PL.edicion[c.plantilla?.edicion]?.nombre || 'Dinámica Viral');
function estilosDe(c) {
  const p = c?.plantilla || {};
  let s = PL.subtitulos[p.subtitulos] || PL.subtitulos.karaoke, e = PL.edicion[p.edicion] || PL.edicion.dinamica;
  if ((p.creativa || p.usar_guardado) && p.estilo_ia) { s = { ...s, ...p.estilo_ia.subtitulos }; e = { ...e, ...p.estilo_ia.edicion }; }
  return { s, e };
}

// ================= PRODUCIR =================
function verProducir() {
  const m = $('main');
  if (!CANALES.length) {
    m.innerHTML = `${avisoConexion()}<div class="vacio"><h2>Tu fábrica está lista para arrancar</h2><p>Crea tu primer canal: tú eliges el tema, el idioma, la voz y las plantillas. O deja que la IA te muestre nichos con buen RPM y poca competencia.</p>
    <div class="fila" style="justify-content:center;margin-top:18px"><button class="btn pri gde" id="nuevo">＋ Crear canal</button><button class="btn gde" id="descubrir">🧭 Descubrir nichos con IA</button></div></div>`;
    $('#nuevo').onclick = () => editarCanal(null);
    $('#descubrir').onclick = () => { irA('canales'); setTimeout(() => $('#btn-desc')?.click(), 50); };
    return;
  }
  const c = canal();
  const vids = VIDEOS.filter(v => v.canal === c.id), semana = vids.filter(v => Date.now() - new Date(v.fecha) < 7 * 864e5).length;
  const vistas = vids.reduce((a, v) => a + (v.youtube?.stats?.vistas || 0), 0);
  m.innerHTML = `${avisoConexion()}
  <div class="hero">${avatarCanal(c, 86)}
    <div><div class="sub" style="margin:0">${enfoque(c) === 'facebook' ? '📘 Página de Facebook' : '▶ Canal de shorts'} · ${esc(PL.idiomas[c.idioma] || c.idioma)}</div><h1>${esc(c.nombre)}</h1>
      <div class="sub" style="margin:0 0 10px">${esc(c.tema || '')}</div>
      <div class="fila">${redesMini(c)}<button class="btn mini" id="h-ajustes">⚙ Ajustes y conexiones</button></div></div>
    <div class="acciones">
      <button class="btn pri gde" id="crear">🎬 Crear video ahora</button>
      <div class="fila"><select id="cant" style="width:auto"><option value="1">1 video</option><option value="2">2 videos</option><option value="3">3 videos</option><option value="5">5 videos</option></select>
      <button class="btn" id="mi-idea" style="flex:1">✍ Con mi idea</button></div>
      ${enfoque(c) === 'facebook' ? '<button class="btn" id="ir-posts">🖼 Posts con imágenes de la página</button>' : '<button class="btn" id="crear-largo">🎞 Video largo + sus shorts</button>'}
    </div>
  </div>
  <div class="kpis"><div class="kpi"><b>${vids.length}</b><small>videos hechos</small></div><div class="kpi"><b>${semana}</b><small>esta semana</small></div>
    <div class="kpi"><b>${vistas.toLocaleString('es-CO')}</b><small>vistas en YouTube</small></div><div class="kpi"><b>${c.auto ? (c.por_dia || 1) + '/día' : 'Manual'}</b><small>${c.auto ? 'piloto automático' : 'produce cuando tú digas'}</small></div></div>
  <div id="caja-idea" class="tarjeta oculto" style="margin-top:12px"><label style="margin-top:0">¿De qué quieres el video? (un tema o una idea, como se la dirías a un editor)</label>
    <textarea id="txt-idea" placeholder="Ej: la verdadera razón por la que los faraones tenían mascotas"></textarea>
    <div class="fila" style="margin-top:10px"><button class="btn pri" id="crear-idea">Crear este video</button></div></div>
  ${resumenCanal(c)}
  <details class="tarjeta plegable" style="margin-top:12px"><summary><b>🎮 Editar un gameplay</b> <span class="ayuda">— tus grabaciones crudas convertidas en shorts</span></summary><p class="sub" style="margin:10px 0 10px">Sube tu grabación cruda a Drive (Compartir → «Cualquier persona con el enlace»), pega el enlace y di en qué enfocarse. La IA ve todo el video, saca los mejores momentos y los edita como shorts.</p>
    <div class="dos"><div><input type="url" id="gp-url" placeholder="https://drive.google.com/file/d/…"></div><div><input type="text" id="gp-tema" placeholder="Ej: las muertes más chistosas, el bug del pico, reacciones"></div></div>
    <div class="fila" style="margin-top:10px"><select id="gp-n" style="width:auto">${[1, 2, 3, 4, 5].map(n => `<option ${n === 3 ? 'selected' : ''}>${n}</option>`).join('')}</select><span class="ayuda" style="margin:0">shorts</span><button class="btn pri" id="gp-ir">🎮 Editar gameplay</button></div></details>
  <div id="en-marcha"></div>
  <h2>Videos de este canal</h2><div id="historial"></div>
  <details class="tarjeta plegable" style="margin-top:22px"><summary><b>⚙ Procesos de este canal</b> <span class="ayuda">— lo que la fábrica ha hecho</span></summary><div class="cola" id="cola" style="margin-top:12px"><div class="sub">Cargando…</div></div></details>`;
  listaVideos($('#historial'), () => VIDEOS.filter(v => v.canal === c.id), true);
  $('#h-ajustes').onclick = () => editarCanal(c);
  if ($('#ir-posts')) $('#ir-posts').onclick = e => conCarga(e.currentTarget, async () => {
    const pags = (await leer('data/facebook/paginas.json', { paginas: [] })).data.paginas || [];
    const nom = (c.meta?.pagina || c.fb_nombre || c.nombre || '').toLowerCase();
    const p = pags.find(x => (x.meta?.pagina || x.nombre_fb || x.nombre || '').toLowerCase() === nom);
    if (p) { LS.set('fbpag', p.id); irA('facebook'); }
    else { irA('facebook'); setTimeout(() => { $('#fb-nueva')?.click(); toast('Esta página todavía no hace posts con imágenes: llena el nombre y conéctala para activarlos.', 8000); }, 400); }
  });
  $('#crear').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'producir', canal: c.id, idea: '', cantidad: $('#cant').value }); toast('🚀 En producción. Tarda unos 3 a 8 minutos por video.'); });
  $('#mi-idea').onclick = () => $('#caja-idea').classList.toggle('oculto');
  $('#gp-ir').onclick = e => conCarga(e.currentTarget, async () => {
    const url = $('#gp-url').value.trim(); if (!/^https?:\/\//.test(url)) throw new Error('Pega el enlace del video');
    await lanzar({ accion: 'gameplay', canal: c.id, idea: JSON.stringify({ url, tema: $('#gp-tema').value.trim(), n: +$('#gp-n').value }), cantidad: '1' });
    toast('🎮 Editando tu gameplay (10-30 min según lo largo). Los clips aparecen en Videos.', 8000);
  });
  if ($('#crear-largo')) $('#crear-largo').onclick = e => conCarga(e.currentTarget, async () => { const t = $('#txt-idea')?.value.trim() || ''; await lanzar({ accion: 'largo', canal: c.id, idea: t.slice(0, 300), cantidad: '1' }); toast(`🎞 Haciendo un video largo de ${c.largo_minutos || 10} min y ${c.shorts_por_largo || 4} shorts que llevan a él (tarda 40-90 min).`, 9000); });
  $('#crear-idea').onclick = e => conCarga(e.currentTarget, async () => { const t = $('#txt-idea').value.trim(); if (!t) throw new Error('Escribe la idea'); await lanzar({ accion: 'producir', canal: c.id, idea: t.slice(0, 300), cantidad: '1' }); $('#txt-idea').value = ''; toast('🚀 Produciendo tu idea'); });
  if ($('#act-stats')) $('#act-stats').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'metricas', canal: '', idea: '', cantidad: '1' }); toast('📊 Actualizando vistas (1 min)…'); });
  pintarCola(); cargarRuns();
}
function statsDe(cid) { return VIDEOS.filter(v => v.canal === cid && v.youtube?.stats); }
function resumenCanal(c) {
  const vs = statsDe(c.id);
  if (!c.youtube) return '';
  if (!vs.length) return `<div class="tarjeta" style="margin-top:12px"><b>Resultados en YouTube</b><p class="sub" style="margin:4px 0 0">Cuando subas videos, aquí verás sus vistas. Se actualizan solas cada mañana y la IA aprende de ellas para las próximas ideas.</p></div>`;
  const tot = vs.reduce((a, v) => a + v.youtube.stats.vistas, 0), mejor = [...vs].sort((a, b) => b.youtube.stats.vistas - a.youtube.stats.vistas)[0];
  const porEstilo = {}; vs.forEach(v => { const e = v.estilo || '—'; (porEstilo[e] ||= []).push(v.youtube.stats.vistas); });
  const est = Object.entries(porEstilo).map(([e, l]) => [e, l.reduce((a, b) => a + b, 0) / l.length]).sort((a, b) => b[1] - a[1])[0];
  return `<div class="tarjeta" style="margin-top:12px"><div class="fila" style="justify-content:space-between"><b>Resultados en YouTube</b><button class="btn mini" id="act-stats">↻ Actualizar</button></div>
    <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(160px,1fr));margin-top:10px">
    <div><div class="nicho"><span class="rpm">${tot.toLocaleString('es-CO')}</span><small class="sub" style="margin:0">vistas en ${vs.length} videos</small></div></div>
    <div><div class="nicho"><span class="rpm">${Math.round(tot / vs.length).toLocaleString('es-CO')}</span><small class="sub" style="margin:0">promedio por video</small></div></div>
    <div><b style="font-size:13px">Mejor video</b><div class="ayuda">${esc(mejor.titulo)} · ${mejor.youtube.stats.vistas.toLocaleString('es-CO')} vistas</div></div>
    <div><b style="font-size:13px">Estilo que más rinde</b><div class="ayuda">${esc(est[0])}</div></div></div>
    <p class="ayuda">La IA usa estos resultados para elegir las próximas ideas y guiones.</p></div>`;
}
function avisoConexion() {
  const caidos = CANALES.filter(c => c.yt_caido);
  const yt = caidos.length ? `<div class="aviso" style="border-color:var(--rojo)"><b>⚠ YouTube le quitó el permiso a ${caidos.map(c => '«' + esc(c.nombre) + '»').join(', ')}</b> y los videos no se están subiendo.<br>
    Pasa porque la app de Google está en modo «Prueba» (el permiso dura solo 7 días). Arréglalo una vez y para siempre:<br>
    1. Abre <a href="https://console.cloud.google.com/auth/audience" target="_blank" rel="noopener">Google Auth Platform → Público</a> y toca <b>Publicar app</b> → Confirmar.<br>
    2. Toca aquí: ${caidos.map(c => `<button class="btn mini pri" onclick="conCarga(this, async () => conectarYouTube('${c.id}'))">🔗 Reconectar ${esc(c.nombre)}</button>`).join(' ')}<br>
    <small>Si Google dice «app no verificada», toca <b>Configuración avanzada → Ir a Fábrica</b>: es tu propia app. Después ve al Calendario y dale «Aprobar y programar los listos» para subir lo que quedó pendiente.</small></div>` : '';
  if (cfg.token) return yt;  // Gemini en el navegador solo hace falta para los botones de ideas: el motor usa su propia clave
  return yt + `<div class="aviso">Falta conectar GitHub (sin eso el panel no puede crear ni guardar nada). Toma 2 minutos: <a href="#" onclick="irA('ajustes');return false">ir a Ajustes</a>.</div>`;
}
function pintarCola() {
  const el = $('#cola'); if (!el) return;
  if (!cfg.token) { el.innerHTML = '<div class="sub">Conecta GitHub en Ajustes para ver las producciones.</div>'; return; }
  const mias = RUNS.filter(r => (r.display_title || '').split(' ')[1] === activo), viva = mias.find(r => r.status !== 'completed' && /^(producir|clips|largo|gameplay)/.test(r.display_title));
  if ($('#en-marcha')) $('#en-marcha').innerHTML = viva ? `<div class="aviso" style="border-color:var(--canal)">🎬 <b>${viva.status === 'queued' ? 'Hay un video en cola' : 'Haciendo un video ahora mismo'}</b>${viva.status === 'queued' ? '' : ` · va en el minuto ${Math.max(0, Math.round((Date.now() - new Date(viva.run_started_at || viva.created_at)) / 60000))}`}. Aparece abajo cuando termine.</div>` : '';
  if (!mias.length) { el.innerHTML = '<div class="sub">Nada reciente en este canal.</div>'; return; }
  el.innerHTML = mias.slice(0, 8).map(r => {
    const vivo = r.status !== 'completed', ok = r.conclusion === 'success';
    const ini = new Date(r.run_started_at || r.created_at), min = Math.max(0, (Date.now() - ini) / 60000);
    const partes = (r.display_title || '').split(' ');
    const cn = CANALES.find(c => c.id === partes[1]);
    let titulo = r.event === 'schedule' ? 'Producción diaria' : r.event === 'push' || partes[0] === 'demo' ? 'Prueba del motor' : partes[0] === 'subir' ? 'Subiendo a YouTube' : partes[0] === 'metricas' ? 'Actualizando estadísticas' : partes[0] === 'largo' ? 'Video largo' + (cn ? ' · ' + cn.nombre : '') : partes[0] === 'productos' ? 'Leyendo productos' + (cn ? ' · ' + cn.nombre : '') : partes[0] === 'formula' || partes[0] === 'referentes' ? 'Aprendiendo fórmulas' + (cn ? ' · ' + cn.nombre : '') : partes[0] === 'gameplay' ? 'Gameplay' + (cn ? ' · ' + cn.nombre : '') : partes[0].startsWith('tiktok') ? 'TikTok' : partes[0] === 'publicar_ya' ? '🚀 Publicando' : partes[0] === 'retocar' ? '✏ Corrigiendo un video' : partes[0] === 'retirar' ? '✋ Quitando de la programación' : partes[0] === 'clips' ? '✂ Haciendo clips' : partes[0] === 'meta_conectar' ? '📘 Conectando Facebook' : partes[0] === 'buffer_conectar' ? '📲 Conectando TikTok automático' : partes[0] === 'facebook' ? '📘 Posts de Facebook' : partes[0] === 'fb_estudiar' ? '📘 Estudiando páginas de referencia' : partes[0] === 'fb_programar' ? '📘 Programando posts' : partes[0] === 'fb_reels' ? '🎬 Reels de Facebook' : partes[0] === 'referencia' ? '🧲 Estudiando canales de referencia' + (cn ? ' · ' + cn.nombre : '') : partes[0] === 'clonar_canal' ? '🧲 Creando canal desde un referente' : partes[0] === 'calendario' ? 'Calendario' + (cn ? ' · ' + cn.nombre : '') : (partes[0] === 'radar' ? 'Buscando ideas' : 'Video') + (cn ? ' · ' + cn.nombre : '');
    const estado = vivo ? (r.status === 'queued' ? 'En cola' : `Produciendo · ${min.toFixed(0)} min`) : ok ? 'Listo ✔' : r.conclusion === 'cancelled' ? 'Cancelado' : 'Falló';
    return `<div class="trabajo"><div class="info"><b>${esc(titulo)}</b><small>${ini.toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' })} · ${estado}</small>
      ${vivo ? `<div class="barrita"><i style="width:${Math.min(95, 8 + min * 14)}%"></i></div>` : ''}</div>
      <a class="btn mini" href="${r.html_url}" target="_blank" rel="noopener">Detalle</a></div>`;
  }).join('');
}

// ================= IDEAS =================
async function radarCanal(c, datos) {
const hoy = new Date().toISOString().slice(0, 10);
  const vs = statsDe(c.id).sort((a, b) => b.youtube.stats.vistas - a.youtube.stats.vistas);
  const res_ = vs.length >= 3 ? `\n\nRESULTADOS REALES DE ESTE CANAL (repite lo que funcionó, evita lo que no):\n${vs.slice(0, 5).map(v => `- "${v.titulo}" → ${v.youtube.stats.vistas} vistas`).join('\n')}\nPeores:\n${vs.slice(-3).map(v => `- "${v.titulo}" → ${v.youtube.stats.vistas} vistas`).join('\n')}` : '';
  const prods = c.estilo_visual === 'ugc' ? ((await leer(`data/productos/${c.id}.json`, { productos: [] })).data.productos || []).filter(p => p.activo !== false) : [];
  const forms = ((await leer(`data/formulas/${c.id}.json`, { formulas: [] })).data.formulas || []).filter(f => f.activo !== false);
  let extra = '';
  if (prods.length) extra += `\n\nEs un canal UGC (reseñas/recomendaciones de productos). Investiga también qué formatos UGC están pegando AHORA en inglés (TikTok Made Me Buy It, POV, "apps que no sabías que existían", antes/después, review honesta, "stop doing X, use Y"), en especial con herramientas y productos de IA. Cada idea es para UNO de estos productos (su id en "producto"); reparte entre todos:\n${JSON.stringify(prods.map(p => ({ id: p.id, nombre: p.nombre, que_es: p.que_es, angulos: (p.angulos || []).slice(0, 6) })))}`;
  extra += await refsTxt(c);
  if (forms.length) extra += `\n\nFórmulas virales ya aprendidas de videos en inglés (asigna a cada idea la que mejor encaje en "formula"):\n${JSON.stringify(forms.map(f => ({ id: f.id, nombre: f.nombre, gancho: f.gancho?.tipo })))}`;
  const prompt = `Eres un estratega de contenido viral para YouTube Shorts, TikTok y Reels. Hoy es ${hoy}.\n${canalTxt(c)}${res_}\n\nInvestiga con la búsqueda de Google qué está funcionando AHORA (últimas semanas) en este nicho en canales de habla inglesa y de otros idiomas (inglés, portugués, hindi, coreano, japonés, alemán…): formatos, ganchos, temas y series que acumulan millones de vistas.\nLuego propone 8 ideas concretas de shorts para ESTE canal, adaptadas a su idioma, que se puedan producir solo con narración + imágenes/video de stock o IA (sin grabar personas).\nNo repitas: ${JSON.stringify(datos.ideas.map(i => i.titulo).slice(-60))}${extra}\n\nResponde SOLO con JSON válido: {"ideas":[{"titulo":"título del short en el idioma del canal (máx 70 caracteres)","gancho":"primera frase exacta que se dice en el segundo 0 (idioma del canal)","angulo":"de qué trata y cómo se cuenta, 1-2 frases en español","referencia":"qué canal/video/tendencia lo inspira y en qué idioma","por_que":"por qué va a funcionar, 1 frase en español","formato":"lista|historia|dato curioso|misterio|ranking|explicación","producto":"id del producto (solo UGC)","formula":"id de fórmula (si hay)","puntaje":0-100}]}`;
  const { res, fuentes } = await gemini(prompt, { buscar: true, temp: 1 });
  const nuevas = (res.ideas || res || []).map(i => ({ ...i, id: hoy.replace(/-/g, '') + '-' + Math.random().toString(36).slice(2, 8), estado: 'pendiente', creada: new Date().toISOString(), fuentes: fuentes.slice(0, 6) }));
  return await cambiar(`data/ideas/${c.id}.json`, { ideas: [] }, d => { d.ideas.push(...nuevas); return d; }, `💡 ${nuevas.length} ideas para ${c.nombre}`);
}

async function verIdeas() {
  const m = $('main');
  if (!CANALES.length) { m.innerHTML = '<div class="vacio"><h2>Primero crea un canal</h2></div>'; return; }
  const c = canal();
  m.innerHTML = `<h1>🧠 Aprender · ${esc(c.nombre)}</h1><p class="sub">Lo que la fábrica estudia para que este canal haga videos virales: canales que imita, recetas de videos que explotaron e ideas nuevas. Todo se usa solo al producir.</p>
  <div class="pestanas" data-grupo="aprender"><button data-t="ref">🧲 Canales de referencia</button><button data-t="for">🧬 Fórmulas virales</button><button data-t="ide">💡 Ideas</button></div>
  <section data-t="ref"><div id="referencias"></div></section>
  <section data-t="for"><div id="formulas"></div></section>
  <section data-t="ide"><p class="sub" style="margin:0 0 12px">La IA busca en internet qué está explotando ahora sobre <b>${esc(c.tema)}</b> (y en tus canales de referencia) y lo adapta a <b>${esc(c.nombre)}</b>.</p>
  <div class="fila"><button class="btn pri gde" id="radar">🔎 Buscar ideas virales ahora</button><select id="filtro" style="width:auto"><option value="pendiente">Pendientes</option><option value="todas">Todas</option><option value="hecho">Hechas</option><option value="error">Con error</option></select></div>
  <div id="lista" class="grid" style="margin-top:18px;grid-template-columns:1fr"></div></section>`;
  pestanas($('main'), 'aprender');
  pintarFormulas(c); pintarReferencias(c);
  let datos = (await leer(`data/ideas/${c.id}.json`, { ideas: [] })).data;
  const pintar = () => {
    const f = $('#filtro').value;
    const ls = datos.ideas.filter(i => f === 'todas' || (i.estado || 'pendiente') === f || (f === 'pendiente' && i.estado === 'en_produccion')).sort((a, b) => (b.puntaje || 0) - (a.puntaje || 0));
    $('#lista').innerHTML = ls.length ? ls.map(i => `<div class="tarjeta idea"><div class="puntaje ${i.puntaje >= 80 ? 'alto' : ''}">${i.puntaje ?? '–'}</div><div>
      <div class="fila" style="justify-content:space-between"><h3 style="margin:0">${esc(i.titulo)}</h3><span class="estado ${i.estado || ''}">${esc((i.estado || 'pendiente').replace('_', ' '))}</span></div>
      ${i.gancho ? `<div class="gancho">“${esc(i.gancho)}”</div>` : ''}<p>${esc(i.angulo || '')}</p>
      ${i.referencia ? `<p>📈 <b>Inspiración:</b> ${esc(i.referencia)}</p>` : ''}${i.producto || i.formula ? `<div class="chips" style="margin:4px 0">${i.producto ? `<span class="chip">🛍 ${esc(i.producto)}</span>` : ''}${i.formula ? '<span class="chip a">🧬 con fórmula viral</span>' : ''}</div>` : ''}${i.por_que ? `<p>💡 ${esc(i.por_que)}</p>` : ''}
      ${i.error ? `<p style="color:var(--rojo)">⚠ ${esc(i.error)}</p>` : ''}
      <div class="fuentes">${(i.fuentes || []).slice(0, 4).map(f => `<a href="${esc(f.url)}" target="_blank" rel="noopener">↗ ${esc((f.titulo || 'fuente').slice(0, 40))}</a>`).join('')}</div>
      <div class="fila" style="margin-top:8px">${i.estado === 'hecho' ? `<button class="btn mini" onclick="irA('videos')">Ver video</button>` : `<button class="btn mini pri" data-prod="${i.id}">🎬 Producir esta</button>`}
      ${i.estado !== 'hecho' ? `<button class="btn mini" data-desc="${i.id}">Descartar</button>` : ''}</div></div></div>`).join('')
      : '<div class="vacio">No hay ideas aquí. Dale a «Buscar ideas virales ahora».</div>';
    $$('[data-prod]').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'producir', canal: c.id, idea: b.dataset.prod, cantidad: '1' }); toast('🚀 Produciendo esa idea'); }));
    $$('[data-desc]').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => {
      datos = await cambiar(`data/ideas/${c.id}.json`, { ideas: [] }, d => { d.ideas.forEach(i => { if (i.id === b.dataset.desc) i.estado = 'descartada'; }); return d; }, 'Idea descartada'); pintar();
    }));
  };
  $('#filtro').onchange = pintar; pintar();
  $('#radar').onclick = e => conCarga(e.currentTarget, async () => {
    toast('🔎 Investigando tendencias… (20-60 s)', 60000);
    const antes = datos.ideas.length;
    datos = await radarCanal(c, datos);
    const nuevas = { length: datos.ideas.length - antes };
    $('#filtro').value = 'pendiente'; pintar(); toast(`💡 ${nuevas.length} ideas nuevas`);
  });
}

// pestañas simples: <div class="pestanas" data-grupo="x"><button data-t="a">…</button></div> + <section data-t="a">…</section>
function pestanas(raiz, grupo, defecto) {
  const bar = $(`.pestanas[data-grupo="${grupo}"]`, raiz); if (!bar) return;
  const ir = t => { $$('button', bar).forEach(b => b.classList.toggle('activo', b.dataset.t === t)); $$(':scope > section[data-t], .editor section[data-t]', raiz).forEach(x => x.classList.toggle('oculto', x.dataset.t !== t)); LS.set('pest.' + grupo, t); };
  $$('button', bar).forEach(b => b.onclick = () => ir(b.dataset.t));
  const guard = LS.get('pest.' + grupo);
  ir($$('button', bar).some(b => b.dataset.t === guard) ? guard : (defecto || $('button', bar).dataset.t));
}

async function refsTxt(c) {  // para el radar de ideas del navegador
  if (!(c.referencias || []).length) return '';
  const d = (await leer(`data/referencias/${c.id}.json`, { canales: [] })).data;
  const rs = (d.canales || []).filter(r => r.perfil && c.referencias.includes(r.url)).slice(0, 3)
    .map(r => ({ canal: r.nombre, formato: r.perfil.formato, temas_ganadores: r.perfil.temas_ganadores, patron_titulos: r.perfil.patron_titulos, sus_mas_vistos: (r.top || []).slice(0, 8).map(t => `${t.titulo} (${(t.vistas || 0).toLocaleString('es-CO')})`) }));
  return rs.length ? `\n\nCANALES DE REFERENCIA del dueño (este canal debe parecerse a ellos: mismo formato, tipo de temas y de títulos; la mayoría de las ideas deben salir de aquí, pero NUNCA un video suyo copiado):\n${JSON.stringify(rs)}` : '';
}

async function pintarReferencias(c) {
  const el = $('#referencias'); if (!el) return;
  const d = (await leer(`data/referencias/${c.id}.json`, { canales: [] })).data;
  const refs = c.referencias || [];
  const fmt = n => Number(n || 0).toLocaleString('es-CO');
  el.innerHTML = `<div class="tarjeta"><b>Canales que este canal debe imitar</b>
    <p class="ayuda" style="margin:4px 0 10px">Pega el enlace de canales de <b>YouTube</b> o perfiles de <b>TikTok</b> que ya la rompen en tu tema (uno por línea). La fábrica lee todos sus videos, ve cuáles explotan, saca su receta (gancho, ritmo, estructura, títulos) y tus videos copian ese <b>formato</b> con contenido propio. No resube sus videos: eso tumba el canal por derechos de autor. Se re-estudian solos cada semana.</p>
    <textarea id="r-urls" placeholder="https://www.youtube.com/@canal\nhttps://www.tiktok.com/@usuario">${esc(refs.join('\n'))}</textarea>
    <div class="fila" style="margin-top:10px"><button class="btn pri" id="r-guardar">🧲 Guardar y estudiar</button>${refs.length ? '<button class="btn" id="r-otra">↻ Volver a estudiar</button>' : ''}</div></div>
    <div class="tarjeta" style="margin-top:12px"><div class="fila" style="justify-content:space-between"><div><b>🔍 Encontrar canales que la rompen en otros idiomas</b>
      <div class="ayuda" style="margin:2px 0 0">Busca videos recientes en inglés, portugués y otros idiomas con muchas más vistas que suscriptores («outliers»): fórmulas probadas que nadie ha hecho en español.</div></div>
      <div class="fila"><select id="r-fmt" style="width:auto"><option value="todos">Shorts y largos</option><option value="short">Solo shorts</option><option value="largo">Solo largos</option></select><button class="btn" id="r-buscar">🔍 Buscar</button></div></div>
      ${(d.descubiertos || []).length ? `<div class="ayuda" style="margin-top:8px">Encontrados el ${esc(d.descubiertos_fecha || '')}:</div>${d.descubiertos.map((x, i) => `<div class="fila" style="justify-content:space-between;border-top:1px solid var(--linea);padding:8px 0;margin-top:6px">
        <div style="flex:1;min-width:220px"><b>${esc(x.nombre)}</b> <span class="chip v">${x.outlier}x</span> <span class="chip">${esc((x.idioma || '').toUpperCase())}</span> <span class="ayuda">${fmt(x.subs)} subs</span>
        ${x.mejor ? `<div class="ayuda" style="margin:2px 0 0">🔥 <a href="${esc(x.mejor.url)}" target="_blank" rel="noopener">${esc(x.mejor.titulo)}</a> · ${fmt(x.mejor.vistas)} vistas</div>` : ''}</div>
        <div class="fila">${refs.includes(x.url) ? '<span class="chip v">Ya es referente</span>' : `<button class="btn mini pri" data-rusar="${esc(x.url)}">＋ Usar de referente</button>`}<button class="btn mini" data-rclon="${esc(x.url)}">🧲 Canal nuevo así</button></div></div>`).join('')}` : ''}</div>
    ${(d.canales || []).filter(r => refs.includes(r.url)).map(r => {
      const p = r.perfil || {};
      return `<div class="tarjeta" style="margin-top:12px"><div class="fila" style="justify-content:space-between"><div><h3 style="margin:0">${r.plataforma === 'tiktok' ? '📲' : '▶'} ${esc(r.nombre || r.url)}</h3>
        <div class="ayuda" style="margin:2px 0 0">${r.seguidores ? fmt(r.seguidores) + ' seguidores · ' : ''}${r.total_videos || 0} videos leídos · ${r.formulas || 0} recetas aprendidas · ${esc(r.actualizado || '')}</div></div><a class="btn mini" href="${esc(r.url)}" target="_blank" rel="noopener">Abrir ↗</a></div>
        ${r.error ? `<div class="ayuda" style="color:var(--rojo)">⚠ ${esc(r.error)}</div>` : ''}
        ${p.formato ? `<p style="margin:10px 0 4px"><b>Formato:</b> ${esc(p.formato)}</p>` : ''}${p.por_que_funciona ? `<p class="ayuda" style="margin:0">${esc(Array.isArray(p.por_que_funciona) ? p.por_que_funciona.join(' · ') : p.por_que_funciona)}</p>` : ''}
        ${(p.temas_ganadores || []).length ? `<div class="chips">${p.temas_ganadores.map(t => `<span class="chip v">${esc(t)}</span>`).join('')}</div>` : ''}
        ${(r.top || []).length ? `<details style="margin-top:6px"><summary class="ayuda" style="cursor:pointer">Sus videos más vistos</summary>${r.top.slice(0, 10).map(t => `<div class="ayuda">👁 ${fmt(t.vistas)} · <a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.titulo)}</a></div>`).join('')}</details>` : ''}
        ${(p.ideas_para_nosotros || []).length ? `<details open style="margin-top:6px"><summary class="ayuda" style="cursor:pointer">Ideas con su mismo formato para ti</summary>${p.ideas_para_nosotros.map((t, i) => `<div class="fila" style="justify-content:space-between;margin-top:6px"><span style="flex:1;font-size:14px">${esc(t)}</span><button class="btn mini pri" data-rprod="${esc(t)}">🎬 Producir</button></div>`).join('')}</details>` : ''}</div>`;
    }).join('')}
    ${refs.length && !(d.canales || []).some(r => refs.includes(r.url)) ? '<div class="ayuda" style="margin-top:10px">Todavía no se han estudiado. Toca «Guardar y estudiar» (tarda 3-8 min).</div>' : ''}`;
  const estudiar = async urls => {
    const dd = await cambiar('data/canales.json', { canales: [] }, x => { const cc = x.canales.find(y => y.id === c.id); if (cc) cc.referencias = urls; return x; }, `Referencias de ${c.nombre}`);
    CANALES = dd.canales; c.referencias = urls;
    if (urls.length) { await lanzar({ accion: 'referencia', canal: c.id, idea: '', cantidad: '2' }); toast('🧲 Estudiando tus canales de referencia: sus videos más vistos, títulos y recetas (3-8 min). Vuelve aquí para ver lo que aprendió.', 9000); }
    else toast('Referencias borradas');
    pintarReferencias(c);
  };
  $('#r-guardar').onclick = e => conCarga(e.currentTarget, async () => {
    const urls = [...new Set($('#r-urls').value.split(/[\s,]+/).map(u => u.trim()).filter(u => /^https?:\/\/(www\.|m\.)?(youtube\.com|youtu\.be|tiktok\.com)\//.test(u)))].slice(0, 5);
    if (!urls.length && $('#r-urls').value.trim()) throw new Error('Pega enlaces de canales de YouTube (youtube.com/@…) o de TikTok (tiktok.com/@…)');
    await estudiar(urls);
  });
  if ($('#r-otra')) $('#r-otra').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'referencia', canal: c.id, idea: '', cantidad: '2' }); toast('🧲 Re-estudiando (3-8 min)', 6000); });
  $('#r-buscar').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'descubrir_ref', canal: c.id, idea: $('#r-fmt').value, cantidad: '1' }); toast('🔍 Buscando canales outlier en otros idiomas (2-4 min). Vuelve aquí para ver la lista.', 8000); });
  $$('[data-rusar]', el).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await estudiar([...new Set([...(c.referencias || []), b.dataset.rusar])].slice(0, 5)); }));
  $$('[data-rclon]', el).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'clonar_canal', canal: '', idea: `${b.dataset.rclon}|${c.idioma || 'es'}`, cantidad: '1' }); toast('🧲 Armando un canal nuevo con ese formato (3-8 min). Aparece en Canales.', 8000); }));
  $$('[data-rprod]', el).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'producir', canal: c.id, idea: b.dataset.rprod.slice(0, 300), cantidad: '1' }); toast('🚀 Produciendo esa idea'); }));
}

async function pintarProductos(c, capa) {
  const el = $('#f-plista', capa); if (!el) return;
  let d = (await leer(`data/productos/${c.id}.json`, { productos: [] })).data;
  const pintar = () => {
    el.innerHTML = d.productos.length ? d.productos.map(p => `<div class="trabajo" style="align-items:flex-start"><div class="info"><b>${esc(p.nombre || p.carpeta)}</b>
      <small>${esc(p.que_es || '')}</small><div class="chips" style="margin:4px 0 0"><span class="chip">📷 ${(p.medios || []).filter(m => m.tipo === 'foto').length} fotos</span><span class="chip">🎬 ${(p.medios || []).filter(m => m.tipo === 'video').length} videos</span><span class="chip">${p.usos || 0} videos hechos</span>${(p.obligatorio_mostrar || []).length ? `<span class="chip a" title="${esc((p.obligatorio_mostrar || []).join(' · '))}">✔ ${(p.obligatorio_mostrar || []).length} cosas que mostrar</span>` : ''}${(p.prohibido || []).length ? `<span class="chip" title="${esc((p.prohibido || []).join(' · '))}">⛔ ${(p.prohibido || []).length} prohibidos</span>` : ''}</div></div>
      <label class="interruptor" style="margin:0"><input type="checkbox" data-pact="${esc(p.id)}" ${p.activo !== false ? 'checked' : ''}><span></span></label></div>`).join('')
      : '<div class="ayuda" style="margin:0">Aún no hay productos leídos.</div>';
    $$('[data-pact]', el).forEach(x => x.onchange = () => conCarga(x.parentElement, async () => {
      d = await cambiar(`data/productos/${c.id}.json`, { productos: [] }, dd => { dd.productos.forEach(p => { if (p.id === x.dataset.pact) p.activo = x.checked; }); return dd; }, 'Producto activo'); pintar();
    }));
  };
  pintar();
}

async function pintarFormulas(c) {
  const el = $('#formulas'); if (!el) return;
  let d = (await leer(`data/formulas/${c.id}.json`, { formulas: [] })).data;
  const vids = (await leer('data/videos.json', { videos: [] })).data.videos || [];
  const pintar = () => {
    el.innerHTML = `<div class="tarjeta" style="padding:14px"><h2 style="margin:0 0 4px">🧬 Fórmulas virales</h2>
      <p class="ayuda" style="margin:0 0 10px">La IA mira videos que ya explotaron (sobre todo en inglés), saca su receta —gancho, estructura segundo a segundo, ritmo, cierre— y tus guiones la copian en ${esc(c.idioma || 'es')}. Cada semana busca sola las nuevas; las que más vistas te dan se usan más.</p>
      <div class="fila"><input type="text" id="f-url" placeholder="Pega 1 o varios enlaces (YouTube Shorts, TikTok, Reels) separados por espacio" style="flex:1;min-width:220px"><button class="btn pri" id="f-aprender">Aprender de este video</button><button class="btn" id="f-buscar">🔎 Buscar virales en inglés</button></div>
      ${(d.errores || []).slice(-2).map(x => `<div class="ayuda" style="color:var(--rojo)">⚠ ${esc(x.url)}: ${esc(x.error)}</div>`).join('')}
      <div style="margin-top:10px">${d.formulas.length ? d.formulas.slice().reverse().map(f => {
        const mios = vids.filter(v => v.formula === f.id && v.youtube?.stats), prom = mios.length ? Math.round(mios.reduce((a, v) => a + v.youtube.stats.vistas, 0) / mios.length) : null;
        return `<div class="trabajo" style="align-items:flex-start"><div class="info"><b>${esc(f.nombre || 'Fórmula')}</b>
        <small>${esc(f.gancho?.tipo || '')}${f.gancho?.plantilla ? ' · «' + esc(f.gancho.plantilla) + '»' : ''}</small>
        <small>${esc(f.por_que_funciona || '')}</small>
        <div class="chips" style="margin:4px 0 0"><a class="chip" href="${esc(f.url)}" target="_blank" rel="noopener">↗ original${f.vistas ? ' · 👁 ' + Number(f.vistas).toLocaleString('es-CO') : ''}</a><span class="chip">${(f.estructura || []).length} momentos</span><span class="chip">usada ${f.usos || 0}×</span>${prom != null ? `<span class="chip v">tus videos: 👁 ${prom.toLocaleString('es-CO')} prom.</span>` : ''}</div></div>
        <label class="interruptor" style="margin:0"><input type="checkbox" data-fact="${esc(f.id)}" ${f.activo !== false ? 'checked' : ''}><span></span></label></div>`; }).join('')
        : '<div class="ayuda" style="margin:0">Todavía no hay fórmulas. Pega el enlace de un video que quieras copiar o dale a «Buscar virales en inglés».</div>'}</div></div>`;
    $('#f-aprender').onclick = e => conCarga(e.currentTarget, async () => {
      const urls = $('#f-url').value.trim().split(/[\s,]+/).filter(u => /^https?:\/\//.test(u));
      if (!urls.length) throw new Error('Pega el enlace del video');
      await lanzar({ accion: 'formula', canal: c.id, idea: urls.join(' ').slice(0, 900), cantidad: '1' });
      $('#f-url').value = ''; toast('🧬 La IA está viendo el video y sacando su fórmula (1-3 min). Vuelve a esta página para verla.', 9000);
    });
    $('#f-buscar').onclick = e => conCarga(e.currentTarget, async () => {
      await lanzar({ accion: 'referentes', canal: c.id, idea: '', cantidad: '3' });
      toast('🔎 Buscando los videos más virales del nicho en inglés y aprendiendo de los 3 mejores (3-6 min).', 9000);
    });
    $$('[data-fact]', el).forEach(x => x.onchange = () => conCarga(x.parentElement, async () => {
      d = await cambiar(`data/formulas/${c.id}.json`, { formulas: [] }, dd => { dd.formulas.forEach(f => { if (f.id === x.dataset.fact) f.activo = x.checked; }); return dd; }, 'Fórmula'); pintar();
    }));
  };
  pintar();
}

// ================= CANALES =================
function tarjetaCanal(c) {
  const col = colorCanal(c.id), f = fotoCanal(c), rep = ['youtube', 'tiktok', 'meta'].some(r => cuentaRepetida(c, r));
  return `<div class="canal-card" data-abrir="${c.id}" style="--c:${col};${f ? `--foto:url('${esc(f)}')` : ''}">
    <div class="banda"></div>${c.id === activo ? '<span class="activo-tag">● Abierto</span>' : ''}<button class="editar" data-ed="${c.id}" title="Ajustes del canal">⚙</button>
    <div class="cuerpo">${avatarCanal(c, 60)}<h3>${esc(c.nombre)}</h3><div class="tema">${esc(c.tema || '')}</div>
      <div class="pie">${redesMini(c)}<span style="flex:1"></span><span class="chip">${esc(PL.idiomas[c.idioma] || c.idioma)}</span>${c.auto ? `<span class="chip a">${c.por_dia || 1}/día</span>` : ''}${rep ? '<span class="chip r" title="La misma cuenta está en otro canal">⚠</span>' : ''}</div></div></div>`;
}
async function verCanales() {
  const m = $('main');
  const video = CANALES.filter(c => enfoque(c) !== 'facebook'), face = CANALES.filter(c => enfoque(c) === 'facebook');
  m.innerHTML = `<div class="fila" style="justify-content:space-between;align-items:flex-end"><div><h1>Canales</h1><p class="sub" style="margin:0">Toca un canal para abrirlo. ⚙ para sus ajustes y conexiones.</p></div>
  <div class="fila"><details class="mas-menu"><summary class="btn">⋯ Más</summary><div class="menu-canales" style="position:absolute;right:0;top:46px;width:270px">
    <button id="btn-desc">🧭 <span><b>Descubrir nichos con IA</b><small>Temas con buen RPM y poca competencia</small></span></button>
    <button id="btn-clonar">🧲 <span><b>Copiar un canal que funciona</b><small>Desde un enlace de YouTube o TikTok</small></span></button>
    <button onclick="irA('estudio')">🎛 <span><b>Estudio de plantillas</b><small>Edita títulos, letras y ritmo en vivo</small></span></button></div></details>
    <button class="btn pri" id="nuevo">＋ Nuevo canal</button></div></div>
  <div id="caja-clonar" class="tarjeta oculto" style="margin-top:14px"><b>🧲 Crear un canal a partir de otro que ya funciona</b>
    <p class="ayuda" style="margin:4px 0 10px">Pega el enlace de un canal de YouTube o un perfil de TikTok. La IA estudia qué le da vistas y te arma un canal con el mismo formato, con contenido propio. Queda en modo manual.</p>
    <div class="fila"><input type="url" id="cl-url" placeholder="https://www.youtube.com/@canal  o  https://www.tiktok.com/@usuario" style="flex:1;min-width:240px">
    <select id="cl-idi" style="width:auto">${Object.entries(PL.idiomas).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select><button class="btn pri" id="cl-ir">Crear canal</button></div></div>
  <div class="seccion-cab"><h2>▶ YouTube y TikTok</h2><span class="cuenta">${video.length}</span><span class="redes"><span class="red yt on">▶</span><span class="red tt on">♪</span></span></div>
  <div class="canales-grid">${video.map(tarjetaCanal).join('')}<div class="canal-card nuevo" data-nuevo="video">＋ Nuevo canal de shorts</div></div>
  <div class="seccion-cab"><h2>📘 Páginas de Facebook</h2><span class="cuenta" id="n-face">${face.length}</span><span class="redes"><span class="red fb on">f</span><span class="red ig on">◎</span></span></div>
  <div class="canales-grid" id="grid-face">${face.map(tarjetaCanal).join('')}<div class="canal-card nuevo" data-nuevo="facebook">＋ Nueva página</div></div>
  <p class="ayuda" style="margin-top:14px">Estar en una sección no limita nada: cualquier canal puede conectar YouTube, TikTok, Instagram y Facebook en ⚙.</p>
  <div id="nichos"></div>`;
  // páginas de posts con imágenes (Nutrizevita y las que crees) también viven aquí
  try {
    const pags = (await leer('data/facebook/paginas.json', { paginas: [] })).data.paginas || [];
    const g = $('#grid-face'); if (g && pags.length) {
      g.insertAdjacentHTML('afterbegin', pags.map(p => { const c = { id: 'fbp-' + p.id, nombre: p.nombre, meta: p.meta, enfoque: 'facebook' }; const col = colorCanal(c.id), f = fotoCanal(c);
        return `<div class="canal-card" data-fbp="${esc(p.id)}" style="--c:${col};${f ? `--foto:url('${esc(f)}')` : ''}"><div class="banda"></div><span class="activo-tag">🖼 Posts con imágenes</span>
        <div class="cuerpo">${avatarCanal(c, 60)}<h3>${esc(p.nombre)}</h3><div class="tema">${esc(p.tema || '')}</div><div class="pie">${redesMini(c)}<span style="flex:1"></span><span class="chip a">${p.por_dia || 30} posts/día</span></div></div></div>`; }).join(''));
      $('#n-face').textContent = face.length + pags.length;
      $$('[data-fbp]').forEach(b => b.onclick = () => { LS.set('fbpag', b.dataset.fbp); irA('facebook'); });
    }
  } catch (e) { console.warn(e); }
  $('#nuevo').onclick = () => editarCanal(null);
  $$('[data-nuevo]').forEach(b => b.onclick = e => {
    if (b.dataset.nuevo !== 'facebook') return editarCanal({ enfoque: 'video' }, true);
    e.stopPropagation(); $('.menu-canales.flota')?.remove();
    const mm = document.createElement('div'); mm.className = 'menu-canales flota';
    mm.innerHTML = `<h4>¿Qué tipo de página?</h4><button data-t="reels">🎬 <span><b>Página de Reels</b><small>Videos como Física al Límite</small></span></button><button data-t="posts">🖼 <span><b>Página de posts con imágenes</b><small>Como Nutrizevita, muchos posts al día</small></span></button>`;
    document.body.appendChild(mm); const r = b.getBoundingClientRect(); mm.style.left = Math.min(r.left, innerWidth - 310) + 'px'; mm.style.top = Math.min(r.top + 20, innerHeight - mm.offsetHeight - 10) + 'px';
    $('[data-t="reels"]', mm).onclick = () => { mm.remove(); editarCanal({ enfoque: 'facebook' }, true); };
    $('[data-t="posts"]', mm).onclick = () => { mm.remove(); irA('facebook'); setTimeout(() => $('#fb-nueva')?.click(), 400); };
    setTimeout(() => document.addEventListener('click', function f2(ev) { if (!mm.contains(ev.target)) { mm.remove(); document.removeEventListener('click', f2); } }), 0);
  });
  $$('[data-ed]').forEach(b => b.onclick = e => { e.stopPropagation(); editarCanal(CANALES.find(c => c.id === b.dataset.ed)); });
  $$('[data-abrir]').forEach(b => b.onclick = () => { activo = b.dataset.abrir; LS.set('canal', activo); pintarSelector(); irA('producir'); });
  $('#btn-desc').onclick = e => { $('.mas-menu').open = false; conCarga(e.currentTarget, descubrir); };
  $('#btn-clonar').onclick = () => { $('.mas-menu').open = false; $('#caja-clonar').classList.toggle('oculto'); };
  $('#cl-ir').onclick = e => conCarga(e.currentTarget, async () => {
    const url = $('#cl-url').value.trim();
    if (!/^https?:\/\/(www\.|m\.)?(youtube\.com|youtu\.be|tiktok\.com)\//.test(url)) throw new Error('Pega el enlace de un canal de YouTube o un perfil de TikTok');
    await lanzar({ accion: 'clonar_canal', canal: '', idea: `${url}|${$('#cl-idi').value}`, cantidad: '1' });
    $('#cl-url').value = ''; toast('🧲 Estudiando ese canal y armando el tuyo (3-8 min). Aparece aquí en Canales cuando termine.', 10000);
  });
}
async function descubrir() {
  toast('🧭 Buscando oportunidades… (20-60 s)', 60000);
  const prompt = `Eres analista de YouTube Shorts/TikTok. Hoy es ${new Date().toISOString().slice(0, 10)}. El dueño habla español pero puede publicar en cualquier idioma con voz IA.
Investiga con Google: nichos de shorts "faceless" (solo narración + imágenes/stock/IA) que están creciendo, qué formatos ya funcionan en inglés, y en qué idiomas hay buen RPM (Shorts/TikTok Creator Rewards/Facebook) y POCA competencia (ej. alemán, francés, portugués, italiano, español).
Propón 6 oportunidades distintas y concretas. Responde SOLO JSON:
{"nichos":[{"nombre":"nombre de canal sugerido, pegajoso","tema":"nicho específico","idioma":"es|en|pt|de|fr|it","rpm":"rango estimado en USD por 1000 vistas","competencia":"baja|media|alta","por_que":"1-2 frases: por qué es oportunidad","referencia":"canales/formatos que ya lo prueban (en otros idiomas)","publico":"para quién","estrategia":"replicar|creativa","subtitulos":"karaoke|palabra|documental","edicion":"dinamica|documental|cinta","visual":"auto|stock|ia|mixto"}]}`;
  const { res, fuentes } = await gemini(prompt, { buscar: true, temp: 1 });
  const ns = res.nichos || [];
  $('#nichos').innerHTML = `<h2>Oportunidades encontradas</h2><div class="grid">${ns.map((n, i) => `<div class="tarjeta nicho"><div class="rpm">${esc(n.rpm || '')}<span style="font-size:13px;color:var(--suave)"> RPM</span></div>
    <h3>${esc(n.nombre)}</h3><div class="chips"><span class="chip">${esc(PL.idiomas[n.idioma] || n.idioma)}</span><span class="chip ${n.competencia === 'baja' ? 'v' : 'a'}">Competencia ${esc(n.competencia)}</span></div>
    <p style="margin:0;color:var(--suave)">${esc(n.tema)}</p><p style="margin:0;font-size:14px">${esc(n.por_que)}</p><p style="margin:0;font-size:13px;color:var(--tenue)">📈 ${esc(n.referencia || '')}</p>
    <button class="btn mini pri" data-n="${i}" style="align-self:flex-start;margin-top:6px">Crear este canal</button></div>`).join('')}</div>
    <div class="fuentes" style="margin-top:10px">${fuentes.slice(0, 6).map(f => `<a href="${esc(f.url)}" target="_blank" rel="noopener">↗ ${esc((f.titulo || '').slice(0, 40))}</a>`).join('')}</div>
    <p class="ayuda">Los RPM son estimados de la IA a partir de lo que encontró publicado; tómalos como referencia, no como garantía.</p>`;
  $$('[data-n]').forEach(b => b.onclick = () => {
    const n = ns[+b.dataset.n];
    editarCanal({ nombre: n.nombre, tema: n.tema, idioma: PL.idiomas[n.idioma] ? n.idioma : 'es', publico: n.publico, estrategia: n.estrategia === 'creativa' ? 'creativa' : 'replicar', visual: n.visual || 'auto', notas: `Oportunidad: ${n.por_que} Referencia: ${n.referencia}`, plantilla: { subtitulos: PL.subtitulos[n.subtitulos] ? n.subtitulos : 'karaoke', edicion: PL.edicion[n.edicion] ? n.edicion : 'dinamica' } }, true);
  });
  toast('🧭 Listo');
}

function editarCanal(c, nuevo = !c) {
  c = structuredClone(c || {});
  c.idioma ||= 'es'; c.plantilla ||= {}; c.plantilla.subtitulos ||= 'karaoke'; c.plantilla.edicion ||= 'dinamica';
  c.yt_publicar ||= 'manual'; c.yt_visibilidad ||= 'public';
  c.estilo_visual ||= 'real';
  c.enfoque ||= enfoque(c); c.duracion ||= 45; c.estrategia ||= 'replicar'; c.visual ||= 'auto'; c.por_dia ||= 1; c.velocidad ||= '+8%'; c.musica ||= 'auto'; c.sfx_tono ??= '';
  const existe = !!(c.id && CANALES.find(x => x.id === c.id));
  const capa = document.createElement('div'); capa.className = 'capa-modal';
  const op = (nombre, val, lista) => lista.map(([v, t, d]) => `<div class="opcion ${(c[nombre] ?? '') === v ? 'sel' : ''}" data-campo="${nombre}" data-val="${v}"><b>${t}</b>${d ? `<small>${d}</small>` : ''}</div>`).join('');
  capa.innerHTML = `<div class="modal" style="border-top:5px solid ${existe ? colorCanal(c.id) : 'var(--linea)'}"><div class="modal-cab"><div><h1 style="font-size:24px;display:flex;align-items:center;gap:12px">${existe ? `${avatarCanal(c, 44)} ${esc(c.nombre)}` : 'Nuevo canal'}</h1>${existe ? '<div class="ayuda" style="margin:2px 0 0">Todo lo que cambies o conectes aquí es solo para este canal.</div>' : ''}</div><button class="btn mini" id="cerrar">✕</button></div>
  <div class="editor"><div>
    <div class="pestanas" data-grupo="editor"><button data-t="b">📝 Básico</button><button data-t="e">🎨 Estilo</button><button data-t="r">📡 Redes</button><button data-t="p">🗓 Publicación</button><button data-t="i">🧠 IA y referentes</button></div>
    <section data-t="b">
    <div class="dos"><div><label>Nombre del canal</label><input type="text" id="f-nombre" value="${esc(c.nombre || '')}" placeholder="Ej: Historia Bestia"></div>
    <div><label>Idioma de publicación</label><select id="f-idioma">${Object.entries(PL.idiomas).map(([k, v]) => `<option value="${k}" ${c.idioma === k ? 'selected' : ''}>${v}</option>`).join('')}</select></div></div>
    <label>Sección</label><div class="opciones">${op('enfoque', 0, [['video', '▶ YouTube y TikTok', 'Canal de shorts'], ['facebook', '📘 Página de Facebook', 'Reels para una página']])}</div>
    <label>Tema / nicho (sé específico)</label><input type="text" id="f-tema" value="${esc(c.tema || '')}" placeholder="Ej: misterios reales de la historia antigua">
    <div class="dos"><div><label>Público</label><input type="text" id="f-publico" value="${esc(c.publico || '')}" placeholder="Ej: hombres 18-34 que aman los datos curiosos"></div>
    <div><label>Voz</label><select id="f-voz"></select></div></div>
    <label>Motor de voz</label><div class="opciones">${op('voz_motor', 0, [['', '🔊 Normal', 'Rápida y estable (la de siempre)'], ['natural', '🎙 Voz natural', 'Suena humana, tipo ElevenLabs, gratis (Chatterbox). Tarda más en hacer cada video']])}</div>
    <div class="ayuda">Con «Voz natural» se imita el timbre de la voz elegida arriba. Si quieres una voz propia del canal, pega aquí el enlace (Drive público) de un audio de unos 15 s hablando claro, sin música, tuyo o de alguien que te dio permiso:</div>
    <input type="text" id="f-vozref" value="${esc(c.voz_ref || '')}" placeholder="Enlace del audio de referencia (opcional)">
    <label>Estrategia de ideas</label><div class="opciones">${op('estrategia', 0, [['replicar', '📈 Replicar lo viral', 'Toma lo que ya funciona en otros idiomas y lo adapta'], ['creativa', '✨ Creativa', 'Ángulos nuevos que nadie está haciendo']])}</div>
    </section><section data-t="e">
    <label>Plantilla de subtítulos</label><div class="opciones">${Object.entries(PL.subtitulos).map(([k, v]) => `<div class="opcion ${c.plantilla.subtitulos === k && !c.plantilla.creativa ? 'sel' : ''}" data-pl="subtitulos" data-val="${k}"><b>${v.nombre}</b></div>`).join('')}</div>
    <label>Tipo de edición</label><div class="opciones">${Object.entries(PL.edicion).map(([k, v]) => `<div class="opcion ${c.plantilla.edicion === k && !c.plantilla.creativa ? 'sel' : ''}" data-pl="edicion" data-val="${k}"><b>${v.nombre}</b></div>`).join('')}</div>
    <label class="interruptor"><input type="checkbox" id="f-creativa" ${c.plantilla.creativa ? 'checked' : ''}><span></span><div><b>Plantilla creativa IA</b><div class="ayuda" style="margin:0">La IA inventa subtítulos y edición distintos para cada video según su tema y emoción.</div></div></label>
    ${c.plantilla.estilo_ia ? `<label class="interruptor"><input type="checkbox" id="f-fijo" ${c.plantilla.usar_guardado ? 'checked' : ''}><span></span><div><b>Usar mi estilo fijo «${esc(c.plantilla.estilo_ia.nombre || '')}»</b><div class="ayuda" style="margin:0">El que guardaste desde Plantillas.</div></div></label>` : ''}
    <div class="dos"><div><label>Duración: <b id="v-dur">${c.duracion}</b> s</label><input type="range" id="f-dur" min="20" max="90" step="5" value="${c.duracion}" style="width:100%"></div>
    <div><label>Velocidad de voz: <b id="v-vel">${c.velocidad}</b></label><input type="range" id="f-vel" min="-10" max="25" step="1" value="${parseInt(c.velocidad)}" style="width:100%"></div></div>
    <label>Estilo visual del video</label><div class="opciones">${op('estilo_visual', 0, [['real', '📷 Real', 'Fotos y videos reales (Pexels + Wikimedia)'], ['devo', '🎮 Gameplay + gráficos', 'Voz en off sobre gameplay libre de derechos con tarjetas animadas, contadores, gráficas y mascota (estilo canales de crecimiento)'], ['fisica3d', '🧪 Física 3D', 'Explicadores 3D low-poly con cámara lenta: peligros de la calle, el agua, la naturaleza y qué le pasa a tu cuerpo (estilo Segundo estirado)'], ['bloques3d', '🏘 Barrio 3D', 'Historias costeñas animadas con muñecos propios: «En este barrio…» y espantos cómicos. Cada video tarda unas 2-3 horas'], ['mitologia', '🏛 Mitología (Top 3)', 'El formato de Guss: lista numerada, pinturas épicas y letras de neón'], ['ia', '🤖 IA + internet', 'Imágenes generadas (necesita Cloudflare)'], ['animado3d', '🎨 Animado 3D', 'Íconos 3D animados + gráficos, cualquier tema'], ['animado2d', '✏️ Animado 2D', 'Íconos planos + gráficos, estilo explicador'], ['maqueta3d', '🧱 Maqueta 3D', 'Solo para lugares y construcciones'], ['ugc', '🛍 UGC producto', 'Creador recomendando un producto'], ['clipper', '✂ Clipper', 'Clips de campañas pagadas por vistas']])}</div>
    <div id="caja-ugc" class="tarjeta ${c.estilo_visual === 'ugc' ? '' : 'oculto'}" style="padding:12px;margin-top:8px">
      <label style="margin-top:0">📁 Carpeta de productos en Drive (lo que te mandan los proveedores)</label>
      <input type="url" id="f-pdrive" value="${esc(c.productos_drive || '')}" placeholder="https://drive.google.com/drive/folders/…">
      <div class="ayuda">Una subcarpeta por producto con sus <b>fotos, videos e instrucciones</b> (PDF, Word o texto). La IA lee todo: qué hay que mostrar, qué decir y qué está prohibido, y usa tus fotos y videos reales en el video. La carpeta debe estar compartida como «Cualquier persona con el enlace» (Lector). Se revisa sola cada día.</div>
      ${existe ? `<div class="fila" style="margin-top:8px"><button class="btn mini pri" id="f-pleer">🛍 Leer productos ahora</button></div><div id="f-plista" style="margin-top:8px"></div>` : ''}
      <details style="margin-top:10px"><summary class="ayuda" style="cursor:pointer">Sin carpeta: un solo producto escrito a mano</summary>
      <label>Producto o servicio</label><input type="text" id="f-pnom" value="${esc(c.producto_nombre || '')}" placeholder="Ej: Lámpara de luna 3D">
      <label>Información real (beneficios, precio, datos). La IA no inventa nada fuera de esto.</label><textarea id="f-pdesc">${esc(c.producto_desc || '')}</textarea>
      <div class="dos"><div><label>Enlace (tienda, TikTok Shop…)</label><input type="url" id="f-purl" value="${esc(c.producto_url || '')}"></div>
      <div><label>Fotos del producto (enlaces directos, separados por coma)</label><input type="text" id="f-pimg" value="${esc((c.producto_imagenes || []).join(', '))}"></div></div>
      </details><div class="ayuda">Se agrega «#publicidad» y el aviso de IA a la descripción, como piden TikTok y YouTube para contenido pagado.</div></div>
    <label>Fuente de imágenes (estilos Real e IA)</label><div class="opciones">${op('visual', 0, [['auto', 'Automático', 'La IA elige'], ['stock', 'Stock real', 'Videos y fotos Pexels'], ['ia', 'Imágenes IA', 'Necesita cupo de imágenes en Gemini'], ['mixto', 'Mixto', 'Alterna']])}</div>
    <label>Efectos de sonido (de tu banco de sonidos)</label><div class="opciones">${op('sfx_tono', 0, [['', 'Automático', 'Según el tema del canal'], ['serio', 'Serios', 'Whoosh, booms, risers, suspenso'], ['chiste', 'Con memes', 'También vine boom, bonk, fahhh…']])}</div>
    <label>Música</label><div class="opciones">${op('musica', 0, [['auto', 'Automática', 'Tu Drive o música libre real'], ['libre', 'Música libre', 'Pistas reales CC BY'], ['generada', 'Generada', 'La del motor'], ['ninguna', 'Sin música', 'Solo voz y efectos']])}</div>
    </section><section data-t="r">
    ${!existe ? '<div class="aviso">Guarda el canal primero y luego conectas sus cuentas.</div>' : `<div class="conexiones">
      <div class="conexion"><span class="red yt ${c.youtube ? 'on' : ''}">▶</span><div class="txt"><b>${c.youtube ? esc(c.youtube.nombre) : 'YouTube'}</b><small>${c.youtube ? '● Conectado' : 'Sin conectar'}</small></div><button class="btn mini" id="f-yt">${c.youtube ? 'Cambiar' : 'Conectar'}</button></div>
      <div class="conexion"><span class="red tt ${c.tiktok ? 'on' : ''}">♪</span><div class="txt"><b>${c.tiktok ? '@' + esc(c.tiktok.nombre) : 'TikTok'}</b><small>${c.tiktok ? '● Conectado' : 'Sin conectar'}</small></div><button class="btn mini" id="f-tt">${c.tiktok ? 'Cambiar' : 'Conectar'}</button></div>
      <div class="conexion"><span class="red fb ${c.meta ? 'on' : ''}">f</span><div class="txt"><b>${c.meta ? esc(c.meta.pagina) : 'Página de Facebook'}</b><small>${c.meta ? '● Conectada' : 'Sin conectar'}</small></div><button class="btn mini" id="f-meta">${c.meta ? 'Cambiar' : 'Conectar'}</button></div>
      <div class="conexion"><span class="red ig ${c.meta?.instagram ? 'on' : ''}">◎</span><div class="txt"><b>${c.meta?.instagram ? '@' + esc(c.meta.instagram) : 'Instagram'}</b><small>${c.meta?.instagram ? '● Conectado' : 'Se conecta junto con Facebook'}</small></div><button class="btn mini" id="f-meta2">${c.meta?.instagram ? 'Cambiar' : 'Conectar'}</button></div>
    </div>
    <div class="conexion" style="margin-top:10px"><span class="red tt ${c.buffer_tt ? 'on' : ''}">♪</span><div class="txt"><b>TikTok automático</b><small>${c.buffer_tt ? '● Publica solo en @' + esc(c.buffer_tt.nombre) : BUFFER.length ? 'Escoge la cuenta de este canal' : 'Actívalo en Ajustes (★), es gratis'}</small></div>${BUFFER.length ? `<select id="f-buffer" style="width:auto"><option value="">Apagado</option>${BUFFER.map(b => `<option value="${esc(b.id)}" ${c.buffer_tt?.id === b.id ? 'selected' : ''}>@${esc(b.nombre)}</option>`).join('')}</select>` : ''}</div>
    ${c.meta_error ? `<div class="ayuda" style="color:var(--rojo)">⚠ ${esc(c.meta_error)}</div>` : ''}${avisoRepetida(c, 'youtube')}${avisoRepetida(c, 'tiktok')}${avisoRepetida(c, 'meta')}
    <div class="ayuda">TikTok conecta la cuenta que tenga la sesión abierta en este navegador. Facebook escoge la página que se llama igual que este canal (o la que tenga Instagram).</div>`}
    <label>Cuándo publicar en YouTube</label><div class="opciones">${op('yt_publicar', 0, [['manual', 'Con mi visto bueno', 'Reviso y toco «Subir»'], ['auto', 'Automático', 'Sube apenas sale el video']])}</div>
    <label>Visibilidad en YouTube</label><div class="opciones">${op('yt_visibilidad', 0, [['public', 'Público', 'Sale de una'], ['programado', 'Programado', 'A la hora que elijas'], ['unlisted', 'Oculto', 'Solo con enlace'], ['private', 'Privado', 'Solo tú']])}</div>
    <div id="caja-hora" class="${c.yt_visibilidad === 'programado' ? '' : 'oculto'}"><label>Hora de publicación (Colombia)</label><input type="time" id="f-hora" value="${esc(c.yt_hora || '18:00')}" style="width:auto;background:var(--panel2);border:1px solid var(--linea);border-radius:10px;padding:9px 12px"></div>
    <label>Horas para el calendario (separadas por coma)</label><input type="text" id="f-horas" value="${esc(c.yt_horas || c.yt_hora || '18:00')}" placeholder="12:00, 18:00, 21:00">
    <label class="interruptor"><input type="checkbox" id="f-ttauto" ${c.tt_auto ? 'checked' : ''}><span></span><div><b>Mandar cada video a TikTok</b><div class="ayuda" style="margin:0">Con «TikTok automático» activo se publica solo. Sin él, llega como borrador a la bandeja de entrada de la app y lo publicas tú.</div></div></label>
    <label class="interruptor"><input type="checkbox" id="f-metaauto" ${c.meta_auto ? 'checked' : ''}><span></span><div><b>Publicar cada video como Reel en Facebook e Instagram</b><div class="ayuda" style="margin:0">Apenas el video sale, en la página conectada.</div></div></label>
    </section><section data-t="p">
    <label>🎞 Videos largos (~10 min) + shorts que llevan a ellos</label><div class="tarjeta" style="padding:12px">
      <div class="dos"><div><label style="margin-top:0">Largos por semana</label><select id="f-lsem">${[0, 1, 2, 3].map(n => `<option value="${n}" ${(+c.largos_semana || 0) === n ? 'selected' : ''}>${n === 0 ? 'Ninguno' : n}</option>`).join('')}</select></div>
      <div><label style="margin-top:0">Duración: <b id="v-lmin">${c.largo_minutos || 10}</b> min</label><input type="range" id="f-lmin" min="5" max="15" value="${c.largo_minutos || 10}" style="width:100%"></div></div>
      <label>Días de los largos</label><div class="opciones">${['lun', 'mar', 'mie', 'jue', 'vie', 'sab', 'dom'].map(dd => `<label class="opcion ${(c.largo_dias || ['sab']).includes(dd) ? 'sel' : ''}" style="flex:0 0 auto;min-width:0;padding:8px 10px"><input type="checkbox" class="f-ldia" value="${dd}" ${(c.largo_dias || ['sab']).includes(dd) ? 'checked' : ''} style="display:none">${dd}</label>`).join('')}</div>
      <div class="dos"><div><label>Hora del largo</label><input type="text" id="f-lhora" value="${esc(c.largo_hora || '17:00')}"></div>
      <div><label>Shorts que salen de cada largo</label><select id="f-lsh">${[3, 4, 5].map(n => `<option ${(+c.shorts_por_largo || 4) === n ? 'selected' : ''}>${n}</option>`).join('')}</select></div></div>
      <div class="ayuda">Los shorts sacados del largo salen uno por día después del largo, a las ${esc(c.hora_derivados || '15:00')}, con el enlace al video completo en la descripción.</div></div>
    <label>Versiones en otros idiomas</label><div class="tarjeta" style="padding:12px">${(() => {
      const otros = CANALES.filter(x => x.id !== c.id && x.idioma !== ($('#f-idioma', capa)?.value || c.idioma));
      return otros.length ? `<div class="ayuda" style="margin:0 0 8px">Cada video de este canal sale también, adaptado y con las mismas tomas, en:</div>` + otros.map(x => `<label class="interruptor" style="margin-top:6px"><input type="checkbox" class="f-clon" value="${x.id}" ${(c.clones || []).includes(x.id) ? 'checked' : ''}><span></span><div><b>${esc(x.nombre)}</b> <span class="chip">${esc(PL.idiomas[x.idioma] || x.idioma)}</span></div></label>`).join('')
        : '<div class="ayuda" style="margin:0">Crea un canal en otro idioma (por ejemplo portugués o alemán, que pagan buen RPM) y aquí podrás hacer que cada video salga también en ese idioma, sin gastar ideas nuevas.</div>';
    })()}</div>
    <label class="interruptor"><input type="checkbox" id="f-auto" ${c.auto ? 'checked' : ''}><span></span><div><b>Producción automática diaria</b><div class="ayuda" style="margin:0">Todos los días a las 7:37 a. m. hace los videos solo, con las mejores ideas.</div></div></label>
    <div id="caja-pordia" class="${c.auto ? '' : 'oculto'}"><label>Videos por día</label><select id="f-pordia" style="width:auto">${[1, 2, 3, 4, 5].map(n => `<option ${+c.por_dia === n ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
    </section><section data-t="i">
    <label>🧲 Canales de referencia (YouTube o TikTok, uno por línea)</label><textarea id="f-refs" placeholder="https://www.youtube.com/@canal&#10;https://www.tiktok.com/@usuario">${esc((c.referencias || []).join('\n'))}</textarea>
    <div class="ayuda">Este canal va a imitar su formato, temas y títulos (con contenido propio). Al guardar se estudian solos; lo aprendido lo ves en 🧠 Aprender.</div>
    <label>Cierre / llamado a la acción (opcional)</label><input type="text" id="f-cta" value="${esc(c.cta || '')}" placeholder="Ej: Sígueme para la parte 2">
    <label>Carpeta de repertorio en Drive (opcional, si este canal usa una distinta)</label><input type="url" id="f-rep" value="${esc(c.repertorio || '')}" placeholder="https://drive.google.com/drive/folders/…">
    <label>Notas para la IA (tono, cosas a evitar, referencias)</label><textarea id="f-notas">${esc(c.notas || '')}</textarea>
    <label class="interruptor"><input type="checkbox" id="f-bucle" ${c.bucle !== false ? 'checked' : ''}><span></span><div><b>Final en bucle</b><div class="ayuda" style="margin:0">La última frase empalma con la primera: la gente lo ve dos veces sin darse cuenta (YouTube premia eso).</div></div></label>
    </section>
    <div class="fila" style="margin-top:22px;justify-content:space-between"><div>${existe ? `<button class="btn peligro" id="borrar">Borrar canal</button>` : ''}</div>
      <div class="fila"><button class="btn" id="cancelar">Cancelar</button><button class="btn pri" id="guardar">Guardar canal</button></div></div>
  </div><div class="lado"><div class="sub" style="margin:0 0 8px">Vista previa</div><div id="prev"></div><p class="ayuda" id="prev-txt"></p></div></div></div>`;
  document.body.appendChild(capa);
  pestanas(capa, 'editor', 'b');
  const cerrar = () => { pv.destruir(); capa.remove(); };
  $('#cerrar', capa).onclick = $('#cancelar', capa).onclick = cerrar;
  const voces = () => { const l = PL.voces[$('#f-idioma', capa).value] || []; $('#f-voz', capa).innerHTML = l.map(([v, n]) => `<option value="${v}" ${c.voz === v ? 'selected' : ''}>${n}</option>`).join(''); };
  voces(); $('#f-idioma', capa).onchange = voces;
  const pv = crearVista($('#prev', capa), {});
  const refrescar = async () => {
    const { s, e } = estilosDe(c);
    const cre = c.plantilla.creativa;
    $('#prev-txt', capa).textContent = cre ? 'Con la plantilla creativa cada video tendrá un estilo propio; esto es solo una muestra.' : `${s.nombre || ''} · ${e.nombre || ''}`;
    pv.actualizar({ sub: s, ed: e, imagenes: await imagenes($('#f-tema', capa).value || 'cinematic') });
  };
  refrescar();
  $$('.opcion[data-campo]', capa).forEach(o => o.onclick = () => { c[o.dataset.campo] = o.dataset.val; $$(`.opcion[data-campo="${o.dataset.campo}"]`, capa).forEach(x => x.classList.toggle('sel', x === o)); $('#caja-hora', capa).classList.toggle('oculto', c.yt_visibilidad !== 'programado'); $('#caja-ugc', capa).classList.toggle('oculto', c.estilo_visual !== 'ugc'); });
  if ($('#f-tt', capa)) $('#f-tt', capa).onclick = e => conCarga(e.currentTarget, async () => conectarTikTok(c.id));
  if ($('#f-plista', capa)) pintarProductos(c, capa);
  if ($('#f-pleer', capa)) $('#f-pleer', capa).onclick = e => conCarga(e.currentTarget, async () => {
    const url = $('#f-pdrive', capa).value.trim();
    if (!/drive\.google\.com/.test(url)) throw new Error('Pega el enlace de la carpeta de Drive');
    if (url !== c.productos_drive) { const d = await cambiar('data/canales.json', { canales: [] }, x => { const cc = x.canales.find(y => y.id === c.id); if (cc) cc.productos_drive = url; return x; }, 'Carpeta de productos'); CANALES = d.canales; c.productos_drive = url; }
    await lanzar({ accion: 'productos', canal: c.id, idea: '', cantidad: '1' });
    toast('🛍 Leyendo tu carpeta: fotos, videos e instrucciones (2-5 min). Vuelve a abrir el canal para ver los productos.', 9000);
  });
  if ($('#f-meta', capa)) $('#f-meta', capa).onclick = e => conCarga(e.currentTarget, async () => conectarMeta(c.id));
  if ($('#f-meta2', capa)) $('#f-meta2', capa).onclick = e => conCarga(e.currentTarget, async () => conectarMeta(c.id));
  if ($('#f-yt', capa)) $('#f-yt', capa).onclick = e => conCarga(e.currentTarget, async () => conectarYouTube(c.id));
  $$('.opcion[data-pl]', capa).forEach(o => o.onclick = () => {
    c.plantilla[o.dataset.pl] = o.dataset.val; c.plantilla.creativa = false; c.plantilla.usar_guardado = false; $('#f-creativa', capa).checked = false; if ($('#f-fijo', capa)) $('#f-fijo', capa).checked = false;
    $$(`.opcion[data-pl="${o.dataset.pl}"]`, capa).forEach(x => x.classList.toggle('sel', x === o)); refrescar();
  });
  $('#f-creativa', capa).onchange = e => { c.plantilla.creativa = e.target.checked; if (e.target.checked) { c.plantilla.usar_guardado = false; if ($('#f-fijo', capa)) $('#f-fijo', capa).checked = false; } $$('.opcion[data-pl]', capa).forEach(x => x.classList.toggle('sel', !c.plantilla.creativa && c.plantilla[x.dataset.pl] === x.dataset.val)); refrescar(); };
  if ($('#f-fijo', capa)) $('#f-fijo', capa).onchange = e => { c.plantilla.usar_guardado = e.target.checked; if (e.target.checked) { c.plantilla.creativa = false; $('#f-creativa', capa).checked = false; } refrescar(); };
  $('#f-tema', capa).onchange = refrescar;
  $('#f-dur', capa).oninput = e => $('#v-dur', capa).textContent = e.target.value;
  $('#f-lmin', capa).oninput = e => $('#v-lmin', capa).textContent = e.target.value;
  $$('.f-ldia', capa).forEach(x => x.onchange = () => x.parentElement.classList.toggle('sel', x.checked));
  $('#f-vel', capa).oninput = e => $('#v-vel', capa).textContent = (e.target.value >= 0 ? '+' : '') + e.target.value + '%';
  $('#f-auto', capa).onchange = e => $('#caja-pordia', capa).classList.toggle('oculto', !e.target.checked);
  if ($('#borrar', capa)) $('#borrar', capa).onclick = e => {
    const b = e.currentTarget;
    if (!b.dataset.seguro) { b.dataset.seguro = 1; b.textContent = '¿Seguro? Toca otra vez para borrar'; return; }
    conCarga(b, async () => {
      const d = await cambiar('data/canales.json', { canales: [] }, d => { d.canales = d.canales.filter(x => x.id !== c.id); return d; }, `Canal borrado: ${c.nombre}`);
      CANALES = d.canales; if (activo === c.id) activo = CANALES[0]?.id || ''; LS.set('canal', activo); pintarSelector(); cerrar(); irA(vistaActual); toast('Canal borrado');
    });
  };
  $('#guardar', capa).onclick = e => conCarga(e.currentTarget, async () => {
    c.nombre = $('#f-nombre', capa).value.trim(); c.tema = $('#f-tema', capa).value.trim();
    if (!c.nombre || !c.tema) throw new Error('Ponle nombre y tema al canal');
    Object.assign(c, { idioma: $('#f-idioma', capa).value, voz: $('#f-voz', capa).value, voz_ref: $('#f-vozref', capa).value.trim(), voz_motor: c.voz_motor || '', publico: $('#f-publico', capa).value.trim(), duracion: +$('#f-dur', capa).value,
      velocidad: $('#v-vel', capa).textContent, cta: $('#f-cta', capa).value.trim(), repertorio: $('#f-rep', capa).value.trim(), notas: $('#f-notas', capa).value.trim(),
      auto: $('#f-auto', capa).checked, por_dia: +$('#f-pordia', capa).value, bucle: $('#f-bucle', capa).checked,
      clones: $$('.f-clon', capa).filter(x => x.checked).map(x => x.value), yt_hora: $('#f-hora', capa).value || '18:00', yt_horas: $('#f-horas', capa).value.trim(),
      largos_semana: +$('#f-lsem', capa).value, tt_auto: $('#f-ttauto', capa).checked, largo_minutos: +$('#f-lmin', capa).value, largo_hora: $('#f-lhora', capa).value.trim() || '17:00',
      largo_dias: $$('.f-ldia', capa).filter(x => x.checked).map(x => x.value), shorts_por_largo: +$('#f-lsh', capa).value,
      producto_nombre: $('#f-pnom', capa).value.trim(), producto_desc: $('#f-pdesc', capa).value.trim(), producto_url: $('#f-purl', capa).value.trim(),
      producto_imagenes: $('#f-pimg', capa).value.split(',').map(x => x.trim()).filter(x => /^https?:\/\//.test(x)), productos_drive: $('#f-pdrive', capa).value.trim() });
    const refsAntes = JSON.stringify(c.referencias || []);
    c.meta_auto = $('#f-metaauto', capa).checked;
    if ($('#f-buffer', capa)) { const b = BUFFER.find(x => x.id === $('#f-buffer', capa).value); if (b) c.buffer_tt = { id: b.id, org: b.org, nombre: b.nombre }; else delete c.buffer_tt; }
    c.referencias = [...new Set($('#f-refs', capa).value.split(/[\s,]+/).map(u => u.trim()).filter(u => /^https?:\/\/(www\.|m\.)?(youtube\.com|youtu\.be|tiktok\.com)\//.test(u)))].slice(0, 5);
    const estudiarRefs = c.referencias.length && JSON.stringify(c.referencias) !== refsAntes;
    if (!c.id) c.id = c.nombre.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24) + '-' + Math.random().toString(36).slice(2, 5);
    const d = await cambiar('data/canales.json', { canales: [] }, d => { const i = d.canales.findIndex(x => x.id === c.id); if (i >= 0) d.canales[i] = c; else d.canales.push(c); return d; }, `${existe ? 'Canal editado' : 'Canal nuevo'}: ${c.nombre}`);
    if (estudiarRefs) { try { await lanzar({ accion: 'referencia', canal: c.id, idea: '', cantidad: '2' }); toast('🧲 Estudiando tus canales de referencia (3-8 min)', 6000); } catch { } }
    CANALES = d.canales; activo = c.id; LS.set('canal', activo); pintarSelector(); cerrar(); irA(existe ? vistaActual : 'producir');
    toast(existe ? '✔ Canal guardado' : '✔ Canal creado. Ya puedes crear su primer video.');
  });
}

// ================= PLANTILLAS =================
async function verPlantillas() {
  const m = $('main'); const c = canal();
  const imgs = await imagenes(c?.tema || 'cinematic night');
  m.innerHTML = `<h1>Plantillas</h1><p class="sub">Así se mueven de verdad. Toca «Usar» y queda aplicada a <b>${esc(c?.nombre || 'tu canal')}</b>.</p>
  <h2>Subtítulos</h2><div class="vitrina" id="v-sub"></div><h2>Edición</h2><div class="vitrina" id="v-ed"></div>
  <h2>Creativa IA</h2><div class="vitrina"><div class="plantilla ${c?.plantilla?.creativa ? 'sel' : ''}" style="grid-column:span 1"><div id="v-cre"></div><b id="cre-nombre">Totalmente creativa</b><p id="cre-txt">La IA lee el tema y la emoción de cada video y diseña sus propios subtítulos, colores, ritmo, transiciones y música.</p>
  <div class="fila"><button class="btn mini" id="cre-gen">✨ Generar una muestra</button><button class="btn mini pri" id="cre-usar">Usar creativa</button></div><button class="btn mini oculto" id="cre-fijar">📌 Fijar este estilo para el canal</button></div></div>`;
  const texto = c?.idioma === 'en' ? 'This lighthouse has been on for one hundred and twenty years and nobody knows who turns it on' : undefined;
  const sel = c?.plantilla || {};
  for (const [tipo, cont] of [['subtitulos', '#v-sub'], ['edicion', '#v-ed']]) {
    $(cont).innerHTML = Object.entries(PL[tipo]).map(([k, v]) => `<div class="plantilla ${!sel.creativa && !sel.usar_guardado && sel[tipo] === k ? 'sel' : ''}"><div data-pv="${tipo}:${k}"></div><b>${v.nombre}</b><p>${v.descripcion}</p><button class="btn mini pri" data-usar="${tipo}:${k}">Usar</button></div>`).join('');
  }
  $$('[data-pv]').forEach(el => {
    const [tipo, k] = el.dataset.pv.split(':');
    const s = tipo === 'subtitulos' ? PL.subtitulos[k] : PL.subtitulos[sel.subtitulos] || PL.subtitulos.karaoke;
    const e = tipo === 'edicion' ? PL.edicion[k] : PL.edicion[sel.edicion || 'dinamica'];
    vista(el, { sub: s, ed: e, imagenes: imgs, texto });
  });
  let muestra = sel.estilo_ia || null;
  const vc = vista($('#v-cre'), { sub: muestra?.subtitulos ? { ...PL.subtitulos.karaoke, ...muestra.subtitulos } : { ...PL.subtitulos.palabra, fuente: 'Bangers', resalte: '#FF4FD8' }, ed: muestra?.edicion ? { ...PL.edicion.dinamica, ...muestra.edicion } : { ...PL.edicion.dinamica, transicion: 'zoomin', trans_dur: .3, saturacion: 1.35 }, imagenes: imgs, texto });
  if (muestra) { $('#cre-nombre').textContent = muestra.nombre || 'Estilo guardado'; $('#cre-txt').textContent = muestra.explicacion || ''; }
  $$('[data-usar]').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => {
    if (!c) throw new Error('Crea un canal primero');
    const [tipo, k] = b.dataset.usar.split(':');
    await guardarPlantilla(c, p => { p[tipo] = k; p.creativa = false; p.usar_guardado = false; });
    toast(`✔ ${PL[tipo][k].nombre} aplicada`); irA('plantillas');
  }));
  $('#cre-usar').onclick = e => conCarga(e.currentTarget, async () => { if (!c) throw new Error('Crea un canal primero'); await guardarPlantilla(c, p => { p.creativa = true; p.usar_guardado = false; }); toast('✔ Plantilla creativa activada'); irA('plantillas'); });
  $('#cre-gen').onclick = e => conCarga(e.currentTarget, async () => {
    if (!c) throw new Error('Crea un canal primero');
    const o = PL.opciones;
    const prompt = `Diseña un estilo de subtítulos y edición ÚNICO y llamativo para shorts de este canal, coherente con la emoción de su tema y legible en móvil.\n${canalTxt(c)}\nResponde SOLO JSON: {"nombre":"nombre creativo corto","explicacion":"por qué encaja (1 frase, español)","subtitulos":{"modo":${JSON.stringify(o.modos)},"fuente":${JSON.stringify(o.fuentes)},"tam":60-160,"mayus":bool,"color":"#hex","resalte":"#hex","borde":"#hex","grosor":0-12,"sombra":0-8,"palabras":1-7,"anim":${JSON.stringify(o.anims)},"pos":0.45-0.82,"caja":bool,"caja_color":"#hex","caja_opacidad":0-1,"rotar":bool},"edicion":{"ritmo":1.5-5,"movimiento":${JSON.stringify(o.movimientos)},"transicion":${JSON.stringify(o.transiciones)},"trans_dur":0.1-0.6,"contraste":0.9-1.25,"saturacion":0.5-1.4,"calidez":-0.1-0.12,"grano":0-25,"vineta":bool,"vhs":bool,"rec":bool,"sfx":${JSON.stringify(o.sfx)},"sacudida_gancho":bool,"musica":${JSON.stringify(o.musicas)},"musica_vol":0.1-0.3}}`;
    const { res } = await gemini(prompt, { temp: 1.15 });
    muestra = res;
    vc.actualizar({ sub: { ...PL.subtitulos.karaoke, ...res.subtitulos }, ed: { ...PL.edicion.dinamica, ...res.edicion } });
    $('#cre-nombre').textContent = res.nombre || 'Estilo creativo'; $('#cre-txt').textContent = res.explicacion || ''; $('#cre-fijar').classList.remove('oculto');
  });
  $('#cre-fijar').onclick = e => conCarga(e.currentTarget, async () => { await guardarPlantilla(c, p => { p.estilo_ia = muestra; p.usar_guardado = true; p.creativa = false; }); toast(`📌 «${esc(muestra.nombre)}» fijado para ${esc(c.nombre)}`); irA('plantillas'); });
}
async function guardarPlantilla(c, fn) {
  const d = await cambiar('data/canales.json', { canales: [] }, d => { const x = d.canales.find(x => x.id === c.id); if (x) { x.plantilla ||= {}; fn(x.plantilla); } return d; }, `Plantilla de ${c.nombre}`);
  CANALES = d.canales;
}

// ================= VIDEOS =================
// estado del video en la página de Facebook del canal (o botón para publicarlo)
function chipFB(v) {
  const c = CANALES.find(c => c.id === v.canal), f = v.facebook;
  if (f?.url) {
    return '';
  }
  if (!c?.meta || v.formato === 'largo') return '';
  return `<button class="btn mini pri" data-fb="${esc(v.tag)}" title="${f?.error ? esc(f.error) : ''}">📘 ${f?.error ? 'Falló: reintentar en' : 'Publicar en'} ${esc(c.meta.pagina || 'Facebook')}</button>`;
}
// ACTIVO (ya se ve), PROGRAMADO (sale solo a una hora) o BORRADOR (no está publicado) en cada red
const REDES_EST = [['youtube', '▶', 'YouTube'], ['tiktok', '♪', 'TikTok'], ['facebook', 'f', 'Facebook'], ['instagram', '◎', 'Instagram']];
function estadoRed(v, red) {
  const d = typeof v[red] === 'object' && v[red] ? v[red] : null, futuro = d?.publica && new Date(d.publica) > new Date();
  if (!d) return { e: 'borrador', t: 'No se ha mandado' };
  if (futuro) return { e: 'programado', t: new Date(d.publica).toLocaleString('es-CO', { weekday: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }), url: d.url };
  if (red === 'tiktok') {
    if (d.status === 'FAILED' || d.error) return { e: 'error', t: d.error || d.estado };
    if (d.status === 'PUBLISH_COMPLETE' || (d.buffer_id && d.estado !== 'publicando')) return { e: 'activo', t: 'Publicado', url: d.url };
    if (d.buffer_id) return { e: 'programado', t: 'saliendo' };
    if (d.publish_id) return { e: 'borrador', t: 'Está en la app de TikTok del celular: Bandeja de entrada (Mensajes) → notificación del video' , bandeja: 1 };
    return { e: 'borrador', t: d.en_cola ? 'En espera: TikTok solo deja 5 borradores al día' : 'No se ha mandado' };
  }
  if (d.error) return { e: 'error', t: d.error };
  if (d.estado === 'private' || d.estado === 'retirado') return { e: 'borrador', t: 'Retirado: nadie lo ve' };
  return d.url || d.id ? { e: 'activo', t: 'Publicado', url: d.url } : { e: 'borrador', t: 'No se ha mandado' };
}
function redesDe(v) {  // las redes que el canal tiene conectadas, más donde ya esté el video
  const c = CANALES.find(c => c.id === v.canal) || {}, con = { youtube: c.youtube, tiktok: c.tiktok || c.buffer_tt, facebook: c.meta, instagram: c.meta?.instagram };
  return REDES_EST.filter(([r]) => (v.formato === 'largo' ? r === 'youtube' : con[r]) || ['activo', 'programado'].includes(estadoRed(v, r).e));
}
function estadoVideo(v) { const es = redesDe(v).map(([r]) => estadoRed(v, r).e); return es.includes('activo') ? 'activo' : es.includes('programado') ? 'programado' : 'borrador'; }
const NOM_EST = { activo: 'ACTIVO', programado: 'PROGRAMADO', borrador: 'BORRADOR', error: 'FALLÓ' };
function estadosHTML(v) {
  const rs = redesDe(v); if (!rs.length) return '<div class="ayuda" style="margin:0">Este canal no tiene redes conectadas.</div>';
  return `<div class="estados">${rs.map(([r, , n]) => { const x = estadoRed(v, r), cont = `<span>${n}</span><b>${NOM_EST[x.e]}${x.bandeja ? ' · en tu celular' : ''}</b>${x.e === 'programado' ? `<small>${esc(x.t)}</small>` : ''}`;
    return x.url ? `<a class="est ${x.e}" href="${esc(x.url)}" target="_blank" rel="noopener" title="${esc(x.t)}">${cont}</a>` : `<div class="est ${x.e}" title="${esc(x.t)}">${cont}</div>`; }).join('')}</div>`;
}
async function verVideos() {
  const m = $('main');
  VIDEOS = (await leer('data/videos.json', { videos: [] })).data.videos || [];
  m.innerHTML = `<div class="fila" style="justify-content:space-between"><div><h1>Videos</h1><p class="sub">Listos para descargar y subir. Título, descripción y comentario fijado incluidos.</p></div>
  <select id="fv" style="width:auto"><option value="">Todos los canales</option>${CANALES.map(c => `<option value="${c.id}">${esc(c.nombre)}</option>`).join('')}</select></div><div id="zona-videos"></div>`;
  const pintar = () => listaVideos($('#zona-videos'), () => { const f = $('#fv').value; return VIDEOS.filter(v => !f || v.canal === f); });
  $('#fv').onchange = pintar; pintar();
}
// lista de videos con filtro por estado: la usan «Videos» (todos) y el inicio de cada canal (solo los suyos)
function listaVideos(zona, dameBase, propia = false) {
  let filtro = '', tope = propia ? 12 : 24;
  const pintar = () => {
    const todos = dameBase(), n = { activo: 0, programado: 0, borrador: 0 }; todos.forEach(v => n[estadoVideo(v)]++);
    zona.innerHTML = `<div class="filtros-est"><button data-e="" class="${filtro ? '' : 'sel'}">Todos <i>${todos.length}</i></button>${[['activo', 'Activos'], ['programado', 'Programados'], ['borrador', 'Borradores']].map(([k, t]) => `<button data-e="${k}" class="${k} ${filtro === k ? 'sel' : ''}">${t} <i>${n[k]}</i></button>`).join('')}</div><div class="videos"></div>`;
    $$('[data-e]', zona).forEach(b => b.onclick = () => { filtro = b.dataset.e; tope = propia ? 12 : 24; pintar(); });
    const filtrados = todos.filter(v => !filtro || estadoVideo(v) === filtro), base = filtrados.slice(0, tope), ls = [], puesto = new Set();
    const poner = v => { if (!v || puesto.has(v.tag)) return; puesto.add(v.tag); ls.push(v); };
    for (const v of base) {  // cada video largo va primero y debajo sus shorts
      const L = v.formato === 'largo' ? v : v.largo ? base.find(x => x.tag === v.largo) : null;
      if (L) { poner(L); base.filter(x => x.largo === L.tag).forEach(poner); ls.push({ _fin: true }); } else poner(v);
    }
    $('.videos', zona).innerHTML = ls.length ? ls.map((v, i) => v._fin ? '<div class="grupo-fin"></div>' : `${v.formato === 'largo' ? `<div class="grupo-largo">🎞 <b>Video largo (horizontal, ${Math.round((v.duracion || 0) / 60)} min)</b> y debajo los ${ls.filter(x => x.largo === v.tag).length} shorts que llevan a él</div>` : ''}<div class="video ${v.formato === 'largo' ? 'es-largo' : ''}"><video controls preload="none" playsinline poster="${esc(v.miniatura)}" src="${esc(v.video)}" ${v.formato === 'largo' ? 'style="aspect-ratio:16/9"' : ''}></video><div class="cuerpo">
      <b>${esc(v.titulo)}</b>${v.youtube?.error ? `<div class="ayuda" style="color:var(--rojo);margin:0">${/invalid_grant|reconéctalo/.test(v.youtube.error) ? '⚠ No subió: YouTube venció el permiso del canal. Reconéctalo (aviso rojo en Producir) y vuelve a subirlo.' : 'YouTube: ' + esc(v.youtube.error)}</div>` : ''}<div class="chips" style="margin:0">${propia ? '' : `<span class="chip">${esc(v.canal_nombre || v.canal)}</span>`}<span class="chip">${new Date(v.fecha).toLocaleDateString('es-CO')}</span><span class="chip">${v.duracion || ''} s</span>${v.original ? '<span class="chip a">🌎 versión</span>' : ''}${v.formato === 'largo' ? '<span class="chip a">🎞 Largo</span>' : v.formato === 'derivado' ? '<span class="chip">✂ del largo</span>' : ''}${v.youtube?.stats ? `<span class="chip v">👁 ${v.youtube.stats.vistas.toLocaleString('es-CO')}</span><span class="chip">❤ ${v.youtube.stats.likes}</span><span class="chip">💬 ${v.youtube.stats.comentarios}</span>${v.youtube.stats.retencion != null ? `<span class="chip a">⏱ ${v.youtube.stats.retencion}% retención</span>` : ''}` : ''}</div>
      ${estadosHTML(v)}
      <div class="fila"><a class="btn mini pri" href="${esc(v.video)}" download>⬇ Descargar</a>${v.youtube?.url ? ''
        : (CANALES.find(c => c.id === v.canal)?.youtube ? [CANALES.find(c => c.id === v.canal)] : CANALES.filter(c => c.youtube))
            .map(c => `<button class="btn mini pri" data-yt="${esc(v.tag)}" data-c="${c.id}">▶ Subir a ${esc(c.youtube.nombre)}</button>`).join('')}
      ${(() => { const c = CANALES.find(c => c.id === v.canal), x = estadoRed(v, 'tiktok'); return (c?.tiktok || c?.buffer_tt) && v.formato !== 'largo' && !['activo', 'programado'].includes(x.e) && (!x.bandeja || c.buffer_tt) ? `<button class="btn mini ${c.buffer_tt ? 'pri' : ''}" data-tt="${esc(v.tag)}">♪ ${c.buffer_tt ? 'Publicar en TikTok' : 'Mandar a TikTok'}</button>` : ''; })()}
      ${chipFB(v)}
      </div><details class="mas-video"><summary>⋯ Copiar textos o borrar</summary><div class="fila"><button class="btn mini" data-cp="${i}:t">Título</button><button class="btn mini" data-cp="${i}:d">Descripción</button><button class="btn mini" data-cp="${i}:c">Comentario</button>${v.formato !== 'largo' ? `<button class="btn mini" data-cp="${i}:tk" title="Pie de foto con hashtags para pegar en TikTok">📋 Texto TikTok</button>` : ''}<button class="btn mini peligro" data-del="${esc(v.tag)}" title="Borrar video">🗑 Borrar</button></div></details></div></div>`).join('')
      : `<div class="vacio">${filtro ? 'No hay videos así.' : 'Aún no hay videos. Dale a «Crear video ahora».'}</div>`;
    if (filtrados.length > tope) { zona.insertAdjacentHTML('beforeend', `<div style="text-align:center;margin-top:16px"><button class="btn" data-mas>Ver más (${filtrados.length - tope})</button></div>`); $('[data-mas]', zona).onclick = () => { tope += 24; pintar(); }; }
    $$('[data-yt]', zona).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'subir', canal: b.dataset.c || '', idea: b.dataset.yt, cantidad: '1' }); toast('▶ Subiendo a YouTube (1-2 min). El botón cambia a «En YouTube» cuando termine.', 7000); }));
    $$('[data-fb]', zona).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'publicar_ya', canal: '', idea: b.dataset.fb + '|facebook', cantidad: '1' }); toast('📘 Publicando el Reel en tu página (1-2 min).', 7000); }));
    $$('[data-tt]', zona).forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'tiktok', canal: '', idea: b.dataset.tt, cantidad: '1' }); toast('📲 Mandándolo a TikTok (1 min).', 8000); }));
    $$('[data-del]', zona).forEach(b => b.onclick = e => {
      const btn = e.currentTarget;
      if (!btn.dataset.seguro) { btn.dataset.seguro = 1; btn.textContent = '¿Borrar? toca otra vez'; return; }
      conCarga(btn, async () => {
        const tag = btn.dataset.del;
        try { const r = await gh(`/repos/${REPO.o}/${REPO.r}/releases/tags/${encodeURIComponent(tag)}`); await gh(`/repos/${REPO.o}/${REPO.r}/releases/${r.id}`, { method: 'DELETE' }); } catch (er) { if (er.status !== 404) throw er; }
        try { await gh(`/repos/${REPO.o}/${REPO.r}/git/refs/tags/${encodeURIComponent(tag)}`, { method: 'DELETE' }); } catch { }
        const d = await cambiar('data/videos.json', { videos: [] }, d => { d.videos = d.videos.filter(v => v.tag !== tag); return d; }, 'Video borrado');
        VIDEOS = d.videos; pintar(); toast('🗑 Video borrado');
      });
    });
    $$('[data-cp]', zona).forEach(b => b.onclick = async () => {
      const [i, k] = b.dataset.cp.split(':'), v = ls[+i];
      const txt = k === 'tk' ? `${v.titulo} ${(v.hashtags || []).join(' ')} ${(v.tiktok_tags || ['#fyp', '#parati']).join(' ')}`.replace(/#shorts/ig, '').replace(/\s+/g, ' ').trim() : k === 't' ? v.titulo : k === 'd' ? `${v.descripcion}\n\n${(v.hashtags || []).join(' ')}` : v.comentario_fijado;
      try { await navigator.clipboard.writeText(txt); toast('📋 Copiado'); } catch { prompt('Copia:', txt); }
    });
  };
  pintar();
}

// ================= AJUSTES =================
async function pintarChequeo() {
  const el = $('#a-estado'); if (!el) return;
  const d = (await leer('data/chequeo.json', null)).data;
  if (!d) { el.innerHTML = 'Todavía no se ha revisado. Toca «Revisar conexiones» (tarda ~1 min).'; return; }
  el.innerHTML = `<small>Última revisión: ${esc(d.fecha.replace('T', ' '))}</small>` + Object.entries(d.resultados).map(([n, r]) =>
    `<div style="margin-top:4px">${r.ok ? '✅' : r.ok === null ? '⚪' : '❌'} <b>${esc(n)}</b> — ${esc(r.msg)}</div>`).join('');
}

function verAjustes() {
  const m = $('main');
  const enlaceToken = `https://github.com/settings/tokens/new?scopes=repo,workflow&description=${encodeURIComponent('Fábrica de Shorts')}`;
  m.innerHTML = `<h1>Ajustes</h1><p class="sub">Se llenan una sola vez. Las claves se guardan cifradas en GitHub para que el motor trabaje solo; los pasos con ✓ ya están listos (tócalos para verlos).</p>
  <div class="tarjeta" style="max-width:720px;margin-bottom:14px"><div class="fila" style="justify-content:space-between"><b>🩺 Estado de las conexiones</b><button class="btn mini pri" id="a-chequeo">Revisar conexiones</button></div><div id="a-estado" class="ayuda" style="margin-top:8px">Cargando…</div></div>
  <div class="tarjeta" style="max-width:720px">
    <div class="paso ${cfg.token ? 'listo' : ''}"><div class="n">1</div><div><b>Conectar GitHub</b><div class="ayuda">Abre <a href="${enlaceToken}" target="_blank" rel="noopener">este enlace</a>, en «Expiration» elige <b>No expiration</b>, baja y toca <b>Generate token</b>. Copia el código (empieza por ghp_) y pégalo aquí.</div>
      <input type="password" id="a-token" placeholder="ghp_…" value="${esc(cfg.token)}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.gemini ? 'listo' : ''}"><div class="n">2</div><div><b>Clave de Gemini</b><div class="ayuda">La de <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">aistudio.google.com/apikey</a> (gratis).</div>
      <input type="password" id="a-gemini" placeholder="AIza…" value="${esc(cfg.gemini)}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.pexels ? 'listo' : ''}"><div class="n">3</div><div><b>Clave de Pexels</b><div class="ayuda">La de <a href="https://www.pexels.com/api/" target="_blank" rel="noopener">pexels.com/api</a> (gratis). Sin ella el motor usa solo imágenes IA.</div>
      <input type="password" id="a-pexels" value="${esc(cfg.pexels)}" style="margin-top:8px"></div></div>
    <div class="paso"><div class="n">4</div><div><b>Carpeta de repertorio en Drive</b><div class="ayuda">Sonidos, música, memes y clips tuyos. En Drive: clic derecho a la carpeta → Compartir → «Cualquier persona con el enlace» (Lector). Si una subcarpeta se llama <i>musica</i>, sus audios se usan de fondo; los sonidos con nombre <i>whoosh, boom, pop</i>… reemplazan los del motor.</div>
      <input type="url" id="a-rep" value="${esc(CONFIG.repertorio || '')}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.ytId ? 'listo' : ''}"><div class="n">5</div><div><b>YouTube (para publicar solo)</b><div class="ayuda">Una sola vez, en Google Cloud (gratis):<br>
      1. Abre <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">crear proyecto</a>, nómbralo «Fabrica» y créalo.<br>
      2. Activa la <a href="https://console.cloud.google.com/apis/library/youtube.googleapis.com" target="_blank" rel="noopener">YouTube Data API v3</a> y la <a href="https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com" target="_blank" rel="noopener">YouTube Analytics API</a> (botón Habilitar en cada una; la segunda da la retención).<br>
      3. Ve a <a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener">Google Auth Platform</a> → Comenzar: nombre «Fábrica», tu correo, público <b>Externo</b>. Luego en <b>Público</b> toca <b>Publicar app</b> (si la dejas en «Prueba», el permiso caduca cada 7 días).<br>
      4. En <a href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noopener">Clientes</a> → Crear cliente → <b>Aplicación web</b>. En «Orígenes de JavaScript» pega <code>${esc(location.origin)}</code> y en «URI de redireccionamiento» pega <code>${esc(REDIRECT)}</code>. Crear.<br>
      5. Copia el <b>ID de cliente</b> y el <b>Secreto</b> aquí abajo. Después conecta cada canal desde Canales → Editar → Conectar YouTube.</div>
      <input type="text" id="a-ytid" placeholder="ID de cliente (…apps.googleusercontent.com)" value="${esc(cfg.ytId)}" style="margin-top:8px">
      <input type="password" id="a-ytsec" placeholder="Secreto del cliente (GOCSPX-…)" value="${esc(cfg.ytSecret)}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.cfId ? 'listo' : ''}"><div class="n">6</div><div><b>Imágenes con IA (gratis, muy recomendado)</b><div class="ayuda">Cuando no hay foto o video que muestre exactamente lo que se narra, la IA crea esa imagen (de la época y el lugar correctos) en vez de poner algo genérico. También para los estilos «IA + internet»: crea una cuenta gratis en <a href="https://dash.cloudflare.com/sign-up" target="_blank" rel="noopener">Cloudflare</a>, entra a <b>AI → Workers AI → Use REST API</b>, toca <b>Create a Workers AI API Token</b> y copia el token y tu <b>Account ID</b>. Da unas 100+ imágenes gratis al día.</div>
      <input type="text" id="a-cfid" placeholder="Account ID" value="${esc(cfg.cfId)}" style="margin-top:8px"><input type="password" id="a-cftok" placeholder="API Token" value="${esc(cfg.cfTok)}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.ttKey ? 'listo' : ''}"><div class="n">7</div><div><b>TikTok (gratis, ~15 min)</b><div class="ayuda">Los videos te llegan como <b>borrador</b> a la app de TikTok: tocas la notificación, le pones un sonido en tendencia, pegas el texto (botón «📋 Texto TikTok» en Videos) y publicas.<br>
      1. Entra a <a href="https://developers.tiktok.com/apps" target="_blank" rel="noopener">developers.tiktok.com</a> con tu cuenta de TikTok → <b>Manage apps → Connect an app</b> (tipo individual). Nómbrala «Fabrica».<br>
      2. En los datos de la app pega: sitio web <code>${esc(REDIRECT)}</code> · términos <code>${esc(REDIRECT)}terminos.html</code> · privacidad <code>${esc(REDIRECT)}privacidad.html</code>. Plataforma: <b>Web</b>.<br>
      3. Arriba, junto al nombre, cambia el interruptor a <b>Sandbox</b> → <b>Create Sandbox</b>.<br>
      4. En el sandbox: <b>Add products</b> → <b>Login Kit</b> (en Redirect URI → Web pega <code>${esc(REDIRECT)}</code>) y <b>Content Posting API</b> (deja «Direct Post» apagado). En <b>Scopes</b> deja <code>user.info.basic</code> y <code>video.upload</code>. Toca <b>Apply changes</b>.<br>
      5. En <b>Sandbox settings → Target users → Add account</b> entra con la cuenta de TikTok donde vas a publicar (hasta 10 cuentas; tarda hasta 1 hora en aparecer).<br>
      6. Copia el <b>Client key</b> y el <b>Client secret</b> del sandbox aquí abajo → Guardar. Luego en Canales → Editar → <b>Conectar TikTok</b>.<br>
      <small>Si TikTok no te deja publicar en público el borrador que llega desde el sandbox, toca «Submit for review» en la app (solo con «Upload», la revisión es más sencilla). Mientras tanto puedes bajar el video y subirlo tú con el mismo texto.</small></div>
      <input type="text" id="a-ttkey" placeholder="Client Key" value="${esc(cfg.ttKey)}" style="margin-top:8px"><input type="password" id="a-ttsec" placeholder="Client Secret" value="${esc(cfg.ttSec)}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.buffer ? 'listo' : ''}"><div class="n">★</div><div><b>TikTok automático, sin borradores (gratis, 5 min)</b><div class="ayuda">Buffer ya tiene el permiso de TikTok para publicar solo. Su plan gratis deja conectar 3 cuentas.<br>
      1. Crea tu cuenta gratis en <a href="https://buffer.com" target="_blank" rel="noopener">buffer.com</a>.<br>
      2. Abre tu TikTok en otra pestaña con la cuenta que vas a usar y conéctala en <a href="https://account.buffer.com/channels" target="_blank" rel="noopener">Buffer → Channels</a>.<br>
      3. Saca tu clave en <a href="https://publish.buffer.com/settings/api" target="_blank" rel="noopener">Buffer → Settings → API</a> y pégala aquí → Guardar.</div>
      <input type="password" id="a-buffer" placeholder="Clave de Buffer (API key)" value="${esc(cfg.buffer || '')}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.sfx ? 'listo' : ''}"><div class="n">8</div><div><b>Tus sonidos de edición</b><div class="ayuda">Tus efectos (whoosh, risers, booms, golpes, suspenso…) están guardados cifrados en la fábrica. Pega aquí la clave que te pasé en el chat y la fábrica los usa en cada video.</div>
      <input type="password" id="a-sfx" placeholder="Clave de sonidos" value="${esc(cfg.sfx || '')}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.metaId ? 'listo' : ''}"><div class="n">9</div><div><b>Instagram y Facebook Reels (gratis, ~15 min)</b><div class="ayuda">Para publicar Reels solo. Necesitas una <b>página de Facebook</b> y tu Instagram en modo <b>profesional</b> (Creador) vinculado a esa página (en Instagram: Configuración → Tipo de cuenta → Cambiar a profesional; luego Centro de cuentas → vincula la página).<br>
      1. Entra a <a href="https://developers.facebook.com/apps/creation/" target="_blank" rel="noopener">developers.facebook.com → Crear app</a>, nómbrala «Fabrica». En casos de uso elige <b>«Administrar todo en tu página»</b> (y, si vas a subir Reels a Instagram, agrega también el de Instagram). Si pregunta por un portafolio empresarial, elige no conectar por ahora.<br>
      2. En <b>Casos de uso → Personalizar</b>: deja marcados <code>pages_show_list, pages_read_engagement, pages_manage_posts</code>. En la configuración de <b>Inicio de sesión con Facebook</b>, en «URI de redireccionamiento de OAuth válidos», pega <code>${esc(REDIRECT)}</code> → Guardar. (El «ID de configuración» de abajo solo hace falta en apps tipo Empresa; si no lo tienes, déjalo vacío).<br>
      3. En <b>Configuración de la app → Básica</b>: pega en «URL de la política de privacidad» <code>${esc(REDIRECT)}privacidad.html</code> y en «Términos» <code>${esc(REDIRECT)}terminos.html</code>. Copia el <b>Identificador de la app</b> y la <b>Clave secreta</b> aquí abajo → Guardar.<br>
      4. Deja la app en modo <b>Desarrollo</b>: así funciona con tus propias cuentas sin revisión de Meta. Luego conecta: cada canal en <b>Canales → Editar → 📡 Redes</b> y cada página de imágenes en <b>📘 Facebook</b>. Acepta todos los permisos.</div>
      <input type="text" id="a-metaid" placeholder="Identificador de la app (App ID)" value="${esc(cfg.metaId || '')}" style="margin-top:8px">
      <input type="password" id="a-metasec" placeholder="Clave secreta de la app (App Secret)" value="${esc(cfg.metaSec || '')}" style="margin-top:8px">
      <input type="text" id="a-metacfg" placeholder="ID de configuración (Inicio de sesión con Facebook para empresas → Configuraciones)" value="${esc(cfg.metaCfg || '')}" style="margin-top:8px"></div></div>
    <div class="paso ${cfg.sketch ? 'listo' : ''}"><div class="n">10</div><div><b>Modelos 3D reales para Física al Límite (gratis, 2 min)</b><div class="ayuda">Con esto la fábrica baja motos, carros, buses y personas 3D de verdad (gratuitos y con licencia libre) desde Sketchfab.<br>
      1. Crea una cuenta gratis en <a href="https://sketchfab.com/signup" target="_blank" rel="noopener">sketchfab.com</a>.<br>
      2. Entra a <a href="https://sketchfab.com/settings/password" target="_blank" rel="noopener">Settings → Password &amp; API</a> y copia tu <b>API Token</b>.<br>
      3. Pégalo aquí abajo → Guardar.</div>
      <input type="password" id="a-sketch" placeholder="API Token de Sketchfab" value="${esc(cfg.sketch || '')}" style="margin-top:8px"></div></div>
    <button class="btn pri gde" id="a-guardar">Guardar y probar todo</button>
    <div id="a-res" style="margin-top:14px"></div>
  </div>
  <h2>Motor</h2><div class="tarjeta" style="max-width:720px"><p style="margin-top:0">Haz un video de prueba con un guion de ejemplo (no gasta ideas).</p><button class="btn" id="a-demo">🧪 Probar el motor</button>
  <p class="ayuda">Repositorio: <a href="https://github.com/${REPO.o}/${REPO.r}" target="_blank" rel="noopener">${REPO.o}/${REPO.r}</a></p></div>`;
  // los pasos ya hechos quedan plegados para que la página no sea un muro de texto
  $$('.paso.listo', m).forEach(x => { x.classList.add('plegado'); const b = $('b', x); b.insertAdjacentHTML('beforeend', ' <span class="chip v">✓ listo · tocar para ver</span>'); b.style.cursor = 'pointer'; b.onclick = () => x.classList.toggle('plegado'); });
  $('#a-demo').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'demo', canal: '', idea: '', cantidad: '1' }); toast('🧪 Prueba en marcha. Mírala en Producir.'); });
  pintarChequeo();
  $('#a-chequeo').onclick = e => conCarga(e.currentTarget, async () => {
    await lanzar({ accion: 'chequeo', canal: '', idea: '', cantidad: '1' });
    $('#a-estado').innerHTML = '⏳ Probando cada clave contra su servicio… (~1 min). Vuelve a abrir Ajustes en un momento.';
    setTimeout(() => { if ($('#a-estado')) pintarChequeo(); }, 90000);
  });
  $('#a-guardar').onclick = e => conCarga(e.currentTarget, async () => {
    const res = [], ok = (b, t) => res.push(`<div>${b ? '✅' : '❌'} ${t}</div>`);
    cfg.token = $('#a-token').value.trim(); cfg.gemini = $('#a-gemini').value.trim(); cfg.pexels = $('#a-pexels').value.trim(); cfg.ytId = $('#a-ytid').value.trim(); cfg.ytSecret = $('#a-ytsec').value.trim(); cfg.cfId = $('#a-cfid').value.trim(); cfg.cfTok = $('#a-cftok').value.trim(); cfg.ttKey = $('#a-ttkey').value.trim(); cfg.ttSec = $('#a-ttsec').value.trim(); cfg.sfx = $('#a-sfx').value.trim(); cfg.metaId = $('#a-metaid').value.trim(); cfg.metaSec = $('#a-metasec').value.trim(); cfg.sketch = $('#a-sketch').value.trim();
    cfg.metaCfg = $('#a-metacfg').value.trim(); const bufAntes = cfg.buffer; cfg.buffer = $('#a-buffer').value.trim();
    ['token', 'gemini', 'pexels', 'ytId', 'ytSecret', 'cfId', 'cfTok', 'ttKey', 'ttSec', 'buffer', 'sfx', 'metaId', 'metaSec', 'metaCfg', 'sketch'].forEach(k => LS.set(k, cfg[k])); MODELOS = null;
    let repoOk = false;
    try { const r = await gh(`/repos/${REPO.o}/${REPO.r}`); repoOk = !!r.permissions?.push; ok(repoOk, repoOk ? 'GitHub conectado' : 'El token no tiene permiso de escritura'); } catch (er) { ok(false, 'GitHub: token inválido'); }
    if (cfg.gemini) { try { const ms = await modelos(); ok(true, `Gemini funciona (${ms[0]})`); } catch (er) { ok(false, 'Gemini: ' + er.message); } }
    if (cfg.pexels) { try { const r = await fetch('https://api.pexels.com/v1/search?query=ocean&per_page=1', { headers: { Authorization: cfg.pexels } }); ok(r.ok, r.ok ? 'Pexels funciona' : 'Pexels: clave inválida'); } catch { ok(true, 'Pexels guardada (se usa en el motor)'); } }
    if (repoOk) {
      try {
        for (const [n, v] of [['GEMINI_API_KEY', cfg.gemini], ['PEXELS_API_KEY', cfg.pexels], ['YT_CLIENT_ID', cfg.ytId], ['YT_CLIENT_SECRET', cfg.ytSecret], ['CF_ACCOUNT_ID', cfg.cfId], ['CF_API_TOKEN', cfg.cfTok], ['TT_CLIENT_KEY', cfg.ttKey], ['TT_CLIENT_SECRET', cfg.ttSec], ['BUFFER_API_KEY', cfg.buffer], ['SFX_CLAVE', cfg.sfx], ['META_APP_ID', cfg.metaId], ['META_APP_SECRET', cfg.metaSec], ['SKETCHFAB_TOKEN', cfg.sketch]]) if (v) await guardarSecreto(n, v);
        ok(true, 'Claves guardadas cifradas para el motor');
        if (cfg.buffer && cfg.buffer !== bufAntes) { await lanzar({ accion: 'buffer_conectar', canal: '', idea: '', cantidad: '1' }); ok(true, 'Conectando TikTok automático (1 min). Después escoge la cuenta en cada canal: ⚙ → Redes'); }
      } catch (er) { ok(false, 'No pude guardar las claves en GitHub: ' + er.message); }
      const rep = $('#a-rep').value.trim();
      if (rep !== (CONFIG.repertorio || '')) { try { CONFIG = await cambiar('data/config.json', {}, d => { d.repertorio = rep; return d; }, 'Repertorio'); ok(true, 'Carpeta de repertorio guardada'); } catch (er) { ok(false, er.message); } }
    }
    $('#a-res').innerHTML = res.join('');
    await cargarTodo(); pintarPill(); cargarRuns();
  });
}

// ---------- arranque ----------
document.addEventListener('DOMContentLoaded', async () => {
  $$('nav button').forEach(b => b.onclick = () => irA(b.dataset.v));
  $('#selcanal').onchange = e => { activo = e.target.value; LS.set('canal', activo); irA(vistaActual); };
  $('main').innerHTML = '<div class="sub">Cargando tu fábrica…</div>';
  await cargarTodo();
  await terminarOAuth();
  pintarPill();
  irA(!cfg.token ? 'ajustes' : 'producir');
  cargarRuns();
});
window.irA = irA;
