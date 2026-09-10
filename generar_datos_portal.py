import os
import sys
import json
import re

# Configuración UTF-8 en consola
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CIDH_DIR = os.path.join(BASE_DIR, "cidh")
FALLOS_DIR = os.path.join(BASE_DIR, "fallos")
CONTRASTE_JSON = os.path.join(BASE_DIR, "contraste_fallos.json")
CAT_CUAD_JSON = os.path.join(CIDH_DIR, "catalogo_cuadernillos.json")
TEXTOS_JS_DIR = os.path.join(BASE_DIR, "textos_js")
os.makedirs(TEXTOS_JS_DIR, exist_ok=True)

print("Generando datos para el portal web y lector formateado...")

with open(CONTRASTE_JSON, "r", encoding="utf-8") as f:
    contraste_data = json.load(f)

with open(CAT_CUAD_JSON, "r", encoding="utf-8") as f:
    cuad_data = json.load(f)

cuad_map = {c["num"]: c for c in cuad_data}

# Mapa de Países
COUNTRIES = [
    'Argentina', 'Barbados', 'Bolivia', 'Brasil', 'Chile', 'Colombia',
    'Costa Rica', 'Ecuador', 'El Salvador', 'Guatemala', 'Haití', 'Honduras',
    'Jamaica', 'México', 'Nicaragua', 'Panamá', 'Paraguay', 'Perú', 'República Dominicana',
    'Surinam', 'Trinidad y Tobago', 'Uruguay', 'Venezuela'
]

# Alias de países para detección infalible
COUNTRY_ALIASES = {
    'Suriname': 'Surinam',
    'Estados Unidos Mexicanos': 'México',
    'Haiti': 'Haití',
    'Republica Dominicana': 'República Dominicana',
    'Panama': 'Panamá',
    'Peru': 'Perú',
    'Mexico': 'México'
}

# Diccionario de materias temáticas según temas de cuadernillos y palabras clave
TOPIC_RULES = {
    "Debido Proceso y Justicia": ["debido proceso", "garantías judiciales", "protección judicial", "juez natural", "defensa", "recurso efectivo", "artículo 8", "artículo 25"],
    "Libertad Personal": ["libertad personal", "prisión preventiva", "detención arbitraria", "habeas corpus", "artículo 7"],
    "Integridad Personal y Tortura": ["integridad personal", "tortura", "tratos crueles", "tratos inhumanos", "artículo 5"],
    "Derechos de las Mujeres y Género": ["mujer", "género", "femicidio", "violencia sexual", "violencia contra la mujer", "maternidad", "belém do pará"],
    "Derechos de la Niñez": ["niño", "niña", "adolescente", "menor", "artículo 19"],
    "Pueblos Indígenas y Tribales": ["indígena", "tribal", "comunidad", "territorio ancestral", "consulta previa", "propiedad comunitaria"],
    "Libertad de Expresión": ["libertad de expresión", "libertad de pensamiento", "censura", "periodista", "acceso a la información", "artículo 13"],
    "Salud y DESCA": ["salud", "seguridad social", "educación", "medio ambiente", "trabajadores", "pensiones", "desca", "artículo 26"],
    "Desaparición Forzada": ["desaparición forzada", "desaparición de personas"],
    "Derechos Políticos": ["derechos políticos", "elecciones", "participación política", "artículo 23"],
    "Control de Convencionalidad": ["control de convencionalidad", "cosa juzgada internacional", "artículo 2"],
    "Justicia Transicional y Amnistías": ["amnistía", "justicia transicional", "crímenes de lesa humanidad", "deber de investigar"]
}

# Materias asociadas a cada cuadernillo
CUAD_MATERIA = {
    1: "Derecho a la Vida y Pena de Muerte",
    2: "Migración y Refugio",
    3: "Desplazamiento Forzado",
    4: "Derechos de las Mujeres y Género",
    5: "Derechos de la Niñez",
    6: "Desaparición Forzada",
    7: "Control de Convencionalidad",
    8: "Libertad Personal",
    9: "Personas Privadas de Libertad",
    10: "Integridad Personal y Tortura",
    11: "Pueblos Indígenas y Tribales",
    12: "Debido Proceso y Justicia",
    13: "Debido Proceso y Justicia",
    14: "Igualdad y No Discriminación",
    15: "Justicia Transicional y Amnistías",
    16: "Libertad de Expresión",
    17: "Derecho Internacional Humanitario",
    18: "Jurisprudencia El Salvador",
    19: "Derechos LGBTI+",
    20: "Derechos Políticos",
    21: "Derecho a la Vida y Pena de Muerte",
    22: "Salud y DESCA",
    23: "Corrupción y Derechos Humanos",
    24: "Jurisprudencia México",
    25: "Orden Público y Uso de la Fuerza",
    26: "Restricción y Suspensión de Derechos",
    27: "Jurisprudencia Panamá",
    28: "Salud y DESCA",
    29: "Jurisprudencia Honduras",
    30: "Defensores de Derechos Humanos",
    31: "Medidas Provisionales",
    32: "Reparaciones y Costas",
    33: "Excepciones Preliminares",
    34: "Jurisprudencia Guatemala",
    35: "Jurisprudencia Nicaragua",
    36: "Jurisprudencia Brasil",
    37: "Independencia Judicial",
    38: "Jurisprudencia Uruguay",
    39: "Jurisprudencia Bolivia",
    40: "Jurisprudencia Paraguay",
    41: "Jurisprudencia Costa Rica",
    42: "Personas con Discapacidad",
    43: "Medio Ambiente y Derechos Humanos"
}

def detect_country(f):
    if f.get("tipo_serie") == "A":
        return "Regional / Consultiva"
    
    caso = f.get("caso", "")
    for alias, formal in COUNTRY_ALIASES.items():
        if re.search(r'\b' + re.escape(alias) + r'\b', caso, re.IGNORECASE):
            return formal
            
    for c in COUNTRIES:
        if re.search(r'\b' + re.escape(c) + r'\b', caso, re.IGNORECASE):
            return c
            
    # Intentar con el texto del markdown
    md_file = f.get("archivo_md")
    if md_file:
        path = os.path.join(FALLOS_DIR, "serie_c", md_file)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                    header = fp.read(1500)
                    for alias, formal in COUNTRY_ALIASES.items():
                        if re.search(r'\b' + re.escape(alias) + r'\b', header, re.IGNORECASE):
                            return formal
                    for c in COUNTRIES:
                        if re.search(r'\b' + re.escape(c) + r'\b', header, re.IGNORECASE):
                            return c
            except Exception:
                pass
                
    # Fallback específico para casos históricos conocidos
    num = f.get("numero")
    if num == 113: return "México" # Caso Martín del Campo Dodd
    if num == 273: return "México" # García Cruz
    if num == 580: return "Argentina"
    if num == 586: return "Perú"
    if num == 590: return "Perú"
    if num == 596: return "Argentina"
    
    return "Interamericano"

def clean_text(t):
    return " ".join(t.split())

def extract_case_details(f):
    md_file = f.get("archivo_md")
    is_c = f.get("tipo_serie") == "C"
    serie_folder = "serie_c" if is_c else "serie_a"
    path = os.path.join(FALLOS_DIR, serie_folder, md_file) if md_file else None
    
    hechos = ""
    decision = ""

    if path and os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                text = fp.read()
            
            # 1. HECHOS Y CONTROVERSIA / OBJETO DEL CASO
            intro = text[:40000]
            if intro.startswith("---"):
                parts = intro.split("---", 2)
                if len(parts) >= 3:
                    intro = parts[2]

            pats_hechos = [
                # Patrones directos de hechos y controversia
                r'(?:Los\s+hechos\s+[^.\n]{0,80}?(?:se\s+refieren\s+a|se\s+relacionan\s+con|versan\s+sobre)|(?:El\s+caso|El\s+presente\s+caso|La\s+demanda|La\s+controversia|El\s+asunto)\s+[^.\n]{0,60}?(?:se\s+refiere\s+a|se\s+relaciona\s+con|versa\s+sobre|gira\s+en\s+torno\s+a|trata\s+de)|(?:La\s+Comisi[oó]n|El\s+peticionario)\s+[^.\n]{0,60}?(?:someti[oó]|present[oó])\s+este\s+caso\s+(?:con\s+el\s+fin|para\s+que)|someti[oó]\s+(?:ante|a)\s+la\s+jurisdicci[oó]n\s+de\s+la\s+Corte\s+(?:una\s+demanda|el\s+caso).*?(?:por\s+la\s+alegada|respecto\s+de|relativo\s+a|sobre\s+la))(.*?)(?=\s+\d+\.\s+|\n\n[A-Z\s]{4,}|\Z)',
                # Sentencias de interpretación o supervisión
                r'(?:resuelve\s+la\s+solicitud\s+de\s+interpretaci[oó]n\s+de\s+la\s+Sentencia.*?)(?=\s+\d+\.\s+|\n\n[A-Z\s]{4,}|\Z)',
                # Patrones de denuncia original
                r'(?:Seg[uú]n\s+la\s+denuncia|De\s+acuerdo\s+con\s+la\s+denuncia)(.*?)(?=\s+\d+\.\s+|\n\n[A-Z\s]{4,}|\Z)',
                # Patrones de solicitud de Opinión Consultiva (Serie A)
                r'(?:solicit[oó]\s+la\s+opini[oó]n\s+consultiva\s+sobre|las\s+preguntas\s+formuladas\s+son|respecto\s+de\s+la\s+interpretaci[oó]n\s+de)(.*?)(?=\s+\d+\.\s+|\n\n[A-Z\s]{4,}|\Z)'
            ]

            for pat in pats_hechos:
                m = re.search(pat, intro, re.I | re.S)
                if m:
                    c = clean_text(m.group(0))
                    if "....." not in c and len(c) > 60:
                        hechos = c[:650]
                        break

            if not hechos:
                # Buscar en párrafos numerados iniciales (1 a 6)
                p_matches = list(re.finditer(r'(?:^|\s)(\d+)\.\s+(.*?)(?=\s+\d+\.\s+|\Z)', intro, re.S))
                cand_pars = []
                for num, p_text in [(m.group(1), m.group(2)) for m in p_matches[:6]]:
                    p_clean = clean_text(p_text)
                    if "....." in p_clean or len(p_clean) < 60:
                        continue
                    if any(k in p_clean.lower() for k in ["integrada por los siguientes", "secretario", "presentes, además", "de acuerdo con el artículo 44"]):
                        continue
                    cand_pars.append(p_clean)

                if cand_pars:
                    for cp in cand_pars:
                        if any(w in cp.lower() for w in ["violación", "víctima", "artículo", "hechos", "demanda", "denuncia", "comisión", "responsabilidad"]):
                            hechos = cp[:650]
                            break
                    if not hechos:
                        hechos = cand_pars[0][:650]

            # 2. DECISIÓN Y PUNTOS RESOLUTIVOS DE LA CORTE
            if is_c:
                pos_v = re.search(r'\n\s*(?:VOTO\s+RAZONADO|VOTO\s+DISIDENTE|VOTO\s+CONCURRENTE|VOTO\s+SEPARADO|DECLARACI[ÓO]N\s+DEL\s+JUEZ|VOTO\s+INDIVIDUAL)\b', text, re.I)
                main_text = text[:pos_v.start()] if pos_v else text

                matches = list(re.finditer(r'(?:POR\s+TANTO,?\s*\n*\s*LA\s+CORTE|LA\s+CORTE\s+(?:DECLARA|DECIDE|RESUELVE)|(?:DECLARA|DECIDE|RESUELVE)[,:\s]+(?:por\s+unanimidad|por\s+mayor[íi]a))', main_text, re.I))
                valid = [m for m in matches if "....." not in main_text[m.start():m.start()+300]]
                if valid:
                    last = valid[-1]
                    chunk = main_text[last.start():last.start()+2500]
                    end_m = re.search(r'(?:\n\s*Redactada\s+en|\n\s*(?:Comun[íi]quese|Notif[íi]quese)|(?:Corte\s+en\s+San\s+Jos[ée]))', chunk, re.I)
                    if end_m:
                        chunk = chunk[:end_m.start()]

                    pts = [p.strip() for p in re.split(r'(?:\n|\s)(?:\d+\.|\([a-z]\))\s+', chunk) if len(p.strip()) > 15 and "....." not in p]
                    if len(pts) > 1:
                        puntos_utiles = [clean_text(p) for p in pts[1:5]]
                        decision = " ".join([f"{idx+1}. {p}" for idx, p in enumerate(puntos_utiles)])[:650]
                    else:
                        decision = clean_text(chunk)[:550]
            else:
                m_oc = list(re.finditer(r'(?:LA\s+CORTE\s+ES\s+DE\s+OPINI[ÓO]N|OPINA)[,:]?\s*(?:por\s+unanimidad|por\s+mayor[íi]a)?', text, re.I))
                valid_oc = [m for m in m_oc if "....." not in text[m.start():m.start()+300]]
                if valid_oc:
                    last_oc = valid_oc[-1]
                    oc_block = text[last_oc.start():last_oc.start()+2500]
                    end_oc = re.search(r'(?:\n\s*(?:Comun[íi]quese|Notif[íi]quese)|(?:Corte\s+en\s+San\s+Jos[ée]))', oc_block, re.I)
                    if end_oc:
                        oc_block = oc_block[:end_oc.start()]
                    pts = [p.strip() for p in re.split(r'(?:\n|\s)(?:\d+\.|\([a-z]\))\s+', oc_block) if len(p.strip()) > 15 and "....." not in p]
                    if len(pts) > 1:
                        decision = " ".join([f"{idx+1}. {clean_text(p)}" for idx, p in enumerate(pts[1:5])])[:650]
                    else:
                        decision = clean_text(oc_block)[:550]
        except Exception:
            pass

    hechos = hechos.strip().strip('"').strip("'")
    decision = decision.strip().strip('"').strip("'")

    # Resumen sintético para tarjetas
    resumen_tarjeta = hechos if hechos else decision
    if not resumen_tarjeta:
        resumen_tarjeta = f"Fallo emitido por la Corte Interamericana de Derechos Humanos ({f.get('serie')})."
    if len(resumen_tarjeta) > 320:
        resumen_tarjeta = resumen_tarjeta[:320] + "..."

    return hechos, decision, resumen_tarjeta

# Enriquecer cada fallo
portal_fallos = []

for f in contraste_data:
    pais = detect_country(f)
    hechos, decision, resumen_tarjeta = extract_case_details(f)
    
    # Asignar materias temáticas
    materias_set = set()
    # 1. A través de los cuadernillos que lo citan
    cuads_citados = f.get("cuadernillos_detalle", [])
    for c in cuads_citados:
        c_num = c["cuadernillo_num"]
        if c_num in CUAD_MATERIA:
            materias_set.add(CUAD_MATERIA[c_num])
            
    # 2. A través de palabras clave en el caso/resumen si tiene pocas
    if len(materias_set) < 2:
        texto_busqueda = (f.get("caso", "") + " " + hechos + " " + decision).lower()
        for mat, keywords in TOPIC_RULES.items():
            if any(k in texto_busqueda for k in keywords):
                materias_set.add(mat)
                
    if not materias_set:
        materias_set.add("Derechos Humanos Generales")
        
    # Clave de documento para el lector formateado
    md_name = f.get('archivo_md', '')
    pdf_name = f.get("archivo_pdf")
    doc_key = os.path.splitext(md_name)[0] if md_name else ""
    rel_md = f"fallos/serie_c/{md_name}" if f.get("tipo_serie") == "C" else f"fallos/serie_a/{md_name}"
    rel_pdf = f"fallos/serie_c/{pdf_name}" if f.get("tipo_serie") == "C" else f"fallos/serie_a/{pdf_name}"

    # Exportar texto a JS para el lector autónomo offline
    if md_name:
        folder = os.path.join(FALLOS_DIR, "serie_c" if f.get("tipo_serie") == "C" else "serie_a")
        md_full = os.path.join(folder, md_name)
        js_dest = os.path.join(TEXTOS_JS_DIR, f"{doc_key}.js")
        if os.path.exists(md_full) and not os.path.exists(js_dest):
            with open(md_full, "r", encoding="utf-8", errors="ignore") as rfp:
                txt = rfp.read()
            with open(js_dest, "w", encoding="utf-8") as wfp:
                wfp.write("window.__DOC_CONTENT = " + json.dumps(txt, ensure_ascii=False) + ";\n")
    
    # Preparar referencias de cuadernillos con links y claves
    cuadernillos_info = []
    for c in cuads_citados:
        c_num = c["cuadernillo_num"]
        c_meta = cuad_map.get(c_num, {})
        c_md_name = c_meta.get('archivo_md', '')
        c_pdf_name = c_meta.get('archivo_pdf', '')
        c_doc_key = os.path.splitext(c_md_name)[0] if c_md_name else ""
        cuadernillos_info.append({
            "num": c_num,
            "tema": c.get("tema", f"Cuadernillo {c_num}"),
            "archivo_md": f"cidh/{c_md_name}",
            "archivo_pdf": f"cidh/pdf/{c_pdf_name}",
            "doc_key": c_doc_key,
            "citas": c.get("total", 1)
        })
        
    portal_fallos.append({
        "id": f"{f.get('tipo_serie')}_{f.get('numero')}",
        "serie": f.get("serie"),
        "numero": f.get("numero"),
        "tipo_serie": f.get("tipo_serie"),
        "caso": f.get("caso"),
        "core_name": f.get("core_name"),
        "pais": pais,
        "anio": f.get("anio"),
        "fecha": f.get("fecha"),
        "tipo_fallo": f.get("tipo_fallo"),
        "resumen": resumen_tarjeta,
        "hechos": hechos,
        "decision": decision,
        "materias": sorted(list(materias_set)),
        "materia_principal": sorted(list(materias_set))[0],
        "nombrado": f.get("nombrado"),
        "total_citas": f.get("total_citas"),
        "cant_cuadernillos": f.get("cant_cuadernillos"),
        "cuadernillos": cuadernillos_info,
        "archivo_md": rel_md,
        "archivo_pdf": rel_pdf,
        "doc_key": doc_key
    })

# Estadísticas precalculadas para el dashboard
stats = {
    "total_fallos": len(portal_fallos),
    "total_serie_c": sum(1 for f in portal_fallos if f["tipo_serie"] == "C"),
    "total_serie_a": sum(1 for f in portal_fallos if f["tipo_serie"] == "A"),
    "nombrados_en_cuadernillos": sum(1 for f in portal_fallos if f["nombrado"]),
    "no_nombrados": sum(1 for f in portal_fallos if not f["nombrado"]),
    "porcentaje_cobertura": round(sum(1 for f in portal_fallos if f["nombrado"]) / len(portal_fallos) * 100, 1),
    "total_cuadernillos": len(cuad_data)
}

# Distribución por país
pais_counts = {}
for f in portal_fallos:
    p = f["pais"]
    pais_counts[p] = pais_counts.get(p, 0) + 1

stats["distribucion_paises"] = sorted([{"pais": k, "total": v} for k, v in pais_counts.items()], key=lambda x: x["total"], reverse=True)

# Distribución por década
decadas = {"1980s": 0, "1990s": 0, "2000s": 0, "2010s": 0, "2020s": 0}
for f in portal_fallos:
    a = f.get("anio")
    if a:
        if a < 1990: decadas["1980s"] += 1
        elif a < 2000: decadas["1990s"] += 1
        elif a < 2010: decadas["2000s"] += 1
        elif a < 2020: decadas["2010s"] += 1
        else: decadas["2020s"] += 1

stats["distribucion_decadas"] = decadas

# Distribución por materias
materias_counts = {}
for f in portal_fallos:
    for m in f["materias"]:
        materias_counts[m] = materias_counts.get(m, 0) + 1
stats["distribucion_materias"] = sorted([{"materia": k, "total": v} for k, v in materias_counts.items()], key=lambda x: x["total"], reverse=True)

# Top 15 más citados
stats["top_citados"] = sorted([f for f in portal_fallos if f["nombrado"]], key=lambda x: x["total_citas"], reverse=True)[:15]

# Cuadernillos catalogados
cuadernillos_export = []
for c in cuad_data:
    c_md = c.get('archivo_md', '')
    c_doc_key = os.path.splitext(c_md)[0] if c_md else ""
    if c_md:
        md_full = os.path.join(CIDH_DIR, c_md)
        js_dest = os.path.join(TEXTOS_JS_DIR, f"{c_doc_key}.js")
        if os.path.exists(md_full) and not os.path.exists(js_dest):
            with open(md_full, "r", encoding="utf-8", errors="ignore") as rfp:
                txt = rfp.read()
            with open(js_dest, "w", encoding="utf-8") as wfp:
                wfp.write("window.__DOC_CONTENT = " + json.dumps(txt, ensure_ascii=False) + ";\n")

    c_pdf = c.get('archivo_pdf', '')
    cuadernillos_export.append({
        "num": c["num"],
        "tema": c["tema"],
        "materia": CUAD_MATERIA.get(c["num"], "Derechos Humanos"),
        "archivo_md": f"cidh/{c_md}",
        "archivo_pdf": f"cidh/pdf/{c_pdf}" if c_pdf else "",
        "doc_key": c_doc_key,
        "tamano_md_kb": c.get("tamano_md_kb", 0),
        "tamano_pdf_mb": c.get("tamano_pdf_mb", 0)
    })

# Exportar como portal_datos.js
output_js = os.path.join(BASE_DIR, "portal_datos.js")
data_bundle = {
    "fallos": portal_fallos,
    "stats": stats,
    "cuadernillos": cuadernillos_export
}
with open(output_js, "w", encoding="utf-8") as f:
    f.write("// Datos oficiales generados automáticamente para el Portal de Jurisprudencia Corte IDH\n")
    f.write("window.PORTAL_DATA = " + json.dumps(data_bundle, ensure_ascii=False, indent=2) + ";\n")

print(f"portal_datos.js generado exitosamente: {os.path.getsize(output_js) / 1024:.1f} KB")
print(f"Total fallos procesados: {len(portal_fallos)}")
print(f"Países contabilizados: {len(stats['distribucion_paises'])}")
print(f"Materias contabilizadas: {len(stats['distribucion_materias'])}")
