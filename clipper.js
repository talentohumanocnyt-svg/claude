// ================= CLIPPER: campañas pagadas por vistas (Content Rewards y similares) =================
const REDES_CLIP = [['youtube', '▶ YouTube'], ['tiktok', '📲 TikTok'], ['instagram', '📸 Instagram'], ['facebook', '📘 Facebook']];
const META_PERMISOS = 'pages_show_list,pages_read_engagement,pages_manage_posts,instagram_basic,instagram_content_publish,instagram_manage_insights,read_insights,business_management';

function conectarMeta(cid) {
  if (!cfg.metaId) { irA('ajustes'); throw new Error('Primero pon el App ID y el App Secret de Meta en Ajustes (paso 9)'); }
  const p = new URLSearchParams({ client_id: cfg.metaId, redirect_uri: REDIRECT, state: 'mt:' + cid, response_type: 'code', ...(cfg.metaCfg ? { config_id: cfg.metaCfg, override_default_response_type: 'true' } : { scope: META_PERMISOS }) });
  location.href = 'https://www.facebook.com/v25.0/dialog/oauth?' + p;
}

const vistasClip = v => ['youtube', 'instagram', 'facebook', 'tiktok'].reduce((a, r) => a + (+(v[r]?.stats?.vistas) || 0), 0);
function ganancia(v, camp) {  // vistas × tarifa de cada red, menos el 10 % de la plataforma, con el tope por clip
  if (!camp) return 0;
  let t = 0;
  for (const [r] of REDES_CLIP) {
    const vis = +(v[r]?.stats?.vistas) || 0, cpm = +(camp.cpm?.[r]) || 0;
    t += Math.min(vis / 1000 * cpm, +(camp.tope?.[r]) || Infinity);
  }
  return t * 0.9;
}

async function verClipper() {
  const m = $('main');
  const c = canal();
  const clippers = CANALES.filter(x => x.estilo_visual === 'clipper');
  if (!c || c.estilo_visual !== 'clipper') {
    m.innerHTML = `<h1>✂ Clipper</h1><p class="sub">Te pagan por cada 1.000 vistas de clips que cortas de streams, podcasts y marcas (Content Rewards y similares). El dueño del video da el permiso, así que no hay problema de derechos.</p>
    <div class="tarjeta" style="max-width:720px">
      ${clippers.length ? `<p>Elige tu canal clipper:</p>${clippers.map(x => `<button class="btn" data-ir="${esc(x.id)}">✂ ${esc(x.nombre)}</button>`).join(' ')}` :
        `<p><b>Primero crea un canal clipper</b> (uno nuevo, aparte de tus otros canales): ahí van tus cuentas de YouTube, TikTok, Instagram y Facebook para clips.</p>
         <button class="btn pri" id="cl-nuevo">✂ Crear canal clipper</button>`}
      <div class="ayuda" style="margin-top:12px">Cómo funciona: 1) te unes a una campaña en <a href="https://contentrewards.com/discover" target="_blank" rel="noopener">contentrewards.com</a> → 2) pegas aquí el enlace del video original y sus reglas → 3) la fábrica corta los mejores momentos → 4) tocas «Publicar ahora» y mandas los enlaces a la campaña antes de 30 minutos → 5) cobras por vistas. La fábrica aprende qué tipo de momento da más vistas.</div>
    </div>`;
    $$('[data-ir]').forEach(b => b.onclick = () => { activo = b.dataset.ir; LS.set('canal', activo); pintarSelector(); verClipper(); });
    if ($('#cl-nuevo')) $('#cl-nuevo').onclick = () => editarCanal({ nombre: 'Clips Virales', tema: 'clips de streams, podcasts y entrevistas para campañas pagadas por vistas', idioma: 'es',
      estilo_visual: 'clipper', yt_publicar: 'manual', auto: false, por_dia: 3, plantilla: { subtitulos: 'pro', edicion: 'dinamica' } }, true);
    return;
  }
  let datos = (await leer(`data/campanas/${c.id}.json`, { campanas: [], usados: {} })).data;
  const vids = ((await leer('data/videos.json', { videos: [] })).data.videos || []).filter(v => v.canal === c.id && v.formato === 'clip');
  const campDe = id => datos.campanas.find(x => x.id === id);
  const total = vids.reduce((a, v) => a + vistasClip(v), 0), plata = vids.reduce((a, v) => a + ganancia(v, campDe(v.campana)), 0);
  const tipos = {};
  vids.filter(v => ['youtube', 'instagram', 'facebook'].some(r => v[r]?.stats)).forEach(v => (tipos[v.tipo_momento || '?'] ||= []).push(vistasClip(v)));
  const metaOk = !!c.meta, ttOk = !!c.tiktok, ytOk = !!c.youtube;

  m.innerHTML = `<h1>✂ Clipper · ${esc(c.nombre)}</h1>
  <p class="sub">${vids.length} clips · 👁 ${total.toLocaleString('es-CO')} vistas · 💵 ~US$ ${plata.toFixed(2)} estimados (ya con el 10 % de la plataforma)</p>
  <div class="tarjeta" style="margin-bottom:14px"><b>Cuentas de este canal</b>
    <div class="fila" style="margin-top:8px;flex-wrap:wrap;gap:8px">
      <span class="chip ${ytOk ? 'v' : ''}">▶ YouTube ${ytOk ? '✓ ' + esc(c.youtube.nombre || '') : '— conéctalo en Canales → Editar'}</span>
      <span class="chip ${ttOk ? 'v' : ''}">📲 TikTok ${ttOk ? '✓ ' + esc(c.tiktok.nombre || '') : '— Canales → Editar'}</span>
      <span class="chip ${metaOk ? 'v' : ''}">📸 Instagram ${metaOk && c.meta.instagram ? '✓ @' + esc(c.meta.instagram) : '—'}</span>
      <span class="chip ${metaOk ? 'v' : ''}">📘 Facebook ${metaOk ? '✓ ' + esc(c.meta.pagina || '') : '—'}</span>
      <button class="btn mini ${metaOk ? '' : 'pri'}" id="cl-meta">${metaOk ? 'Reconectar' : 'Conectar'} Instagram y Facebook</button>
    </div>
    ${c.meta_error ? `<div class="ayuda" style="color:var(--rojo)">⚠ ${esc(c.meta_error)}</div>` : ''}
    <label class="interruptor" style="margin-top:10px"><input type="checkbox" id="cl-auto" ${c.clip_auto ? 'checked' : ''}><span></span> Publicar cada clip apenas sale (si lo apagas, tú tocas «Publicar ahora» cuando puedas mandar los enlaces a tiempo)</label>
  </div>
  ${Object.keys(tipos).length ? `<div class="tarjeta" style="margin-bottom:14px"><b>🧠 Lo que va aprendiendo</b><div class="ayuda" style="margin-top:6px">${Object.entries(tipos).map(([t, x]) => [t, Math.round(x.reduce((a, b) => a + b, 0) / x.length), x.length]).sort((a, b) => b[1] - a[1]).map(([t, p, n]) => `«${esc(t)}»: 👁 ${p.toLocaleString('es-CO')} promedio (${n})`).join(' · ')}<br>La IA prefiere los tipos de momento que más vistas te dan y evita los que no.</div></div>` : ''}
  <div class="fila" style="justify-content:space-between;margin:6px 0 10px"><h2 style="margin:0">Campañas</h2><button class="btn pri" id="cl-nueva">+ Nueva campaña</button></div>
  <div id="cl-camps"></div>
  <h2 style="margin:22px 0 10px">Clips</h2>
  <div id="cl-clips" class="videos"></div>`;

  $('#cl-meta').onclick = e => conCarga(e.currentTarget, async () => conectarMeta(c.id));
  $('#cl-auto').onchange = e => conCarga(e.target.parentElement, async () => {
    const d = await cambiar('data/canales.json', { canales: [] }, x => { const cc = x.canales.find(y => y.id === c.id); if (cc) cc.clip_auto = e.target.checked; return x; }, 'Clipper: publicar solo');
    CANALES = d.canales; toast(e.target.checked ? 'Cada clip se publicará apenas salga' : 'Tú decides cuándo publicar cada clip');
  });
  $('#cl-nueva').onclick = () => editarCampana(c, null, () => verClipper());

  const pintarCamps = () => {
    $('#cl-camps').innerHTML = datos.campanas.length ? datos.campanas.map(k => {
      const mios = vids.filter(v => v.campana === k.id), vis = mios.reduce((a, v) => a + vistasClip(v), 0), pl = mios.reduce((a, v) => a + ganancia(v, k), 0);
      return `<div class="trabajo" style="align-items:flex-start;margin-bottom:8px"><div class="info"><b>${esc(k.nombre)}</b>${k.activa === false ? ' <span class="chip">pausada</span>' : ''}
        <small>${REDES_CLIP.filter(([r]) => +k.cpm?.[r]).map(([r, n]) => `${n.split(' ')[1]} $${k.cpm[r]}/1K`).join(' · ') || 'sin tarifas'} · ${k.idioma || 'es'} · ${mios.length} clips · 👁 ${vis.toLocaleString('es-CO')} · ~US$ ${pl.toFixed(2)}</small>
        <small>${(k.fuentes || []).length} video(s) original(es)${k.enlace ? ` · <a href="${esc(k.enlace)}" target="_blank" rel="noopener">abrir campaña ↗</a>` : ''}</small></div>
        <div class="fila" style="gap:6px"><select data-n="${esc(k.id)}" title="Cuántos clips" style="width:auto;padding:6px 10px">${[3, 5, 8, 10].map(n => `<option>${n}</option>`).join('')}</select>
        <button class="btn mini pri" data-hacer="${esc(k.id)}">✂ Hacer clips</button><button class="btn mini" data-edcamp="${esc(k.id)}">Editar</button></div></div>`;
    }).join('') : '<div class="tarjeta ayuda">Aún no hay campañas. Únete a una en Content Rewards y toca «+ Nueva campaña».</div>';
    $$('[data-hacer]').forEach(b => b.onclick = () => conCarga(b, async () => {
      const n = $(`[data-n="${b.dataset.hacer}"]`).value;
      await lanzar({ accion: 'clips', canal: c.id, idea: b.dataset.hacer, cantidad: n });
      toast(`✂ La IA está viendo el video y cortando ${n} clips (5-15 min). Aparecen abajo cuando estén.`, 9000);
    }));
    $$('[data-edcamp]').forEach(b => b.onclick = () => editarCampana(c, campDe(b.dataset.edcamp), () => verClipper()));
  };
  pintarCamps();

  const ahora = Date.now();
  $('#cl-clips').innerHTML = vids.length ? vids.map((v, i) => {
    const k = campDe(v.campana), pub = v.publicado_en ? new Date(v.publicado_en) : null, limite = pub ? new Date(pub.getTime() + 30 * 60000) : null;
    const links = REDES_CLIP.filter(([r]) => v[r]?.url).map(([r, n]) => `<a class="chip v" href="${esc(v[r].url)}" target="_blank" rel="noopener">${n}${v[r].stats ? ' · 👁 ' + (+v[r].stats.vistas).toLocaleString('es-CO') : ''}</a>`).join('');
    const errores = REDES_CLIP.filter(([r]) => v[r]?.error).map(([r, n]) => `<div class="ayuda" style="color:var(--rojo);margin:0">${n}: ${esc(v[r].error)}</div>`).join('');
    return `<div class="video"><video src="${esc(v.video)}" poster="${esc(v.miniatura)}" controls preload="none" playsinline></video><div class="info">
      <b>${esc(v.titulo)}</b><small>${esc(k?.nombre || '')} · ${esc(v.tipo_momento || '')} · ${v.duracion}s${v.gancho ? ' · «' + esc(v.gancho) + '»' : ''}</small>
      ${v.por_que ? `<small class="ayuda">${esc(v.por_que)}</small>` : ''}
      <div class="chips" style="margin:6px 0">${links}</div>${errores}
      ${pub ? (ahora < limite ? `<div class="aviso" style="margin:6px 0">⏱ Manda los enlaces a la campaña antes de las <b>${limite.toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}</b></div>` : '') : ''}
      <div class="fila" style="gap:6px;flex-wrap:wrap">
        ${!pub ? `${REDES_CLIP.map(([r, n]) => `<label style="font-size:12px"><input type="checkbox" data-red="${i}" value="${r}" checked> ${n.split(' ')[1]}</label>`).join(' ')}<button class="btn mini pri" data-pub="${i}">🚀 Publicar ahora</button>` : ''}
        ${links ? `<button class="btn mini" data-links="${i}">📋 Copiar enlaces para la campaña</button>` : ''}
        <button class="btn mini" data-txt="${i}">📋 Copiar texto</button>
        ${k ? `<span class="chip">💵 ~US$ ${ganancia(v, k).toFixed(2)}</span>` : ''}
      </div></div></div>`;
  }).join('') : '<div class="tarjeta ayuda">Todavía no hay clips.</div>';
  $$('[data-pub]').forEach(b => b.onclick = () => conCarga(b, async () => {
    const i = +b.dataset.pub, redes = $$(`[data-red="${i}"]`).filter(x => x.checked).map(x => x.value);
    if (!redes.length) throw new Error('Elige al menos una red');
    await lanzar({ accion: 'publicar_ya', canal: c.id, idea: `${vids[i].tag}|${redes.join(',')}`, cantidad: '1' });
    toast('🚀 Publicando (2-4 min). Cuando aparezcan los enlaces, cópialos y mándalos a la campaña antes de 30 minutos.', 10000);
  }));
  $$('[data-links]').forEach(b => b.onclick = async () => {
    const v = vids[+b.dataset.links];
    await navigator.clipboard.writeText(REDES_CLIP.filter(([r]) => v[r]?.url).map(([r]) => v[r].url).join('\n'));
    toast('📋 Enlaces copiados: pégalos en la campaña de Content Rewards');
  });
  $$('[data-txt]').forEach(b => b.onclick = async () => {
    const v = vids[+b.dataset.txt];
    await navigator.clipboard.writeText(`${v.titulo}\n\n${v.descripcion || ''}\n\n${(v.hashtags || []).join(' ')}`.trim());
    toast('📋 Texto copiado');
  });
}

function editarCampana(c, k, listo) {
  const nueva = !k;
  k = k ? JSON.parse(JSON.stringify(k)) : { id: Math.random().toString(36).slice(2, 9), nombre: '', enlace: '', fuentes: [], brief: '', hashtags: [], mencion: '', logo: '', idioma: c.idioma || 'es', cpm: {}, tope: {}, min_seg: 15, max_seg: 59, activa: true };
  const capa = document.createElement('div');
  capa.className = 'capa-modal';
  capa.innerHTML = `<div class="modal" style="max-width:680px"><h2>${nueva ? 'Nueva campaña' : 'Editar campaña'}</h2>
    <label>Nombre</label><input type="text" id="k-nom" value="${esc(k.nombre)}" placeholder="Ej: Carlos Esparraga — Clips hablando">
    <label>Enlace de la campaña (Content Rewards u otra)</label><input type="text" id="k-enl" value="${esc(k.enlace)}" placeholder="https://contentrewards.com/…">
    <label>Video(s) original(es) — uno por línea</label><textarea id="k-fue" rows="3" placeholder="Enlace de Drive (archivo o carpeta), YouTube, Twitch o Kick">${esc((k.fuentes || []).join('\n'))}</textarea>
    <div class="ayuda">Usa los que da la campaña en «Reference materials». Si un enlace de YouTube no baja, súbelo a Drive y pega ese.</div>
    <label>Reglas de la campaña (pégalas tal cual)</label><textarea id="k-brf" rows="5" placeholder="Duración mínima, qué mostrar, qué no, si piden logo, menciones, hashtags…">${esc(k.brief)}</textarea>
    <div class="grid" style="grid-template-columns:1fr 1fr;gap:10px">
      <div><label>Hashtags obligatorios</label><input type="text" id="k-hash" value="${esc((k.hashtags || []).join(' '))}" placeholder="#marca #clips"></div>
      <div><label>Mención obligatoria</label><input type="text" id="k-men" value="${esc(k.mencion)}" placeholder="@creador"></div>
      <div><label>Logo (enlace a imagen, si lo piden)</label><input type="text" id="k-logo" value="${esc(k.logo)}" placeholder="https://… o Drive"></div>
      <div><label>Idioma de los clips</label><select id="k-idi">${Object.entries(PL.idiomas || { es: 'Español' }).map(([i, x]) => `<option value="${i}" ${i === k.idioma ? 'selected' : ''}>${esc(typeof x === 'string' ? x : (x.nombre || i))}</option>`).join('')}</select></div>
      <div><label>Duración mínima (s)</label><input type="number" id="k-min" value="${k.min_seg}"></div>
      <div><label>Duración máxima (s)</label><input type="number" id="k-max" value="${k.max_seg}"></div>
    </div>
    <label>Pago por cada 1.000 vistas (US$) y tope por clip</label>
    <div class="grid" style="grid-template-columns:repeat(4,1fr);gap:8px">${REDES_CLIP.map(([r, n]) => `<div><small>${n}</small><input type="number" step="0.05" data-cpm="${r}" value="${k.cpm?.[r] ?? ''}" placeholder="$/1K"><input type="number" data-tope="${r}" value="${k.tope?.[r] ?? ''}" placeholder="tope $" style="margin-top:4px"></div>`).join('')}</div>
    <label class="interruptor" style="margin-top:10px"><input type="checkbox" id="k-act" ${k.activa !== false ? 'checked' : ''}><span></span> Campaña activa</label>
    <div class="fila" style="justify-content:flex-end;margin-top:14px;gap:8px">${nueva ? '' : '<button class="btn" id="k-borrar">Borrar</button>'}<button class="btn" id="k-cancelar">Cancelar</button><button class="btn pri" id="k-guardar">Guardar</button></div></div>`;
  document.body.appendChild(capa);
  const cerrarC = () => capa.remove();
  $('#k-cancelar', capa).onclick = cerrarC;
  $('#k-guardar', capa).onclick = e => conCarga(e.currentTarget, async () => {
    Object.assign(k, { nombre: $('#k-nom', capa).value.trim(), enlace: $('#k-enl', capa).value.trim(), fuentes: $('#k-fue', capa).value.split('\n').map(x => x.trim()).filter(Boolean),
      brief: $('#k-brf', capa).value.trim(), hashtags: $('#k-hash', capa).value.split(/[\s,]+/).filter(Boolean), mencion: $('#k-men', capa).value.trim(), logo: $('#k-logo', capa).value.trim(),
      idioma: $('#k-idi', capa).value, min_seg: +$('#k-min', capa).value || 15, max_seg: +$('#k-max', capa).value || 59, activa: $('#k-act', capa).checked,
      cpm: Object.fromEntries($$('[data-cpm]', capa).filter(x => x.value).map(x => [x.dataset.cpm, +x.value])),
      tope: Object.fromEntries($$('[data-tope]', capa).filter(x => x.value).map(x => [x.dataset.tope, +x.value])) });
    if (!k.nombre) throw new Error('Ponle nombre a la campaña');
    if (!k.fuentes.length) throw new Error('Falta el enlace del video original');
    await cambiar(`data/campanas/${c.id}.json`, { campanas: [], usados: {} }, d => { d.campanas = d.campanas.filter(x => x.id !== k.id); d.campanas.push(k); return d; }, 'Campaña: ' + k.nombre);
    cerrarC(); toast('Campaña guardada'); listo();
  });
  if ($('#k-borrar', capa)) $('#k-borrar', capa).onclick = e => conCarga(e.currentTarget, async () => {
    await cambiar(`data/campanas/${c.id}.json`, { campanas: [], usados: {} }, d => { d.campanas = d.campanas.filter(x => x.id !== k.id); return d; }, 'Campaña borrada');
    cerrarC(); listo();
  });
}

VISTAS.clipper = verClipper;
