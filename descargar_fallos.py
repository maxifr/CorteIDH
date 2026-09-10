import os
import sys
import time
import json
import csv
import re
import urllib.request
import urllib.error
import ssl
from concurrent.futures import ThreadPoolExecutor, as_completed
import fitz  # PyMuPDF

# Asegurar encoding UTF-8 en consola de Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Configuración de directorios
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR_C = os.path.join(BASE_DIR, "fallos", "serie_c")
OUTPUT_DIR_A = os.path.join(BASE_DIR, "fallos", "serie_a")
os.makedirs(OUTPUT_DIR_C, exist_ok=True)
os.makedirs(OUTPUT_DIR_A, exist_ok=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
    'Accept': 'application/pdf,*/*'
}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

def get_url_candidates_c(num):
    return [
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/Seriec_{num}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num:02d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/Seriec_{num:02d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num:03d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/Seriec_{num:03d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num}_es.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num:02d}_es.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num}.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num:02d}.pdf",
        f"https://www.corteidh.or.cr/docs/casos/articulos/seriec_{num}_esp_1.pdf",
    ]

def get_url_candidates_a(num):
    return [
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/Seriea_{num}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num:02d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/Seriea_{num:02d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num:03d}_esp.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num}_es.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num:02d}_es.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num}.pdf",
        f"https://www.corteidh.or.cr/docs/opiniones/seriea_{num:02d}.pdf",
    ]

def is_valid_pdf(file_path):
    if not os.path.isfile(file_path):
        return False
    if os.path.getsize(file_path) < 1024:
        return False
    try:
        with open(file_path, "rb") as f:
            header = f.read(5)
            if header != b"%PDF-":
                return False
        doc = fitz.open(file_path)
        valid = doc.page_count > 0
        doc.close()
        return valid
    except Exception:
        return False

def extract_pdf_metadata(file_path):
    metadata = {
        "titulo": "",
        "fecha": "",
        "paginas": 0
    }
    try:
        doc = fitz.open(file_path)
        metadata["paginas"] = doc.page_count
        if doc.page_count > 0:
            text = doc[0].get_text("text")
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            for l in lines[:15]:
                if any(k in l.lower() for k in ["caso ", "asunto ", "opinión consultiva", "opinion consultiva"]):
                    metadata["titulo"] = l
                    break
            if not metadata["titulo"] and lines:
                metadata["titulo"] = lines[0][:100]

            date_match = re.search(r'(\d{1,2}\s+de\s+[a-zñA-Z]+\s+de\s+\d{4})', text)
            if date_match:
                metadata["fecha"] = date_match.group(1)
        doc.close()
    except Exception:
        pass
    return metadata

def download_file(url, target_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as response:
                if response.status != 200:
                    continue
                content = response.read()
                if content.startswith(b"%PDF-") and len(content) > 1024:
                    with open(target_path, "wb") as f:
                        f.write(content)
                    return True
        except Exception:
            time.sleep(1)
    return False

def process_item(item_type, num):
    if item_type == "C":
        out_name = f"seriec_{num:03d}.pdf"
        out_path = os.path.join(OUTPUT_DIR_C, out_name)
        candidates = get_url_candidates_c(num)
        serie_label = f"Serie C No. {num}"
    else:
        out_name = f"seriea_{num:02d}.pdf"
        out_path = os.path.join(OUTPUT_DIR_A, out_name)
        candidates = get_url_candidates_a(num)
        serie_label = f"Serie A OC-{num}"

    # Si ya está descargado y es válido
    if is_valid_pdf(out_path):
        meta = extract_pdf_metadata(out_path)
        return {
            "serie": serie_label,
            "numero": num,
            "estado": "EXISTENTE",
            "archivo": out_name,
            "ruta": out_path,
            "tamano_kb": round(os.path.getsize(out_path) / 1024, 1),
            "paginas": meta["paginas"],
            "titulo": meta["titulo"],
            "fecha": meta["fecha"],
            "url": candidates[0]
        }

    # Probar candidatos
    for url in candidates:
        if download_file(url, out_path):
            if is_valid_pdf(out_path):
                meta = extract_pdf_metadata(out_path)
                return {
                    "serie": serie_label,
                    "numero": num,
                    "estado": "DESCARGADO",
                    "archivo": out_name,
                    "ruta": out_path,
                    "tamano_kb": round(os.path.getsize(out_path) / 1024, 1),
                    "paginas": meta["paginas"],
                    "titulo": meta["titulo"],
                    "fecha": meta["fecha"],
                    "url": url
                }
            else:
                if os.path.exists(out_path):
                    os.remove(out_path)

    return {
        "serie": serie_label,
        "numero": num,
        "estado": "NO_DISPONIBLE",
        "archivo": "",
        "ruta": "",
        "tamano_kb": 0,
        "paginas": 0,
        "titulo": "",
        "fecha": "",
        "url": ""
    }

def main():
    print("=" * 70)
    print("RELEVAMIENTO Y DESCARGA DE FALLOS - CORTE IDH")
    print("=" * 70)

    # Rango de la Serie C (1 a 610)
    tasks_c = [("C", n) for n in range(1, 611)]
    # Rango de la Serie A (1 a 35)
    tasks_a = [("A", n) for n in range(1, 36)]
    all_tasks = tasks_c + tasks_a

    print(f"Total de documentos a verificar y descargar: {len(all_tasks)}")
    print(f"  - Serie C (Casos Contenciosos): {len(tasks_c)}")
    print(f"  - Serie A (Opiniones Consultivas): {len(tasks_a)}")
    print(f"Carpeta de destino Serie C: {OUTPUT_DIR_C}")
    print(f"Carpeta de destino Serie A: {OUTPUT_DIR_A}")
    print("-" * 70)

    results = []
    descargados = 0
    existentes = 0
    no_disponibles = 0
    t0 = time.time()

    # Descarga paralela con 6 workers
    max_workers = 6
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_item, t[0], t[1]): t for t in all_tasks}
        completed = 0
        total = len(all_tasks)

        for future in as_completed(futures):
            res = future.result()
            results.append(res)
            completed += 1

            if res["estado"] == "DESCARGADO":
                descargados += 1
                titulo_safe = res['titulo'][:35].encode('ascii', errors='replace').decode('ascii')
                sys.stdout.write(f"\r[{completed}/{total}] + OK: {res['serie']} ({res['tamano_kb']} KB) - {titulo_safe}...")
            elif res["estado"] == "EXISTENTE":
                existentes += 1
                sys.stdout.write(f"\r[{completed}/{total}] = YA EXISTE: {res['serie']}                                        ")
            else:
                no_disponibles += 1
                sys.stdout.write(f"\r[{completed}/{total}] - NO DISPONIBLE: {res['serie']}                                  ")
            sys.stdout.flush()

    print("\n" + "-" * 70)
    print(f"Descarga finalizada en {time.time() - t0:.1f} segundos.")
    print(f"Total procesados: {len(results)}")
    print(f"  - Descargados exitosamente: {descargados}")
    print(f"  - Ya existían previamente: {existentes}")
    print(f"  - No disponibles / no emitidos: {no_disponibles}")
    print(f"Total fallos disponibles en disco: {descargados + existentes}")
    print("-" * 70)

    # Ordenar resultados
    def sort_key(r):
        tipo = 0 if "Serie C" in r["serie"] else 1
        return (tipo, r["numero"])

    results.sort(key=sort_key)

    # Guardar catálogo JSON
    json_path = os.path.join(BASE_DIR, "catalogo_fallos.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"Catálogo JSON guardado en: {json_path}")

    # Guardar catálogo CSV
    csv_path = os.path.join(BASE_DIR, "catalogo_fallos.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "serie", "numero", "estado", "archivo", "tamano_kb", "paginas", "titulo", "fecha", "url"
        ])
        writer.writeheader()
        for r in results:
            writer.writerow({
                "serie": r["serie"],
                "numero": r["numero"],
                "estado": r["estado"],
                "archivo": r["archivo"],
                "tamano_kb": r["tamano_kb"],
                "paginas": r["paginas"],
                "titulo": r["titulo"],
                "fecha": r["fecha"],
                "url": r["url"]
            })
    print(f"Catálogo CSV guardado en: {csv_path}")

    # Generar README resumen
    readme_path = os.path.join(BASE_DIR, "README_fallos.md")
    disponibles = [r for r in results if r["estado"] in ("DESCARGADO", "EXISTENTE")]
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("# Colección Oficial de Fallos de la Corte Interamericana de Derechos Humanos\n\n")
        f.write(f"- **Total de fallos descargados:** {len(disponibles)}\n")
        f.write(f"- **Serie C (Casos Contenciosos):** {sum(1 for r in disponibles if 'Serie C' in r['serie'])}\n")
        f.write(f"- **Serie A (Opiniones Consultivas):** {sum(1 for r in disponibles if 'Serie A' in r['serie'])}\n\n")
        f.write("## Catálogo Resumido\n\n")
        f.write("| Serie | Archivo | Tamaño (KB) | Páginas | Título / Caso | Fecha |\n")
        f.write("|-------|---------|-------------|---------|---------------|-------|\n")
        for r in disponibles:
            f.write(f"| {r['serie']} | `{r['archivo']}` | {r['tamano_kb']} | {r['paginas']} | {r['titulo']} | {r['fecha']} |\n")
    print(f"Informe README guardado en: {readme_path}")
    print("=" * 70)

if __name__ == "__main__":
    main()
