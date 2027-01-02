/* Calendario de contenido + ciclos de aprendizaje. Usa las funciones globales de app.js. */
'use strict';
let CAL = {}, CAL_MES = null;
const ESTADOS = {
  planeado: ['Planeado', '#5ab0ff'], produciendo: ['Produciendo', '#FFE14D'], listo: ['Listo · falta tu visto bueno', '#ff9f43'],
  programado: ['Programado', '#b98cff'], publicado: ['Publicado', '#7CFF4F'], error: ['Error', '#ff4d5e'],
};
const DIAS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const hoyCO = () => { const d = new Date(Date.now() - 5 * 3600e3); return d.toISOString().slice(0, 10); };
const sumarDias = (f, n) => { const d = new Date(f + 'T12:00:00'); d.setDate(d.getDate() + n); return iso(d); };
const uid = () => Math.random().toString(36).slice(2, 9);
const fechaPub = v => { const f = v.youtube?.publica || v.youtube?.subido || v.fecha; if (!f) return null; return new Date(new Date(f).getTime() - 5 * 3600e3).toISOString().slice(0, 10); };
// Reels que el piloto dejó en la página de Facebook (programados o ya publicados)
const fechaFB = v => { const f = v.facebook?.url && (v.facebook.publica || v.facebook.subido); return f ? new Date(new Date(f).getTime() - 5 * 3600e3).toISOString() : ''; };
const dc = cid => (CAL[cid] ||= { plan: [], ciclos: [], lecciones: [] });

function horasDe(c) {
  let hs = String(c.yt_horas || c.yt_hora || '18:00').split(',').map(x => x.trim()).filter(x => /^\d{1,2}:\d{2}$/.test(x)).map(x => x.padStart(5, '0'));
  if (!hs.length) hs = ['18:00'];
  const n = Math.max(1, +c.por_dia || 1);
  const base = ['18:00', '12:00', '21:00', '09:00', '15:00'];
  while (hs.length < n) hs.push(base.find(b => !hs.includes(b)) || '20:00');
  return hs.slice(0, n).sort();
}

function metricasDe(vids) {
  if (!vids.length) return { videos: 0 };
  const st = vids.map(v => v.youtube?.stats || {});
  const vistas = st.map(s => s.vistas || 0), tot = vistas.reduce((a, b) => a + b, 0);
  const ret = st.map(s => s.retencion).filter(x => x != null);
  const orden = [...vistas].sort((a, b) => a - b);
  return { videos: vids.length, vistas: tot, promedio: Math.round(tot / vids.length), mediana: orden[Math.floor(orden.length / 2)],
    retencion: ret.length ? Math.round(ret.reduce((a, b) => a + b, 0) / ret.length * 10) / 10 : null,
    likes_por_mil: Math.round(1000 * st.reduce((a, s) => a + (s.likes || 0), 0) / Math.max(1, tot) * 10) / 10 };
}
const videosCiclo = (cid, x) => VIDEOS.filter(v => v.canal === cid && v.youtube?.id && (f => f && f >= x.inicio && f <= x.fin)(fechaPub(v)));

async function verCalendario() {
  const m = $('main');
  if (!CANALES.length) { m.innerHTML = '<div class="vacio"><h2>Primero crea un canal</h2></div>'; return; }
  const c = canal();
  m.innerHTML = '<div class="sub">Cargando calendario…</div>';
  CAL = (await leer('data/calendario.json', {})).data || {};
  VIDEOS = (await leer('data/videos.json', { videos: [] })).data.videos || [];
  if (!CAL_MES) CAL_MES = hoyCO().slice(0, 7);
  pintarCalendario(c);
}

function pintarCalendario(c) {
  const m = $('main'), d = dc(c.id), hoy = hoyCO();
  const [a, mes] = CAL_MES.split('-').map(Number);
  const primero = new Date(a, mes - 1, 1), desfase = (primero.getDay() + 6) % 7;
  const ini = new Date(a, mes - 1, 1 - desfase);
  const pendientes = d.plan.filter(h => h.fecha >= hoy && ['planeado', 'listo'].includes(h.estado)).length;
  const porAprobar = d.plan.filter(h => h.estado === 'listo' && h.tag).length;
  const activo_ = d.ciclos.find(x => x.estado !== 'cerrado' && x.inicio <= hoy && x.fin >= hoy);
  let celdas = '';
  for (let k = 0; k < 42; k++) {
    const dia = new Date(ini); dia.setDate(ini.getDate() + k);
    const f = iso(dia), fuera = dia.getMonth() !== mes - 1;
    const huecos = d.plan.filter(h => h.fecha === f).sort((x, y) => x.hora.localeCompare(y.hora));
    const tagsPlan = new Set(huecos.map(h => h.tag).filter(Boolean));
    const sueltos = VIDEOS.filter(v => v.canal === c.id && v.youtube?.id && fechaPub(v) === f && !tagsPlan.has(v.tag));
    const enCiclo = d.ciclos.some(x => f >= x.inicio && f <= x.fin);
    celdas += `<div class="cal-dia ${fuera ? 'fuera' : ''} ${f === hoy ? 'hoy' : ''} ${enCiclo ? 'ciclo' : ''}" data-f="${f}">
      <div class="cal-num">${dia.getDate()}${f >= hoy ? `<button class="cal-mas" data-nuevo="${f}" title="Agregar video">＋</button>` : ''}</div>
      ${huecos.map(h => { const v = VIDEOS.find(x => x.tag === h.tag); const e = ESTADOS[h.estado] || ESTADOS.planeado;
        return `<div class="cal-h" data-h="${h.id}" style="--c:${e[1]}"><b>${h.tipo === 'largo' ? '🎞 ' : h.tipo === 'derivado' ? '✂ ' : ''}${esc(h.hora)}</b> ${esc((h.titulo || (h.tipo === 'largo' ? 'Video largo' : 'Idea automática')).slice(0, 42))}${v?.youtube?.stats ? `<i>👁 ${v.youtube.stats.vistas.toLocaleString('es-CO')}</i>` : ''}</div>`; }).join('')}
      ${sueltos.map(v => `<a class="cal-h" style="--c:${ESTADOS.publicado[1]}" href="${esc(v.youtube.url)}" target="_blank" rel="noopener"><b>✔</b> ${esc(v.titulo.slice(0, 42))}${v.youtube.stats ? `<i>👁 ${v.youtube.stats.vistas.toLocaleString('es-CO')}</i>` : ''}</a>`).join('')}
      ${VIDEOS.filter(v => v.canal === c.id && !v.youtube?.id && fechaFB(v).slice(0, 10) === f && !tagsPlan.has(v.tag)).sort((x, y) => fechaFB(x).localeCompare(fechaFB(y))).map(v => { const esp = new Date(v.facebook.publica || 0) > new Date(); return `<a class="cal-h" style="--c:${ESTADOS[esp ? 'programado' : 'publicado'][1]}" href="${esc(v.facebook.url)}" target="_blank" rel="noopener"><b>📘 ${esp ? '⏰' : '✔'} ${fechaFB(v).slice(11, 16)}</b> ${esc(v.titulo.slice(0, 42))}</a>`; }).join('')}
    </div>`;
  }
  const hs = horasDe(c), manana = sumarDias(hoy, 1);
  const cuantosManana = d.plan.filter(h => h.fecha === manana && h.estado !== 'error').length;
  m.innerHTML = `<h1>Calendario · ${esc(c.nombre)}</h1>
    ${c.yt_caido ? avisoConexion() : ''}
    <div class="tarjeta resalta" style="margin:12px 0 14px"><div class="fila" style="justify-content:space-between"><b style="font-size:17px">🤖 Piloto automático</b>
      <span class="ayuda" style="margin:0">${c.auto ? `Cada día hace ${c.por_dia || 1} short${(c.por_dia || 1) > 1 ? 's' : ''} para las ${hs.join(', ')}${c.yt_publicar === 'auto' && c.youtube ? ' y los programa en YouTube' : c.meta && c.meta_auto ? ' y los programa en tu página de Facebook' : ' y espera tu visto bueno'}${c.fb_pagina ? ' · también salen como Reel en tu página' : ''}.` : 'Apagado: solo se hace lo que planees o pidas a mano.'}</span></div>
      <div class="dos" style="margin-top:6px">
        <label class="interruptor"><input type="checkbox" id="pil-auto" ${c.auto ? 'checked' : ''}><span></span><div><b>Hacer videos solo todos los días</b></div></label>
        <label class="interruptor"><input type="checkbox" id="pil-pub" ${(c.meta && !c.youtube ? c.meta_auto : c.yt_publicar === 'auto') ? 'checked' : ''}><span></span><div><b>Publicar sin mi aprobación</b><div class="ayuda" style="margin:0">${c.youtube ? 'Suben solos a YouTube a su hora.' : c.meta ? 'Salen solos como Reel en tu página, a su hora.' : 'Conecta YouTube o Facebook en el canal.'}</div></div></label></div>
      <div class="dos"><div><label>Shorts por día</label><select id="pil-n">${[1, 2, 3, 4, 5].map(n => `<option ${n === (+c.por_dia || 1) ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
        <div><label>Horas de publicación (Colombia)</label><input type="text" id="pil-h" value="${esc(hs.join(', '))}" placeholder="12:00, 18:00, 21:00"></div></div>
      <label class="interruptor"><input type="checkbox" id="auto-mejora" ${c.auto_mejora ? 'checked' : ''}><span></span><div><b>Mejora automática</b><div class="ayuda" style="margin:0">Cada 2 semanas la IA revisa qué funcionó y ajusta el canal sola.</div></div></label>
      <div class="fila" style="margin-top:12px"><button class="btn pri" id="pil-ok">Guardar</button>${porAprobar ? `<button class="btn pri" id="cal-aprobar">✅ Aprobar y programar los ${porAprobar} listos</button>` : ''}<span class="ayuda" style="margin:0">${pendientes} por salir${cuantosManana ? ` · mañana ${cuantosManana}` : ''}${activo_ ? ` · ciclo: «${esc(activo_.nombre)}»` : ''}</span></div></div>
    ${porAprobar ? `<div class="aviso">Tienes ${porAprobar} video(s) listo(s) esperando tu visto bueno: botón «Aprobar» de arriba, o tócalos en el calendario.</div>` : ''}
    <div class="cal-nav"><button class="btn mini" id="cal-ant">◀</button><b>${MESES[mes - 1]} ${a}</b><button class="btn mini" id="cal-sig">▶</button>
      <span class="chips" style="margin:0 0 0 auto">${Object.values(ESTADOS).map(([t, col]) => `<span class="chip" style="border-color:${col}55"><span style="color:${col}">●</span> ${t.split(' ·')[0]}</span>`).join('')}</span></div>
    <div class="cal-grid">${DIAS.map(x => `<div class="cal-cab">${x}</div>`).join('')}${celdas}</div>
    <h2>📋 Ideas de los próximos días</h2><div id="cal-lista" class="cola"></div>
    ${d.lecciones?.length ? `<h2>📚 Lo que la fábrica ya aprendió</h2><div class="tarjeta"><ul class="lista">${d.lecciones.slice(-8).map(x => `<li>${esc(x)}</li>`).join('')}</ul><p class="ayuda">Se usan solas en cada idea y guion nuevo.</p></div>` : ''}
    <details class="tarjeta plegable" style="margin-top:18px"><summary><b>🛠 Herramientas avanzadas</b> <span class="ayuda">— planear días a mano, producir un lapso, ciclos de aprendizaje</span></summary>
      <div class="fila" style="margin-top:12px"><select id="cal-dias" style="width:auto"><option value="7">7 días</option><option value="14" selected>14 días</option><option value="30">30 días</option></select>
        <button class="btn" id="cal-planear">🗓 Planear esos días</button><button class="btn" id="cal-ya" title="Hace ya todos los videos planeados de esos días">🎬 Producir todo ese lapso</button></div>
      <p class="ayuda">Planear llena el calendario con ideas a las horas del piloto; puedes tocar cualquier día para cambiar la idea, la hora o agregar un video (＋).</p>
      <div class="fila" style="justify-content:space-between;margin-top:16px"><div><b>🔬 Ciclos de aprendizaje</b><p class="ayuda" style="margin:2px 0 0">Marca un lapso, di qué quieres probar y al final la IA te dice qué funcionó y qué cambiar.</p></div>
      <button class="btn" id="ciclo-nuevo">＋ Nuevo ciclo</button></div>
      <div id="ciclo-form" class="tarjeta oculto" style="margin-top:12px"></div>
      <div id="ciclos" class="cola" style="margin-top:12px"></div></details>`;
  $('#pil-ok').onclick = e => conCarga(e.currentTarget, async () => {
    const horas = $('#pil-h').value.split(',').map(x => x.trim()).filter(Boolean);
    if (horas.some(x => !/^\d{1,2}:\d{2}$/.test(x))) throw new Error('Escribe las horas así: 12:00, 18:00, 21:00');
    const val = { auto: $('#pil-auto').checked, yt_publicar: $('#pil-pub').checked ? 'auto' : 'manual', por_dia: +$('#pil-n').value, yt_horas: horas.map(x => x.padStart(5, '0')).join(','), auto_mejora: $('#auto-mejora').checked };
    if (c.meta && !c.youtube) { val.meta_auto = $('#pil-pub').checked; val.yt_publicar = c.yt_publicar || 'manual'; }
    if (val.yt_publicar === 'auto' && !c.youtube && !c.meta) toast('Ojo: para publicar solo, conecta YouTube en Canales → Editar → Redes.', 7000);
    const nuevo = await cambiar('data/canales.json', { canales: [] }, x => { const cc = x.canales.find(y => y.id === c.id); if (cc) Object.assign(cc, val); return x; }, `Piloto automático de ${c.nombre}`);
    CANALES = nuevo.canales; Object.assign(c, val);
    toast(val.auto ? `🤖 Piloto activo: ${val.por_dia}/día a las ${val.yt_horas.replaceAll(',', ', ')}` : '✋ Piloto apagado', 6000);
    pintarCalendario(c);
  });
  $('#cal-ant').onclick = () => { CAL_MES = sumarDias(CAL_MES + '-01', -1).slice(0, 7); pintarCalendario(c); };
  $('#cal-sig').onclick = () => { CAL_MES = sumarDias(CAL_MES + '-28', 7).slice(0, 7); pintarCalendario(c); };
  $('#cal-planear').onclick = e => conCarga(e.currentTarget, () => planear(c, +$('#cal-dias').value));
  $('#cal-ya').onclick = e => conCarga(e.currentTarget, async () => {
    const n = +$('#cal-dias').value, cuantos = d.plan.filter(h => h.estado === 'planeado' && h.fecha <= sumarDias(hoy, n)).length;
    if (!cuantos) throw new Error('No hay videos planeados en ese lapso. Toca «Planear» primero.');
    await lanzar({ accion: 'calendario', canal: c.id, idea: 'dias:' + n, cantidad: '1' });
    toast(`🎬 Produciendo ${cuantos} videos (unos 8-12 min cada uno). Van apareciendo en naranja para tu visto bueno.`, 8000);
  });
  if ($('#cal-aprobar')) $('#cal-aprobar').onclick = e => conCarga(e.currentTarget, async () => {
    if (!c.youtube) throw new Error('Conecta YouTube en el canal primero');
    if (c.yt_caido) throw new Error('Primero reconecta YouTube (aviso rojo de arriba)');
    const ls = d.plan.filter(h => h.estado === 'listo' && h.tag).sort((a, b) => (a.fecha + a.hora).localeCompare(b.fecha + b.hora));  // el largo sube antes que sus shorts
    await lanzar({ accion: 'subir', canal: c.id, idea: ls.map(h => `${h.tag}@${h.fecha}T${h.hora}`).join(','), cantidad: '1' });
    toast(`✅ Subiendo y programando ${ls.length} videos, cada uno a su hora (1-2 min por video).`, 8000);
  });
  $$('[data-h]').forEach(x => x.onclick = () => editarHueco(c, d.plan.find(h => h.id === x.dataset.h)));
  $$('[data-nuevo]').forEach(x => x.onclick = ev => { ev.stopPropagation(); editarHueco(c, { id: uid(), fecha: x.dataset.nuevo, hora: horasDe(c)[0], idea: null, titulo: '', estado: 'planeado', nuevo: true }); });
  $('#ciclo-nuevo').onclick = () => formCiclo(c);
  pintarCiclos(c);
  pintarLista(c);
}

async function pintarLista(c) {
  const d = dc(c.id), hoy = hoyCO(), el = $('#cal-lista');
  const futuros = d.plan.filter(h => h.fecha >= hoy && h.estado !== 'publicado').sort((a, b) => (a.fecha + a.hora).localeCompare(b.fecha + b.hora));
  if (!futuros.length) { el.innerHTML = `<div class="sub">${c.auto ? 'El piloto elige los temas solo. Si quieres decidir tú qué sale, toca «Planear».' : 'No hay nada planeado. Toca «Planear».'}</div>`; return; }
  const ideas = (await leer(`data/ideas/${c.id}.json`, { ideas: [] })).data.ideas;
  const pend = ideas.filter(i => (i.estado || 'pendiente') === 'pendiente');
  const dia = f => new Date(f + 'T12:00:00').toLocaleDateString('es-CO', { weekday: 'short', day: 'numeric', month: 'short' });
  el.innerHTML = futuros.map(h => {
    const e = ESTADOS[h.estado] || ESTADOS.planeado, idea = ideas.find(i => i.id === h.idea), v = VIDEOS.find(x => x.tag === h.tag);
    return `<div class="trabajo" style="align-items:flex-start;border-left:3px solid ${e[1]}"><div style="min-width:92px"><b>${h.tipo === 'largo' ? '🎞 ' : h.tipo === 'derivado' ? '✂ ' : ''}${dia(h.fecha)}</b>${h.variante ? `<div class="chip" style="margin-top:4px;font-size:11px">🧪 ${esc(String(h.variante.valor))}</div>` : ''}<div class="ayuda" style="margin:0">${h.hora} · <span style="color:${e[1]}">${e[0].split(' ·')[0]}</span></div></div>
      <div class="info" style="white-space:normal">${h.estado === 'planeado'
        ? `<select data-li="${h.id}" style="padding:6px 8px"><option value="">✨ Idea automática (la mejor del momento)</option>${[...(idea && !pend.includes(idea) ? [idea] : []), ...pend].map(i => `<option value="${i.id}" ${i.id === h.idea ? 'selected' : ''}>${i.puntaje ?? '–'} · ${esc(i.titulo)}</option>`).join('')}</select>`
        : `<b>${esc(h.titulo || '')}</b>`}
        ${idea?.gancho ? `<div class="ayuda" style="margin:4px 0 0">🎣 “${esc(idea.gancho)}”</div>` : ''}${idea?.angulo && h.estado === 'planeado' ? `<div class="ayuda" style="margin:2px 0 0">${esc(idea.angulo)}</div>` : ''}
        ${h.error ? `<div class="ayuda" style="color:var(--rojo);margin:2px 0 0">⚠ ${esc(h.error)}</div>` : ''}</div>
      <div class="fila">${['planeado', 'error'].includes(h.estado) ? `<button class="btn mini" data-lp="${h.id}">🎬 Producir</button>` : ''}
        ${h.estado === 'listo' && h.tag && c.youtube ? `<button class="btn mini pri" data-la="${h.id}">✅ Aprobar</button>` : ''}
        ${v ? `<button class="btn mini" data-h="${h.id}">▶ Ver</button>` : ''}</div></div>`;
  }).join('');
  $$('[data-li]', el).forEach(s => s.onchange = () => conCarga(s, async () => {
    const i = ideas.find(x => x.id === s.value);
    await guardarCal(c, x => { const y = x.plan.find(y => y.id === s.dataset.li); if (y) { y.idea = s.value || null; y.titulo = i?.titulo || ''; } }, 'Calendario');
    toast('✔ Idea cambiada'); pintarCalendario(c);
  }));
  $$('[data-lp]', el).forEach(b => b.onclick = ev => conCarga(ev.currentTarget, async () => { await lanzar({ accion: 'calendario', canal: c.id, idea: 'hueco:' + b.dataset.lp, cantidad: '1' }); toast('🎬 Produciendo ese video (8-12 min)'); }));
  $$('[data-la]', el).forEach(b => b.onclick = ev => conCarga(ev.currentTarget, async () => { const h = d.plan.find(y => y.id === b.dataset.la); await lanzar({ accion: 'subir', canal: c.id, idea: `${h.tag}@${h.fecha}T${h.hora}`, cantidad: '1' }); toast(`✅ Programando para el ${h.fecha} a las ${h.hora}`); }));
  $$('[data-h]', el).forEach(x => x.onclick = () => editarHueco(c, d.plan.find(h => h.id === x.dataset.h)));
}

async function guardarCal(c, fn, msg) {
  CAL = await cambiar('data/calendario.json', {}, x => { x[c.id] ||= { plan: [], ciclos: [], lecciones: [] }; fn(x[c.id]); return x; }, msg);
}

async function planear(c, dias) {
  let datos = (await leer(`data/ideas/${c.id}.json`, { ideas: [] })).data;
  const hoy = hoyCO(), horas = horasDe(c), ahora = new Date(Date.now() - 5 * 3600e3).toISOString().slice(11, 16);
  const d = dc(c.id);
  const usadas = new Set(d.plan.filter(h => ['planeado', 'produciendo'].includes(h.estado)).map(h => h.idea).filter(Boolean));
  const huecos = [];
  for (let k = 0; k < dias; k++) {
    const f = sumarDias(hoy, k);
    for (const h of horas) {
      if (k === 0 && h <= ahora) continue;
      if (d.plan.some(x => x.fecha === f && x.hora === h)) continue;
      huecos.push({ fecha: f, hora: h });
    }
  }
  if (!huecos.length) { toast('Ese lapso ya está planeado'); return; }
  let pend = datos.ideas.filter(i => (i.estado || 'pendiente') === 'pendiente' && !usadas.has(i.id));
  if (pend.length < huecos.length && cfg.gemini) {
    toast('🔎 Faltan ideas: buscando ideas virales nuevas… (20-60 s)', 60000);
    try { datos = await radarCanal(c, datos); pend = datos.ideas.filter(i => (i.estado || 'pendiente') === 'pendiente' && !usadas.has(i.id)); } catch (e) { console.warn(e); }
  }
  pend.sort((a, b) => (b.puntaje || 0) - (a.puntaje || 0));
  let prev = '';
  const nuevos = huecos.map(h => {
    let k = pend.findIndex(i => (i.formato || '') !== prev);
    if (k < 0) k = 0;
    const idea = pend.splice(k, 1)[0];
    prev = idea?.formato || '';
    const exp = d.ciclos.find(x => x.experimento && x.estado !== 'cerrado' && h.fecha >= x.inicio && h.fecha <= x.fin);
    const variante = exp ? { campo: exp.experimento.campo, valor: exp.experimento.valores[(exp._k = (exp._k || 0) + 1) % exp.experimento.valores.length] } : undefined;
    return { id: uid(), ...h, idea: idea?.id || null, titulo: idea?.titulo || '', estado: 'planeado', ...(variante ? { variante } : {}) };
  });
  // videos largos en los días elegidos
  const DS = ['dom', 'lun', 'mar', 'mie', 'jue', 'vie', 'sab'], lsem = +c.largos_semana || 0;
  if (lsem > 0) {
    const dias_l = (c.largo_dias?.length ? c.largo_dias : ['sab']).slice(0, lsem), hl = (c.largo_hora || '17:00').padStart(5, '0');
    for (let k = 0; k < dias; k++) {
      const f = sumarDias(hoy, k);
      if (!dias_l.includes(DS[new Date(f + 'T12:00:00').getDay()]) || d.plan.some(x => x.fecha === f && x.tipo === 'largo') || (k === 0 && hl <= ahora)) continue;
      const idea = pend.shift();
      nuevos.push({ id: uid(), fecha: f, hora: hl, tipo: 'largo', idea: idea?.id || null, titulo: idea?.titulo || '', estado: 'planeado' });
    }
  }
  await guardarCal(c, x => { x.plan.push(...nuevos); }, `📅 ${nuevos.length} videos planeados para ${c.nombre}`);
  toast(`🗓 ${nuevos.length} videos planeados. ${nuevos.some(n => !n.idea) ? 'Los que dicen «Idea automática» tomarán la mejor idea del momento.' : ''}`, 6000);
  pintarCalendario(c);
}

async function editarHueco(c, h) {
  if (!h) return;
  const datos = (await leer(`data/ideas/${c.id}.json`, { ideas: [] })).data;
  const pend = datos.ideas.filter(i => (i.estado || 'pendiente') === 'pendiente' || i.id === h.idea).sort((a, b) => (b.puntaje || 0) - (a.puntaje || 0));
  const v = VIDEOS.find(x => x.tag === h.tag);
  const editable = ['planeado', 'error'].includes(h.estado);
  const capa = document.createElement('div'); capa.className = 'capa-modal';
  const e = ESTADOS[h.estado] || ESTADOS.planeado;
  capa.innerHTML = `<div class="modal" style="max-width:560px"><div class="modal-cab"><h1 style="font-size:22px">${h.nuevo ? 'Agregar video' : 'Video del calendario'}</h1><button class="btn mini" id="x">✕</button></div>
    <div class="chips"><span class="chip" style="color:${e[1]}">● ${e[0]}</span>${v?.youtube?.stats ? `<span class="chip v">👁 ${v.youtube.stats.vistas.toLocaleString('es-CO')}</span>` : ''}</div>
    ${h.error ? `<div class="aviso">⚠ ${esc(h.error)}</div>` : ''}
    <div class="dos"><div><label>Fecha</label><input type="text" id="hf" value="${h.fecha}" ${editable ? '' : 'disabled'} placeholder="AAAA-MM-DD"></div>
    <div><label>Hora (Colombia)</label><input type="text" id="hh" value="${h.hora}" ${['planeado', 'error', 'listo'].includes(h.estado) ? '' : 'disabled'} placeholder="18:00"></div></div>
    <label>Idea</label>${editable ? `<select id="hi"><option value="">✨ Idea automática (la mejor del momento)</option>${pend.map(i => `<option value="${i.id}" ${i.id === h.idea ? 'selected' : ''}>${i.puntaje ?? '–'} · ${esc(i.titulo)}</option>`).join('')}</select>`
      : `<div class="tarjeta" style="padding:10px">${esc(h.titulo || '')}</div>`}
    ${editable ? (() => { const i = pend.find(x => x.id === h.idea); return i ? `<div class="tarjeta" style="padding:10px;margin-top:10px">${i.gancho ? `<div class="gancho" style="color:var(--acento2)">🎣 “${esc(i.gancho)}”</div>` : ''}<div class="ayuda" style="margin:4px 0 0">${esc(i.angulo || '')}</div>${i.referencia ? `<div class="ayuda" style="margin:4px 0 0">📈 ${esc(i.referencia)}</div>` : ''}</div>` : ''; })() : ''}
    ${v ? `<video controls preload="none" playsinline poster="${esc(v.miniatura)}" src="${esc(v.video)}" style="width:100%;max-height:420px;margin-top:12px;border-radius:12px;background:#000"></video>` : ''}
    <div class="fila" style="margin-top:16px;justify-content:space-between"><div>${!['produciendo', 'publicado', 'programado'].includes(h.estado) && !h.nuevo ? '<button class="btn peligro" id="hb">Quitar del calendario</button>' : ''}</div>
    <div class="fila">${h.estado === 'listo' && h.tag && c.youtube ? `<button class="btn pri" id="hok">✅ Visto bueno: programar</button>` : ''}
    ${editable || h.estado === 'listo' ? '<button class="btn" id="hg">Guardar</button>' : ''}${editable && !h.nuevo ? '<button class="btn pri" id="hp">🎬 Producir ahora</button>' : ''}${h.yt_url ? `<a class="btn" href="${esc(h.yt_url)}" target="_blank" rel="noopener">▶ Ver en YouTube</a>` : ''}</div></div>
    ${h.estado === 'listo' && !c.youtube ? '<p class="ayuda">Conecta YouTube en el canal para programarlo desde aquí.</p>' : ''}</div>`;
  document.body.appendChild(capa);
  const cerrar = () => capa.remove();
  $('#x', capa).onclick = cerrar;
  const valida = () => {
    const f = $('#hf', capa).value.trim(), hr = $('#hh', capa).value.trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(f)) throw new Error('Fecha con formato AAAA-MM-DD');
    if (!/^\d{1,2}:\d{2}$/.test(hr)) throw new Error('Hora con formato 18:00');
    return [f, hr.padStart(5, '0')];
  };
  if ($('#hg', capa)) $('#hg', capa).onclick = ev => conCarga(ev.currentTarget, async () => {
    const [f, hr] = valida();
    const ideaId = $('#hi', capa) ? $('#hi', capa).value || null : h.idea;
    const titulo = ideaId ? (pend.find(i => i.id === ideaId)?.titulo || h.titulo) : (editable ? '' : h.titulo);
    await guardarCal(c, x => {
      const i = x.plan.findIndex(y => y.id === h.id);
      const nuevo = { ...h, fecha: f, hora: hr, idea: ideaId, titulo, estado: h.estado === 'error' ? 'planeado' : h.estado, error: null };
      delete nuevo.nuevo;
      if (i >= 0) x.plan[i] = nuevo; else x.plan.push(nuevo);
    }, 'Calendario');
    cerrar(); pintarCalendario(c); toast('✔ Guardado');
  });
  if ($('#hp', capa)) $('#hp', capa).onclick = ev => conCarga(ev.currentTarget, async () => {
    const ideaId = $('#hi', capa)?.value || null;
    if (ideaId !== (h.idea || null)) await guardarCal(c, x => { const y = x.plan.find(y => y.id === h.id); if (y) { y.idea = ideaId; y.titulo = pend.find(i => i.id === ideaId)?.titulo || ''; } }, 'Calendario');
    await lanzar({ accion: 'calendario', canal: c.id, idea: 'hueco:' + h.id, cantidad: '1' });
    cerrar(); toast('🎬 Produciendo ese video (8-12 min). Aparecerá en naranja para tu visto bueno.', 7000);
  });
  if ($('#hb', capa)) $('#hb', capa).onclick = ev => conCarga(ev.currentTarget, async () => { await guardarCal(c, x => { x.plan = x.plan.filter(y => y.id !== h.id); }, 'Calendario'); cerrar(); pintarCalendario(c); });
  if ($('#hok', capa)) $('#hok', capa).onclick = ev => conCarga(ev.currentTarget, async () => {
    const [f, hr] = valida();
    if (f !== h.fecha || hr !== h.hora) await guardarCal(c, x => { const y = x.plan.find(y => y.id === h.id); if (y) Object.assign(y, { fecha: f, hora: hr }); }, 'Calendario');
    await lanzar({ accion: 'subir', canal: c.id, idea: `${h.tag}@${f}T${hr}`, cantidad: '1' });
    cerrar(); toast(`✅ Subiendo y programando para el ${f} a las ${hr} (1-2 min)`, 7000);
  });
}

function formCiclo(c, sug) {
  const box = $('#ciclo-form'); box.classList.remove('oculto');
  const hoy = hoyCO();
  box.innerHTML = `<div class="dos"><div><label style="margin-top:0">Nombre del ciclo</label><input type="text" id="cn" value="${esc(sug?.nombre || '')}" placeholder="Ej: Semana de ganchos con números"></div>
    <div><label style="margin-top:0">Duración</label><div class="opciones">${[7, 14, 30].map(n => `<div class="opcion ${n === 14 ? 'sel' : ''}" data-dur="${n}"><b>${n} días</b></div>`).join('')}</div></div></div>
    <div class="dos"><div><label>Desde</label><input type="text" id="ci" value="${hoy}"></div><div><label>Hasta</label><input type="text" id="cf" value="${sumarDias(hoy, 13)}"></div></div>
    <label>Experimento A/B (opcional): alterna una cosa entre los videos del ciclo y mide cuál gana</label>
    <div class="dos"><div><select id="ce"><option value="">Sin experimento</option><option value="plantilla.subtitulos">Subtítulos</option><option value="plantilla.edicion">Edición</option><option value="estilo_visual">Estilo visual</option><option value="duracion">Duración (s)</option><option value="yt_hora">Hora de publicación</option><option value="estrategia">Estrategia de ideas</option></select></div>
    <div><input type="text" id="cev" placeholder="Valores A, B (ej: pro, karaoke)"></div></div>
    <div class="ayuda" id="cev-ayuda">Subtítulos: pro, karaoke, palabra, documental · Edición: dinamica, documental, cinta · Estilo: real, ia, animado2d, maqueta3d · Duración: 30, 45 · Hora: 12:00, 18:00 · Estrategia: replicar, creativa</div>
    <label>¿Qué quieres probar o lograr? (la IA lo evalúa al final)</label><textarea id="co" placeholder="Ej: ¿Rinden más los casos del FBI que los de desaparecidos? ¿Publicar a las 12:00 en vez de 18:00?">${esc(sug?.objetivo || '')}</textarea>
    <div class="fila" style="margin-top:12px"><button class="btn pri" id="cg">Crear ciclo</button><button class="btn" id="cx">Cancelar</button></div>`;
  $$('[data-dur]', box).forEach(o => o.onclick = () => { $$('[data-dur]', box).forEach(x => x.classList.toggle('sel', x === o)); $('#cf', box).value = sumarDias($('#ci', box).value, +o.dataset.dur - 1); });
  $('#cx', box).onclick = () => box.classList.add('oculto');
  $('#cg', box).onclick = ev => conCarga(ev.currentTarget, async () => {
    const x = { id: uid(), nombre: $('#cn', box).value.trim() || 'Ciclo ' + hoy, inicio: $('#ci', box).value.trim(), fin: $('#cf', box).value.trim(), objetivo: $('#co', box).value.trim(), estado: 'activo' };
    const campo = $('#ce', box).value, vals = $('#cev', box).value.split(',').map(v => v.trim()).filter(Boolean);
    if (campo) { if (vals.length < 2) throw new Error('Pon al menos 2 valores separados por coma para el experimento'); x.experimento = { campo, valores: vals.slice(0, 3) }; }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(x.inicio) || !/^\d{4}-\d{2}-\d{2}$/.test(x.fin) || x.fin < x.inicio) throw new Error('Revisa las fechas (AAAA-MM-DD)');
    await guardarCal(c, d => {
      d.ciclos.push(x);
      if (x.experimento) { let k = 0; d.plan.filter(h => h.estado === 'planeado' && h.fecha >= x.inicio && h.fecha <= x.fin && h.tipo !== 'largo').sort((a, b) => (a.fecha + a.hora).localeCompare(b.fecha + b.hora))
        .forEach(h => { h.variante = { campo: x.experimento.campo, valor: x.experimento.valores[k++ % x.experimento.valores.length] }; }); }
    }, `🔬 Ciclo nuevo: ${x.nombre}`);
    box.classList.add('oculto'); pintarCalendario(c); toast('🔬 Ciclo creado. Al terminar se analiza solo.');
  });
}

function pintarCiclos(c) {
  const d = dc(c.id), el = $('#ciclos'), hoy = hoyCO();
  if (!d.ciclos.length) { el.innerHTML = '<div class="sub">Aún no tienes ciclos. Crea uno de 14 días para empezar a medir.</div>'; return; }
  el.innerHTML = [...d.ciclos].reverse().map(x => {
    const vids = videosCiclo(c.id, x), met = metricasDe(vids);
    const tot = (new Date(x.fin) - new Date(x.inicio)) / 864e5 + 1, pas = Math.min(tot, Math.max(0, (new Date(hoy) - new Date(x.inicio)) / 864e5 + 1));
    const a = x.analisis, maxV = Math.max(1, ...vids.map(v => v.youtube.stats?.vistas || 0));
    return `<div class="tarjeta"><div class="fila" style="justify-content:space-between"><div><b style="font-size:16px">${esc(x.nombre)}</b> <span class="estado ${x.estado === 'cerrado' ? 'hecho' : 'en_produccion'}">${x.estado === 'cerrado' ? 'cerrado' : hoy < x.inicio ? 'por empezar' : 'en curso'}</span>
      <div class="ayuda" style="margin:2px 0 0">${x.inicio} → ${x.fin}${x.objetivo ? ' · 🎯 ' + esc(x.objetivo) : ''}</div></div>
      <div class="fila"><button class="btn mini" data-an="${x.id}">🔬 Analizar ahora</button><button class="btn mini peligro" data-bc="${x.id}">🗑</button></div></div>
      <div class="barrita"><i style="width:${Math.round(100 * pas / tot)}%;background:var(--acento)"></i></div>
      <div class="grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));margin-top:12px">
        ${[['Videos', met.videos], ['Vistas', met.vistas?.toLocaleString('es-CO') ?? '0'], ['Promedio', met.promedio?.toLocaleString('es-CO') ?? '–'], ['Retención', met.retencion != null ? met.retencion + '%' : '–'], ['Likes / 1000', met.likes_por_mil ?? '–']]
          .map(([t, n]) => `<div><div class="rpm" style="font:20px var(--display);color:var(--acento)">${n}</div><small class="ayuda">${t}</small></div>`).join('')}</div>
      ${x.experimento ? `<div class="tarjeta" style="padding:10px;margin-top:10px"><b>🧪 ${esc(x.experimento.campo)}</b><div class="grid" style="grid-template-columns:repeat(${x.experimento.valores.length},1fr);margin-top:6px">${x.experimento.valores.map(val => { const g = vids.filter(v => v.variante === `${x.experimento.campo}=${val}`), mm = metricasDe(g); return `<div><b>${esc(val)}</b><div class="ayuda" style="margin:0">${mm.videos} videos · ${mm.promedio?.toLocaleString('es-CO') ?? '–'} vistas prom.${mm.retencion != null ? ' · ' + mm.retencion + '% ret.' : ''}</div></div>`; }).join('')}</div></div>` : ''}
      ${vids.length ? `<div class="barras">${vids.sort((p, q) => (q.youtube.stats?.vistas || 0) - (p.youtube.stats?.vistas || 0)).slice(0, 10).map(v => `<div class="barra-f"><span title="${esc(v.titulo)}">${esc(v.titulo.slice(0, 38))}</span><i style="width:${Math.max(2, 100 * (v.youtube.stats?.vistas || 0) / maxV)}%"></i><b>${(v.youtube.stats?.vistas || 0).toLocaleString('es-CO')}</b></div>`).join('')}</div>` : '<p class="ayuda">Todavía no hay videos publicados dentro de estas fechas.</p>'}
      ${a ? `<div class="analisis"><h3>Análisis de la IA</h3><p>${esc(a.resumen || '')}</p>${a.veredicto_hipotesis ? `<p>🎯 <b>Tu objetivo:</b> ${esc(a.veredicto_hipotesis)}</p>` : ''}
        <div class="dos">${a.funciono?.length ? `<div><b style="color:var(--acento)">✔ Funcionó</b><ul class="lista">${a.funciono.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>` : ''}${a.no_funciono?.length ? `<div><b style="color:var(--rojo)">✖ No funcionó</b><ul class="lista">${a.no_funciono.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>` : ''}</div>
        ${(a.recs || []).length ? `<b>Qué cambiar</b><div class="cola" style="margin-top:6px">${a.recs.map((r, i) => `<div class="trabajo"><div class="info" style="white-space:normal">${esc(r.texto)}</div>${r.aplicable ? `<button class="btn mini pri" data-ap="${x.id}:${i}">Aplicar</button>` : ''}</div>`).join('')}</div>` : ''}
        ${a.siguiente_ciclo?.nombre ? `<div class="fila" style="margin-top:10px"><span class="ayuda" style="margin:0">Próximo ciclo sugerido: <b>${esc(a.siguiente_ciclo.nombre)}</b> — ${esc(a.siguiente_ciclo.objetivo || '')}</span><button class="btn mini" data-sig="${x.id}">Crear ese ciclo</button></div>` : ''}
        <p class="ayuda">Analizado el ${new Date(a.fecha || Date.now()).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' })}</p></div>` : ''}
    </div>`;
  }).join('');
  $$('[data-an]').forEach(b => b.onclick = ev => conCarga(ev.currentTarget, async () => { await lanzar({ accion: 'metricas', canal: '', idea: '', cantidad: '1' }); await lanzar({ accion: 'analizar', canal: c.id, idea: b.dataset.an, cantidad: '1' }); toast('🔬 Actualizando vistas y analizando (2-3 min). Vuelve a abrir el Calendario.', 7000); }));
  $$('[data-bc]').forEach(b => b.onclick = ev => { const btn = ev.currentTarget; if (!btn.dataset.ok) { btn.dataset.ok = 1; btn.textContent = '¿Borrar?'; return; } conCarga(btn, async () => { await guardarCal(c, x => { x.ciclos = x.ciclos.filter(y => y.id !== b.dataset.bc); }, 'Ciclo borrado'); pintarCalendario(c); }); });
  $$('[data-sig]').forEach(b => b.onclick = () => { const x = d.ciclos.find(y => y.id === b.dataset.sig); formCiclo(c, x.analisis.siguiente_ciclo); $('#ciclo-form').scrollIntoView({ behavior: 'smooth' }); });
  $$('[data-ap]').forEach(b => b.onclick = ev => conCarga(ev.currentTarget, async () => {
    const [cid_, i] = b.dataset.ap.split(':'); const r = d.ciclos.find(y => y.id === cid_).analisis.recs[+i];
    const nuevo = await cambiar('data/canales.json', { canales: [] }, x => {
      const cc = x.canales.find(y => y.id === c.id); if (!cc) return x;
      let val = r.valor; if (['duracion', 'por_dia'].includes(r.campo)) val = parseInt(val) || cc[r.campo];
      if (r.campo.startsWith('plantilla.')) { cc.plantilla ||= {}; cc.plantilla[r.campo.split('.')[1]] = val; cc.plantilla.creativa = false; cc.plantilla.usar_guardado = false; }
      else cc[r.campo] = val;
      if (r.campo === 'yt_hora') cc.yt_horas = val;
      return x;
    }, `Aplicar recomendación: ${r.texto.slice(0, 60)}`);
    CANALES = nuevo.canales; b.textContent = '✔ Aplicado'; b.disabled = true; toast('✔ Cambio aplicado al canal');
  }));
}
window.verCalendario = verCalendario;
