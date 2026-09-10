import os
import sys
import time
import json
import csv
import re
import urllib.request
import urllib.error
import ssl
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
import fitz  # PyMuPDF

# Configurar encoding UTF-8 en consola de Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CIDH_DIR = os.path.join(BASE_DIR, "cidh")
PDF_DIR = os.path.join(CIDH_DIR, "pdf")
os.makedirs(CIDH_DIR, exist_ok=True)
os.makedirs(PDF_DIR, exist_ok=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
    'Accept': 'application/pdf,*/*'
}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

def slugify(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    text = re.sub(r'[^\w\s-]', '', text).strip().lower()
    return re.sub(r'[-\s]+', '-', text)

def download_file(url, target_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60, context=SSL_CTX) as response:
                if response.status != 200:
                    continue
                content = response.read()
                if content.startswith(b"%PDF-") and len(content) > 5000:
                    with open(target_path, "wb") as f:
                        f.write(content)
                    return True
        except Exception as e:
            time.sleep(2)
    return False

def convert_pdf_to_markdown(pdf_path, num, tema):
    doc = fitz.open(pdf_path)
    lines_out = []
    
    # Extraer información de edición
    edicion = "San Jose de Costa Rica, Corte IDH"
    full_first_text = "\n".join([doc[i].get_text("text") for i in range(min(5, doc.page_count))])
    
    ed_match = re.search(r'(\d+°?\s*ed\.?\s*--\s*San\s+Jos[ée],?\s+C\.?R\.?\s*:\s*Corte\s+IDH,\s*\d{4})', full_first_text, re.IGNORECASE)
    if not ed_match:
        ed_match = re.search(r'(San\s+Jos[ée],?\s+C\.?R\.?\s*:\s*Corte\s+IDH,\s*\d{4})', full_first_text, re.IGNORECASE)
    if ed_match:
        edicion = ed_match.group(1).replace('°', 'a').replace('é', 'e')
    else:
        y_match = re.search(r'20\d\d', full_first_text)
        if y_match:
            edicion = f"San Jose de Costa Rica, Corte IDH, {y_match.group(0)}"
            
    edicion = " ".join(edicion.split())

    header = f"""---
tipo: jurisprudencia
tribunal: "Corte Interamericana de Derechos Humanos"
titulo: "Corte IDH, Cuadernillo de Jurisprudencia N {num}: {tema}"
cuadernillo: {num}
edicion: "{edicion}"
tags: [jurisprudencia, cidh, corte-idh, cuadernillo]
---

# Corte IDH, Cuadernillo de Jurisprudencia N {num}: {tema}

"""
    lines_out.append(header)
    
    for page_idx in range(doc.page_count):
        page = doc[page_idx]
        blocks = page.get_text("blocks")
        for b in blocks:
            if b[6] == 0:  # bloque de texto
                text = b[4].strip()
                if not text:
                    continue
                # Descartar números de página aislados
                if text.isdigit() and int(text) < 1000:
                    continue
                # Descartar encabezado recurrente
                if "cuadernillos de jurisprudencia de la corte interamericana" in text.lower() and len(text) < 120:
                    continue
                    
                lines = text.split("\n")
                first_line = lines[0].strip()
                
                # Encabezados con números romanos o títulos
                if re.match(r'^(?:[IVXLCDM]+\.|\d+\.)\s+[A-ZÁÉÍÓÚÑ]', first_line) and len(first_line) < 130:
                    lines_out.append(f"\n## {first_line}\n\n")
                    if len(lines) > 1:
                        rest = "\n".join(lines[1:]).strip()
                        if rest:
                            lines_out.append(f"{rest}\n\n")
                elif first_line.isupper() and len(first_line) < 80 and not first_line.endswith('.'):
                    lines_out.append(f"\n### {first_line}\n\n")
                    if len(lines) > 1:
                        rest = "\n".join(lines[1:]).strip()
                        if rest:
                            lines_out.append(f"{rest}\n\n")
                else:
                    clean_text = " ".join(lines).strip()
                    clean_text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', clean_text)
                    lines_out.append(f"{clean_text}\n\n")

    doc.close()
    return "".join(lines_out)

def process_cuadernillo(item):
    num = item['num']
    tema = item['tema']
    slug = item['slug']
    dl_url = item['download_url']
    
    md_filename = f"cuadernillo-{num:02d}-{slug}-corte-idh.md"
    md_path = os.path.join(CIDH_DIR, md_filename)
    pdf_filename = f"cuadernillo-{num:02d}-{slug}.pdf"
    pdf_path = os.path.join(PDF_DIR, pdf_filename)
    
    # Si el markdown ya existe en la carpeta cidh
    if os.path.isfile(md_path) and os.path.getsize(md_path) > 1000:
        return {
            "num": num,
            "tema": tema,
            "estado": "EXISTENTE",
            "archivo_md": md_filename,
            "archivo_pdf": pdf_filename if os.path.isfile(pdf_path) else "",
            "tamano_md_kb": round(os.path.getsize(md_path) / 1024, 1),
            "tamano_pdf_mb": round(os.path.getsize(pdf_path) / (1024 * 1024), 2) if os.path.isfile(pdf_path) else 0,
            "url": dl_url
        }
        
    # Si falta el archivo, descargar PDF
    if not os.path.isfile(pdf_path) or os.path.getsize(pdf_path) < 5000:
        ok = download_file(dl_url, pdf_path)
        if not ok:
            return {
                "num": num,
                "tema": tema,
                "estado": "ERROR_DESCARGA",
                "archivo_md": "",
                "archivo_pdf": "",
                "tamano_md_kb": 0,
                "tamano_pdf_mb": 0,
                "url": dl_url
            }
            
    # Convertir a Markdown
    try:
        md_text = convert_pdf_to_markdown(pdf_path, num, tema)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_text)
        return {
            "num": num,
            "tema": tema,
            "estado": "DESCARGADO",
            "archivo_md": md_filename,
            "archivo_pdf": pdf_filename,
            "tamano_md_kb": round(os.path.getsize(md_path) / 1024, 1),
            "tamano_pdf_mb": round(os.path.getsize(pdf_path) / (1024 * 1024), 2),
            "url": dl_url
        }
    except Exception as e:
        return {
            "num": num,
            "tema": tema,
            "estado": f"ERROR_CONVERSION: {e}",
            "archivo_md": "",
            "archivo_pdf": pdf_filename,
            "tamano_md_kb": 0,
            "tamano_pdf_mb": round(os.path.getsize(pdf_path) / (1024 * 1024), 2),
            "url": dl_url
        }

def main():
    print("=" * 70)
    print("DESCARGA Y CONVERSIÓN DE CUADERNILLOS DE JURISPRUDENCIA CORTE IDH")
    print("=" * 70)
    
    # Cargar catálogo de 43 cuadernillos
    cat_path = os.path.join(r"C:\Users\Max\.gemini\antigravity\brain\d967a06f-ea5b-4961-a927-4df17b2ab035\scratch", "catalog_43.json")
    with open(cat_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)
        
    items = [catalog[k] for k in sorted(catalog.keys(), key=lambda x: int(x))]
    
    # Identificar cuáles ya existen (por número en el nombre del archivo)
    existing_files = os.listdir(CIDH_DIR)
    existing_nums = set()
    for f in existing_files:
        m = re.match(r'cuadernillo-(\d+)-', f)
        if m:
            existing_nums.add(int(m.group(1)))
            
    print(f"Total cuadernillos en biblioteca oficial: {len(items)}")
    print(f"Cuadernillos preexistentes en carpeta CIDH: {len(existing_nums)} ({sorted(existing_nums)})")
    
    missing_items = [it for it in items if it['num'] not in existing_nums]
    print(f"Cuadernillos faltantes a descargar y convertir: {len(missing_items)}")
    print("-" * 70)
    
    t0 = time.time()
    results = []
    
    # Registrar primero los existentes
    for it in items:
        if it['num'] in existing_nums:
            res = process_cuadernillo(it)
            results.append(res)
            
    # Descargar y procesar los faltantes con 4 workers
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(process_cuadernillo, it): it for it in missing_items}
        completed = 0
        total = len(missing_items)
        
        for future in as_completed(futures):
            res = future.result()
            results.append(res)
            completed += 1
            status_symbol = "+" if res["estado"] == "DESCARGADO" else "!"
            print(f"[{completed}/{total}] {status_symbol} No. {res['num']:02d}: {res['tema'][:40]} -> {res['estado']} (MD: {res['tamano_md_kb']} KB, PDF: {res['tamano_pdf_mb']} MB)")

    results.sort(key=lambda x: x["num"])
    
    print("\n" + "-" * 70)
    print(f"Proceso finalizado en {time.time() - t0:.1f} segundos.")
    completos = sum(1 for r in results if r["estado"] in ("DESCARGADO", "EXISTENTE"))
    print(f"Total de cuadernillos disponibles en cidh/: {completos} de {len(items)}")
    print("-" * 70)
    
    # Guardar catálogo en CSV
    csv_path = os.path.join(CIDH_DIR, "catalogo_cuadernillos.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "num", "tema", "estado", "archivo_md", "archivo_pdf", "tamano_md_kb", "tamano_pdf_mb", "url"
        ])
        writer.writeheader()
        for r in results:
            writer.writerow(r)
    print(f"Catálogo CSV guardado en: {csv_path}")

    # Guardar catálogo en JSON
    json_path = os.path.join(CIDH_DIR, "catalogo_cuadernillos.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"Catálogo JSON guardado en: {json_path}")
    
    # Generar README de los cuadernillos
    readme_path = os.path.join(CIDH_DIR, "README_cuadernillos.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("# Cuadernillos de Jurisprudencia de la Corte Interamericana de Derechos Humanos\n\n")
        f.write(f"Colección oficial completa de **{completos} Cuadernillos de Jurisprudencia** temáticos.\n\n")
        f.write("| N° | Tema | Archivo Markdown | Archivo PDF | Tamaño MD | Tamaño PDF |\n")
        f.write("|----|------|------------------|-------------|-----------|------------|\n")
        for r in results:
            f.write(f"| {r['num']} | {r['tema']} | [`{r['archivo_md']}`](./{r['archivo_md']}) | [`{r['archivo_pdf']}`](./pdf/{r['archivo_pdf']}) | {r['tamano_md_kb']} KB | {r['tamano_pdf_mb']} MB |\n")
    print(f"README resumen guardado en: {readme_path}")
    print("=" * 70)

if __name__ == "__main__":
    main()
