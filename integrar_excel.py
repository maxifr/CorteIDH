#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
integrar_excel.py
-----------------
Lee una hoja del Excel de jurisprudencia (por ejemplo "PER" o "ARG") y la integra
en portal_datos.js:

  * Si un caso del Excel ya existe en el portal, ACTUALIZA esa ficha con los datos
    del Excel (conserva id, citas, cuadernillos y puntos resolutivos oficiales).
  * Si no existe, lo AGREGA como ficha nueva (PER_1, PER_2, ...).
  * Si el Excel trae el mismo caso dos veces, deja la fila más completa.
  * Recalcula los contadores (stats) y escribe un informe con todo lo que hizo.

Nunca copia la columna "Anotaciones agus" (notas personales).

Uso (desde la carpeta donde estén los archivos):

    python integrar_excel.py --excel Corte_interamericana_BDD_ARG-PER_vers_4.xlsx ^
        --hoja PER --pais Perú --prefijo PER_ ^
        --portal portal_datos.js --salida portal_datos_NUEVO.js --informe informe_PER.txt

Se puede volver a ejecutar con un Excel más nuevo: reconoce las fichas que ya
integró y las actualiza en vez de duplicarlas.
Requiere: Python 3 y openpyxl  (pip install openpyxl)
"""
import argparse
import difflib
import json
import re
import sys
import unicodedata

import openpyxl

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
         "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
MESES_TXT = {v: k for k, v in MESES.items() if k != "setiembre"}
CABECERA_JS = "// Datos oficiales generados automáticamente para el Portal de Jurisprudencia Corte IDH\n"


# ----------------------------------------------------------------- utilidades de texto
def sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def limpiar_linea(s):
    s = str(s).replace("\xa0", " ").strip()
    s = re.sub(r"^[\s\.\-–—_•·*]+", "", s)      # viñetas escritas a mano: ".", "-", "_"
    s = re.sub(r"[\s\.;,]+$", "", s)
    return re.sub(r"\s+", " ", s)


def lineas(celda):
    if celda is None:
        return []
    return [l for l in (limpiar_linea(x) for x in str(celda).split("\n")) if l]


def texto(celda):
    return "" if celda is None else str(celda).replace("\xa0", " ").strip()


def quitar_duplicado_interno(s):
    """Algunas celdas repiten el mismo texto dos veces seguidas."""
    s = s.strip()
    if len(s) > 80:
        cabeza = s[:40]
        i = s.find(cabeza, 40)
        if i > 0:
            return s[:i].strip()
    return s


# ----------------------------------------------------------------- fechas y tipos
def parsear_fecha(t):
    """Devuelve (dia, mes, anio) con None donde no se pueda."""
    t = (t or "").lower()
    m = re.search(r"(\d{1,2})\s+de\s+([a-záéíóúñ]+)\s+de\s+(\d{4})", t)
    if m and m.group(2) in MESES:
        return int(m.group(1)), MESES[m.group(2)], int(m.group(3))
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", t)
    if m:
        return None, None, int(m.group(1))
    return None, None, None


def fecha_en_texto(d):
    dia, mes, anio = d
    if dia and mes and anio:
        return f"{dia} de {MESES_TXT[mes]} de {anio}"
    return None


def tipo_procesal(*textos):
    t = sin_acentos(" ".join(x for x in textos if x)).lower()
    if "interpretac" in t:
        return "Interpretación"
    if "cumplimiento" in t:
        return "Cumplimiento"
    exc, fondo, rep = "excepcion" in t, "fondo" in t, "reparac" in t
    if exc and (fondo or rep):
        return "Excepciones Preliminares, Fondo y Reparaciones"
    if fondo and rep:
        return "Fondo y Reparaciones"
    if fondo:
        return "Fondo"
    if rep:
        return "Reparaciones y Costas"
    if exc:
        return "Excepciones Preliminares"
    if "competencia" in t:
        return "Competencia"
    return None


# ----------------------------------------------------------------- nombres
PALABRAS_TIPO = re.compile(r"excepci|fondo|reparac|interpret|competen|cumplim|costas|sentencia|rectific|solicitud", re.I)


def clave_nombre(s):
    s = sin_acentos(str(s)).lower().replace("*", "")
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[“”\"'«»]", " ", s)
    s = re.sub(r"\b(vs?\.?|contra)\s*peru\b", " ", s)
    s = re.sub(r"^\s*(en\s+)?(el\s+)?caso\s+(del?\s+(los|las|la|el)\s+|del\s+|de\s+)?", "", s)
    s = re.sub(r"\b(y otros?|y otras?|y familiares|y familia|e hija)\b", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [t for t in s.split() if t not in {"de", "del", "la", "los", "las", "el", "en", "y"}]
    return " ".join(toks)


def mismo_caso(a, b):
    if not a or not b:
        return False
    if a == b:
        return True
    corto, largo = sorted((a, b), key=len)
    if len(corto) >= 8 and largo.startswith(corto):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.88


def titulo_caso(nombre, pais):
    """'Neira Alegría y otros vs. Perú (Reparaciones)' -> 'Caso Neira Alegría y otros Vs. Perú'"""
    n = texto(nombre).replace("*", "")
    # quita paréntesis que solo describen el tipo de sentencia; conserva los demás
    n = re.sub(r"\(([^)]*)\)", lambda m: "" if PALABRAS_TIPO.search(m.group(1)) else m.group(0), n)
    n = re.sub(r"\s+", " ", n).strip(" ,.")
    n = re.sub(r"(?i)\s+vs?\.?\s+per[uú]\b\.?", "", n)
    n = re.sub(r"(?i)^(en el\s+)?caso\s+", "", n).strip(" ,")
    if n.endswith(".") and not re.search(r"\b[A-ZÁÉÍÓÚ]\.$", n):
        n = n[:-1]
    n = re.sub(r"^rabajadores\b", "Trabajadores", n)
    return f"Caso {n} Vs. {pais}", n


# ----------------------------------------------------------------- campos de la ficha
def parsear_articulos(celda):
    """Lee la columna de artículos; los subtítulos (p. ej. 'No declarados violados') se
    anteponen a los artículos que siguen, para no perder esa información."""
    out, etiqueta, pendiente = [], "", None
    for l in lineas(celda):
        es_art = re.match(r"(?i)^(arts?\.?|art[ií]culos?)\s*\d", l) or l.lower().startswith("en relaci")
        if not es_art and len(l) <= 90:
            if pendiente:
                out.append(pendiente)
            pendiente = None
            if re.match(r"(?i)^convenci[oó]n americana", l):
                etiqueta = ""
            else:
                etiqueta = l
                pendiente = l
            continue
        pendiente = None
        out.append(f"{etiqueta}: {l}" if etiqueta else l)
    if pendiente:
        out.append(pendiente)
    return out


def parsear_derechos(celda):
    out = []
    for l in lineas(celda):
        if re.match(r"(?i)^respecto\s+(de|a)\b", l):       # subtítulos
            continue
        out.append(l)
    return out


def hechos_limpios(t):
    t = re.sub(r"^\s*Hechos\s*:\s*", "", texto(t))
    return t.strip()


def hechos_sospechosos(t):
    """Texto vacío, muy corto o que parece una lista de nombres (jueces) en vez de hechos."""
    if len(t) < 100:
        return True
    if re.match(r"(?i)^\s*corte idh\.", t) and re.search(r"Serie C No\.", t):   # cita bibliográfica pegada en vez de los hechos
        return True
    palabras = re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]+", t)
    if len(t) < 250 and palabras and sum(p[0].isupper() for p in palabras) / len(palabras) > 0.6:
        return True
    return False


def nota_publica(t):
    """'Observaciones' mezcla comentarios de trabajo ('Corregido') con notas jurisprudenciales reales."""
    t = (t or "").strip()
    return "" if t.lower().strip(" .") in {"corregido", "ok", "revisar", "revisado", "listo"} else t


def sin_dup_ci(items):
    visto, out = set(), []
    for i in items:
        k = sin_acentos(i).lower()
        if k not in visto:
            visto.add(k)
            out.append(i)
    return out


# ----------------------------------------------------------------- lectura del Excel
def leer_hoja(ruta, hoja, pais):
    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb[hoja]
    filas, avisos = [], []
    for r in ws.iter_rows(min_row=2):
        v = [c.value for c in r] + [None] * 12
        if not texto(v[1]):
            continue
        idx = int(v[0]) if str(v[0]).strip().isdigit() else None
        nombre, f_txt, t_txt = texto(v[1]), texto(v[2]), texto(v[3])
        # columnas Fecha y Tipo intercambiadas
        if parsear_fecha(f_txt)[2] is None and parsear_fecha(t_txt)[2] is not None:
            f_txt, t_txt = t_txt, f_txt
            avisos.append(f"ID {idx}: la fecha y el tipo de fallo estaban intercambiados en el Excel (corregido).")
        d = parsear_fecha(f_txt)
        titulo, core = titulo_caso(nombre, pais)
        reps = lineas(v[8])
        prec = lineas(v[7])
        # precedentes <-> reparaciones intercambiados (listas de 'Artículo 67' vs 'X vs. Y')
        if prec and reps and all(re.match(r"(?i)^art", p) for p in prec) and any(" vs" in x.lower() for x in reps) \
                and not any(re.match(r"(?i)^art", x) for x in reps):
            prec, reps = reps, prec
            avisos.append(f"ID {idx}: 'Precedentes' y 'Reparaciones' parecían intercambiados en el Excel (corregido).")
        h = hechos_limpios(v[4])
        procesal = tipo_procesal(f_txt, nombre)
        # fila sin etiqueta de tipo en la fecha: se mira cómo empieza la descripción
        if procesal is None and re.search(r"(?i)^\s*interpretaci[oó]n|interpretaci[oó]n de (la )?sentencia|rectificaci[oó]n de error", t_txt):
            procesal = "Interpretación"
        fila = dict(
            id_excel=idx, nombre=nombre, titulo=titulo, core=core, clave=clave_nombre(nombre), fecha=d,
            fecha_txt=fecha_en_texto(d), procesal=procesal,
            descripcion=quitar_duplicado_interno(t_txt),
            hechos=h, hechos_ok=not hechos_sospechosos(h),
            derechos=parsear_derechos(v[5]), articulos=parsear_articulos(v[6]),
            precedentes=prec, reparaciones=reps, claves=lineas(v[9]), nota=texto(v[10]),
        )
        fila["tamano"] = sum(len(str(fila[k])) for k in ("hechos", "derechos", "articulos", "precedentes",
                                                         "reparaciones", "claves", "descripcion"))
        filas.append(fila)
    return filas, avisos


def quitar_repetidos(filas):
    """Mismo caso + misma fecha completa => se queda la fila más completa."""
    mejor, descartadas = {}, []
    for f in filas:
        dia, mes, anio = f["fecha"]
        if not (dia and mes and anio):
            mejor[("sin-fecha", f["id_excel"])] = f
            continue
        k = (f["clave"], f["fecha"])
        previo = mejor.get(k)
        if previo is None:
            mejor[k] = f
        elif f["tamano"] > previo["tamano"]:
            descartadas.append((previo, f))
            mejor[k] = f
        else:
            descartadas.append((f, previo))
    conservar = set(id(x) for x in mejor.values())
    return [f for f in filas if id(f) in conservar], descartadas


# ----------------------------------------------------------------- emparejar con el portal
def es_interpretacion_viejo(o):
    """El portal etiqueta mal algunas interpretaciones: se detectan por el texto resolutivo."""
    dec = (o.get("decision") or "")[:500]
    res = (o.get("resumen") or "")[:300]
    pat = r"(demanda|solicitud(es)?)\s+de\s+interpretaci[oó]n|interpretaci[oó]n\s+de\s+(la\s+)?sentencia|DEMANDA DE INTERPRETACI"
    if re.search(pat, dec, re.I) or re.search(pat, res, re.I):
        return True
    if dec or res:
        return False
    return tipo_procesal((o.get("tipo_fallo") or "").split(":")[0]) == "Interpretación"


def datos_viejo(o):
    d = parsear_fecha(o.get("fecha") or "")
    if d[2] is None and o.get("anio"):
        d = (None, None, int(o["anio"]))
    tipo = tipo_procesal((o.get("tipo_fallo") or "").split(":")[0])
    return d, tipo


def puntuar(n, o, rank_n, rank_o, mismo_tam):
    s = 0
    if o.get("fuente_excel") and o.get("id_excel") == n["id_excel"]:
        s += 200
    dn, (do, to) = n["fecha"], datos_viejo(o)
    if all(dn) and all(do):
        s += 100 if dn == do else -20
    if dn[2] and do[2]:
        s += 30 if dn[2] == do[2] else -40
    if (n["procesal"] == "Interpretación") == es_interpretacion_viejo(o):
        s += 40
        if n["procesal"] and n["procesal"] == to:
            s += 10
    else:
        s -= 200          # una interpretación nunca se empareja con una sentencia principal
    if mismo_tam and rank_n == rank_o:
        s += 25
    if n["procesal"] == "Interpretación":
        s += (o.get("numero") or 0) / 100000.0   # desempate: la interpretación es la de número más alto
    return s


def emparejar(nuevas, viejos):
    pares = []
    for n in nuevas:
        cands = [o for o in viejos if mismo_caso(n["clave"], clave_nombre(o.get("caso", "")))]
        hermanas = [m for m in nuevas if mismo_caso(n["clave"], m["clave"])]
        orden_n = sorted(hermanas, key=lambda m: (m["fecha"][2] or 9999, m["fecha"][1] or 13, m["fecha"][0] or 32, m["id_excel"] or 0))
        orden_o = sorted(cands, key=lambda o: o.get("numero") or 0)
        for o in cands:
            s = puntuar(n, o, orden_n.index(n), orden_o.index(o), len(orden_n) == len(orden_o))
            pares.append((s, n, o, len(orden_n) == 1 and len(orden_o) == 1))
    pares.sort(key=lambda p: -p[0])
    usados_n, usados_o, res = set(), set(), {}
    for s, n, o, unico in pares:
        if id(n) in usados_n or id(o) in usados_o:
            continue
        if s >= 10 or (unico and s > -100):
            res[id(n)] = (o, s)
            usados_n.add(id(n))
            usados_o.add(id(o))
    # relevo: si en un mismo caso queda UNA fila sin pareja y UNA ficha vieja compatible, se emparejan
    # (el portal a veces tiene la fecha equivocada y por eso no coincidía)
    for n in nuevas:
        if id(n) in usados_n:
            continue
        flag = n["procesal"] == "Interpretación"
        cands = [o for o in viejos if id(o) not in usados_o and mismo_caso(n["clave"], clave_nombre(o.get("caso", "")))
                 and es_interpretacion_viejo(o) == flag]
        otras = [m for m in nuevas if id(m) not in usados_n and mismo_caso(n["clave"], m["clave"])
                 and (m["procesal"] == "Interpretación") == flag]
        if len(cands) == 1 and len(otras) == 1:
            res[id(n)] = (cands[0], 1)
            usados_n.add(id(n))
            usados_o.add(id(cands[0]))
    return res


# ----------------------------------------------------------------- construir la ficha
def url_oficial(o):
    if o.get("tipo_serie") == "C" and o.get("numero"):
        return f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{o['numero']}_esp.pdf"
    return o.get("archivo_pdf") or ""


def construir(n, viejo, pais, prefijo, avisos):
    f = dict(viejo) if viejo else {}
    if not viejo:
        f.update(id=f"{prefijo}{n['id_excel']}", serie=f"Serie C ({pais})", numero=n["id_excel"], tipo_serie="C",
                 nombrado=False, total_citas=0, cant_cuadernillos=0, cuadernillos=[], paginas=None,
                 archivo_pdf="https://www.corteidh.or.cr/casos_sentencias.cfm")
    anio = n["fecha"][2] or f.get("anio")
    procesal = n["procesal"] or (tipo_procesal((f.get("tipo_fallo") or "").split(":")[0]) if viejo else None) or "Sentencia"
    desc = n["descripcion"]
    if n["hechos_ok"]:
        hechos = n["hechos"]
    else:
        hechos = f.get("hechos") or f.get("resumen") or ""
        avisos.append(f"ID {n['id_excel']} ({n['titulo']}): el texto de 'Hechos' del Excel está vacío, es muy corto o parece "
                      f"una lista de nombres; " + ("se conservaron los hechos oficiales que ya tenía el portal." if hechos else "queda sin hechos."))
    derechos = [d for d in n["derechos"] if not re.match(r"(?i)^no se (declar|establec)", d)]
    materias = sin_dup_ci(list(f.get("materias") or []) + derechos + n["claves"])[:12]
    f.update(
        caso=n["titulo"], core_name=n["core"], pais=pais, anio=anio,
        fecha=n["fecha_txt"] or f.get("fecha"),
        tipo_fallo=f"{procesal}: {desc}" if desc else procesal,
        hechos=hechos, resumen=hechos,
        decision=f.get("decision") if viejo and f.get("decision") else "; ".join(n["reparaciones"]),
        materias=materias, materia_principal=f.get("materia_principal") or (derechos[0] if derechos else "General"),
        derechos_vulnerados=n["derechos"], articulos_cadh=n["articulos"],
        precedentes_citados=n["precedentes"], reparaciones_ordenadas=n["reparaciones"],
        palabras_clave=n["claves"], nota_jurisprudencial=nota_publica(n["nota"]),
        fuente_excel=True, id_excel=n["id_excel"],
    )
    f["archivo_pdf"] = url_oficial(f) if viejo else f["archivo_pdf"]
    return f


# ----------------------------------------------------------------- portal_datos.js
def leer_portal(ruta):
    src = open(ruta, encoding="utf-8").read()
    i = src.index("window.PORTAL_DATA")
    cuerpo = src[src.index("=", i) + 1:]
    cuerpo = "\n".join(l for l in cuerpo.splitlines() if not l.strip().startswith("//"))
    return json.loads(cuerpo.strip().rstrip(";").strip())


def recalcular_stats(d):
    s, fallos = d["stats"], d["fallos"]
    s["total_fallos"] = len(fallos)
    s["total_serie_c"] = sum(f.get("tipo_serie") == "C" for f in fallos)
    s["total_serie_a"] = sum(f.get("tipo_serie") == "A" for f in fallos)
    nomb = sum(bool(f.get("nombrado")) for f in fallos)
    s["nombrados_en_cuadernillos"] = nomb
    s["no_nombrados"] = len(fallos) - nomb
    s["porcentaje_cobertura"] = round(1000 * nomb / len(fallos)) / 10
    por_pais = {}
    for f in fallos:
        por_pais[f["pais"]] = por_pais.get(f["pais"], 0) + 1
    s["distribucion_paises"] = [{"pais": p, "total": t} for p, t in sorted(por_pais.items(), key=lambda x: (-x[1], x[0]))]
    dec = {"1980s": 0, "1990s": 0, "2000s": 0, "2010s": 0, "2020s": 0}
    for f in fallos:
        if f.get("anio"):
            k = f"{int(f['anio']) // 10 * 10}s"
            if k in dec:
                dec[k] += 1
    s["distribucion_decadas"] = dec
    por_id = {f["id"]: f for f in fallos}
    s["top_citados"] = [por_id.get(t["id"], t) for t in s.get("top_citados", [])]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--excel", required=True)
    ap.add_argument("--hoja", default="PER")
    ap.add_argument("--pais", default="Perú", help="como figura en portal_datos.js (con tilde)")
    ap.add_argument("--prefijo", default="PER_")
    ap.add_argument("--portal", default="portal_datos.js")
    ap.add_argument("--salida", default="portal_datos_NUEVO.js")
    ap.add_argument("--informe", default="informe_integracion.txt")
    a = ap.parse_args()

    datos = leer_portal(a.portal)
    nuevas, avisos = leer_hoja(a.excel, a.hoja, a.pais)
    total_excel = len(nuevas)
    nuevas, repetidas = quitar_repetidos(nuevas)

    viejos = [f for f in datos["fallos"] if f.get("pais") == a.pais]
    pares = emparejar(nuevas, viejos)

    reemplazo, agregadas, log = {}, [], []
    for n in nuevas:
        if id(n) in pares:
            o, s = pares[id(n)]
            reemplazo[o["id"]] = construir(n, o, a.pais, a.prefijo, avisos)
            log.append(f"  Excel ID {n['id_excel']:>3} | {n['titulo'][:48]:<48} | {n['fecha_txt'] or '(sin fecha)':<24} -> {o['id']:<7} (puntaje {s})")
        else:
            agregadas.append(construir(n, None, a.pais, a.prefijo, avisos))
            log.append(f"  Excel ID {n['id_excel']:>3} | {n['titulo'][:48]:<48} | {n['fecha_txt'] or '(sin fecha)':<24} -> FICHA NUEVA {a.prefijo}{n['id_excel']}")

    fallos = [reemplazo.get(f["id"], f) for f in datos["fallos"]]
    fallos += agregadas

    # limpieza general: "Hechos:" repetido al comienzo (se ve duplicado en la tarjeta)
    for f in fallos:
        if f.get("fuente_excel"):
            for k in ("hechos", "resumen"):
                if isinstance(f.get(k), str):
                    f[k] = re.sub(r"^\s*Hechos\s*:\s*", "", f[k])

    ids = [f["id"] for f in fallos]
    assert len(ids) == len(set(ids)), "IDs duplicados"
    datos["fallos"] = fallos
    recalcular_stats(datos)

    with open(a.salida, "w", encoding="utf-8") as fh:
        fh.write(CABECERA_JS + "window.PORTAL_DATA = " + json.dumps(datos, ensure_ascii=False, indent=2) + ";\n")

    quedan = [o for o in viejos if o["id"] not in reemplazo]
    with open(a.informe, "w", encoding="utf-8") as fh:
        w = lambda s="": fh.write(s + "\n")
        w(f"INFORME — hoja {a.hoja} ({a.pais})")
        w(f"Filas con caso en el Excel: {total_excel} | repetidas descartadas: {len(repetidas)} | procesadas: {len(nuevas)}")
        w(f"Fichas actualizadas: {len(reemplazo)} | fichas nuevas: {len(agregadas)} | fichas viejas sin tocar: {len(quedan)}")
        w(f"Total de fallos en el portal: {len(fallos)}")
        w("\nCOMO SE EMPAREJÓ CADA FILA (revisar los de puntaje bajo):")
        [w(l) for l in log]
        w("\nFILAS REPETIDAS EN EL EXCEL (se descartó la menos completa):")
        [w(f"  descartada ID {d['id_excel']} | se conservó ID {k['id_excel']} | {k['titulo']} | {k['fecha_txt']}") for d, k in repetidas]
        w("\nFICHAS VIEJAS DEL PORTAL SIN FILA EN EL EXCEL (quedaron como estaban):")
        [w(f"  {o['id']:<7} {o['caso'][:60]} | {o.get('fecha') or o.get('anio')}") for o in quedan]
        w("\nAVISOS SOBRE LOS DATOS DEL EXCEL:")
        [w("  " + x) for x in avisos]
    print(open(a.informe, encoding="utf-8").read().split("COMO SE EMPAREJÓ")[0])
    print(f"Listo: {a.salida}  |  informe: {a.informe}")


if __name__ == "__main__":
    sys.exit(main())
