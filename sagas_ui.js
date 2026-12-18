/* =====================================================================
   sagas_ui.js  —  SAGAS jurisprudenciales para el portal
   Requiere: sagas.js (datos) cargado antes. Se carga DESPUÉS del script
   principal de index.html y de ficha_extra.js.

   Una "saga" es un caso con varias sentencias (fondo, interpretación,
   reparaciones, cumplimiento). Este archivo hace cuatro cosas:
     1. Agrega la pestaña "Sagas".
     2. Agrega un bloque "Saga" dentro de la ficha (modal) de cada fallo.
     3. Agrega una etiqueta "Saga · N sentencias" en las tarjetas del explorador.
     4. Conecta todo: desde la etiqueta o la ficha se salta a la pestaña.
   ===================================================================== */
(function () {
  'use strict';
  var SAGAS = window.SAGAS || [];
  if (!SAGAS.length) { console.warn('[sagas] no hay datos (¿falta sagas.js?)'); return; }

  // ---------- utilidades ----------
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function norm(s) {
    return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  }
  function fallosPortal() { return (window.PORTAL_DATA && window.PORTAL_DATA.fallos) || []; }

  // Índice: id de fallo -> saga (solo se cuentan sentencias que existen en el portal)
  var existentes = {};
  fallosPortal().forEach(function (f) { existentes[f.id] = true; });
  var sagaDe = {};
  SAGAS.forEach(function (s) {
    s.fallos = s.fallos.filter(function (f) { return existentes[f.id]; });
    s.fallos.forEach(function (f) { sagaDe[f.id] = s; });
  });

  var COLOR = {
    'Interpretación': 'bg-violet-500', 'Fondo': 'bg-blue-600', 'Fondo y reparaciones': 'bg-blue-600',
    'Excepciones, fondo y reparaciones': 'bg-blue-600', 'Reparaciones': 'bg-emerald-600',
    'Cumplimiento': 'bg-amber-500', 'Excepciones preliminares': 'bg-slate-400', 'Competencia': 'bg-slate-400'
  };

  // ---------- línea de tiempo de sentencias ----------
  // Cada paso es un botón; al hacer clic se abre la ficha de esa sentencia.
  function lineaDeTiempo(saga, idActual) {
    var html = '<ol class="flex flex-wrap items-stretch gap-2">';
    saga.fallos.forEach(function (f, i) {
      var actual = f.id === idActual;
      html += '<li class="flex items-center gap-2">' +
        '<button type="button" data-saga-fallo="' + esc(f.id) + '" ' +
        'class="flex items-center gap-2 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition-colors ' +
        (actual ? 'bg-blue-600 text-white border-blue-600' : 'bg-white text-slate-700 border-slate-200 hover:border-blue-400 hover:bg-blue-50') + '">' +
        '<span class="w-2 h-2 rounded-full ' + (actual ? 'bg-white' : (COLOR[f.tipo] || 'bg-slate-400')) + '"></span>' +
        esc(f.tipo) + (f.anio ? ' · ' + esc(f.anio) : '') + '</button>' +
        (i < saga.fallos.length - 1 ? '<span class="text-slate-300">→</span>' : '') + '</li>';
    });
    return html + '</ol>';
  }

  function chips(lista, clase) {
    return lista.map(function (a) {
      return '<span class="' + clase + '">' + esc(a) + '</span>';
    }).join('');
  }
  var CHIP_APORTE = 'bg-amber-50 text-amber-900 border border-amber-200 text-[11px] px-2 py-0.5 rounded-md font-medium';

  // ---------- 1) PESTAÑA "SAGAS" ----------
  var estado = { pais: 'todos', soloDestacadas: false, q: '' };

  function agregarPestana(id, etiqueta, svgPath) {
    var nav = document.querySelector('nav.flex');
    var main = document.querySelector('main');
    if (!nav || !main) return null;
    nav.classList.add('overflow-x-auto');
    var btn = document.createElement('button');
    btn.id = 'btn-' + id;
    btn.className = 'tab-btn py-3 px-2 border-b-2 border-transparent font-medium text-slate-400 hover:text-white transition-colors flex items-center gap-2 whitespace-nowrap';
    btn.setAttribute('onclick', "switchTab('" + id + "')");
    btn.innerHTML = '<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="' + svgPath + '"></path></svg>' + etiqueta;
    nav.appendChild(btn);
    var sec = document.createElement('section');
    sec.id = id;
    sec.className = 'tab-content hidden space-y-6';
    main.appendChild(sec);
    return sec;
  }

  var seccion = agregarPestana('tab-sagas', 'Sagas',
    'M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1');
  if (!seccion) { console.warn('[sagas] no se encontró la barra de pestañas'); return; }

  seccion.innerHTML =
    '<div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">' +
      '<div><h2 class="text-lg font-bold text-slate-900">Sagas jurisprudenciales</h2>' +
      '<p class="text-sm text-slate-600 mt-1">Casos que dieron lugar a varias sentencias de la Corte IDH (excepciones, fondo, interpretación, reparaciones, cumplimiento), ordenados por tema. Hacé clic en cada paso para abrir la ficha de esa sentencia.</p></div>' +
      '<div class="flex flex-wrap items-center gap-3">' +
        '<div id="sagasPais" class="inline-flex rounded-lg border border-slate-200 overflow-hidden text-xs font-semibold"></div>' +
        '<label class="flex items-center gap-1.5 text-xs text-slate-700 cursor-pointer"><input id="sagasDest" type="checkbox" class="rounded"> Solo destacadas ★</label>' +
        '<input id="sagasBuscar" type="search" placeholder="Buscar saga o aporte (ej: tortura, amnistía)…" class="flex-1 min-w-[220px] px-3 py-2 text-sm rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500">' +
      '</div>' +
      '<p id="sagasResumen" class="text-xs text-slate-500"></p>' +
    '</div>' +
    '<div id="sagasLista" class="space-y-8"></div>';

  function tarjetaSaga(s) {
    var n = s.fallos.length;
    return '<article id="saga-' + esc(s.id) + '" class="bg-white rounded-2xl border border-slate-200 p-5 space-y-3 shadow-xs">' +
      '<div class="flex items-start justify-between gap-3">' +
        '<h4 class="font-bold text-slate-900 text-sm leading-snug">' + (s.destacada ? '<span title="Causa destacada" class="text-amber-500">★</span> ' : '') + esc(s.caso) + '</h4>' +
        '<span class="shrink-0 bg-slate-100 text-slate-600 text-[10px] font-semibold px-2 py-0.5 rounded-full border border-slate-200">' + n + (n === 1 ? ' sentencia' : ' sentencias') + '</span>' +
      '</div>' +
      (s.aportes.length ? '<div><div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1">Aportes</div><div class="flex flex-wrap gap-1.5">' + chips(s.aportes, CHIP_APORTE) + '</div></div>' : '') +
      (s.valoracion ? '<p class="text-xs text-slate-600 italic">' + esc(s.valoracion) + '</p>' : '') +
      (s.importancia ? '<p class="text-xs text-slate-700">' + esc(s.importancia) + '</p>' : '') +
      (n ? '<div><div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1">Sentencias</div>' + lineaDeTiempo(s, null) + '</div>'
         : '<p class="text-xs text-slate-400 italic">Todavía no hay sentencias de este caso cargadas en el portal.</p>') +
      '</article>';
  }

  function renderSagas() {
    var q = norm(estado.q.trim());
    var paises = ['Perú', 'Argentina'].filter(function (p) { return estado.pais === 'todos' || estado.pais === p; });

    // botones de país
    var cont = document.getElementById('sagasPais');
    cont.innerHTML = ['todos', 'Perú', 'Argentina'].map(function (p) {
      var on = estado.pais === p;
      return '<button type="button" data-sagas-pais="' + p + '" class="px-3 py-1.5 ' + (on ? 'bg-blue-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-50') + '">' + (p === 'todos' ? 'Todos' : p) + '</button>';
    }).join('');

    var html = '', totalS = 0, totalF = 0;
    paises.forEach(function (pais) {
      var delPais = SAGAS.filter(function (s) {
        if (s.pais !== pais) return false;
        if (estado.soloDestacadas && !s.destacada) return false;
        if (q && norm(s.caso + ' ' + s.aportes.join(' ') + ' ' + s.nivel_titulo).indexOf(q) < 0) return false;
        return true;
      });
      if (!delPais.length) return;
      html += '<div class="space-y-5"><h3 class="text-base font-bold text-slate-900 border-b border-slate-200 pb-1">' + pais + '</h3>';
      var niveles = [];
      delPais.forEach(function (s) { if (niveles.indexOf(s.nivel) < 0) niveles.push(s.nivel); });
      niveles.forEach(function (nv) {
        var grupo = delPais.filter(function (s) { return s.nivel === nv; });
        html += '<div class="space-y-3"><h4 class="text-xs font-bold text-slate-500 uppercase tracking-wider">Nivel ' + nv + ' · ' + esc(grupo[0].nivel_titulo) + '</h4>' +
          '<div class="grid grid-cols-1 lg:grid-cols-2 gap-4">' + grupo.map(tarjetaSaga).join('') + '</div></div>';
        totalS += grupo.length;
        grupo.forEach(function (s) { totalF += s.fallos.length; });
      });
      html += '</div>';
    });
    document.getElementById('sagasLista').innerHTML = html ||
      '<div class="text-center text-slate-400 py-12 text-sm">No hay sagas que coincidan con la búsqueda.</div>';
    document.getElementById('sagasResumen').textContent = totalS + ' sagas · ' + totalF + ' sentencias';
  }

  // eventos de la pestaña
  seccion.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sagas-pais]');
    if (b) { estado.pais = b.getAttribute('data-sagas-pais'); renderSagas(); }
  });
  document.getElementById('sagasDest').addEventListener('change', function (e) { estado.soloDestacadas = e.target.checked; renderSagas(); });
  document.getElementById('sagasBuscar').addEventListener('input', function (e) { estado.q = e.target.value; renderSagas(); });

  // Cualquier botón con data-saga-fallo (pestaña o ficha) abre esa sentencia
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-saga-fallo]');
    if (!b) return;
    window.openModal(b.getAttribute('data-saga-fallo'));
    var modal = document.getElementById('falloModal');
    if (modal) { modal.scrollTop = 0; var inner = modal.querySelector('.overflow-y-auto'); if (inner) inner.scrollTop = 0; }
  });

  // Saltar a una saga desde la ficha o desde una tarjeta
  window.abrirSaga = function (id) {
    var s = SAGAS.filter(function (x) { return x.id === id; })[0];
    if (!s) return;
    estado = { pais: s.pais, soloDestacadas: false, q: '' };
    document.getElementById('sagasDest').checked = false;
    document.getElementById('sagasBuscar').value = '';
    renderSagas();
    if (typeof window.closeModal === 'function') window.closeModal();
    window.switchTab('tab-sagas');
    var el = document.getElementById('saga-' + id);
    if (el) {
      el.style.scrollMarginTop = '180px';
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      el.classList.add('ring-2', 'ring-blue-500');
      setTimeout(function () { el.classList.remove('ring-2', 'ring-blue-500'); }, 2500);
    }
  };

  renderSagas();

  // ---------- 2) BLOQUE "SAGA" DENTRO DE LA FICHA ----------
  var openModalOriginal = window.openModal;
  window.openModal = function (falloId) {
    openModalOriginal.apply(this, arguments);
    var previo = document.getElementById('bloqueSaga');
    if (previo) previo.remove();
    var saga = sagaDe[falloId];
    var mat = document.getElementById('modalMaterias');
    if (!saga || !mat) return;
    var box = document.createElement('div');
    box.id = 'bloqueSaga';
    box.className = 'space-y-3 bg-blue-50/60 p-4 rounded-xl border border-blue-100';
    var n = saga.fallos.length;
    box.innerHTML =
      '<div class="flex items-start justify-between gap-3">' +
        '<div><h4 class="text-xs font-bold text-blue-700 uppercase tracking-wider">Saga jurisprudencial</h4>' +
        '<div class="text-sm font-semibold text-slate-900 mt-0.5">' + (saga.destacada ? '<span class="text-amber-500">★</span> ' : '') + esc(saga.caso) + '</div></div>' +
        '<button type="button" onclick="abrirSaga(\'' + esc(saga.id) + '\')" class="shrink-0 text-xs font-semibold text-blue-700 hover:underline">Ver en Sagas →</button>' +
      '</div>' +
      (saga.aportes.length ? '<div class="flex flex-wrap gap-1.5">' + chips(saga.aportes, CHIP_APORTE) + '</div>' : '') +
      (n > 1 ? '<div><div class="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">Las ' + n + ' sentencias de este caso</div>' + lineaDeTiempo(saga, falloId) + '</div>'
             : '<p class="text-xs text-slate-500">Este caso tiene una sola sentencia cargada en el portal.</p>');
    mat.parentElement.insertAdjacentElement('afterend', box);
  };

  // ---------- 3) ETIQUETA "SAGA" EN LAS TARJETAS DEL EXPLORADOR ----------
  function marcarTarjetas() {
    document.querySelectorAll('#gridContainer h3[onclick^="openModal("]').forEach(function (h) {
      var m = h.getAttribute('onclick').match(/openModal\('([^']+)'/);
      var saga = m && sagaDe[m[1]];
      if (!saga || h.parentElement.querySelector('.saga-badge')) return;
      var n = saga.fallos.length;
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'saga-badge mb-2 inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100';
      b.textContent = (saga.destacada ? '★ ' : '') + 'Saga · ' + n + (n === 1 ? ' sentencia' : ' sentencias');
      b.addEventListener('click', function () { window.abrirSaga(saga.id); });
      h.insertAdjacentElement('afterend', b);
    });
  }
  if (typeof window.renderGridView === 'function') {
    var renderOriginal = window.renderGridView;
    window.renderGridView = function () { renderOriginal.apply(this, arguments); marcarTarjetas(); };
    marcarTarjetas();
  }
})();
