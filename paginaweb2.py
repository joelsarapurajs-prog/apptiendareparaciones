import hashlib
import os
import re
import time
from collections import deque
from io import BytesIO
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
import mysql.connector

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# Configuración de conexión a MySQL
db_config = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', '2809'),
    'database': os.environ.get('DB_NAME', 'tienda_reparaciones')
}

CARPETA_IMAGENES = 'static/imagenes'
os.makedirs(CARPETA_IMAGENES, exist_ok=True)

MARGEN_GANANCIA = 3000.00
ANCHO_MINIMO_PX = 250

HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
}

# Reglas de clasificación exacta con límites de palabra
RE_MOTO = re.compile(r"\bmotorola\b|\bmotrola\b|\bmoto\s+(?:[egzcx]\d*|one)\b")
RE_APPLE = re.compile(r"\b(?:iphone|apple|ipad|airpods|magsafe)\b")
RE_XIAOMI = re.compile(r"\b(?:xiaomi|redmi|poco)\b")
RE_TCL = re.compile(r"\b(?:tcl|alcatel)\b")
RE_ZTE = re.compile(r"\b(?:zte|nubia)\b")
RE_LG = re.compile(r"\blg\b")
RE_JBL = re.compile(r"\bjbl\b")
RE_SAMSUNG_EXPLICITO = re.compile(r"\b(?:samsung|galaxy)\b")
RE_SAMSUNG_MODELOS = re.compile(
    r"\b(?:a0[1-7][se]?|a1[0-7][s]?|a2[0-6][s]?|a3[0-6][s]?|a5[0-7][s]?|a7[0-3]|"
    r"j[1-8]|j\d{3}|m1[0-3]|m23|m33|m52|s[5-9]|s10|s2[0-5]|g530|g532|g950|g960|g98[56]|g99[18])\b"
)
RE_NO_ES_CEL_SAMSUNG = re.compile(r"\b(?:toner|drum|cooler|gabinete|fuente|teclado|mouse|ssd|ram|silla|tv)\b")

RE_HERR_EQUIP = re.compile(
    r"\b(?:plancha separadora|camara termica|cámara térmica|estacion de soldado|estación de soldado|"
    r"multimetro|multímetro|tester usb|cable tester|boot power|reactivador de baterias|reactivador de baterías|"
    r"programadora jc|lampara uv|lámpara uv|fuente multicargador)\b"
)
RE_HERR_SOLDADURA = re.compile(
    r"\b(?:soldador|cautin|cautín|estano|estaño|flux|malla desoldante|sopapa desoldador|"
    r"mascara uv|máscara uv|hilo jumper|limpiador punta)\b"
)
RE_HERR_MANO = re.compile(
    r"\b(?:destornillador|destornilladores|destornallidor|pinza brusela|brusela|tweezer|"
    r"espatula|espátula|espatulas|espátulas|bisturi|bisturí|cuchillas bisturi|alicate|"
    r"spudger|palito metalico|pua relife|rompe vidrio|cepillo doble|kit 3 cepillos|"
    r"kit de herramientas|organizador de herramientas|caja organizadora|manta antiestatica|manta antiestática|"
    r"guantes antiestatica|guantes antiestática|sopapa ventosa|mango con bisturies)\b"
)
RE_HERR_INSUMOS = re.compile(
    r"\b(?:alcohol isopropilico|alcohol isopropílico|dispensador.*alcohol|pegamento|"
    r"b7000|t7000|cp-0001|cp-0002|cinta kapton|pasta termica|pasta térmica|"
    r"quick air|aire comprimido|quick cold|jet clean|screen cleaner|limpia pantallas|"
    r"removedor de flux|jugo de pitufo|removedor de sulfato)\b"
)
RE_FUNDAS = re.compile(r"\bfunda\b")
RE_TEMPLADOS = re.compile(r"\b(?:vidrio templado|film hidrogel|film blindado)\b")

RE_REP_MODULO = re.compile(r"\b(?:modulo|módulo|display|pantalla|touch)\b")
RE_REP_BATERIA = re.compile(r"\b(?:bateria|batería)\b")
RE_REP_PIN_FLEX = re.compile(
    r"\b(?:pin de carga|pin carga|placa de carga|placa carga|flex|dock flex|"
    r"puerto de carga|centro de carga|conector de carga)\b"
)
RE_REP_TAPA_CAM = re.compile(
    r"\b(?:tapa trasera|tapa iphone|tapa samsung|lente de camara|lente de cámara|"
    r"camara principal|cámara principal|camara frontal|cámara frontal|camara trasera|cámara trasera|"
    r"chasis|huella|antena wifi|boton plastico|botón plástico|set tornillos|sello de agua|glass vidrio)\b"
)
RE_REP_AUDIO_INT = re.compile(
    r"\b(?:parlante altavoz|parlante auricular|microfono motorola|micrófono motorola|microfono samsung)\b"
)

RE_AUDIO_AURI = re.compile(r"\b(?:auricular|auriculares|airpods|earbuds|tws)\b")
RE_AUDIO_PARLANTE = re.compile(r"\b(?:parlante|parlantes|soundbar|bocina)\b")
RE_AUDIO_MIC = re.compile(r"\b(?:microfono|micrófono)\b")

RE_ENERGIA_ESTAB = re.compile(r"\b(?:estabilizador|ups|zapatilla)\b")
RE_ENERGIA_PB_PILAS = re.compile(r"\b(?:power bank|cargador portatil|cargador portátil|pila|pilas)\b")
RE_ENERGIA_NOTEBOOK = re.compile(r"\bcargador.*notebook\b|\bfuente.*(?:switching|vapex|5v|9v|12v)\b")
RE_ENERGIA_CARGADOR = re.compile(r"\b(?:cargador|base carga rapida|base carga rápida)\b")

RE_CABLE_VIDEO = re.compile(r"\b(?:hdmi|vga|displayport|minidisplayport|rca|auxiliar|jack 3\.5|plug 3\.5|audio video)\b")
RE_CABLE_RED_DATOS = re.compile(r"\b(?:cable de red|rj45|hub|otg|splitter|serial db9|lector memorias|adaptador lector|adaptador usb|usb a sata)\b")
RE_CABLE_GENERAL = re.compile(r"\b(?:cable|adaptador|conversor)\b")

RE_PC_GAMING = re.compile(
    r"\b(?:joystick|consola gamer|volante noga|silla gamer|mouse|mouse pad|teclado|web cam|webcam|"
    r"disco ssd|memoria ddr|memoria sodimm|memoria ram|gabinete|cooler|fan cooler|water cooling|"
    r"mother gigabyte|pc escritorio|controlador argb|soporte placa video)\b"
)
RE_PC_REDES_CAM = re.compile(
    r"\b(?:extensor de rango|repetidor|receptor usb|receptor bluetooth|receptor de audio|"
    r"trasmisor fm|transmisor fm|carplay|tapo c\d+|camara ip|cámara ip|micro sd|pen drive|pendrive)\b"
)
RE_PC_TONER = re.compile(r"\b(?:toner|tóner|drum|drump)\b")


def detectar_marca(nombre):
    txt = (nombre or "").lower()
    if RE_APPLE.search(txt):
        return "apple"
    if RE_MOTO.search(txt):
        return "motorola"
    if RE_XIAOMI.search(txt):
        return "xiaomi"
    if RE_TCL.search(txt):
        return "tcl"
    if RE_ZTE.search(txt):
        return "zte"
    if RE_JBL.search(txt):
        return "jbl"
    if RE_LG.search(txt):
        return "lg"
    if RE_SAMSUNG_EXPLICITO.search(txt):
        return "samsung"
    if not RE_NO_ES_CEL_SAMSUNG.search(txt) and RE_SAMSUNG_MODELOS.search(txt):
        return "samsung"
    return "otras"


def clasificar_producto(nombre, url_producto=""):
    txt = (nombre or "").lower()
    marca = detectar_marca(nombre)

    if RE_HERR_EQUIP.search(txt):
        return "herramientas_insumos", "equipamiento_taller", marca
    if RE_HERR_SOLDADURA.search(txt):
        return "herramientas_insumos", "soldadura_flux", marca
    if RE_HERR_MANO.search(txt):
        return "herramientas_insumos", "herramientas_mano", marca
    if RE_HERR_INSUMOS.search(txt):
        return "herramientas_insumos", "pegamentos_insumos", marca

    if RE_TEMPLADOS.search(txt):
        return "fundas_templados", "templados_hidrogel", marca
    if RE_FUNDAS.search(txt) and "joystick" not in txt:
        return "fundas_templados", "fundas", marca

    if RE_REP_PIN_FLEX.search(txt):
        return "repuestos", "pin_flex", marca
    if RE_REP_AUDIO_INT.search(txt):
        return "repuestos", "audio_mic_interno", marca
    if RE_REP_TAPA_CAM.search(txt) and "web cam" not in txt:
        return "repuestos", "tapa_camara", marca
    if RE_REP_MODULO.search(txt) and "displayport" not in txt and "minidisplayport" not in txt:
        return "repuestos", "modulo_pantalla", marca
    if RE_REP_BATERIA.search(txt) and "pila" not in txt and "cargador universal" not in txt:
        return "repuestos", "bateria", marca

    if RE_AUDIO_AURI.search(txt):
        return "auriculares_parlantes", "auriculares", marca
    if RE_AUDIO_PARLANTE.search(txt) and "gabinete" not in txt:
        return "auriculares_parlantes", "parlantes", marca
    if RE_AUDIO_MIC.search(txt) and "web cam" not in txt:
        return "auriculares_parlantes", "microfonos", marca

    if RE_PC_TONER.search(txt):
        return "computacion_gaming", "toners_impresion", marca
    if RE_PC_GAMING.search(txt) and "cable carga joystick" not in txt:
        if any(k in txt for k in ("joystick", "consola", "volante", "silla gamer", "base carga")):
            return "computacion_gaming", "gaming_consolas", marca
        if any(k in txt for k in ("disco ssd", "memoria")):
            return "computacion_gaming", "almacenamiento_ram", marca
        return "computacion_gaming", "perifericos_pc", marca
    if RE_PC_REDES_CAM.search(txt):
        if any(k in txt for k in ("micro sd", "pen drive", "pendrive")):
            return "computacion_gaming", "almacenamiento_ram", marca
        return "computacion_gaming", "redes_camaras", marca

    if RE_ENERGIA_ESTAB.search(txt):
        return "cargadores_energia", "estabilizadores_zapatillas", marca
    if RE_ENERGIA_PB_PILAS.search(txt):
        return "cargadores_energia", "powerbank_pilas", marca
    if RE_ENERGIA_NOTEBOOK.search(txt) or ("cargador" in txt and any(k in txt for k in ("macbook", "dell", "lenovo", "hp", "asus", "acer"))):
        return "cargadores_energia", "fuentes_notebook", marca
    if RE_ENERGIA_CARGADOR.search(txt) and "cable adaptador" not in txt:
        return "cargadores_energia", "cargadores_celular", marca

    if RE_CABLE_VIDEO.search(txt):
        return "cables_adaptadores", "hdmi_video_audio", marca
    if RE_CABLE_RED_DATOS.search(txt):
        return "cables_adaptadores", "redes_datos", marca
    if RE_CABLE_GENERAL.search(txt):
        if "lightning" in txt or ("iphone" in txt and "tipo c a tipo c" not in txt):
            return "cables_adaptadores", "lightning", marca
        if any(k in txt for k in ("tipo c", "type-c", "type c", "usb-c", "usb c")):
            return "cables_adaptadores", "tipo_c", marca
        if any(k in txt for k in ("micro usb", "v8")):
            return "cables_adaptadores", "micro_usb", marca
        return "cables_adaptadores", "general", marca

    return "otros", "general", marca


def _normalizar_host(host):
    host = (host or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def _normalizar_url_producto(url):
    if not url:
        return ""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def limpiar_precio(texto_precio):
    if not texto_precio:
        return 0.0
    limpio = re.sub(r"[^\d,.-]", "", str(texto_precio)).strip()
    if not limpio:
        return 0.0
    if "," in limpio and "." in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif "," in limpio:
        limpio = limpio.replace(",", ".")
    elif limpio.count(".") > 1:
        limpio = limpio.replace(".", "")
    elif re.match(r"^\d+\.\d{3}$", limpio):
        limpio = limpio.replace(".", "")
    try:
        return float(limpio)
    except ValueError:
        return 0.0


def _limpiar_url_imagen(url, url_base=None):
    if not url:
        return None
    u = str(url).strip()
    if not u or u.startswith("data:image") or u.startswith("#"):
        return None
    if "{width}" in u:
        u = u.replace("{width}", "640")
    if u.startswith("//"):
        u = "https:" + u
    elif url_base and not u.startswith(("http://", "https://")):
        u = urljoin(url_base, u)
    return u


def _es_imagen_valida(url):
    if not url:
        return False
    low = url.lower().strip()
    if not low or low.startswith("data:image") or low.startswith("#"):
        return False
    bloqueados = (
        "/themes/",
        "empty-placeholder",
        "placeholder",
        "no-image",
        "sin-imagen",
        "spinner",
        "loading.gif",
    )
    if any(b in low for b in bloqueados):
        return False
    if "logo-" in low and "/products/" not in low:
        return False
    return True


def _elegir_mayor_de_srcset(srcset_val, url_base=None):
    mejor_url = None
    mejor_peso = -1.0

    for parte in srcset_val.split(","):
        pedazos = parte.strip().split()
        if not pedazos:
            continue
        url = _limpiar_url_imagen(pedazos[0], url_base=url_base)
        if not _es_imagen_valida(url):
            continue

        peso = 0.0
        if len(pedazos) > 1:
            desc = pedazos[1].strip().lower()
            match_w = re.match(r"^(\d+)w$", desc)
            match_x = re.match(r"^([\d.]+)x$", desc)
            if match_w:
                peso = float(match_w.group(1))
            elif match_x:
                peso = float(match_x.group(1)) * 1000.0

        if peso >= mejor_peso:
            mejor_peso = peso
            mejor_url = url

    return mejor_url


def _extraer_url_de_elemento(el, url_base=None):
    if not el:
        return None

    for attr_set in ("data-srcset", "srcset"):
        srcset = (el.get(attr_set) or "").strip()
        if srcset:
            url_grande = _elegir_mayor_de_srcset(srcset, url_base=url_base)
            if url_grande:
                return url_grande

    atributos = (
        "data-large-src",
        "data-zoom-image",
        "data-src",
        "data-lazy-src",
        "data-original",
        "data-image",
        "href",
        "src",
    )
    for attr in atributos:
        valor_raw = (el.get(attr) or "").strip()
        if not valor_raw or valor_raw.startswith("data:image") or valor_raw.startswith("#"):
            continue
        if attr == "href" and not re.search(r"\.(jpg|jpeg|png|webp|gif)(\?|$)", valor_raw.lower()):
            continue
        url_limpia = _limpiar_url_imagen(valor_raw, url_base=url_base)
        if _es_imagen_valida(url_limpia):
            return url_limpia

    return None


def obtener_url_imagen(img_el, contenedor=None, url_base=None):
    url = _extraer_url_de_elemento(img_el, url_base=url_base)
    if url:
        return url

    if contenedor is not None:
        candidatos = contenedor.select(
            "img.js-product-slide-img, img.js-item-image, "
            "img[data-srcset], img[data-src], img[srcset], img[data-lazy-src], img[src], "
            "a[data-fancybox='product-gallery'], a[data-zoom-image], "
            "a[href*='.jpg'], a[href*='.jpeg'], a[href*='.png'], a[href*='.webp']"
        )
        for cand in candidatos:
            url_cand = _extraer_url_de_elemento(cand, url_base=url_base)
            if url_cand:
                return url_cand

    return None


def descargar_imagen(url_img, nombre_archivo, session=None, reintentos=3):
    url_img = _limpiar_url_imagen(url_img)
    if not _es_imagen_valida(url_img):
        return ""

    ruta_local = os.path.join(CARPETA_IMAGENES, nombre_archivo).replace("\\", "/")

    if os.path.exists(ruta_local) and os.path.getsize(ruta_local) > 200:
        return ruta_local

    cliente = session or requests
    headers = {
        "User-Agent": HEADERS_HTTP["User-Agent"],
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }

    for intento in range(1, reintentos + 1):
        try:
            respuesta = cliente.get(url_img, headers=headers, timeout=15)
            content_type = (respuesta.headers.get("Content-Type") or "").lower()
            if (
                respuesta.status_code == 200
                and respuesta.content
                and len(respuesta.content) > 200
                and "text/html" not in content_type
            ):
                contenido = respuesta.content

                if HAS_PIL:
                    try:
                        with Image.open(BytesIO(contenido)) as im:
                            ancho, alto = im.size
                            if ancho < ANCHO_MINIMO_PX:
                                print(f"Aviso: imagen chica ({ancho}x{alto}) en {url_img}")
                    except Exception:
                        pass

                with open(ruta_local, "wb") as f:
                    f.write(contenido)
                return ruta_local
        except Exception as e:
            if intento == reintentos:
                print(f"Error descargando imagen {url_img}: {e}")
            else:
                time.sleep(0.5 * intento)

    return ""


def _es_url_util(url_base, enlace_abs):
    base_host = _normalizar_host(urlparse(url_base).netloc)
    parsed = urlparse(enlace_abs)
    if _normalizar_host(parsed.netloc) != base_host:
        return False

    ruta = parsed.path.lower()
    if ruta in ("/productos", "/productos/"):
        return False

    excluidos = (
        "/cart", "/checkout", "/account", "/login", "/registro",
        "/buscar", "/search", "/contacto", "/nosotros", "/politica",
        "/terminos", "/preguntas-frecuentes", "/envios",
        ".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg", ".pdf", ".xml", ".css", ".js", ".md"
    )
    if any(ex in ruta for ex in excluidos):
        return False

    return True


def _extraer_urls_sitemap(url_sitemap, session, limite=5000):
    encontradas = []
    por_visitar = deque([url_sitemap])
    vistos_xml = set()

    while por_visitar and len(encontradas) < limite:
        actual = por_visitar.popleft()
        if actual in vistos_xml:
            continue
        vistos_xml.add(actual)

        try:
            r = session.get(actual, timeout=15)
            if r.status_code != 200 or not r.text:
                continue
            locs = re.findall(r"<loc>\s*(.*?)\s*</loc>", r.text, flags=re.IGNORECASE)
            for loc in locs:
                loc = loc.strip()
                if not loc:
                    continue
                if loc.endswith(".xml") and loc not in vistos_xml:
                    por_visitar.append(loc)
                else:
                    encontradas.append(loc)
                    if len(encontradas) >= limite:
                        break
        except Exception as e:
            print(f"Error leyendo sitemap {actual}: {e}")

    return encontradas


def _extraer_desde_ficha_producto(soup, url_pagina):
    ruta = urlparse(url_pagina).path.lower()
    if ruta in ("/productos", "/productos/"):
        return None

    titulo_el = soup.select_one('h1.js-product-name, h1.product-name, h1')
    precio_el = soup.select_one('.js-price-display, .product-price, [data-price], .price')

    if not titulo_el:
        return None

    nombre = titulo_el.get_text(strip=True)
    if not nombre or nombre.lower() == "productos":
        return None

    precio_base = limpiar_precio(precio_el.get_text()) if precio_el else 0.0
    if precio_base <= 0:
        print(f"Aviso: ficha sin precio válido en {url_pagina} ({nombre})")
        return None

    selectores_imagen = (
        'img.js-product-slide-img',
        '.js-product-slide img',
        '.js-swiper-product img',
        'a[data-fancybox="product-gallery"]',
        '.js-product-img img',
        'img.js-product-img',
        '.product-photo img',
        '.cloud-zoom-gallery img',
        '.js-product-detail img',
        '.product-detail img',
    )

    url_img = None
    for sel in selectores_imagen:
        for candidato in soup.select(sel):
            url_img = _extraer_url_de_elemento(candidato, url_base=url_pagina)
            if url_img:
                break
        if url_img:
            break

    if not url_img:
        for meta_sel in ('meta[property="og:image"]', 'meta[name="twitter:image"]'):
            meta_el = soup.select_one(meta_sel)
            if meta_el:
                cand_meta = _limpiar_url_imagen(meta_el.get("content"), url_base=url_pagina)
                if _es_imagen_valida(cand_meta):
                    url_img = cand_meta
                    break

    return nombre, precio_base, url_img, _normalizar_url_producto(url_pagina)


def _guardar_producto(cursor, nombre, precio_base, url_img, url_producto, session=None):
    url_producto = _normalizar_url_producto(url_producto)
    precio_final = precio_base + MARGEN_GANANCIA
    hash_url = hashlib.md5(url_producto.encode("utf-8")).hexdigest()[:16]
    nombre_img = f"prod_{hash_url}.jpg"

    ruta_img = descargar_imagen(url_img, nombre_img, session=session) if url_img else ""
    categoria, subtipo, marca = clasificar_producto(nombre, url_producto)

    sql = """
        INSERT INTO productos (nombre, precio_proveedor, precio_venta, imagen_ruta, url_origen, categoria, subtipo, marca)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            precio_proveedor = VALUES(precio_proveedor),
            precio_venta = VALUES(precio_venta),
            imagen_ruta = COALESCE(NULLIF(VALUES(imagen_ruta), ''), imagen_ruta),
            categoria = IF(clasificacion_manual = 1, categoria, VALUES(categoria)),
            subtipo = IF(clasificacion_manual = 1, subtipo, VALUES(subtipo)),
            marca = IF(clasificacion_manual = 1, marca, VALUES(marca))
    """
    cursor.execute(sql, (nombre, precio_base, precio_final, ruta_img, url_producto, categoria, subtipo, marca))


def sincronizar_catalogo(url_catalogo):
    session = requests.Session()
    session.headers.update(HEADERS_HTTP)

    conexion = mysql.connector.connect(**db_config)
    cursor = conexion.cursor()

    cola_paginas = deque([url_catalogo])
    paginas_visitadas = set()
    urls_vistas = set()
    nombres_vistos = set()

    url_sitemap = urljoin(url_catalogo.rstrip("/") + "/", "sitemap.xml")
    urls_sitemap = _extraer_urls_sitemap(url_sitemap, session, limite=5000)
    if urls_sitemap:
        print(f"Sitemap detectado: {len(urls_sitemap)} URLs encontradas")
        urls_ordenadas = sorted(
            urls_sitemap,
            key=lambda u: 0 if "/productos/" in urlparse(u).path.lower() else 1,
        )
        for u in urls_ordenadas:
            if _es_url_util(url_catalogo, u) and u not in paginas_visitadas:
                cola_paginas.append(u)
        print(f"URLs útiles encoladas desde sitemap: {len(cola_paginas) - 1}")
    else:
        print("Sitemap no encontrado o sin URLs.")

    while cola_paginas:
        url_pagina = cola_paginas.popleft()
        if url_pagina in paginas_visitadas:
            continue
        paginas_visitadas.add(url_pagina)

        try:
            resp = session.get(url_pagina, timeout=15)
        except Exception as e:
            print(f"Error al pedir {url_pagina}: {e}")
            continue

        if resp.status_code != 200:
            continue

        soup = BeautifulSoup(resp.text, 'html.parser')
        ruta_actual = urlparse(url_pagina).path.lower()

        if "/productos/" in ruta_actual and ruta_actual not in ("/productos", "/productos/"):
            ficha = _extraer_desde_ficha_producto(soup, url_pagina)
            if ficha:
                nombre, precio_base, url_img, url_producto = ficha
                clave_nombre = nombre.lower()
                if url_producto not in urls_vistas and clave_nombre not in nombres_vistos:
                    urls_vistas.add(url_producto)
                    nombres_vistos.add(clave_nombre)
                    _guardar_producto(cursor, nombre, precio_base, url_img, url_producto, session=session)
            if len(paginas_visitadas) % 25 == 0:
                conexion.commit()
                print(
                    f"Progreso -> Páginas visitadas: {len(paginas_visitadas)} | "
                    f"Productos únicos: {len(urls_vistas)} | Cola: {len(cola_paginas)}"
                )
            continue

        items = soup.select('.item-product, .product-item, .js-item-product')
        if items:
            print(f"Listado {url_pagina} -> Items: {len(items)} | Cola: {len(cola_paginas)}")
            for idx, item in enumerate(items):
                titulo_el = item.select_one('.item-name, .product-title, h2, h3')
                precio_el = item.select_one('.item-price, .price, .js-price-display')
                img_el = item.select_one('img.js-item-image, img')
                link_el = item.select_one('a')

                if not (titulo_el and precio_el):
                    continue

                nombre = titulo_el.get_text(strip=True)
                clave_nombre = nombre.lower()
                precio_base = limpiar_precio(precio_el.get_text())
                if not nombre or precio_base <= 0:
                    continue

                href_prod = link_el.get('href').strip() if link_el and link_el.get('href') else ''
                url_producto = _normalizar_url_producto(urljoin(url_pagina, href_prod)) if href_prod else f"{url_pagina}#{idx}"

                if url_producto in urls_vistas or clave_nombre in nombres_vistos:
                    continue
                urls_vistas.add(url_producto)
                nombres_vistos.add(clave_nombre)

                url_img = obtener_url_imagen(img_el, contenedor=item, url_base=url_pagina)
                _guardar_producto(cursor, nombre, precio_base, url_img, url_producto, session=session)

        if len(paginas_visitadas) % 25 == 0:
            conexion.commit()
            print(
                f"Progreso -> Páginas visitadas: {len(paginas_visitadas)} | "
                f"Productos únicos: {len(urls_vistas)} | Cola: {len(cola_paginas)}"
            )

    conexion.commit()
    cursor.close()
    conexion.close()
    session.close()
    print(
        f"Sincronización finalizada. Páginas visitadas: {len(paginas_visitadas)} | "
        f"Total productos únicos: {len(urls_vistas)}"
    )


if __name__ == '__main__':
    sincronizar_catalogo("https://www.bgpinamar.com.ar")
    sincronizar_catalogo("https://www.bgpinamar.com.ar")