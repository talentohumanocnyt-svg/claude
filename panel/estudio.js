/* 🎛 Estudio de plantillas: editar subtítulos y edición con vista previa en vivo, guardar en una biblioteca y aplicar a cualquier canal. */
const BIB_RUTA = 'data/plantillas_propias.json';
async function verEstudio(inicial) {
  const m = $('main'), c = canal();
  const bib = (await leer(BIB_RUTA, { plantillas: [] })).data.plantillas || [];
  const p = c?.plantilla || {};
  const base = () => {
    if (inicial) return JSON.parse(JSON.stringify(inicial));
    if (p.estilo_ia && p.usar_guardado) return { nombre: p.estilo_ia.nombre || 'Mi plantilla', subtitulos: { ...(PL.subtitulos[p.subtitulos] || PL.subtitulos.karaoke), ...p.estilo_ia.subtitulos }, edicion: { ...(PL.edicion[p.edicion] || PL.edicion.dinamica), ...p.estilo_ia.edicion } };
    const s = PL.subtitulos[p.subtitulos] || PL.subtitulos.karaoke, e = PL.edicion[p.edicion] || PL.edicion.dinamica;
    return { nombre: `${s.nombre} + ${e.nombre}`, subtitulos: { ...s }, edicion: { ...e } };
  };
  let est = base();
  delete est.subtitulos.nombre; delete est.subtitulos.descripcion; delete est.edicion.nombre; delete est.edicion.descripcion;
  const o = PL.opciones;
  const N = { karaoke: 'Karaoke (palabra activa)', palabra: 'Una palabra a la vez', bloque: 'Bloque fijo', maquina: 'Máquina de escribir', pop: 'Pop', rebote: 'Rebote', slide: 'Deslizar', fade: 'Aparecer suave',
    punch: 'Zoom de golpe', kenburns: 'Zoom lento', mano: 'Cámara en mano', estatico: 'Quieto', corte: 'Corte seco', flash: 'Destello', glitch: 'Glitch', negro: 'A negro', fade_t: 'Fundido', slideleft: 'Barrido ←', slideup: 'Barrido ↑', zoomin: 'Zoom entrando', circleopen: 'Círculo', smoothleft: 'Barrido suave', radial: 'Radial', hblur: 'Desenfoque', pixelize: 'Pixelado', distance: 'Distancia',
    whoosh: 'Whoosh', suave: 'Suave', estatica: 'Estática', ninguno: 'Ninguno', energia: 'Energía', epica: 'Épica', misterio: 'Misterio', tension: 'Tensión', lofi: 'Lo-fi', divertida: 'Divertida', ninguna: 'Sin música' };
  const nom = (k, campo) => (campo === 'transicion' && k === 'fade') ? N.fade_t : (N[k] || k);
  const CTRL = [
    ['Texto en pantalla', [
      ['sub', 'modo', 'Cómo aparecen', 'sel', o.modos], ['sub', 'fuente', 'Letra', 'fuente', o.fuentes], ['sub', 'tam', 'Tamaño', 'rango', [50, 170, 1]],
      ['sub', 'palabras', 'Palabras a la vez', 'rango', [1, 7, 1]], ['sub', 'mayus', 'MAYÚSCULAS', 'si'], ['sub', 'pos', 'Altura en pantalla', 'rango', [0.4, 0.85, 0.01]],
      ['sub', 'anim', 'Animación', 'sel', o.anims], ['sub', 'rotar', 'Inclinado', 'si']]],
    ['Colores', [['sub', 'color', 'Texto', 'color'], ['sub', 'resalte', 'Palabra clave', 'color'], ['sub', 'borde', 'Borde', 'color'],
      ['sub', 'grosor', 'Grosor del borde', 'rango', [0, 14, 1]], ['sub', 'sombra', 'Sombra', 'rango', [0, 10, 1]],
      ['sub', 'caja', 'Caja detrás del texto', 'si'], ['sub', 'caja_color', 'Color de la caja', 'color'], ['sub', 'caja_opacidad', 'Opacidad de la caja', 'rango', [0, 1, 0.05]]]],
    ['Palabras clave', [['sub', 'subrayado', 'Subrayado a mano', 'si'], ['sub', 'golpes', 'Golpe gigante en pantalla', 'si']]],
    ['Ritmo e imágenes', [['ed', 'ritmo', 'Segundos por imagen', 'rango', [1.2, 6, 0.1]], ['ed', 'movimiento', 'Movimiento', 'sel', o.movimientos],
      ['ed', 'transicion', 'Transición', 'sel', o.transiciones], ['ed', 'trans_dur', 'Duración de la transición', 'rango', [0.05, 0.7, 0.01]], ['ed', 'sacudida_gancho', 'Sacudida en el gancho', 'si']]],
    ['Color de la imagen', [['ed', 'contraste', 'Contraste', 'rango', [0.8, 1.35, 0.01]], ['ed', 'saturacion', 'Saturación', 'rango', [0.3, 1.6, 0.01]],
      ['ed', 'calidez', 'Calidez', 'rango', [-0.15, 0.15, 0.01]], ['ed', 'grano', 'Grano', 'rango', [0, 30, 1]], ['ed', 'vineta', 'Viñeta', 'si'], ['ed', 'vhs', 'VHS', 'si'], ['ed', 'rec', 'Marco de cámara (REC)', 'si']]],
    ['Sonido', [['ed', 'sfx', 'Efectos en los cortes', 'sel', o.sfx], ['ed', 'musica', 'Música', 'sel', o.musicas], ['ed', 'musica_vol', 'Volumen de la música', 'rango', [0.05, 0.35, 0.01]]]],
  ];
  const val = (g, k) => (g === 'sub' ? est.subtitulos : est.edicion)[k];
  const ctrl = ([g, k, lab, tipo, op]) => {
    const v = val(g, k), id = `es-${g}-${k}`;
    if (tipo === 'si') return `<label class="es-fila es-si"><span>${lab}</span><input type="checkbox" id="${id}" ${v ? 'checked' : ''}></label>`;
    if (tipo === 'color') return `<label class="es-fila"><span>${lab}</span><input type="color" id="${id}" value="${esc(v || '#ffffff')}"></label>`;
    if (tipo === 'rango') return `<label class="es-fila es-col"><span>${lab} <b id="${id}-v">${v ?? ''}</b></span><input type="range" id="${id}" min="${op[0]}" max="${op[1]}" step="${op[2]}" value="${v ?? op[0]}"></label>`;
    if (tipo === 'fuente') return `<div class="es-fila es-col"><span>${lab}</span><div class="es-fuentes">${op.map(f => `<button data-fuente="${esc(f)}" class="${f === v ? 'sel' : ''}" style="font-family:${/Poppins/.test(f) ? "'Poppins';font-weight:" + (/Extra/.test(f) ? 800 : 600) : `'${f}'`}">Aa<small>${esc(f)}</small></button>`).join('')}</div></div>`;
    return `<label class="es-fila es-col"><span>${lab}</span><select id="${id}">${op.map(x => `<option value="${x}" ${x === v ? 'selected' : ''}>${nom(x, k)}</option>`).join('')}</select></label>`;
  };
  m.innerHTML = `<div class="fila" style="justify-content:space-between;align-items:flex-end"><div><h1>🎛 Estudio de plantillas</h1><p class="sub" style="margin:0">Mueve lo que quieras y míralo en vivo. Guárdala en tu biblioteca y úsala en cualquier canal.</p></div>
    <button class="btn" onclick="irA('plantillas')">🎨 Plantillas prediseñadas</button></div>
  <div class="estudio">
    <div class="es-panel">
      <div class="tarjeta" style="padding:14px"><div class="fila"><input type="text" id="es-nombre" value="${esc(est.nombre)}" placeholder="Nombre de la plantilla" style="flex:1">
        <select id="es-desde" style="width:auto"><option value="">Empezar desde…</option>
          <optgroup label="Prediseñadas · texto">${Object.entries(PL.subtitulos).map(([k, v]) => `<option value="s:${k}">${esc(v.nombre)}</option>`).join('')}</optgroup>
          <optgroup label="Prediseñadas · edición">${Object.entries(PL.edicion).map(([k, v]) => `<option value="e:${k}">${esc(v.nombre)}</option>`).join('')}</optgroup>
          ${bib.length ? `<optgroup label="Mi biblioteca">${bib.map(b => `<option value="b:${b.id}">${esc(b.nombre)}</option>`).join('')}</optgroup>` : ''}
          ${CANALES.filter(x => x.plantilla?.estilo_ia).map(x => `<option value="c:${x.id}">De ${esc(x.nombre)}</option>`).join('')}</select></div></div>
      ${CTRL.map(([t, cs], i) => `<details class="tarjeta es-grupo" ${i < 2 ? 'open' : ''}><summary>${t}</summary>${cs.map(ctrl).join('')}</details>`).join('')}
    </div>
    <div class="es-vista"><div id="es-tel"></div>
      <input type="text" id="es-texto" placeholder="Escribe una frase para probar…" value="">
      <div class="es-acciones">
        <button class="btn pri" id="es-aplicar">✔ Usar en ${esc(c?.nombre || 'este canal')}</button>
        <button class="btn" id="es-guardar">💾 Guardar en mi biblioteca</button>
      </div>
    </div>
  </div>
  <h2 style="margin-top:34px">📚 Mi biblioteca</h2><div class="es-bib">${bib.length ? bib.map(b => `<div class="plantilla"><div data-bpv="${b.id}"></div><b>${esc(b.nombre)}</b><p>${esc(b.fecha || '')}</p>
    <div class="fila"><button class="btn mini" data-bed="${b.id}">Editar</button><button class="btn mini pri" data-bus="${b.id}">Usar</button><button class="btn mini" data-bdel="${b.id}" title="Quitar de la biblioteca">✕</button></div></div>`).join('') : '<p class="sub">Todavía vacía. Arma una plantilla arriba y toca «Guardar en mi biblioteca».</p>'}</div>`;
  const imgs = await imagenes(c?.tema || 'cinematic');
  const v = vista($('#es-tel'), { sub: est.subtitulos, ed: est.edicion, imagenes: imgs });
  const refrescar = () => v.actualizar({ sub: { ...est.subtitulos }, ed: { ...est.edicion }, texto: $('#es-texto').value.trim() || undefined });
  CTRL.forEach(([, cs]) => cs.forEach(([g, k, , tipo]) => {
    const el = $(`#es-${g}-${k}`); if (!el) return;
    el.oninput = () => { const obj = g === 'sub' ? est.subtitulos : est.edicion; obj[k] = tipo === 'si' ? el.checked : tipo === 'rango' ? +el.value : el.value; if ($(`#es-${g}-${k}-v`)) $(`#es-${g}-${k}-v`).textContent = el.value; refrescar(); };
  }));
  $$('[data-fuente]').forEach(b => b.onclick = () => { est.subtitulos.fuente = b.dataset.fuente; $$('[data-fuente]').forEach(x => x.classList.toggle('sel', x === b)); refrescar(); });
  $('#es-texto').oninput = refrescar;
  $('#es-nombre').oninput = e => est.nombre = e.target.value;
  $('#es-desde').onchange = e => {
    const [t, k] = e.target.value.split(':'); if (!t) return;
    let n = JSON.parse(JSON.stringify(est));
    if (t === 's') { n.subtitulos = { ...PL.subtitulos[k] }; n.nombre = PL.subtitulos[k].nombre + ' (mía)'; }
    if (t === 'e') { n.edicion = { ...PL.edicion[k] }; }
    if (t === 'b') n = JSON.parse(JSON.stringify(bib.find(b => b.id === k)));
    if (t === 'c') { const x = CANALES.find(x => x.id === k); n = { nombre: x.plantilla.estilo_ia.nombre || 'De ' + x.nombre, subtitulos: { ...PL.subtitulos.karaoke, ...x.plantilla.estilo_ia.subtitulos }, edicion: { ...PL.edicion.dinamica, ...x.plantilla.estilo_ia.edicion } }; }
    verEstudio(n);
  };
  const limpio = () => ({ nombre: (est.nombre || 'Mi plantilla').trim(), subtitulos: { ...est.subtitulos }, edicion: { ...est.edicion } });
  $('#es-aplicar').onclick = e => conCarga(e.currentTarget, async () => {
    if (!c) throw new Error('Abre un canal primero');
    const x = limpio(); await guardarPlantilla(c, pl => { pl.estilo_ia = x; pl.usar_guardado = true; pl.creativa = false; });
    toast(`✔ «${x.nombre}» queda para ${c.nombre}: los próximos videos salen así`, 7000);
  });
  $('#es-guardar').onclick = e => conCarga(e.currentTarget, async () => {
    const x = limpio(); x.id = (x.nombre.toLowerCase().normalize('NFD').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '') || 'plantilla') + '-' + Date.now().toString(36).slice(-4);
    x.fecha = new Date().toLocaleDateString('es-CO');
    await cambiar(BIB_RUTA, { plantillas: [] }, d => { d.plantillas ||= []; d.plantillas = d.plantillas.filter(b => b.nombre !== x.nombre); d.plantillas.unshift(x); return d; }, `Plantilla guardada: ${x.nombre}`);
    toast('💾 Guardada en tu biblioteca'); verEstudio(est);
  });
  bib.forEach(b => { const el = $(`[data-bpv="${b.id}"]`); if (el) vista(el, { sub: b.subtitulos, ed: b.edicion, imagenes: imgs }); });
  $$('[data-bed]').forEach(b => b.onclick = () => { verEstudio(bib.find(x => x.id === b.dataset.bed)); scrollTo({ top: 0, behavior: 'smooth' }); });
  $$('[data-bus]').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => {
    if (!c) throw new Error('Abre un canal primero');
    const x = bib.find(y => y.id === b.dataset.bus);
    await guardarPlantilla(c, pl => { pl.estilo_ia = { nombre: x.nombre, subtitulos: x.subtitulos, edicion: x.edicion }; pl.usar_guardado = true; pl.creativa = false; });
    toast(`✔ «${x.nombre}» queda para ${c.nombre}`);
  }));
  $$('[data-bdel]').forEach(b => b.onclick = e => conCarga(e.currentTarget, async () => {
    await cambiar(BIB_RUTA, { plantillas: [] }, d => { d.plantillas = (d.plantillas || []).filter(x => x.id !== b.dataset.bdel); return d; }, 'Plantilla quitada');
    verEstudio(est);
  }));
}
VISTAS.estudio = () => verEstudio();
