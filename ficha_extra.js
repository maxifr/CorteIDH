// Apartado "Fundamentos jurídicos" para el modal de cada fallo.
// Muestra: artículos de la CADH, precedentes citados, reparaciones ordenadas y palabras clave
// (solo para los fallos que tienen esos datos, por ejemplo los ARG_...).
(function () {
  function limpiarLista(arr) {
    return (arr || []).map(s => String(s).trim()).filter(Boolean);
  }

  // Los precedentes vienen pegados en un solo texto: "Caso A. .Caso B. .Caso C"
  function separarPrecedentes(arr) {
    const out = [];
    limpiarLista(arr).forEach(txt => {
      txt.replace(/\n/g, ' ').split(/\.\s+\.(?=\S)|\s+\.(?=[A-ZÁÉÍÓÚÑ"“])/).forEach(p => {
        p = p.replace(/^[<.\s]+/, '').replace(/[.\s]+$/, '').trim();
        if (p.length > 2 && !out.includes(p)) out.push(p);
      });
    });
    return out;
  }

  function chip(texto, clase) {
    const s = document.createElement('span');
    s.className = clase;
    s.textContent = texto;
    return s;
  }

  function titulo(texto) {
    const h = document.createElement('div');
    h.className = 'text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-1.5';
    h.textContent = texto;
    return h;
  }

  function construir(f) {
    const articulos = limpiarLista(f.articulos_cadh)
      .filter(a => !/^c?o?\s*\]?nvención Americana$/i.test(a));
    const precedentes = separarPrecedentes(f.precedentes_citados);
    const reparaciones = limpiarLista(f.reparaciones_ordenadas);
    const claves = limpiarLista(f.palabras_clave);
    if (!articulos.length && !precedentes.length && !reparaciones.length && !claves.length) return null;

    const box = document.createElement('div');
    box.id = 'fichaExtra';
    box.className = 'space-y-3 bg-slate-50 p-4 rounded-xl border border-slate-200';

    const h = document.createElement('h4');
    h.className = 'text-xs font-bold text-slate-400 uppercase tracking-wider';
    h.textContent = 'Fundamentos jurídicos';
    box.appendChild(h);

    if (articulos.length) {
      const d = document.createElement('div');
      d.appendChild(titulo('Artículos de la Convención invocados'));
      const w = document.createElement('div');
      w.className = 'flex flex-wrap gap-1.5';
      articulos.forEach(a => w.appendChild(chip(a, 'bg-amber-50 text-amber-900 border border-amber-200 text-xs px-2.5 py-1 rounded-md font-medium')));
      d.appendChild(w);
      box.appendChild(d);
    }

    if (precedentes.length) {
      const d = document.createElement('div');
      d.appendChild(titulo('Precedentes citados'));
      const ul = document.createElement('ul');
      ul.className = 'list-disc pl-5 space-y-0.5 text-xs text-slate-700';
      precedentes.forEach(p => { const li = document.createElement('li'); li.textContent = p; ul.appendChild(li); });
      d.appendChild(ul);
      box.appendChild(d);
    }

    if (reparaciones.length) {
      const det = document.createElement('details');
      det.className = 'text-xs';
      const sum = document.createElement('summary');
      sum.className = 'cursor-pointer text-[11px] font-bold text-slate-500 uppercase tracking-wider';
      sum.textContent = `Reparaciones ordenadas (${reparaciones.length})`;
      det.appendChild(sum);
      const ul = document.createElement('ul');
      ul.className = 'list-disc pl-5 space-y-0.5 mt-1.5 text-slate-700';
      reparaciones.forEach(r => { const li = document.createElement('li'); li.textContent = r; ul.appendChild(li); });
      det.appendChild(ul);
      box.appendChild(det);
    }

    if (claves.length) {
      const w = document.createElement('div');
      w.className = 'flex flex-wrap gap-1.5 pt-1';
      claves.forEach(c => w.appendChild(chip('-' + c.replace(/[;.]+$/, ''), 'text-[11px] text-slate-500 bg-white border border-slate-200 px-2 py-0.5 rounded-full')));
      box.appendChild(w);
    }
    return box;
  }

  const original = window.openModal;
  window.openModal = function (falloId) {
    original(falloId);
    const previo = document.getElementById('fichaExtra');
    if (previo) previo.remove();
    const f = (window.PORTAL_DATA.fallos || []).find(x => x.id === falloId);
    const mat = document.getElementById('modalMaterias');
    if (!f || !mat) return;
    const box = construir(f);
    if (box) mat.parentElement.insertAdjacentElement('afterend', box);
  };
  window.__fichaExtraParse = separarPrecedentes; // solo para pruebas
})();
