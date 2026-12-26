/* Vista previa animada de una plantilla (subtítulos + edición) dentro de un "teléfono".
   Usa los mismos parámetros que el motor, así lo que ves aquí es lo que sale en el video. */
(function () {
  const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const eBack = x => { x = cl(x); const c = 2.0; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
  const FUENTE_CSS = { 'Poppins ExtraBold': "'Poppins', sans-serif;font-weight:800", 'Poppins SemiBold': "'Poppins', sans-serif;font-weight:600" };
  const fam = f => (FUENTE_CSS[f] || `'${f}', sans-serif`);
  const rgba = (hex, a) => { hex = (hex || '#000000').replace('#', ''); const n = parseInt(hex, 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };

  function crearVista(el, opts) {
    el.classList.add('telefono');
    el.innerHTML = `<div class="tv-capa tv-a"><img alt=""></div><div class="tv-capa tv-b"><img alt=""></div>
      <canvas class="tv-grano" width="90" height="160"></canvas><div class="tv-vineta"></div><div class="tv-lineas"></div>
      <div class="tv-negro"></div><div class="tv-flash"></div><div class="tv-gancho"></div><div class="tv-golpe"></div><div class="tv-sub"></div>
      <div class="tv-rec"><span class="tv-dot">●</span> REC</div><div class="tv-play">PLAY ▶</div><div class="tv-hora"></div>`;
    const $ = s => el.querySelector(s);
    const A = $('.tv-a'), B = $('.tv-b'), imgA = A.querySelector('img'), imgB = B.querySelector('img');
    const sub = $('.tv-sub'), gan = $('.tv-gancho'), golpe = $('.tv-golpe'), flash = $('.tv-flash'), negro = $('.tv-negro');
    const grano = $('.tv-grano'), gctx = grano.getContext('2d');
    let o = {}, palabras = [], golpes = [], L = 10, raf = 0, t0 = performance.now(), vivo = true;

    function config(n) {
      o = Object.assign({}, o, n);
      o.texto ||= 'Este faro lleva ciento veinte años encendido y nadie sabe quién lo prende'; o.gancho ??= 'NADIE LO APAGA'; o.imagenes ||= [];
      const ws = o.texto.split(/\s+/).filter(Boolean);
      const enf = new Set((o.enfasis || ['faro', 'nadie', 'prende', 'encendido']).map(x => x.toLowerCase()));
      palabras = ws.map((w, i) => ({ w, s: 0.35 + i * 0.31, e: 0.35 + (i + 1) * 0.31 - 0.03, enf: enf.has(w.toLowerCase().replace(/[^\wáéíóúñü]/g, '')) }));
      L = palabras.length * 0.31 + 1.4;
      golpes = []; let ult = -9;
      palabras.forEach(p => { if (p.enf && p.s >= 2.6 && p.s - ult >= 3.2) { golpes.push(p); ult = p.s; } });
      const s = o.sub || {}, e = o.ed || {};
      el.querySelector('.tv-vineta').style.opacity = e.vineta ? 1 : 0;
      el.querySelector('.tv-lineas').style.opacity = e.vhs ? 1 : 0;
      ['.tv-rec', '.tv-play', '.tv-hora'].forEach(q => el.querySelector(q).style.display = e.rec ? 'block' : 'none');
      grano.style.opacity = (e.grano || 0) / 45;
      const filtro = `contrast(${e.contraste || 1}) saturate(${e.saturacion || 1}) sepia(${Math.max(0, (e.calidez || 0) * 3)}) ${e.vhs ? 'blur(0.5px)' : ''}`;
      A.style.filter = B.style.filter = filtro;
      [sub, gan].forEach(d => { d.style.cssText += `;font-family:${fam(s.fuente || 'Anton')}`; });
    }

    function grupos(max) {
      const out = []; let cur = [];
      palabras.forEach(p => {
        const largo = cur.reduce((a, x) => a + x.w.length + 1, 0) + p.w.length;
        if (cur.length && (cur.length >= max || largo > (max > 3 ? 36 : 18) || /[.,;:!?…]$/.test(cur[cur.length - 1].w))) { out.push(cur); cur = []; }
        cur.push(p);
      });
      if (cur.length) out.push(cur);
      return out;
    }

    function animar(u, s) {
      const a = s.anim || 'pop';
      if (a === 'pop') { const k = u < 0.09 ? 0.75 + 0.32 * (u / 0.09) : 1.07 - 0.07 * cl((u - 0.09) / 0.08); return `scale(${k})`; }
      if (a === 'rebote') { const k = u < 0.09 ? 1.45 - 0.53 * (u / 0.09) : 0.92 + 0.08 * cl((u - 0.09) / 0.08); return `scale(${k})`; }
      if (a === 'slide') return `translateY(${(1 - eBack(u / 0.16)) * 70 * kk}px)`;
      return 'none';
    }
    let kk = 0.3;

    function frame(now) {
      if (!vivo) return;
      raf = requestAnimationFrame(frame);
      if (!el.isConnected) { vivo = false; return; }
      const W = el.clientWidth || 270; kk = W / 1080;
      const t = ((now - t0) / 1000) % L;
      const s = o.sub || {}, e = o.ed || {};
      const ritmo = e.ritmo || 2.5, td = e.trans_dur || 0.2, tr = e.transicion || 'corte';
      const idx = Math.floor(t / ritmo), u = t - idx * ritmo;
      const imgs = o.imagenes.length ? o.imagenes : ['https://picsum.photos/seed/a/540/960'];
      const src = imgs[idx % imgs.length], prev = imgs[(idx - 1 + imgs.length) % imgs.length];
      if (imgA.dataset.src !== src) { imgA.src = src; imgA.dataset.src = src; }
      if (imgB.dataset.src !== prev) { imgB.src = prev; imgB.dataset.src = prev; }
      // movimiento
      const mov = e.movimiento || 'kenburns';
      let sc = 1.04, tx = 0, ty = 0;
      if (mov === 'punch') sc = 1 + 0.16 * Math.max(0, 1 - u / 0.22) + 0.05 * u / ritmo;
      else if (mov === 'kenburns') sc = idx % 2 ? 1.12 - 0.1 * u / ritmo : 1.02 + 0.1 * u / ritmo;
      else if (mov === 'mano') { sc = 1.08; tx = 30 * Math.sin(t * 1.7) + 12 * Math.sin(t * 4.3); ty = 40 * Math.sin(t * 1.3 + 1) + 14 * Math.sin(t * 3.7); }
      if (e.sacudida_gancho && idx === 0 && u < 0.5) { const f = 1 - u / 0.5; tx += 26 * Math.sin(u * 71) * f; ty += 26 * Math.sin(u * 53) * f; }
      A.style.transform = `translate(${tx * kk}px,${ty * kk}px) scale(${sc})`;
      // transiciones
      const enT = idx > 0 && u < td, p = cl(u / td);
      B.style.opacity = 0; flash.style.opacity = 0; negro.style.opacity = 0; A.style.opacity = 1; A.classList.remove('glitch');
      if (enT) {
        if (tr === 'flash') flash.style.opacity = 1 - p;
        else if (tr === 'negro') negro.style.opacity = 1 - p;
        else if (tr === 'glitch') { A.classList.add('glitch'); A.style.transform += ` translateX(${(Math.random() - .5) * 30 * kk}px) skewX(${(Math.random() - .5) * 8}deg)`; }
        else if (tr !== 'corte') {
          B.style.opacity = 1;
          if (tr.startsWith('slide')) { const d = tr === 'slideup' ? 'Y' : 'X'; B.style.transform = `translate${d}(${-p * 100}%)`; A.style.transform += ` translate${d}(${(1 - p) * 100 / sc}%)`; }
          else if (tr === 'zoomin') { B.style.transform = `scale(${1 + p * 0.6})`; B.style.opacity = 1 - p; }
          else if (tr === 'circleopen') { B.style.transform = 'none'; A.style.clipPath = `circle(${p * 75}% at 50% 50%)`; B.style.zIndex = 0; }
          else { B.style.transform = 'scale(1.04)'; B.style.opacity = 1 - p; }
        }
      }
      if (!(enT && tr === 'circleopen')) A.style.clipPath = 'none';
      if (tr === 'negro' && ritmo - u < td) negro.style.opacity = 1 - (ritmo - u) / td;
      // grano
      if ((e.grano || 0) > 0) { const im = gctx.createImageData(90, 160); for (let i = 0; i < im.data.length; i += 4) { const v = Math.random() * 255; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; } gctx.putImageData(im, 0, 0); }
      if (e.rec) { el.querySelector('.tv-dot').style.opacity = Math.floor(t / 0.7) % 2 ? 0.15 : 1; el.querySelector('.tv-hora').textContent = `AM 03:12:${String(7 + Math.floor(t)).padStart(2, '0')}`; }
      // subtítulos
      const may = s.mayus !== false, T = w => may ? w.toUpperCase() : w;
      const tam = (s.tam || 110) * kk, col = s.color || '#fff', res = s.resalte || '#FFE14D';
      const borde = s.caja ? 0 : (s.grosor ?? 8) * 2 * kk;
      sub.style.cssText = `font-family:${fam(s.fuente || 'Anton')};font-size:${tam}px;color:${col};top:${(s.pos || .62) * 100}%;` +
        `-webkit-text-stroke:${borde}px ${s.borde || '#000'};text-shadow:${(s.sombra || 0) * kk}px ${(s.sombra || 0) * kk}px 0 rgba(0,0,0,.55);`;
      const modo = s.modo || 'karaoke';
      let html = '', u0 = 0;
      const span = (w, c, extra = '') => `<span style="color:${c};${extra}">${T(w)}</span>`;
      const cajaCss = s.caja ? `background:${rgba(s.caja_color, s.caja_opacidad ?? .55)};padding:${10 * kk}px ${18 * kk}px;box-decoration-break:clone;-webkit-box-decoration-break:clone;border-radius:${6 * kk}px;line-height:1.5` : '';
      if (modo === 'palabra') {
        let i = palabras.findIndex((p, j) => t >= p.s && (j + 1 >= palabras.length ? t < p.e + .3 : t < palabras[j + 1].s));
        if (i >= 0) { const p = palabras[i]; u0 = t - p.s; const c = (p.enf || i % 5 === 3) ? res : col; html = span(p.w, c, `display:inline-block;transform:rotate(${s.rotar ? (i % 2 ? 4 : -4) : 0}deg)${p.enf ? ';font-size:1.18em' : ''}`); }
      } else {
        const gs = grupos(s.palabras || (modo === 'bloque' ? 7 : 3));
        const g = gs.find((g, j) => t >= g[0].s - .04 && t < (gs[j + 1] ? gs[j + 1][0].s - .04 : g[g.length - 1].e + .3));
        if (g) {
          u0 = t - g[0].s;
          let act = 0; g.forEach((p, i) => { if (t >= p.s) act = i; });
          html = g.map((p, i) => {
            if (modo === 'bloque') return p.enf ? span(p.w, res) : T(p.w);
            if (modo === 'maquina' && i > act) return span(p.w, col, 'opacity:0');
            const raya = s.subrayado && p.enf && t >= p.s ? `;background:linear-gradient(${res},${res}) no-repeat 0 100%/${Math.min(100, (t - p.s) / .26 * 100)}% ${Math.max(3, 7 * kk)}px;padding-bottom:${4 * kk}px` : '';
            if (i === act) return span(p.w, res, `display:inline-block;transform:scale(${i ? 1.06 + .1 * Math.max(0, 1 - (t - p.s) / .1) : 1})${raya}`);
            return p.enf ? span(p.w, res, raya ? 'display:inline-block' + raya : '') : T(p.w);
          }).join(' ');
          if (s.caja) html = `<span style="${cajaCss}">${html}</span>`;
        }
      }
      sub.innerHTML = `<div style="transform:${animar(u0, s)};opacity:${s.anim === 'fade' ? cl(u0 / .14) : 1}">${html}</div>`;
      // golpes: palabra clave gigante + destello
      const gp = s.golpes && (s.modo || 'karaoke') !== 'palabra' ? golpes.find(p => t >= p.s && t < p.s + .8) : null;
      if (gp) {
        const u = t - gp.s, k = u < .11 ? 1.9 - .98 * u / .11 : .92 + .08 * cl((u - .11) / .08);
        golpe.style.cssText = `font-family:${fam(s.fuente || 'Anton')};font-size:${Math.min(210, (s.tam || 100) * 1.8) * kk}px;color:${res};-webkit-text-stroke:${Math.max(10, (s.grosor || 8) + 3) * 2 * kk}px ${s.borde || '#000'};transform:translate(-50%,-50%) rotate(-3deg) scale(${k});opacity:${u > .64 ? 1 - (u - .64) / .16 : 1}`;
        golpe.textContent = T(gp.w.replace(/[.,;:!?…¡¿]/g, ''));
        if (u < .22) flash.style.opacity = Math.max(+flash.style.opacity || 0, .56 * (1 - u / .22));
        if (u < .3) { const f = 1 - u / .3; A.style.transform += ` translate(${16 * Math.sin(u * 97) * f * kk}px,${12 * Math.sin(u * 71) * f * kk}px)`; }
      } else golpe.style.opacity = 0;
      // gancho
      const g = o.gancho || '';
      if (g && t < 2.4) {
        const k = t < .11 ? .6 + .52 * t / .11 : 1.12 - .12 * cl((t - .11) / .09);
        gan.style.cssText = `font-family:${fam(s.fuente || 'Anton')};font-size:${Math.max(110, Math.min(170, (s.tam || 110) * 1.25)) * kk}px;color:${res};` +
          `-webkit-text-stroke:${Math.max(8, s.grosor || 8) * 2 * kk}px ${s.borde || '#000'};transform:translate(-50%,-50%) scale(${k});opacity:${t > 2.18 ? 1 - (t - 2.18) / .22 : 1}`;
        gan.textContent = g.toUpperCase();
      } else gan.style.opacity = 0;
    }
    config(opts);
    raf = requestAnimationFrame(frame);
    return { actualizar: n => config(n), destruir: () => { vivo = false; cancelAnimationFrame(raf); } };
  }
  window.crearVista = crearVista;
})();
