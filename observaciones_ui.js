/* =====================================================================
   observaciones_ui.js — pestaña "Observaciones Generales (CDN)"
   Muestra las Observaciones Generales del Comité de los Derechos del Niño,
   divididas por párrafo numerado, con buscador y botón "copiar con cita".

   Los datos (observaciones_cdn.js, ~1,9 MB) NO se cargan al abrir el portal:
   se descargan recién la primera vez que se entra a la pestaña.
   Se carga DESPUÉS del script principal de index.html.
   ===================================================================== */
(function () {
  'use strict';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function norm(s) {
    return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  }

  // ---------- pestaña ----------
  var nav = document.querySelector('nav.flex');
  var main = document.querySelector('main');
  if (!nav || !main) { console.warn('[obs] no se encontró la barra de pestañas'); return; }
  nav.classList.add('overflow-x-auto');

  var btn = document.createElement('button');
  btn.id = 'btn-tab-obs';
  btn.className = 'tab-btn py-3 px-2 border-b-2 border-transparent font-medium text-slate-400 hover:text-white transition-colors flex items-center gap-2 whitespace-nowrap';
  btn.innerHTML = '<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>Observaciones Generales (CDN)';
  btn.addEventListener('click', function () { window.switchTab('tab-obs'); cargarDatos(); });
  nav.appendChild(btn);

  var sec = document.createElement('section');
  sec.id = 'tab-obs';
  sec.className = 'tab-content hidden space-y-6';
  sec.innerHTML =
    '<div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">' +
      '<div><h2 class="text-lg font-bold text-slate-900">Observaciones Generales del Comité de los Derechos del Niño</h2>' +
      '<p class="text-sm text-slate-600 mt-1">Texto dividido por párrafo numerado, para citar como “OG 14, párr. 6”. ' +
      'La OG Nº 10 no figura en la compilación (fue sustituida por la OG Nº 24). Antes de citar en un escrito, verificá el párrafo contra el documento oficial.</p></div>' +
      '<input id="obsBuscar" type="search" placeholder="Buscar en todas las observaciones (ej: interés superior, escuchado, castigo corporal)…" class="w-full px-3 py-2 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500">' +
    '</div>' +
    '<div id="obsCuerpo" class="text-sm text-slate-500 py-8 text-center">Cargando observaciones…</div>';
  main.appendChild(sec);

  // ---------- carga diferida de los datos ----------
  var cargado = false, cargando = false, OBS = [], indice = [];
  function cargarDatos() {
    if (cargado || cargando) return;
    cargando = true;
    var s = document.createElement('script');
    s.src = 'observaciones_cdn.js';
    s.onload = function () {
      OBS = window.OBS_CDN || [];
      OBS.forEach(function (og) {
        og.parrafos.forEach(function (p) { indice.push({ og: og, p: p, t: norm(p.texto) }); });
      });
      cargado = true; cargando = false;
      dibujar();
    };
    s.onerror = function () {
      cargando = false;
      document.getElementById('obsCuerpo').innerHTML = '<p class="text-red-600">No se pudo cargar observaciones_cdn.js. Verificá que esté en la misma carpeta que index.html.</p>';
    };
    document.head.appendChild(s);
  }

  // ---------- estado y dibujo ----------
  var actual = null;      // número de OG abierta
  function porNumero(n) { return OBS.filter(function (o) { return o.n === n; })[0]; }

  function dibujar() {
    var cuerpo = document.getElementById('obsCuerpo');
    cuerpo.className = 'grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-5 items-start';
    cuerpo.innerHTML =
      '<aside id="obsLista" class="bg-white rounded-2xl border border-slate-200 p-2 space-y-1 lg:sticky lg:top-40 max-h-[70vh] overflow-y-auto"></aside>' +
      '<div id="obsLector" class="bg-white rounded-2xl border border-slate-200 p-5 min-h-[300px]"></div>';
    var lista = document.getElementById('obsLista');
    lista.innerHTML = OBS.map(function (og) {
      return '<button type="button" data-obs="' + og.n + '" class="w-full text-left px-3 py-2 rounded-lg hover:bg-slate-50 flex gap-3 items-start">' +
        '<span class="shrink-0 bg-blue-600 text-white text-[11px] font-bold px-2 py-0.5 rounded-md mt-0.5">OG ' + og.n + '</span>' +
        '<span class="text-xs text-slate-700 leading-snug">' + esc(og.titulo) + '<span class="block text-[10px] text-slate-400 mt-0.5">' + og.anio + ' · ' + og.total_parrafos + ' párrafos</span></span></button>';
    }).join('');
    lista.addEventListener('click', function (e) {
      var b = e.target.closest('[data-obs]');
      if (b) abrir(parseInt(b.getAttribute('data-obs'), 10));
    });
    abrir(actual || OBS[0].n);
    var q = document.getElementById('obsBuscar').value;
    if (q.trim()) buscar(q);
  }

  function abrir(n, parrafo) {
    var og = porNumero(n);
    if (!og) return;
    actual = n;
    document.querySelectorAll('#obsLista [data-obs]').forEach(function (b) {
      var on = parseInt(b.getAttribute('data-obs'), 10) === n;
      b.classList.toggle('bg-blue-50', on);
    });
    var lector = document.getElementById('obsLector');
    var secs = og.secciones.length ?
      '<details class="mb-4 text-xs"><summary class="cursor-pointer font-semibold text-slate-600">Índice de secciones (' + og.secciones.length + ')</summary>' +
      '<ul class="mt-2 space-y-1 text-slate-600 list-disc pl-5">' + og.secciones.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul></details>' : '';
    var ultimaSec = null;
    var cuerpo = og.parrafos.map(function (p) {
      var cab = '';
      if (p.seccion && p.seccion !== ultimaSec) {
        cab = '<h4 class="mt-6 mb-2 text-xs font-bold text-slate-500 uppercase tracking-wider">' + esc(p.seccion) + '</h4>';
        ultimaSec = p.seccion;
      }
      return cab +
        '<div id="og' + og.n + '-p' + p.n + '" class="group flex gap-3 py-2 px-2 -mx-2 rounded-lg">' +
          '<span class="shrink-0 w-8 text-right text-xs font-bold text-blue-700 pt-0.5">' + p.n + '.</span>' +
          '<div class="flex-1 text-sm text-slate-800 leading-relaxed whitespace-pre-line">' + esc(p.texto) + '</div>' +
          '<button type="button" data-copiar="' + og.n + ':' + p.n + '" title="Copiar el párrafo con su cita" class="shrink-0 self-start text-[11px] text-slate-400 hover:text-blue-700 opacity-0 group-hover:opacity-100 focus:opacity-100">Copiar cita</button>' +
        '</div>';
    }).join('');
    lector.innerHTML =
      '<div class="flex flex-wrap items-center gap-2 mb-1"><span class="bg-blue-600 text-white text-xs font-bold px-2 py-0.5 rounded-md">Observación General Nº ' + og.n + '</span>' +
      '<span class="bg-slate-100 text-slate-600 text-xs px-2 py-0.5 rounded-full">' + og.anio + '</span>' +
      '<span class="bg-slate-100 text-slate-600 text-xs px-2 py-0.5 rounded-full">' + og.total_parrafos + ' párrafos</span></div>' +
      '<h3 class="text-base font-bold text-slate-900 mb-1">' + esc(og.titulo) + '</h3>' +
      '<p class="text-[11px] text-slate-400 mb-4">' + esc(og.organo) + ' · págs. ' + og.pagina_pdf_inicio + '–' + og.pagina_pdf_fin + ' del PDF de la compilación</p>' + secs + cuerpo;
    if (parrafo) {
      var el = document.getElementById('og' + n + '-p' + parrafo);
      if (el) {
        el.style.scrollMarginTop = '180px';
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('bg-amber-100');
        setTimeout(function () { el.classList.remove('bg-amber-100'); }, 2500);
      }
    } else {
      lector.style.scrollMarginTop = '170px';
      lector.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  // copiar párrafo + cita
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-copiar]');
    if (!b) return;
    var par = b.getAttribute('data-copiar').split(':');
    var og = porNumero(parseInt(par[0], 10));
    var p = og && og.parrafos.filter(function (x) { return x.n === parseInt(par[1], 10); })[0];
    if (!p) return;
    var texto = '«' + p.texto.replace(/\s*\n\s*/g, ' ') + '»\n' + og.cita + ', párr. ' + p.n + '.';
    var listo = function () { b.textContent = '¡Copiado!'; setTimeout(function () { b.textContent = 'Copiar cita'; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(texto).then(listo, function () { window.prompt('Copiá el texto:', texto); });
    } else { window.prompt('Copiá el texto:', texto); }
  });

  // ---------- buscador global ----------
  function buscar(q) {
    var lector = document.getElementById('obsLector');
    if (!lector) return;
    var t = norm(q.trim());
    if (t.length < 3) { if (actual) abrir(actual); return; }
    var palabras = t.split(/\s+/);
    var res = indice.filter(function (r) { return palabras.every(function (w) { return r.t.indexOf(w) >= 0; }); });
    var mostrados = res.slice(0, 80);
    lector.innerHTML =
      '<div class="flex items-center justify-between mb-3"><h3 class="text-sm font-bold text-slate-900">' + res.length + ' resultado' + (res.length === 1 ? '' : 's') +
      (res.length > 80 ? ' (se muestran los primeros 80)' : '') + '</h3>' +
      '<button type="button" id="obsLimpiar" class="text-xs font-semibold text-blue-700 hover:underline">Volver a la lectura</button></div>' +
      (mostrados.length ? mostrados.map(function (r) {
        var i = r.t.indexOf(palabras[0]);
        var ini = Math.max(0, i - 80);
        var frag = r.p.texto.replace(/\s+/g, ' ').slice(ini, ini + 260);
        return '<button type="button" data-ir="' + r.og.n + ':' + r.p.n + '" class="w-full text-left p-3 rounded-lg border border-slate-100 hover:bg-slate-50 mb-2">' +
          '<div class="text-[11px] font-bold text-blue-700 mb-1">OG ' + r.og.n + ' (' + r.og.anio + '), párr. ' + r.p.n + '</div>' +
          '<div class="text-xs text-slate-700">' + (ini > 0 ? '…' : '') + esc(frag) + '…</div></button>';
      }).join('') : '<p class="text-sm text-slate-400 py-6 text-center">Sin resultados.</p>');
    document.getElementById('obsLimpiar').addEventListener('click', function () {
      document.getElementById('obsBuscar').value = '';
      abrir(actual || OBS[0].n);
    });
    lector.querySelectorAll('[data-ir]').forEach(function (el) {
      el.addEventListener('click', function () {
        var d = el.getAttribute('data-ir').split(':');
        abrir(parseInt(d[0], 10), parseInt(d[1], 10));
      });
    });
  }
  var temporizador = null;
  document.getElementById('obsBuscar').addEventListener('input', function (e) {
    cargarDatos();
    clearTimeout(temporizador);
    var v = e.target.value;
    temporizador = setTimeout(function () { if (cargado) buscar(v); }, 250);
  });
})();
