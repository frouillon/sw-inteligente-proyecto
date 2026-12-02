import time
import re
import json
import os
import random
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

# ─── CONFIGURACIÓN ────────────────────────────────────────────────
MAX_PAGINAS   = 492
OUTPUT_FILE   = "foro_tripadvisor_completo.xlsx" 
PROGRESO_FILE = "progreso.json"
BLOQUEADOS_FILE = "hilos_bloqueados.json"  # ← NUEVO

def construir_urls(max_paginas):
    urls = []
    for i in range(max_paginas):
        if i == 0:
            urls.append("https://www.tripadvisor.com.pe/ShowForum-g294311-i818-Peru.html")
        else:
            offset = i * 20
            urls.append(f"https://www.tripadvisor.com.pe/ShowForum-g294311-i818-o{offset}-Peru.html")
    return urls

def guardar_progreso(pagina, msg_counter, thread_counter):
    with open(PROGRESO_FILE, "w") as f:
        json.dump({
            "pagina": pagina,
            "msg_counter": msg_counter,
            "thread_counter": thread_counter
        }, f)

def cargar_progreso():
    if os.path.exists(PROGRESO_FILE):
        with open(PROGRESO_FILE, "r") as f:
            datos = json.load(f)
        print(f" Progreso encontrado: retomando desde página {datos['pagina']}")
        return datos["pagina"], datos["msg_counter"], datos["thread_counter"]
    return 1, 1001, 1

# ─── NUEVO: guardar hilo bloqueado ────────────────────────────────
def guardar_hilo_bloqueado(titulo, url_hilo, thread_id):
    bloqueados = []
    if os.path.exists(BLOQUEADOS_FILE):
        with open(BLOQUEADOS_FILE, "r") as f:
            bloqueados = json.load(f)
    urls_existentes = [b["url_hilo"] for b in bloqueados]
    if url_hilo not in urls_existentes:
        bloqueados.append({
            "titulo": titulo,
            "url_hilo": url_hilo,
            "thread_id": thread_id
        })
        with open(BLOQUEADOS_FILE, "w") as f:
            json.dump(bloqueados, f, ensure_ascii=False, indent=2)

def cargar_filas_existentes():
    if os.path.exists(OUTPUT_FILE):
        try:
            wb = load_workbook(OUTPUT_FILE)
            ws = wb.active
            filas = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row[0] is not None:
                    filas.append({
                        "msg_id":    row[0],
                        "thread_id": row[1],
                        "parent_id": row[2],
                        "tipo":      row[3],
                        "tema":      row[4],
                        "url_tema":  row[5],
                        "autor":     row[6],
                        "fecha":     row[7],
                        "texto":     row[8],
                    })
            print(f" Excel existente cargado: {len(filas)} filas previas")
            return filas
        except Exception as e:
            print(f"⚠️  No se pudo cargar Excel existente: {e}")
    return []

def iniciar_driver():
    opciones = Options()
    opciones.add_argument("--start-maximized")
    opciones.add_argument("--disable-blink-features=AutomationControlled")
    opciones.add_argument("--no-sandbox")
    opciones.add_argument("--disable-dev-shm-usage")
    opciones.add_argument("--disable-extensions")
    opciones.add_argument("--remote-debugging-port=9222")
    opciones.add_experimental_option("excludeSwitches", ["enable-automation"])
    opciones.add_experimental_option("useAutomationExtension", False)
    opciones.add_argument(
        "user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
    )
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opciones)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['es-PE','es','en']});
            window.chrome = {runtime: {}};
        """
    })
    return driver

def obtener_hilos_pagina(driver, url):
    hilos = []
    driver.get(url)
    time.sleep(6)
    driver.execute_script("window.scrollTo(0, 400)")
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 800)")
    time.sleep(2)

    soup = BeautifulSoup(driver.page_source, "html.parser")

    if len(driver.page_source) < 5000:
        print(f"     Página bloqueada ({len(driver.page_source)} caracteres)")
        return hilos

    filas = soup.find_all("tr")
    for fila in filas:
        celdas = fila.find_all("td")
        if len(celdas) < 4:
            continue
        link_tag = fila.find("a", href=lambda h: h and "ShowTopic" in h)
        if not link_tag:
            continue
        titulo = link_tag.get_text(strip=True)
        href = link_tag["href"]
        url_hilo = ("https://www.tripadvisor.com.pe" + href
                    if href.startswith("/") else href)
        celda_reply = fila.find("td", class_="reply")
        num_respuestas = 0
        if celda_reply:
            texto_num = celda_reply.get_text(strip=True)
            if texto_num.isdigit():
                num_respuestas = int(texto_num)
        if num_respuestas > 0:
            hilos.append({"titulo": titulo, "url_hilo": url_hilo})

    return hilos

def extraer_mensajes_hilo(driver, url_hilo, titulo, thread_id, msg_counter):
    filas = []
    try:
        driver.get(url_hilo)
        time.sleep(random.uniform(4, 8))  # ← pausa aleatoria (antes era fija)
        driver.execute_script("window.scrollTo(0, 600)")
        time.sleep(2)
        soup = BeautifulSoup(driver.page_source, "html.parser")

        if len(driver.page_source) < 5000:
            print(f"        Hilo bloqueado → guardado para reintento")
            return None, msg_counter  # ← None indica bloqueo

        posts = (
            soup.find_all("div", class_=re.compile(r"postBody|post_body|reviewText|forumPost")) or
            soup.find_all("div", attrs={"data-test-target": re.compile(r"post|reply")}) or
            soup.find_all("p", class_=re.compile(r"post|body|message"))
        )

        autores = soup.find_all(class_=re.compile(r"memberOverlayLink|username|author|member"))
        fechas  = soup.find_all(class_=re.compile(r"postDate|ratingDate|date|posted"))
        original_msg_id = None

        for i, post in enumerate(posts):
            texto = post.get_text(" ", strip=True)
            if len(texto) < 15:
                continue
            autor = autores[i].get_text(strip=True) if i < len(autores) else "Desconocido"
            fecha = fechas[i].get_text(strip=True) if i < len(fechas) else "Sin fecha"
            msg_id = msg_counter

            if i == 0:
                tipo      = "Original"
                parent_id = "NULL"
                original_msg_id = msg_id
            else:
                tipo      = "Respuesta"
                parent_id = original_msg_id if original_msg_id else "NULL"

            filas.append({
                "msg_id":    msg_id,
                "thread_id": thread_id,
                "parent_id": parent_id,
                "tipo":      tipo,
                "tema":      titulo,
                "url_tema":  url_hilo,
                "autor":     autor,
                "fecha":     fecha,
                "texto":     texto,
            })
            msg_counter += 1

    except Exception as e:
        print(f"        Error: {e}")

    return filas, msg_counter

def exportar_excel(todas_las_filas, archivo):
    wb = Workbook()
    ws = wb.active
    ws.title = "foro_tripadvisor_peru"

    headers = ["msg_id", "thread_id", "parent_id", "tipo", "tema", "url_tema", "autor", "fecha", "texto"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(1, col, h)
        c.font = Font(bold=True, color="FFFFFF", name="Arial", size=11)
        c.fill = PatternFill("solid", start_color="1A73E8")
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 20

    anchos = [10, 12, 12, 12, 40, 60, 25, 20, 90]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w

    for fila_num, fila in enumerate(todas_las_filas, 2):
        ws.cell(fila_num, 1, fila["msg_id"])
        ws.cell(fila_num, 2, fila["thread_id"])
        ws.cell(fila_num, 3, fila["parent_id"])
        ws.cell(fila_num, 4, fila["tipo"])
        ws.cell(fila_num, 5, fila["tema"])
        c_url = ws.cell(fila_num, 6, fila["url_tema"])
        c_url.font = Font(color="1A73E8", underline="single", name="Arial")
        ws.cell(fila_num, 7, fila["autor"])
        ws.cell(fila_num, 8, fila["fecha"])
        c_txt = ws.cell(fila_num, 9, fila["texto"])
        c_txt.alignment = Alignment(wrap_text=True, vertical="top")

        color = "FFF9C4" if fila["tipo"] == "Original" else ("F1F8E9" if fila_num % 2 == 0 else "FFFFFF")
        for col in range(1, 10):
            ws.cell(fila_num, col).fill = PatternFill("solid", start_color=color)

    wb.save(archivo)
    print(f"\n✅ Excel guardado: {archivo} ({len(todas_las_filas)} filas)")

def main():
    urls = construir_urls(MAX_PAGINAS)

    pagina_inicio, msg_counter, thread_counter = cargar_progreso()
    todas = cargar_filas_existentes()

    if pagina_inicio > 1:
        print(f"▶  Reanudando desde página {pagina_inicio} ({len(todas)} filas ya guardadas)\n")
    else:
        print(f" Iniciando desde cero\n")

    print(f"📋 Total URLs: {len(urls)}")
    driver = iniciar_driver()

    paginas_bloqueadas_seguidas = 0  # ← NUEVO: contador de bloqueos consecutivos

    try:
        print("\n Scraping iniciado...\n")

        for pagina in range(pagina_inicio, MAX_PAGINAS + 1):
            url = urls[pagina - 1]
            print(f"📄 Página {pagina}/{MAX_PAGINAS}: {url}")
            hilos = obtener_hilos_pagina(driver, url)

            # ─── NUEVO: detectar bloqueos consecutivos ───────────
            if len(hilos) == 0 and len(driver.page_source) < 5000:
                paginas_bloqueadas_seguidas += 1
                if paginas_bloqueadas_seguidas >= 3:
                    print(f"   🛑 {paginas_bloqueadas_seguidas} bloqueos seguidos. Pausa de 5 minutos...")
                    time.sleep(300)
                    paginas_bloqueadas_seguidas = 0
            else:
                paginas_bloqueadas_seguidas = 0  # reset si la página cargó bien
            # ─────────────────────────────────────────────────────

            print(f"   → {len(hilos)} hilos con respuestas")

            for hilo in hilos:
                thread_id = f"T{thread_counter:04d}"
                print(f"    [{thread_id}] {hilo['titulo'][:50]}...")
                filas, msg_counter = extraer_mensajes_hilo(
                    driver, hilo["url_hilo"], hilo["titulo"],
                    thread_id, msg_counter
                )

                # ─── NUEVO: si fue bloqueado, guardar para reintento ───
                if filas is None:
                    guardar_hilo_bloqueado(hilo["titulo"], hilo["url_hilo"], thread_id)
                else:
                    todas.extend(filas)
                # ──────────────────────────────────────────────────────

                thread_counter += 1
                time.sleep(random.uniform(3, 7))  # ← pausa aleatoria (antes era fija)

            # Guardar progreso cada 5 páginas
            if pagina % 5 == 0 and todas:
                exportar_excel(todas, OUTPUT_FILE)
                guardar_progreso(pagina + 1, msg_counter, thread_counter)
                print(f"   💾 Progreso guardado en página {pagina} ({len(todas)} filas)")

            # ─── NUEVO: pausa larga cada 20 páginas ──────────────
            if pagina % 20 == 0:
                print(f"   ⏸️  Pausa anti-bloqueo de 2 minutos (página {pagina})...")
                time.sleep(120)
            else:
                time.sleep(random.uniform(3, 6))
            # ─────────────────────────────────────────────────────

    except KeyboardInterrupt:
        print("\n⏸️  Scraping pausado por el usuario.")
        if todas:
            exportar_excel(todas, OUTPUT_FILE)
            guardar_progreso(pagina, msg_counter, thread_counter)
            print(f"💾 Progreso guardado en página {pagina}. Ejecuta de nuevo para continuar.")

    finally:
        driver.quit()

    print(f"\n Total filas: {len(todas)}")
    if todas:
        exportar_excel(todas, OUTPUT_FILE)
        if pagina == MAX_PAGINAS and os.path.exists(PROGRESO_FILE):
            os.remove(PROGRESO_FILE)
            print(" ¡Scraping completado! Archivo de progreso eliminado.")

if __name__ == "__main__":
    main()
