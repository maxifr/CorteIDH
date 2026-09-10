import os
import sys
import time
import json
import csv
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import fitz  # PyMuPDF

# Configuración de encoding UTF-8 en consola de Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FALLOS_DIR = os.path.join(BASE_DIR, "fallos")
DIR_SERIE_C = os.path.join(FALLOS_DIR, "serie_c")
DIR_SERIE_A = os.path.join(FALLOS_DIR, "serie_a")

# Cargar catálogo de fallos para obtener metadatos
cat_path = os.path.join(BASE_DIR, "catalogo_fallos.json")
meta_map = {}
if os.path.isfile(cat_path):
    with open(cat_path, "r", encoding="utf-8") as f:
        cat_data = json.load(f)
        for item in cat_data:
            if item.get("archivo"):
                meta_map[item["archivo"]] = item

def convert_pdf_to_md(pdf_path, serie_type):
    filename = os.path.basename(pdf_path)
    base_name = os.path.splitext(filename)[0]
    md_filename = f"{base_name}.md"
    target_dir = os.path.dirname(pdf_path)
    md_path = os.path.join(target_dir, md_filename)

    # Si ya existe y es válido, omitir
    if os.path.isfile(md_path) and os.path.getsize(md_path) > 500:
        return {
            "archivo_pdf": filename,
            "archivo_md": md_filename,
            "estado": "EXISTENTE",
            "tamano_md_kb": round(os.path.getsize(md_path) / 1024, 1),
            "ruta_md": md_path
        }

    meta = meta_map.get(filename, {})
    doc = fitz.open(pdf_path)
    lines_out = []

    serie = meta.get("serie", "Serie C" if serie_type == "C" else "Serie A")
    num = meta.get("numero", "")
    titulo = meta.get("titulo", "")
    fecha = meta.get("fecha", "")
    paginas = doc.page_count

    # Si no tiene título o fecha en el catálogo, extraer de la carátula
    if not titulo or not fecha:
        if paginas > 0:
            p1_text = doc[0].get_text("text")
            p_lines = [l.strip() for l in p1_text.split("\n") if l.strip()]
            if not titulo:
                for l in p_lines[:15]:
                    if any(k in l.lower() for k in ["caso ", "asunto ", "opinión consultiva", "opinion consultiva"]):
                        titulo = l
                        break
                if not titulo and p_lines:
                    titulo = p_lines[0][:100]
            if not fecha:
                d_match = re.search(r'(\d{1,2}\s+de\s+[a-zñA-Z]+\s+de\s+\d{4})', p1_text)
                if d_match:
                    fecha = d_match.group(1)

    frontmatter = f"""---
tipo: jurisprudencia
tribunal: "Corte Interamericana de Derechos Humanos"
serie: "{serie}"
numero: {num}
caso: "{titulo}"
fecha: "{fecha}"
paginas: {paginas}
archivo_origen: "{filename}"
tags: [jurisprudencia, corte-idh, fallo, sentencia]
---

# {titulo if titulo else f"Corte IDH - {serie}"}

"""
    lines_out.append(frontmatter)

    for page_idx in range(paginas):
        page = doc[page_idx]
        blocks = page.get_text("blocks")
        for b in blocks:
            if b[6] == 0:  # bloque de texto
                text = b[4].strip()
                if not text:
                    continue
                # Omitir números de página aislados
                if text.isdigit() and int(text) < 2000:
                    continue
                # Omitir encabezado recurrente de tribunal
                if text.lower() in ("corte interamericana de derechos humanos", "corte idh") and page_idx > 0:
                    continue
                if len(text) < 60 and re.match(r'^(caso\s+|serie\s+[ca]|sentencia\s+de\s+)', text, re.IGNORECASE) and page_idx > 1:
                    continue

                lines = [l.strip() for l in text.split("\n") if l.strip()]
                if not lines:
                    continue
                first_line = lines[0]

                # Detección de títulos de sección
                if re.match(r'^(?:[IVXLCDM]+\.|\d+\.)\s+[A-ZÁÉÍÓÚÑ]', first_line) and len(first_line) < 120 and first_line.isupper():
                    lines_out.append(f"\n## {first_line}\n\n")
                    if len(lines) > 1:
                        rest = " ".join(lines[1:])
                        lines_out.append(f"{rest}\n\n")
                elif any(first_line.startswith(k) for k in ["VOTO ", "RESOLUCIÓN", "RESUELVE", "PUNTOS RESOLUTIVOS", "DECLARA", "DECIDE", "TABLA DE CONTENIDO", "ÍNDICE"]):
                    lines_out.append(f"\n### {first_line}\n\n")
                    if len(lines) > 1:
                        rest = " ".join(lines[1:])
                        lines_out.append(f"{rest}\n\n")
                elif re.match(r'^\d+\.\s+', first_line):
                    # Párrafo numerado típico de sentencias
                    p_text = " ".join(lines)
                    p_text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', p_text)
                    lines_out.append(f"{p_text}\n\n")
                else:
                    p_text = " ".join(lines)
                    p_text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', p_text)
                    lines_out.append(f"{p_text}\n\n")

    doc.close()

    content = "".join(lines_out)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(content)

    return {
        "archivo_pdf": filename,
        "archivo_md": md_filename,
        "estado": "CONVERTIDO",
        "tamano_md_kb": round(os.path.getsize(md_path) / 1024, 1),
        "ruta_md": md_path
    }

def main():
    print("=" * 70)
    print("CONVERSIÓN MASIVA DE FALLOS PDF A MARKDOWN (CORTE IDH)")
    print("=" * 70)

    # Identificar todos los PDFs disponibles
    pdfs_c = [os.path.join(DIR_SERIE_C, f) for f in os.listdir(DIR_SERIE_C) if f.endswith(".pdf")]
    pdfs_a = [os.path.join(DIR_SERIE_A, f) for f in os.listdir(DIR_SERIE_A) if f.endswith(".pdf")]

    all_jobs = [(p, "C") for p in pdfs_c] + [(p, "A") for p in pdfs_a]
    total = len(all_jobs)

    print(f"Total de archivos PDF a convertir:")
    print(f"  - Serie C (Casos Contenciosos): {len(pdfs_c)}")
    print(f"  - Serie A (Opiniones Consultivas): {len(pdfs_a)}")
    print(f"  - Total: {total}")
    print("-" * 70)

    t0 = time.time()
    results = []
    convertidos = 0
    existentes = 0

    max_workers = 8
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(convert_pdf_to_md, p, s): (p, s) for p, s in all_jobs}
        completed = 0

        for future in as_completed(futures):
            res = future.result()
            results.append(res)
            completed += 1

            if res["estado"] == "CONVERTIDO":
                convertidos += 1
                sys.stdout.write(f"\r[{completed}/{total}] + CONVERTIDO: {res['archivo_md']} ({res['tamano_md_kb']} KB)     ")
            else:
                existentes += 1
                sys.stdout.write(f"\r[{completed}/{total}] = YA EXISTE: {res['archivo_md']}                                  ")
            sys.stdout.flush()

    print("\n" + "-" * 70)
    print(f"Conversión finalizada en {time.time() - t0:.1f} segundos.")
    print(f"  - Convertidos ahora: {convertidos}")
    print(f"  - Ya existían previamente: {existentes}")
    print(f"  - Total disponibles en Markdown: {convertidos + existentes}")
    print("-" * 70)

    # Actualizar catálogos si existen
    if os.path.isfile(cat_path):
        md_map = {r["archivo_pdf"]: r["archivo_md"] for r in results}
        with open(cat_path, "r", encoding="utf-8") as f:
            cat_list = json.load(f)

        for item in cat_list:
            pdf_name = item.get("archivo")
            if pdf_name in md_map:
                item["archivo_md"] = md_map[pdf_name]

        with open(cat_path, "w", encoding="utf-8") as f:
            json.dump(cat_list, f, ensure_ascii=False, indent=2)
        print(f"Catálogo JSON actualizado con rutas MD: {cat_path}")

        csv_cat_path = os.path.join(BASE_DIR, "catalogo_fallos.csv")
        if os.path.isfile(csv_cat_path):
            with open(csv_cat_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "serie", "numero", "estado", "archivo", "archivo_md", "tamano_kb", "paginas", "titulo", "fecha", "url"
                ])
                writer.writeheader()
                for r in cat_list:
                    writer.writerow({
                        "serie": r.get("serie", ""),
                        "numero": r.get("numero", ""),
                        "estado": r.get("estado", ""),
                        "archivo": r.get("archivo", ""),
                        "archivo_md": r.get("archivo_md", ""),
                        "tamano_kb": r.get("tamano_kb", ""),
                        "paginas": r.get("paginas", ""),
                        "titulo": r.get("titulo", ""),
                        "fecha": r.get("fecha", ""),
                        "url": r.get("url", "")
                    })
            print(f"Catálogo CSV actualizado con rutas MD: {csv_cat_path}")

    print("=" * 70)

if __name__ == "__main__":
    main()
