// ================= FACEBOOK: páginas de imágenes con posts diarios =================
const FB_RUTA = 'data/facebook/paginas.json';

function conectarPaginaFB(pid) {
  if (!cfg.metaId) { irA('ajustes'); throw new Error('Primero pon el App ID y el App Secret de Meta en Ajustes (paso 9)'); }
  const p = new URLSearchParams({ client_id: cfg.metaId, redirect_uri: REDIRECT, state: 'fb:' + pid, response_type: 'code', ...(cfg.metaCfg ? { config_id: cfg.metaCfg, override_default_response_type: 'true' } : { scope: 'pages_show_list,pages_read_engagement,pages_manage_posts' }) });
  location.href = 'https://www.facebook.com/v25.0/dialog/oauth?' + p;
}

const fbNum = n => Number(n || 0).toLocaleString('es-CO');
const fbHora = iso => { try { return new Date(iso).toLocaleString('es-CO', { weekday: 'short', hour: 'numeric', minute: '2-digit' }); } catch { return iso; } };

async function verFacebook() {
  const m = $('main');
  const pags = (await leer(FB_RUTA, { paginas: [] })).data.paginas || [];
  if (!pags.length) {
    m.innerHTML = `<h1>📘 Páginas de Facebook</h1><div class="vacio" style="max-width:720px;margin-top:14px"><h2>Una página de imágenes que se llena sola</h2>
      <p>Cada día la fábrica hace los posts de tu página (imagen con texto + pie de foto) sobre el tema que elijas, copiando el estilo de páginas famosas que le des como referencia, y los deja programados en Facebook repartidos durante el día. Mide las reacciones y aprende qué tipo de post funciona.</p>
      <p class="ayuda">Necesitas: una página de Facebook tuya y la app de Meta (Ajustes → paso 9). Mientras tanto ya puede hacer los posts y tú los bajas.</p>
      <div class="fila" style="justify-content:center;margin-top:16px"><button class="btn pri gde" id="fb-nueva">＋ Crear página</button></div></div>`;
    $('#fb-nueva').onclick = () => editarPaginaFB(null);
    return;
  }
  let pid = LS.get('fbpag');
  if (!pags.some(p => p.id === pid)) pid = pags[0].id;
  const pag = pags.find(p => p.id === pid);
  const datos = (await leer(`data/facebook/${pid}.json`, { posts: [], receta: {} })).data;
  // Facebook los publica solo a su hora: si la hora ya pasó, ya salió
  (datos.posts || []).concat(datos.reels || []).forEach(p => { if (p.estado === 'programado' && p.fb?.publica && new Date(p.fb.publica) <= new Date()) p.estado = 'publicado'; });
  const posts = (datos.posts || []).slice().reverse(), rec = datos.receta || {};
  const pub = posts.filter(p => p.stats), inter = p => (p.stats?.reacciones || 0) + (p.stats?.comentarios || 0) + (p.stats?.compartidos || 0);
  const porTipo = {}; pub.forEach(p => (porTipo[p.tipo || '?'] ||= []).push(inter(p)));
  const rank = Object.entries(porTipo).map(([t, l]) => [t, l.reduce((a, b) => a + b, 0) / l.length, l.length]).sort((a, b) => b[1] - a[1]);
  const borr = posts.filter(p => p.estado === 'borrador' || p.estado === 'error').concat((datos.reels || []).filter(r => r.estado === 'borrador' || r.estado === 'error'));
  const ok = !!pag.meta, dis = rec.diseno || {};

  m.innerHTML = `<div class="fila" style="justify-content:space-between"><div><h1>📘 ${esc(pag.nombre)}</h1><p class="sub" style="margin:0">${esc(pag.tema || '')}</p></div>
    <div class="fila">${pags.length > 1 ? `<select id="fb-sel" style="width:auto">${pags.map(p => `<option value="${esc(p.id)}" ${p.id === pid ? 'selected' : ''}>${esc(p.nombre)}</option>`).join('')}</select>` : ''}
    <button class="btn" id="fb-nueva">＋ Otra página</button></div></div>
  <div class="tarjeta resalta" style="margin-top:14px"><div class="canal-hero"><div>
    <div class="chips"><span class="chip">${esc(PL.idiomas[pag.idioma] || pag.idioma || 'es')}</span><span class="chip a">${pag.por_dia || 30} posts/día</span>
      <span class="chip ${pag.auto ? 'v' : ''}">${pag.auto ? 'Automático cada día' : 'Manual'}</span><span class="chip">${pag.publicar === 'auto' ? 'Se programan solos' : 'Los apruebo yo'}</span>
      <span class="chip ${ok ? 'v' : ''}">${ok ? '📘 Conectada: ' + esc(pag.meta.pagina || '') : '📘 Sin conectar'}</span>
      ${+pag.reels_por_dia ? `<span class="chip a">🎬 ${pag.reels_por_dia} Reels/día sin voz</span>` : ''}${(() => { const cr = CANALES.find(c => c.fb_pagina === pag.id); return cr ? `<span class="chip a">🎙 Reels con voz: ${esc(cr.nombre)}${cr.auto ? ` · ${cr.por_dia || 1}/día` : ' · manual'}</span>` : (+pag.reels_por_dia ? '' : '<span class="chip">🎬 Sin Reels</span>'); })()}</div>
    ${pag.meta_error ? `<div class="ayuda" style="color:var(--rojo)">⚠ ${esc(pag.meta_error)}</div>` : ''}
    <div class="ayuda">${posts.length} posts hechos · <b>${posts.filter(p => p.estado === 'publicado').length} ya publicados</b> (${posts.filter(p => p.estado === 'publicado' && new Date(p.fb?.publica || 0).toDateString() === new Date().toDateString()).length} hoy) · ${borr.length} esperando aprobación</div>
    ${(() => { const prox = posts.filter(p => p.estado === 'programado' && p.fb?.publica && new Date(p.fb.publica) > new Date()).sort((a, b) => new Date(a.fb.publica) - new Date(b.fb.publica)); return prox.length ? `<div style="margin-top:6px">⏰ Próximo post: <b>${esc(fbHora(prox[0].fb.publica))}</b> · ${prox.length} en cola hasta ${esc(fbHora(prox[prox.length - 1].fb.publica))}</div>` : ''; })()}</div>
    <div style="display:flex;flex-direction:column;gap:8px;min-width:250px">
      <div class="fila"><select id="fb-n" style="width:auto">${[5, 10, 20, 30].map(n => `<option ${n === Math.min(30, +pag.por_dia || 30) ? 'selected' : ''}>${n}</option>`).join('')}</select><button class="btn pri" id="fb-hacer" style="flex:1">🖼 Hacer posts ahora</button></div>
      ${ok ? `<button class="btn ${borr.length ? 'pri' : ''}" id="fb-prog" ${borr.length ? '' : 'disabled'}>📤 Aprobar y programar ${borr.length || ''} borradores</button>` : `<button class="btn pri" id="fb-con">📘 Conectar mi página</button>`}
      <button class="btn" id="fb-reels">🎬 Hacer Reels sin voz ahora</button>
      ${CANALES.some(c => c.fb_pagina === pag.id) ? '<button class="btn" id="fb-reel">🎙 Hacer un Reel con voz</button>' : ''}
      <div class="fila"><button class="btn mini" id="fb-est" style="flex:1">🧠 Re-estudiar referencias</button><button class="btn mini" id="fb-ed" style="flex:1">Editar</button>${ok ? '<button class="btn mini" id="fb-con">Reconectar</button>' : ''}</div>
    </div></div></div>
  ${rec.resumen ? `<details class="tarjeta plegable" style="margin-top:12px"><summary><b>🧠 Estilo aprendido de tus referencias</b> <span class="ayuda">— ${esc(rec.fecha || '')}${rec.con_ejemplos ? ` · con ${rec.con_ejemplos} ejemplos` : ''}</span></summary>
    <p style="margin:10px 0 6px">${esc(rec.resumen)}</p>
    <div class="chips">${(rec.tipos || []).map(t => `<span class="chip" title="${esc(t.como || '')}">${esc(t.tipo)} · ${t.peso || '?'}</span>`).join('')}</div>
    <div class="ayuda">Diseño: ${(dis.plantillas || []).join(', ')} · ${esc(dis.fuente || '')} <span class="muestra" style="background:${esc(dis.color_texto || '#fff')}"></span> <span class="muestra" style="background:${esc(dis.color_fondo || '#111')}"></span> <span class="muestra" style="background:${esc(dis.color_acento || '#ff0')}"></span> · Tono: ${esc(rec.tono || '')}</div></details>` : ''}
  ${Object.keys(datos.horas || {}).length ? `<div class="tarjeta" style="margin-top:12px"><b>🕒 Horas que más rinden</b> <span class="ayuda">— la fábrica pone más posts en estas horas</span>
    <div class="chips">${Object.entries(datos.horas).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([h, w]) => `<span class="chip ${w > 1.15 ? 'v' : ''}">${String(h).padStart(2, '0')}:00 · ${w > 1 ? '+' : ''}${Math.round((w - 1) * 100)}%</span>`).join('')}</div></div>`
    : `<div class="ayuda" style="margin-top:10px">🕒 Por ahora reparte los posts parejo en el día. Cuando haya unos 20 publicados con reacciones, aprende a qué horas responde tu público y pone más posts ahí.</div>`}
  ${rank.length ? `<div class="tarjeta" style="margin-top:12px"><b>📈 Lo que mejor funciona en tu página</b>${rank.map(([t, v, n]) => `<div class="ayuda">• <b>${esc(t)}</b>: ${Math.round(v)} interacciones promedio (${n} posts)</div>`).join('')}</div>` : ''}
  ${(datos.reels || []).length ? `<h2 style="margin:22px 0 10px">🎬 Reels sin voz</h2><div class="posts">${(datos.reels || []).slice().reverse().slice(0, 12).map(r => `<div class="post"><video src="${esc(r.video || '')}" controls preload="none" playsinline style="width:100%;aspect-ratio:9/16;background:#000;border-radius:10px"></video>
    <div class="ayuda" style="margin:6px 0 0"><b>${esc(r.titulo || '')}</b></div><div class="chips">${r.estado === 'publicado' ? `<a class="chip v" href="${esc(r.fb?.url || '#')}" target="_blank">✅ publicado · ver</a>` : r.estado === 'programado' ? `<span class="chip v">⏰ ${esc(fbHora(r.fb?.publica || ''))}</span>` : r.estado === 'error' ? `<span class="chip r" title="${esc(r.error || '')}">⚠ error</span>` : '<span class="chip">borrador</span>'}</div></div>`).join('')}</div>` : ''}
  <div class="fila" style="justify-content:space-between;margin:22px 0 10px"><h2 style="margin:0">Posts</h2>
    <select id="fb-f" style="width:auto"><option value="">Todos</option><option value="borrador">Borradores</option><option value="programado">Programados</option><option value="publicado">Publicados</option><option value="error">Con error</option></select></div>
  <div class="posts" id="fb-posts"></div>`;

  const pintar = () => {
    const f = $('#fb-f').value, ls = posts.filter(p => !f || p.estado === f).slice(0, 90);
    $('#fb-posts').innerHTML = ls.length ? ls.map(p => `<div class="post"><a href="${esc(p.imagen)}" target="_blank" rel="noopener"><img loading="lazy" src="${esc(p.imagen)}" alt=""></a><div class="cuerpo">
      <div class="chips" style="margin:0"><span class="chip ${p.estado === 'publicado' ? 'v' : p.estado === 'programado' ? 'a' : ''}">${p.estado === 'programado' ? '⏰ ' + esc(fbHora(p.fb?.publica)) : p.estado === 'publicado' ? '✅ publicado ' + esc(fbHora(p.fb?.publica)) : esc(p.estado || '')}</span><span class="chip">${esc(p.tipo || '')}</span></div>
      ${p.stats ? `<div>❤ ${fbNum(p.stats.reacciones)} · 💬 ${fbNum(p.stats.comentarios)} · ↗ ${fbNum(p.stats.compartidos)}</div>` : ''}
      ${p.error ? `<div class="ayuda" style="color:var(--rojo);margin:0">⚠ ${esc(p.error)}</div>` : ''}
      <p>${esc(p.pie || '')}</p>
      <div class="fila" style="gap:6px"><a class="btn mini" href="${esc(p.imagen)}" download>⬇</a><button class="btn mini" data-pie="${esc(p.id)}">📋 Pie</button>${p.fb?.url ? `<a class="btn mini" href="${esc(p.fb.url)}" target="_blank" rel="noopener">Ver ↗</a>` : ''}</div></div></div>`).join('')
      : '<div class="vacio">Aún no hay posts aquí. Dale a «Hacer posts ahora».</div>';
    $$('[data-pie]').forEach(b => b.onclick = async () => { const p = posts.find(x => x.id === b.dataset.pie); try { await navigator.clipboard.writeText(p.pie || ''); toast('📋 Pie de foto copiado'); } catch { toast('No pude copiar'); } });
  };
  $('#fb-f').onchange = pintar; pintar();
  if ($('#fb-sel')) $('#fb-sel').onchange = e => { LS.set('fbpag', e.target.value); verFacebook(); };
  $('#fb-nueva').onclick = () => editarPaginaFB(null);
  $('#fb-ed').onclick = () => editarPaginaFB(pag);
  $$('#fb-con').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => conectarPaginaFB(pag.id)));
  $('#fb-hacer').onclick = e => conCarga(e.currentTarget, async () => {
    const n = $('#fb-n').value;
    await lanzar({ accion: 'facebook', canal: pag.id, idea: n, cantidad: '1' });
    toast(`🖼 Haciendo ${n} posts${rec.resumen ? '' : ' (primero estudia tus páginas de referencia)'}: ~${Math.ceil(n / 3) + 2} min. Aparecen aquí abajo.`, 9000);
  });
  if ($('#fb-reel')) $('#fb-reel').onclick = e => conCarga(e.currentTarget, async () => {
    const cr = CANALES.find(c => c.fb_pagina === pag.id);
    await lanzar({ accion: 'producir', canal: cr.id, idea: '', cantidad: '1' });
    toast(`🎬 Haciendo un Reel con el canal «${cr.nombre}» (8-12 min). Sale en tu página apenas esté${cr.youtube ? ' y en YouTube según tu aprobación' : ''}.`, 9000);
  });
  $('#fb-reels').onclick = e => conCarga(e.currentTarget, async () => { const n = Math.max(1, +pag.reels_por_dia || 2); await lanzar({ accion: 'fb_reels', canal: pag.id, idea: String(n), cantidad: '1' }); toast(`🎬 Haciendo ${n} Reels de video real con texto y música (5-10 min). ${pag.publicar === 'auto' ? 'Se programan solos en tu página.' : 'Quedan para que los apruebes.'}`, 9000); });
  $('#fb-est').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'fb_estudiar', canal: pag.id, idea: '', cantidad: '1' }); toast('🧠 Estudiando tus páginas de referencia (1-3 min)', 7000); });
  if ($('#fb-prog')) $('#fb-prog').onclick = e => conCarga(e.currentTarget, async () => { await lanzar({ accion: 'fb_programar', canal: pag.id, idea: '', cantidad: '1' }); toast(`📤 Programando ${borr.length} posts en tu página, repartidos entre las ${pag.hora_inicio || '06:00'} y las ${pag.hora_fin || '23:00'} (1-2 min).`, 9000); });
}

function editarPaginaFB(pag) {
  const nuevo = !pag;
  const p = structuredClone(pag || { idioma: 'es', por_dia: 30, imagenes: 'mixto', hora_inicio: '06:00', hora_fin: '23:00', publicar: 'manual', auto: false, referencias: [] });
  const capa = document.createElement('div'); capa.className = 'capa-modal';
  const op = (campo, lista) => lista.map(([v, t, d]) => `<div class="opcion ${p[campo] === v ? 'sel' : ''}" data-campo="${campo}" data-val="${v}"><b>${t}</b>${d ? `<small>${d}</small>` : ''}</div>`).join('');
  capa.innerHTML = `<div class="modal" style="max-width:720px"><div class="modal-cab"><h1 style="font-size:24px">${nuevo ? 'Nueva página de Facebook' : 'Editar página'}</h1><button class="btn mini" id="x">✕</button></div>
    <div class="dos"><div><label>Nombre (para ti)</label><input type="text" id="p-nom" value="${esc(p.nombre || '')}" placeholder="Ej: Datos Bestiales"></div>
    <div><label>Idioma</label><select id="p-idi">${Object.entries(PL.idiomas).map(([k, v]) => `<option value="${k}" ${p.idioma === k ? 'selected' : ''}>${v}</option>`).join('')}</select></div></div>
    <label>Tema de la página (sé específico)</label><input type="text" id="p-tema" value="${esc(p.tema || '')}" placeholder="Ej: datos curiosos de animales y del cuerpo humano">
    <label>Páginas famosas de referencia (enlaces o nombres, una por línea)</label><textarea id="p-refs" placeholder="https://www.facebook.com/pagina-famosa">${esc((p.referencias || []).join('\n'))}</textarea>
    <div class="ayuda">La IA investiga qué publican, por qué tienen tanto alcance y copia su formato (tipo de post, diseño, tono) con textos e imágenes propios.</div>
    <label>📁 Capturas de posts de ejemplo en Drive (opcional, muy recomendado)</label><input type="url" id="p-ej" value="${esc(p.ejemplos || '')}" placeholder="https://drive.google.com/drive/folders/…">
    <div class="ayuda">Una carpeta con 5-10 capturas de los posts que más te gustan de esas páginas (compartida como «Cualquier persona con el enlace»). Así la IA copia el diseño exacto: letra, colores y dónde va el texto.</div>
    <div class="dos"><div><label>Posts por día: <b id="v-pd">${p.por_dia || 30}</b></label><input type="range" id="p-pd" min="3" max="40" value="${p.por_dia || 30}" style="width:100%"></div>
    <div><label>Marca de agua (opcional)</label><input type="text" id="p-marca" value="${esc(p.marca || '')}" placeholder="Ej: @DatosBestiales"></div></div>
    <label>Imágenes</label><div class="opciones">${op('imagenes', [['mixto', 'Mixto', 'IA y fotos reales'], ['ia', 'IA', 'Ilustraciones generadas'], ['fotos', 'Fotos reales', 'De Pexels']])}</div>
    <div class="dos"><div><label>Publicar desde</label><input type="text" id="p-hi" value="${esc(p.hora_inicio || '06:00')}"></div><div><label>hasta (hora Colombia)</label><input type="text" id="p-hf" value="${esc(p.hora_fin || '23:00')}"></div></div>
    <label>Nombre exacto de la página en Facebook</label><input type="text" id="p-nfb" value="${esc(p.nombre_fb || '')}" placeholder="Si administras varias páginas, para conectar la correcta">
    <label>🎬 Reels sin voz por día: <b id="v-rpd">${+p.reels_por_dia || 0}</b></label><input type="range" id="p-rpd" min="0" max="6" value="${+p.reels_por_dia || 0}" style="width:100%">
    <div class="ayuda">Como los de las páginas de recetas: video real (manos cocinando, ingredientes, el plato final), cada paso escrito encima y música de fondo. Sin voz. Se programan en las horas que más rinden, junto con los posts. 0 = ninguno.</div>
    <label>🎙 Reels con voz (opcional)</label>
    <div class="tarjeta" style="padding:12px"><div class="ayuda" style="margin:0 0 8px">Elige un canal de videos de la fábrica: cada short que haga también sale aquí como Reel, a la misma hora del calendario. Si no tienes uno de este tema, crea uno nuevo (queda en automático; YouTube es opcional).</div>
      <select id="p-canal"><option value="">Sin Reels</option>${CANALES.filter(c => c.estilo_visual !== 'clipper').map(c => `<option value="${esc(c.id)}" ${c.fb_pagina && c.fb_pagina === p.id ? 'selected' : ''}>${esc(c.nombre)} · ${esc(c.tema || '')}</option>`).join('')}<option value="__nuevo">➕ Crear un canal de videos para esta página</option></select>
      <div class="dos" id="p-nuevo" style="display:none"><div><label>Reels por día</label><select id="p-rd">${[1, 2, 3, 4].map(n => `<option ${n === 2 ? 'selected' : ''}>${n}</option>`).join('')}</select></div><div><label>Duración</label><select id="p-dur"><option value="30">30 s</option><option value="45" selected>45 s</option><option value="60">60 s</option></select></div></div></div>
    <label>Cuando salen los posts</label><div class="opciones">${op('publicar', [['manual', 'Los apruebo yo', 'Quedan en borrador; tocas «Aprobar y programar»'], ['auto', 'Programar solos', 'Se programan apenas salen']])}</div>
    <label class="interruptor"><input type="checkbox" id="p-auto" ${p.auto ? 'checked' : ''}><span></span><div><b>Hacer los posts todos los días</b><div class="ayuda" style="margin:0">Con la producción diaria de la mañana.</div></div></label>
    <div class="fila" style="margin-top:22px;justify-content:space-between"><div>${nuevo ? '' : '<button class="btn peligro" id="p-borrar">Borrar página</button>'}</div>
      <div class="fila"><button class="btn" id="p-cancelar">Cancelar</button><button class="btn pri" id="p-guardar">Guardar</button></div></div></div>`;
  document.body.appendChild(capa);
  const cerrar = () => capa.remove();
  $('#x', capa).onclick = $('#p-cancelar', capa).onclick = cerrar;
  $('#p-pd', capa).oninput = e => $('#v-pd', capa).textContent = e.target.value;
  $('#p-rpd', capa).oninput = e => $('#v-rpd', capa).textContent = e.target.value;
  $('#p-canal', capa).onchange = e => $('#p-nuevo', capa).style.display = e.target.value === '__nuevo' ? 'grid' : 'none';
  $$('.opcion[data-campo]', capa).forEach(o => o.onclick = () => { p[o.dataset.campo] = o.dataset.val; $$(`.opcion[data-campo="${o.dataset.campo}"]`, capa).forEach(x => x.classList.toggle('sel', x === o)); });
  if ($('#p-borrar', capa)) $('#p-borrar', capa).onclick = e => {
    const b = e.currentTarget;
    if (!b.dataset.seguro) { b.dataset.seguro = 1; b.textContent = '¿Seguro? Toca otra vez'; return; }
    conCarga(b, async () => { await cambiar(FB_RUTA, { paginas: [] }, d => { d.paginas = d.paginas.filter(x => x.id !== p.id); return d; }, `Página borrada: ${p.nombre}`); cerrar(); LS.set('fbpag', ''); verFacebook(); toast('Página borrada'); });
  };
  $('#p-guardar', capa).onclick = e => conCarga(e.currentTarget, async () => {
    const refsAntes = JSON.stringify([p.referencias, p.ejemplos]);
    Object.assign(p, { nombre: $('#p-nom', capa).value.trim(), idioma: $('#p-idi', capa).value, tema: $('#p-tema', capa).value.trim(),
      referencias: $('#p-refs', capa).value.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 8), ejemplos: $('#p-ej', capa).value.trim(),
      por_dia: +$('#p-pd', capa).value, reels_por_dia: +$('#p-rpd', capa).value, marca: $('#p-marca', capa).value.trim(), hora_inicio: $('#p-hi', capa).value.trim() || '06:00', hora_fin: $('#p-hf', capa).value.trim() || '23:00',
      nombre_fb: $('#p-nfb', capa).value.trim(), auto: $('#p-auto', capa).checked });
    if (!p.nombre || !p.tema) throw new Error('Ponle nombre y tema a la página');
    if (!/^\d{1,2}:\d{2}$/.test(p.hora_inicio) || !/^\d{1,2}:\d{2}$/.test(p.hora_fin)) throw new Error('Escribe las horas así: 06:00 y 23:00');
    if (!p.id) p.id = p.nombre.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 20) + '-' + Math.random().toString(36).slice(2, 5);
    await cambiar(FB_RUTA, { paginas: [] }, d => { const i = d.paginas.findIndex(x => x.id === p.id); if (i >= 0) d.paginas[i] = p; else d.paginas.push(p); return d; }, `${nuevo ? 'Página nueva' : 'Página editada'}: ${p.nombre}`);
    // Reels: vincular (o crear) el canal de videos que también publica aquí
    const elegido = $('#p-canal', capa).value;
    const antes = CANALES.find(c => c.fb_pagina === p.id)?.id || '';
    if (elegido !== antes) {
      const d2 = await cambiar('data/canales.json', { canales: [] }, x => {
        x.canales.forEach(c => { if (c.fb_pagina === p.id) delete c.fb_pagina; });
        if (elegido === '__nuevo') {
          x.canales.push({ id: p.id.replace(/-[a-z0-9]{3}$/, '') + '-reels-' + Math.random().toString(36).slice(2, 5), nombre: p.nombre, tema: p.tema, idioma: p.idioma, publico: '',
            estilo_visual: 'real', estrategia: 'viral', visual: 'auto', plantilla: { subtitulos: 'karaoke', edicion: 'dinamica' }, duracion: +$('#p-dur', capa).value, velocidad: '+8%', musica: 'auto',
            auto: true, por_dia: +$('#p-rd', capa).value, yt_publicar: 'manual', yt_visibilidad: 'public', fb_pagina: p.id, referencias: [], notas: `Videos para la página de Facebook «${p.nombre}». Tono cercano, útil y práctico.` });
        } else if (elegido) { const c = x.canales.find(y => y.id === elegido); if (c) c.fb_pagina = p.id; }
        return x;
      }, `Reels de la página ${p.nombre}`);
      CANALES = d2.canales; pintarSelector();
    }
    LS.set('fbpag', p.id); cerrar();
    if (nuevo || JSON.stringify([p.referencias, p.ejemplos]) !== refsAntes) {
      try { await lanzar({ accion: 'fb_estudiar', canal: p.id, idea: '', cantidad: '1' }); } catch { }
      toast('✔ Guardada. Estudiando tus páginas de referencia (1-3 min); luego dale a «Hacer posts ahora».', 9000);
    } else toast('✔ Página guardada');
    verFacebook();
  });
}

VISTAS.facebook = verFacebook;
