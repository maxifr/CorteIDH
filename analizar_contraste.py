import os
import sys
import json
import csv
import re
from collections import defaultdict

# Configuración UTF-8 para consola Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CIDH_DIR = os.path.join(BASE_DIR, "cidh")
CAT_FALLOS_PATH = os.path.join(BASE_DIR, "catalogo_fallos.json")
CAT_CUAD_PATH = os.path.join(CIDH_DIR, "catalogo_cuadernillos.json")

print("=" * 75)
print("ANÁLISIS DE CONTRASTE: FALLOS CORTE IDH vs. CUADERNILLOS DE JURISPRUDENCIA")
print("=" * 75)

# 1. Cargar catálogo de fallos
with open(CAT_FALLOS_PATH, "r", encoding="utf-8") as f:
    cat_fallos = json.load(f)

# Filtrar solo los disponibles en disco
fallos_disponibles = [f for f in cat_fallos if f.get("estado") in ("DESCARGADO", "EXISTENTE")]
print(f"Total fallos disponibles cargados: {len(fallos_disponibles)}")

fallos_c = [f for f in fallos_disponibles if "Serie C" in f.get("serie", "")]
fallos_a = [f for f in fallos_disponibles if "Serie A" in f.get("serie", "")]
print(f"  - Serie C (Casos Contenciosos): {len(fallos_c)}")
print(f"  - Serie A (Opiniones Consultivas): {len(fallos_a)}")

# 2. Cargar textos de los 43 cuadernillos
cuadernillos_text = {}
cuad_info = {}
if os.path.isfile(CAT_CUAD_PATH):
    with open(CAT_CUAD_PATH, "r", encoding="utf-8") as f:
        for c in json.load(f):
            cuad_info[c["num"]] = c

for fname in sorted(os.listdir(CIDH_DIR)):
    if fname.startswith("cuadernillo-") and fname.endswith(".md"):
        m = re.match(r'cuadernillo-(\d+)-', fname)
        if m:
            num_c = int(m.group(1))
            with open(os.path.join(CIDH_DIR, fname), "r", encoding="utf-8", errors="ignore") as fp:
                cuadernillos_text[num_c] = {
                    "filename": fname,
                    "text": fp.read(),
                    "tema": cuad_info.get(num_c, {}).get("tema", fname)
                }

print(f"Total de cuadernillos leídos: {len(cuadernillos_text)}")
print("-" * 75)

# 3. Preparar diccionarios de búsqueda
valid_c_nums = {f["numero"] for f in fallos_c}
valid_a_nums = {f["numero"] for f in fallos_a}

# Función para extraer el nombre corto del caso (ej: "Velásquez Rodríguez", "Almonacid Arellano")
def get_case_core_name(titulo):
    if not titulo:
        return ""
    # Quitar "CASO", "Caso"
    t = re.sub(r'^(?:CASO|Caso)\s+', '', titulo).strip()
    # Tomar antes de Vs o vs o contra
    parts = re.split(r'\s+(?:Vs\.?|vs\.?|contra)\s+', t, flags=re.IGNORECASE)
    core = parts[0].strip()
    # Quitar "y otros", "y otro", "y sus familiares"
    core = re.sub(r'\s+y\s+(?:otros|otro|otra|otras|sus\s+familiares|su\s+familia).*$', '', core, flags=re.IGNORECASE).strip()
    return core

# Clasificar tipo de fallo (Fondo, Excepciones, Interpretación, etc.)
def classify_ruling_type(pdf_path, titulo):
    t_lower = titulo.lower() if titulo else ""
    if os.path.isfile(pdf_path):
        try:
            # Leer primeras 2 páginas con fitz
            import fitz
            doc = fitz.open(pdf_path)
            header_text = ""
            for i in range(min(2, doc.page_count)):
                header_text += doc[i].get_text("text") + " "
            doc.close()
            h_lower = header_text.lower()
            if "excepciones preliminares, fondo" in h_lower:
                return "Excepciones Preliminares, Fondo y Reparaciones"
            elif "excepciones preliminares" in h_lower:
                return "Excepciones Preliminares"
            elif "fondo, reparaciones y costas" in h_lower or "fondo y reparaciones" in h_lower:
                return "Fondo y Reparaciones"
            elif "interpretación" in h_lower or "interpretacion" in h_lower:
                return "Interpretación"
            elif "supervisión" in h_lower or "supervision" in h_lower:
                return "Supervisión de Cumplimiento"
            elif "desistimiento" in h_lower or "archivo" in h_lower:
                return "Desistimiento / Archivo"
            elif "reparaciones y costas" in h_lower:
                return "Reparaciones y Costas"
            elif "fondo" in h_lower:
                return "Fondo"
        except Exception:
            pass
    return "Sentencia Contenciosa"

# 4. Análisis de citación de cada fallo en los cuadernillos
contraste_resultados = []

for f in fallos_disponibles:
    is_c = "Serie C" in f.get("serie", "")
    num = f["numero"]
    titulo = f.get("titulo", "")
    fecha = f.get("fecha", "")
    pdf_path = f.get("ruta", "")
    
    # Extraer año de la fecha
    anio_match = re.search(r'\b(19\d\d|20\d\d)\b', fecha)
    anio = int(anio_match.group(1)) if anio_match else None
    
    tipo_fallo = classify_ruling_type(pdf_path, titulo) if is_c else "Opinión Consultiva"
    core_name = get_case_core_name(titulo) if is_c else f"OC-{num}"

    # Buscar en qué cuadernillos aparece
    cuadernillos_menciones = []
    citas_por_numero = 0
    citas_por_nombre = 0

    for c_num, c_data in cuadernillos_text.items():
        text = c_data["text"]
        count_num = 0
        count_nom = 0
        
        if is_c:
            # Búsqueda por número: "Serie C No. {num}" (teniendo en cuenta posibles notas al pie pegadas)
            # Regex: Serie C seguido de No/N°/espacio y num, asegurando que no continúe con más dígitos válidos de otro número
            pattern_num = rf'Serie\s+C\s*(?:No\.?|N°?|N|num\.?|núm\.?)?[\s.:-]*{num}(?!\d)'
            matches_num = re.findall(pattern_num, text, re.IGNORECASE)
            count_num = len(matches_num)
            
            # Búsqueda por nombre del caso si tiene al menos 5 caracteres
            if core_name and len(core_name) >= 5:
                # Buscar nombre del caso
                pattern_nom = re.escape(core_name)
                matches_nom = re.findall(pattern_nom, text, re.IGNORECASE)
                count_nom = len(matches_nom)
        else:
            # Serie A / OC: "OC-{num}" o "OC {num}" o "Serie A No. {num}"
            pattern_oc = rf'(?:OC\s*[-/No.º°]*\s*{num}(?!\d)|Serie\s+A\s*(?:No\.?|N°?|N)?[\s.:-]*{num}(?!\d))'
            matches_oc = re.findall(pattern_oc, text, re.IGNORECASE)
            count_num = len(matches_oc)

        total_en_cuad = count_num + (count_nom if count_num == 0 else 0)
        if total_en_cuad > 0:
            cuadernillos_menciones.append({
                "cuadernillo_num": c_num,
                "tema": c_data["tema"],
                "citas_num": count_num,
                "citas_nombre": count_nom,
                "total": total_en_cuad
            })
            citas_por_numero += count_num
            citas_por_nombre += count_nom

    total_menciones = sum(c["total"] for c in cuadernillos_menciones)
    nombrado_en_cuadernillos = len(cuadernillos_menciones) > 0

    contraste_resultados.append({
        "serie": f.get("serie", ""),
        "numero": num,
        "tipo_serie": "C" if is_c else "A",
        "caso": titulo,
        "core_name": core_name,
        "fecha": fecha,
        "anio": anio,
        "tipo_fallo": tipo_fallo,
        "archivo_pdf": f.get("archivo", ""),
        "archivo_md": f.get("archivo_md", ""),
        "nombrado": nombrado_en_cuadernillos,
        "total_citas": total_menciones,
        "citas_por_numero": citas_por_numero,
        "citas_por_nombre": citas_por_nombre,
        "cant_cuadernillos": len(cuadernillos_menciones),
        "cuadernillos_list": [c["cuadernillo_num"] for c in cuadernillos_menciones],
        "cuadernillos_detalle": cuadernillos_menciones
    })

# 5. Estadísticas Globales
total_fallos = len(contraste_resultados)
nombrados = [r for r in contraste_resultados if r["nombrado"]]
no_nombrados = [r for r in contraste_resultados if not r["nombrado"]]

print(f"Total de fallos analizados: {total_fallos}")
print(f"  - NOMBRADOS / ANALIZADOS en cuadernillos: {len(nombrados)} ({len(nombrados)/total_fallos*100:.1f}%)")
print(f"  - NO NOMBRADOS en cuadernillos: {len(no_nombrados)} ({len(no_nombrados)/total_fallos*100:.1f}%)")
print("-" * 75)

# Desglose Serie C
nombrados_c = [r for r in nombrados if r["tipo_serie"] == "C"]
no_nombrados_c = [r for r in no_nombrados if r["tipo_serie"] == "C"]
print(f"Serie C (Casos Contenciosos): {len(fallos_c)} fallos")
print(f"  - Nombrados: {len(nombrados_c)} ({len(nombrados_c)/len(fallos_c)*100:.1f}%)")
print(f"  - No nombrados: {len(no_nombrados_c)} ({len(no_nombrados_c)/len(fallos_c)*100:.1f}%)")

# Desglose Serie A
nombrados_a = [r for r in nombrados if r["tipo_serie"] == "A"]
no_nombrados_a = [r for r in no_nombrados if r["tipo_serie"] == "A"]
print(f"Serie A (Opiniones Consultivas): {len(fallos_a)} fallos")
print(f"  - Nombradas: {len(nombrados_a)} ({len(nombrados_a)/len(fallos_a)*100:.1f}%)")
print(f"  - No nombradas: {len(no_nombrados_a)} ({len(no_nombrados_a)/len(fallos_a)*100:.1f}%)")
print("-" * 75)

# Desglose de no nombrados por causa
no_nombrados_recientes = [r for r in no_nombrados if r["anio"] and r["anio"] >= 2024]
no_nombrados_interp = [r for r in no_nombrados if r["tipo_fallo"] == "Interpretación"]
no_nombrados_desist = [r for r in no_nombrados if r["tipo_fallo"] == "Desistimiento / Archivo"]
no_nombrados_otros = [r for r in no_nombrados if r not in no_nombrados_recientes and r not in no_nombrados_interp and r not in no_nombrados_desist]

print(f"Causas principales de fallos no nombrados:")
print(f"  1. Fallos recientes (2024-2026, posteriores a los cuadernillos): {len(no_nombrados_recientes)}")
print(f"  2. Sentencias de Interpretación (decisiones de trámite procesal): {len(no_nombrados_interp)}")
print(f"  3. Desistimientos / Archivos (sin estándar sustantivo): {len(no_nombrados_desist)}")
print(f"  4. Otros fallos anteriores no incluidos en las temáticas de los 43 cuadernillos: {len(no_nombrados_otros)}")
print("-" * 75)

# Ranking de fallos más citados
nombrados.sort(key=lambda x: x["total_citas"], reverse=True)
print("Top 10 fallos más citados en los cuadernillos:")
for i, r in enumerate(nombrados[:10], 1):
    print(f"  {i:02d}. {r['serie']}: {r['caso'][:45]} -> {r['total_citas']} citas en {r['cant_cuadernillos']} cuadernillos")
print("-" * 75)

# 6. Guardar CSV de Contraste
csv_out = os.path.join(BASE_DIR, "contraste_fallos.csv")
with open(csv_out, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "serie", "numero", "tipo_serie", "caso", "anio", "tipo_fallo", "nombrado",
        "total_citas", "cant_cuadernillos", "cuadernillos_list", "archivo_pdf", "archivo_md"
    ])
    writer.writeheader()
    for r in contraste_resultados:
        writer.writerow({
            "serie": r["serie"],
            "numero": r["numero"],
            "tipo_serie": r["tipo_serie"],
            "caso": r["caso"],
            "anio": r["anio"],
            "tipo_fallo": r["tipo_fallo"],
            "nombrado": "SI" if r["nombrado"] else "NO",
            "total_citas": r["total_citas"],
            "cant_cuadernillos": r["cant_cuadernillos"],
            "cuadernillos_list": ", ".join(map(str, r["cuadernillos_list"])),
            "archivo_pdf": r["archivo_pdf"],
            "archivo_md": r["archivo_md"]
        })
print(f"Catálogo CSV de contraste guardado en: {csv_out}")

# 7. Guardar JSON de Contraste
json_out = os.path.join(BASE_DIR, "contraste_fallos.json")
with open(json_out, "w", encoding="utf-8") as f:
    json.dump(contraste_resultados, f, ensure_ascii=False, indent=2)
print(f"Base de datos JSON de contraste guardada en: {json_out}")

# 8. Generar Informe Detallado Markdown
md_report_path = os.path.join(BASE_DIR, "contraste_fallos_cuadernillos.md")
with open(md_report_path, "w", encoding="utf-8") as f:
    f.write("# Informe de Contraste: Fallos de la Corte IDH vs. Cuadernillos de Jurisprudencia\n\n")
    f.write("Este informe presenta la auditoría cruzada exhaustiva entre la totalidad de fallos emitidos por la Corte Interamericana de Derechos Humanos (626 fallos) y los estándares sistematizados en los **43 Cuadernillos de Jurisprudencia** de la Corte.\n\n")
    
    f.write("## 1. Resumen Ejecutivo\n\n")
    f.write(f"- **Total de fallos de la Corte IDH analizados:** **{total_fallos} fallos**\n")
    f.write(f"- **Fallos NOMBRADOS / ANALIZADOS en los cuadernillos:** **{len(nombrados)} fallos** ({len(nombrados)/total_fallos*100:.1f}%)\n")
    f.write(f"- **Fallos NO NOMBRADOS en ningún cuadernillo:** **{len(no_nombrados)} fallos** ({len(no_nombrados)/total_fallos*100:.1f}%)\n\n")
    
    f.write("### Desglose por Serie\n\n")
    f.write("| Categoría | Universo Total | Nombrados | % Nombrados | No Nombrados | % No Nombrados |\n")
    f.write("|-----------|----------------|-----------|-------------|--------------|----------------|\n")
    f.write(f"| **Serie C (Casos Contenciosos)** | {len(fallos_c)} | {len(nombrados_c)} | {len(nombrados_c)/len(fallos_c)*100:.1f}% | {len(no_nombrados_c)} | {len(no_nombrados_c)/len(fallos_c)*100:.1f}% |\n")
    f.write(f"| **Serie A (Opiniones Consultivas)** | {len(fallos_a)} | {len(nombrados_a)} | {len(nombrados_a)/len(fallos_a)*100:.1f}% | {len(no_nombrados_a)} | {len(no_nombrados_a)/len(fallos_a)*100:.1f}% |\n")
    f.write(f"| **TOTAL** | **{total_fallos}** | **{len(nombrados)}** | **{len(nombrados)/total_fallos*100:.1f}%** | **{len(no_nombrados)}** | **{len(no_nombrados)/total_fallos*100:.1f}%** |\n\n")
    
    f.write("## 2. ¿Por qué faltan fallos en los Cuadernillos?\n\n")
    f.write("El hecho de que no todos los fallos figuren en los Cuadernillos responde a cuatro razones jurídicas y editoriales fundamentales:\n\n")
    f.write(f"1. **Corte Temporal de Publicación ({len(no_nombrados_recientes)} fallos):** Los cuadernillos vigentes de la Corte IDH fueron editados y actualizados en su mayoría entre 2020 y mediados de 2025. Los fallos dictados a finales de 2025 y durante 2026 son posteriores a la edición de dichos cuadernillos y aún no han sido incorporados en una nueva edición.\n")
    f.write(f"2. **Naturaleza del Fallo - Sentencias de Interpretación ({len(no_nombrados_interp)} fallos):** Muchas sentencias corresponden a aclaraciones de costas, plazos o peticiones procesales específicas que no sientan doctrina ni estándares sustantivos sobre derechos humanos.\n")
    f.write(f"3. **Desistimientos y Archivos ({len(no_nombrados_desist)} fallos):** Casos concluidos por desistimiento de las partes o soluciones amistosas iniciales sin pronunciamiento de fondo.\n")
    f.write(f"4. **Delimitación Temática de los 43 Cuadernillos ({len(no_nombrados_otros)} fallos):** Los cuadernillos no son una compilación exhaustiva de cada sentencia histórica, sino guías temáticas selectivas de estándares principales. Aquellos casos cuyos hechos no encuadran en los 43 ejes temáticos o que reiteran jurisprudencia ya consolidada en fallos líderes no son citados expresamente.\n\n")
    
    f.write("## 3. Top 20 Fallos Más Influyentes y Citados en los Cuadernillos\n\n")
    f.write("| N° | Serie | Caso | Año | Total Citas | Cuadernillos que lo analizan |\n")
    f.write("|----|-------|------|-----|-------------|------------------------------|\n")
    for i, r in enumerate(nombrados[:20], 1):
        c_str = ", ".join(map(str, r["cuadernillos_list"][:10]))
        if len(r["cuadernillos_list"]) > 10:
            c_str += f" (+{len(r['cuadernillos_list'])-10} más)"
        f.write(f"| {i} | {r['serie']} | {r['caso']} | {r['anio']} | **{r['total_citas']}** | Cuadernillos: {c_str} |\n")
    
    f.write("\n## 4. Listado Completo de Fallos NO Nombrados en los Cuadernillos\n\n")
    f.write(f"Total: **{len(no_nombrados)} fallos**\n\n")
    f.write("| Serie | Caso / Título | Año | Tipo de Fallo | Causa Principal |\n")
    f.write("|-------|---------------|-----|---------------|-----------------|\n")
    for r in sorted(no_nombrados, key=lambda x: (x["tipo_serie"], x["numero"])):
        causa = "Posterior a la edición (reciente)" if r in no_nombrados_recientes else (
            "Trámite de Interpretación" if r in no_nombrados_interp else (
                "Desistimiento / Archivo" if r in no_nombrados_desist else "Específico / Fuera de temática"
            )
        )
        f.write(f"| {r['serie']} | {r['caso']} | {r['anio'] or 'S/D'} | {r['tipo_fallo']} | {causa} |\n")

print(f"Informe completo Markdown guardado en: {md_report_path}")
print("=" * 75)
