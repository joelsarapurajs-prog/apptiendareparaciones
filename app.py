import hashlib
import math
import os
import random
import re
import urllib.parse
import mysql.connector
from mysql.connector import pooling
from flask import Flask, Response, render_template_string, request, send_from_directory

app = Flask(__name__)

db_config = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "3306")),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", "2809"),
    "database": os.environ.get("DB_NAME", "tienda_reparaciones"),
}

if os.environ.get("DB_SSL", "false").lower() == "true":
    import certifi
    db_config["ssl_ca"] = certifi.where()
    db_config["ssl_disabled"] = False

_db_pool = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARPETA_IMAGENES = os.path.realpath(os.path.join(BASE_DIR, "static", "imagenes"))

PRODUCTOS_POR_PAGINA = 20

# Datos de contacto y ubicación de ARIA
UBICACION_LOCAL = "Villa Gesell, Buenos Aires"
INSTAGRAM_USER = "Joelarian05"
INSTAGRAM_URL = f"https://www.instagram.com/{INSTAGRAM_USER}/"
WHATSAPP_NUMERO = "2255606843"
WHATSAPP_WA_NUMERO = "549" + re.sub(r"\D", "", WHATSAPP_NUMERO)
EMAIL_CONTACTO = os.environ.get("EMAIL_CONTACTO", "aria.reparaciones@gmail.com")  # Cambiá este Gmail por el tuyo real

# Mano de obra base por tipo de reparación (en ARS)
MANO_DE_OBRA = {
    "pantalla": 18000.0,
    "bateria": 12000.0,
    "pin_carga": 14000.0,
    "tapa_camara": 10000.0,
}

TIPOS_REPARACION = (
    (
        "pantalla",
        "Cambio de Módulo / Pantalla",
        "Repuesto sin marco (más económico) + Mano de obra · Si el marco está dañado se cambia aparte",
    ),
    (
        "bateria",
        "Cambio de Batería",
        "Batería compatible/original + Mano de obra incluida",
    ),
    (
        "pin_carga",
        "Pin / Placa / Flex de carga",
        "Pin, placa o flex de carga + Mano de obra incluida",
    ),
    (
        "tapa_camara",
        "Tapa / Cámaras",
        "Tapa trasera o lente de cámara + Mano de obra incluida",
    ),
)

MODELOS_SUGERIDOS = (
    "Motorola G14",
    "Motorola E22",
    "Samsung A51",
    "iPhone 11",
    "Redmi Note 12",
)

CATEGORIAS = (
    ("repuestos", "Repuestos"),
    ("auriculares_parlantes", "Audio y Auriculares"),
    ("cables_adaptadores", "Cables y Adaptadores"),
    ("cargadores_energia", "Cargadores y Energía"),
    ("fundas_templados", "Fundas y Templados"),
    ("herramientas_insumos", "Herramientas e Insumos"),
    ("computacion_gaming", "PC, Gaming y Redes"),
    ("otros", "Otros"),
)
CATEGORIAS_VALIDAS = {slug for slug, _ in CATEGORIAS}
MAPA_TITULOS_CATEGORIAS = dict(CATEGORIAS)

MARCAS = (
    ("todas", "Todas las marcas"),
    ("motorola", "Motorola"),
    ("samsung", "Samsung"),
    ("apple", "Apple / iPhone"),
    ("xiaomi", "Xiaomi / Redmi"),
    ("lg", "LG"),
    ("tcl", "TCL / Alcatel"),
    ("zte", "ZTE"),
    ("jbl", "JBL"),
    ("otras", "Otras marcas"),
)
MARCAS_VALIDAS = {slug for slug, _ in MARCAS}
MAPA_MARCAS = dict(MARCAS)

SUBTIPOS_POR_CATEGORIA = {
    "repuestos": (
        ("todos", "Todos los repuestos"),
        ("modulo_pantalla", "Módulos / Pantallas"),
        ("bateria", "Baterías"),
        ("pin_flex", "Pin / Placa / Flex"),
        ("tapa_camara", "Tapas / Cámaras"),
        ("audio_mic_interno", "Parlantes / Mic internos"),
        ("general", "Otros repuestos"),
    ),
    "auriculares_parlantes": (
        ("todos", "Todo audio"),
        ("auriculares", "Auriculares / TWS"),
        ("parlantes", "Parlantes"),
        ("microfonos", "Micrófonos"),
        ("general", "Otros de audio"),
    ),
    "cables_adaptadores": (
        ("todos", "Todos los cables y adaptadores"),
        ("tipo_c", "Tipo C"),
        ("lightning", "Lightning / iPhone"),
        ("micro_usb", "Micro USB / V8"),
        ("hdmi_video_audio", "HDMI / VGA / DisplayPort / Audio"),
        ("redes_datos", "Red / USB / OTG / Hubs"),
        ("general", "Otros cables / adaptadores"),
    ),
    "cargadores_energia": (
        ("todos", "Todo cargadores y energía"),
        ("cargadores_celular", "Cargadores de celular / Auto"),
        ("fuentes_notebook", "Fuentes y Cargadores Notebook"),
        ("powerbank_pilas", "Power Banks y Pilas"),
        ("estabilizadores_zapatillas", "Estabilizadores / UPS / Zapatillas"),
        ("general", "Otros de energía"),
    ),
    "fundas_templados": (
        ("todos", "Todas las fundas y templados"),
        ("fundas", "Fundas"),
        ("templados_hidrogel", "Vidrios Templados e Hidrogel"),
        ("general", "Otros protectores"),
    ),
    "herramientas_insumos": (
        ("todos", "Todas las herramientas e insumos"),
        ("soldadura_flux", "Soldadura / Estaño / Flux"),
        ("herramientas_mano", "Destornilladores / Pinzas / Bisturíes"),
        ("pegamentos_insumos", "Pegamentos / Alcohol / Cintas"),
        ("equipamiento_taller", "Estaciones / Planchas / Testers"),
        ("general", "Otros insumos"),
    ),
    "computacion_gaming": (
        ("todos", "Todo PC, Gaming y Redes"),
        ("gaming_consolas", "Joysticks / Consolas / Gaming"),
        ("perifericos_pc", "Mouse / Teclados / Webcams"),
        ("almacenamiento_ram", "SSD / RAM / Memorias / Pendrives"),
        ("redes_camaras", "WiFi / Redes / Cámaras IP"),
        ("toners_impresion", "Toners / Impresión"),
        ("general", "Otros PC / Hardware"),
    ),
    "otros": (
        ("todos", "Todos"),
        ("general", "General"),
    ),
}

MAPA_SUBTIPOS_GLOBAL = {
    sub_slug: sub_label
    for lista in SUBTIPOS_POR_CATEGORIA.values()
    for sub_slug, sub_label in lista
}

VARIANTES_ESTRICTAS = (
    "pro", "max", "plus", "mini", "ultra", "lite", "fe", "neo",
    "power", "play", "core", "prime", "edge", "fusion", "activ", "se",
)
ALIASES_MARCA_COTIZADOR = {
    "iphone": "apple",
    "apple": "apple",
    "ipad": "apple",
    "samsung": "samsung",
    "galaxy": "samsung",
    "motorola": "motorola",
    "moto": "motorola",
    "xiaomi": "xiaomi",
    "redmi": "xiaomi",
    "poco": "xiaomi",
    "lg": "lg",
    "tcl": "tcl",
    "alcatel": "tcl",
    "zte": "zte",
}

PALMERAS_FONDO = (
    {"top": "12%", "left": "6%", "size": 46, "delay": "0s", "dur": "16s", "color": "#22D3EE", "op": 0.16},
    {"top": "24%", "left": "88%", "size": 58, "delay": "-3s", "dur": "19s", "color": "#EC4899", "op": 0.14},
    {"top": "42%", "left": "14%", "size": 40, "delay": "-6s", "dur": "14s", "color": "#C084FC", "op": 0.15},
    {"top": "58%", "left": "82%", "size": 50, "delay": "-9s", "dur": "21s", "color": "#22D3EE", "op": 0.15},
    {"top": "74%", "left": "9%", "size": 54, "delay": "-2s", "dur": "18s", "color": "#34D399", "op": 0.13},
    {"top": "82%", "left": "70%", "size": 44, "delay": "-11s", "dur": "17s", "color": "#EC4899", "op": 0.14},
    {"top": "34%", "left": "48%", "size": 36, "delay": "-7s", "dur": "20s", "color": "#8B5CF6", "op": 0.12},
)


@app.after_request
def agregar_headers_seguridad(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def formato_ars(valor: float) -> str:
    return "$ " + f"{float(valor or 0.0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _obtener_conexion():
    global _db_pool
    if _db_pool is None:
        _db_pool = pooling.MySQLConnectionPool(
            pool_name="aria_pool",
            pool_size=5,
            connection_timeout=5,
            **db_config,
        )
    conexion = _db_pool.get_connection()
    try:
        conexion.ping(reconnect=True, attempts=2, delay=1)
    except mysql.connector.Error:
        conexion.reconnect(attempts=2, delay=1)
    return conexion


def _resolver_img_url(imagen_ruta: str) -> str:
    img_raw = (imagen_ruta or "").strip().replace("\\", "/")
    if img_raw.startswith("static/imagenes/"):
        img_nombre = os.path.basename(img_raw.split("static/imagenes/", 1)[1])
        return f"/imagenes/{img_nombre}" if img_nombre else ""
    if img_raw.startswith(("https://", "http://")):
        return img_raw
    if img_raw.startswith("/imagenes/"):
        img_nombre = os.path.basename(img_raw)
        return f"/imagenes/{img_nombre}" if img_nombre else ""
    if img_raw:
        return f"/imagenes/{os.path.basename(img_raw)}"
    return ""


def _formatear_fila_producto(fila: dict) -> dict:
    cat_slug = fila.get("categoria") or "otros"
    sub_slug = fila.get("subtipo") or "general"
    marca_slug = fila.get("marca") or "otras"
    precio_venta = float(fila.get("precio_venta") or 0.0)

    return {
        "id": fila["id"],
        "nombre": fila.get("nombre") or "",
        "precio_venta": precio_venta,
        "precio_formateado": formato_ars(precio_venta),
        "categoria_slug": cat_slug,
        "categoria_label": MAPA_TITULOS_CATEGORIAS.get(cat_slug, cat_slug),
        "subtipo_slug": sub_slug,
        "subtipo_label": MAPA_SUBTIPOS_GLOBAL.get(sub_slug, sub_slug),
        "marca_slug": marca_slug,
        "marca_label": MAPA_MARCAS.get(marca_slug, marca_slug),
        "img_url": _resolver_img_url(fila.get("imagen_ruta") or ""),
    }


def obtener_marcas_por_categoria() -> dict[str, list[tuple[str, str]]]:
    fallback = {slug: [(m_s, m_l) for m_s, m_l in MARCAS if m_s != "todas"] for slug, _ in CATEGORIAS}
    conexion = None
    cursor = None
    try:
        conexion = _obtener_conexion()
        cursor = conexion.cursor()
        cursor.execute("SELECT DISTINCT categoria, marca FROM productos")
        encontradas: dict[str, set[str]] = {}
        for cat, marca in cursor.fetchall():
            if cat:
                encontradas.setdefault(cat, set()).add(marca or "otras")

        resultado = {}
        for cat_slug, _ in CATEGORIAS:
            marcas_cat = encontradas.get(cat_slug)
            if marcas_cat:
                resultado[cat_slug] = [
                    (m_s, m_l)
                    for m_s, m_l in MARCAS
                    if m_s != "todas" and m_s in marcas_cat
                ]
            else:
                resultado[cat_slug] = fallback[cat_slug]
        return resultado
    except mysql.connector.Error:
        return fallback
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None:
            conexion.close()


def consultar_productos_db(
    categoria="todas",
    subtipo="todos",
    marca="todas",
    busqueda="",
    aleatorio=False,
    semilla="",
    pagina=1,
    por_pagina=PRODUCTOS_POR_PAGINA,
) -> tuple[list[dict], int, int, int, list[tuple[str, str, int]], str | None]:
    conexion = None
    cursor = None
    try:
        conexion = _obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        tokens_q = [t for t in (busqueda or "").strip().split() if t]

        conteo_categorias_busqueda: list[tuple[str, str, int]] = []
        if tokens_q:
            conds_q = []
            params_q = []
            for tok in tokens_q:
                conds_q.append("LOWER(nombre) LIKE %s")
                params_q.append(f"%{tok.lower()}%")
            where_q = " WHERE " + " AND ".join(conds_q)
            cursor.execute(
                f"SELECT categoria, COUNT(*) AS cant FROM productos{where_q} GROUP BY categoria",
                tuple(params_q),
            )
            mapa_conteo = {row["categoria"]: int(row["cant"]) for row in cursor.fetchall()}
            for c_slug, c_label in CATEGORIAS:
                cant = mapa_conteo.get(c_slug, 0)
                if cant > 0:
                    conteo_categorias_busqueda.append((c_slug, c_label, cant))

        condiciones = []
        params = []

        if categoria and categoria != "todas":
            condiciones.append("categoria = %s")
            params.append(categoria)

        if subtipo and subtipo != "todos":
            condiciones.append("subtipo = %s")
            params.append(subtipo)

        if marca and marca != "todas":
            condiciones.append("marca = %s")
            params.append(marca)

        for tok in tokens_q:
            condiciones.append("LOWER(nombre) LIKE %s")
            params.append(f"%{tok.lower()}%")

        where_sql = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""

        cursor.execute(f"SELECT COUNT(*) AS total FROM productos{where_sql}", tuple(params))
        total_filtrados = int((cursor.fetchone() or {}).get("total") or 0)

        total_paginas = max(1, math.ceil(total_filtrados / por_pagina))
        pagina_segura = min(max(1, pagina), total_paginas)
        offset = (pagina_segura - 1) * por_pagina

        if aleatorio and not tokens_q and marca == "todas" and subtipo == "todos" and categoria == "todas":
            semilla_int = int(semilla) if str(semilla).isdigit() else 123456
            orden_sql = f"ORDER BY RAND({semilla_int})"
        else:
            orden_sql = "ORDER BY id DESC"

        sql_data = (
            "SELECT id, nombre, precio_venta, imagen_ruta, categoria, subtipo, marca "
            f"FROM productos{where_sql} {orden_sql} LIMIT %s OFFSET %s"
        )
        cursor.execute(sql_data, tuple(params) + (por_pagina, offset))
        filas = cursor.fetchall()

        return (
            [_formatear_fila_producto(f) for f in filas],
            total_filtrados,
            total_paginas,
            pagina_segura,
            conteo_categorias_busqueda,
            None,
        )
    except mysql.connector.Error:
        return [], 0, 1, 1, [], "No se pudo conectar con la base de datos en este momento."
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None:
            conexion.close()


def _generar_descripcion_producto(prod: dict) -> tuple[str, list[str]]:
    nombre = prod.get("nombre") or ""
    low = nombre.lower()
    cat = prod.get("categoria_slug") or "otros"
    sub = prod.get("subtipo_slug") or "general"
    marca = prod.get("marca_label") or "Otras marcas"

    puntos = [f"Marca / Compatibilidad: {marca}", f"Categoría: {prod.get('categoria_label')} · {prod.get('subtipo_label')}"]

    if cat == "repuestos":
        if sub == "modulo_pantalla":
            resumen = (
                f"Repuesto de módulo / pantalla para {nombre}. "
                "Ideal para reemplazar displays rotos, sin imagen o con fallas en el táctil."
            )
            if "con marco" in low:
                puntos.append("Presentación: Con marco incluido (facilita el montaje si el chasis está golpeado).")
            else:
                puntos.append("Presentación: Sin marco (opción más económica manteniendo el marco original).")
            if "oled" in low or "amoled" in low:
                puntos.append("Tecnología: OLED / AMOLED de excelente contraste y brillo.")
            elif "incell" in low:
                puntos.append("Tecnología: Incell compatible de buena respuesta táctil.")
            elif "wuzip" in low or "original" in low:
                puntos.append("Calidad seleccionada de alta durabilidad para servicio técnico.")
        elif sub == "bateria":
            resumen = f"Batería de reemplazo ({nombre}) para devolver la autonomía original a tu equipo."
            if "foxconn" in low or "wuzip" in low:
                puntos.append("Calidad técnica premium (Foxconn / Wuzip).")
            if "auto programable" in low or "tag-on" in low:
                puntos.append("Apta para restauración de condición de batería en taller.")
        elif sub == "pin_flex":
            resumen = f"Repuesto de carga / conexión ({nombre}) para solucionar fallas de carga o datos."
        else:
            resumen = f"Repuesto técnico ({nombre}) verificado para reparación en taller ARIA Villa Gesell."
        puntos.append("Podés comprar el repuesto o coordinar el turno con colocación profesional en nuestro taller.")
    elif cat == "auriculares_parlantes":
        resumen = f"Producto de audio ({nombre}) pensado para escuchar música, llamadas o gaming con excelente sonido."
        if "bluetooth" in low or "tws" in low or "airpods" in low:
            puntos.append("Conectividad inalámbrica Bluetooth.")
        if "tipo c" in low:
            puntos.append("Conector USB Tipo C.")
    elif cat == "cables_adaptadores":
        resumen = f"Cable / adaptador ({nombre}) para carga estable y transferencia de datos, video o audio."
        if "tipo c" in low:
            puntos.append("Interfaz: USB Tipo C.")
        elif "lightning" in low:
            puntos.append("Interfaz: Lightning compatible con Apple / iPhone.")
        elif "hdmi" in low or "vga" in low or "displayport" in low:
            puntos.append("Uso recomendado: Conexión de video / monitores / TV.")
    elif cat == "cargadores_energia":
        resumen = f"Solución de carga y energía ({nombre}) para proteger tus dispositivos con voltaje estable."
        match_w = re.search(r"\b(\d+\s*w)\b", low)
        if match_w:
            puntos.append(f"Potencia destacada: {match_w.group(1).upper()}.")
    elif cat == "fundas_templados":
        resumen = f"Protección ({nombre}) para cuidar tu celular frente a golpes, caídas y rayones diarios."
        if "hidrogel" in low:
            puntos.append("Material flexible hidrogel cortado a medida.")
        elif "templado" in low:
            puntos.append("Vidrio templado de alta resistencia.")
    elif cat == "herramientas_insumos":
        resumen = f"Herramienta / insumo profesional ({nombre}) para técnicos y laboratorio de reparación electrónica."
    elif cat == "computacion_gaming":
        resumen = f"Equipamiento de computación, redes o gaming ({nombre}) listo para usar."
    else:
        resumen = f"Accesorio ({nombre}) disponible en ARIA Villa Gesell."

    puntos.append(f"Retiro o consulta directa en {UBICACION_LOCAL}.")
    return resumen, puntos


def obtener_producto_detalle(prod_id: int) -> tuple[dict | None, list[dict], str | None]:
    conexion = None
    cursor = None
    try:
        conexion = _obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, nombre, precio_venta, imagen_ruta, categoria, subtipo, marca "
            "FROM productos WHERE id = %s",
            (prod_id,),
        )
        fila = cursor.fetchone()
        if not fila:
            return None, [], None

        prod = _formatear_fila_producto(fila)
        resumen, puntos = _generar_descripcion_producto(prod)
        prod["descripcion"] = resumen
        prod["puntos"] = puntos

        cursor.execute(
            "SELECT id, nombre, precio_venta, imagen_ruta, categoria, subtipo, marca "
            "FROM productos WHERE categoria = %s AND id <> %s "
            "ORDER BY (marca = %s) DESC, RAND() LIMIT 4",
            (prod["categoria_slug"], prod_id, prod["marca_slug"]),
        )
        relacionados = [_formatear_fila_producto(r) for r in cursor.fetchall()]
        return prod, relacionados, None
    except mysql.connector.Error:
        return None, [], "No se pudo conectar con la base de datos en este momento."
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None:
            conexion.close()


def _segmento_coincide_modelo(segmento: str, tokens_modelo: list[str], variantes_pedidas: set[str], pide_4g: bool, pide_5g: bool) -> tuple[bool, int]:
    for tok in tokens_modelo:
        if not re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", segmento):
            return False, -9999

    tokens_seg = set(re.findall(r"[a-z0-9]+", segmento))

    for var in VARIANTES_ESTRICTAS:
        if var in tokens_seg and var not in variantes_pedidas:
            return False, -9999

    for var in variantes_pedidas:
        if var not in tokens_seg:
            return False, -9999

    if pide_5g and "5g" not in tokens_seg:
        return False, -9999
    if pide_4g and "5g" in tokens_seg and "4g" not in tokens_seg:
        return False, -9999

    penalizacion = 0
    if not pide_5g and not pide_4g and "5g" in tokens_seg and "4g" not in tokens_seg:
        penalizacion -= 25

    return True, penalizacion


def _evaluar_candidato_reparacion(fila: dict, slug_rep: str, brand_slug: str | None, tokens_modelo: list[str], variantes_pedidas: set[str], pide_4g: bool, pide_5g: bool) -> int | None:
    subtipo = fila.get("subtipo") or ""
    marca_fila = fila.get("marca") or "otras"
    nombre_low = (fila.get("nombre") or "").lower()

    if slug_rep == "pantalla":
        if subtipo != "modulo_pantalla":
            return None
        if "glass vidrio" in nombre_low or "sin ic" in nombre_low:
            return None
    elif slug_rep == "bateria":
        if subtipo != "bateria":
            return None
        if any(bad in nombre_low for bad in ("programadora", "reactivador", "cargador universal")):
            return None
    elif slug_rep == "pin_carga":
        if subtipo != "pin_flex":
            return None
        if not any(k in nombre_low for k in ("pin", "placa", "carga", "conector")):
            return None
    elif slug_rep == "tapa_camara":
        if subtipo != "tapa_camara":
            return None
        if not any(k in nombre_low for k in ("tapa", "camara", "cámara", "lente")):
            return None

    if brand_slug:
        es_pin_universal = slug_rep == "pin_carga" and "/" in nombre_low
        if marca_fila != brand_slug and not es_pin_universal:
            if brand_slug == "apple" and "iphone" not in nombre_low:
                return None
            if brand_slug != "apple" and brand_slug not in nombre_low:
                return None

    segmentos = [s.strip() for s in nombre_low.split("/") if s.strip()]
    mejor_score = None
    for idx_seg, seg in enumerate(segmentos):
        ok, pen = _segmento_coincide_modelo(seg, tokens_modelo, variantes_pedidas, pide_4g, pide_5g)
        if not ok and idx_seg > 0 and brand_slug and len(tokens_modelo) >= 1:
            seg_con_marca = f"{brand_slug} {seg}"
            ok, pen = _segmento_coincide_modelo(seg_con_marca, tokens_modelo, variantes_pedidas, pide_4g, pide_5g)

        if ok:
            score_seg = 100 + pen
            if len(segmentos) == 1:
                score_seg += 20
            if mejor_score is None or score_seg > mejor_score:
                mejor_score = score_seg

    if mejor_score is None:
        return None

    if slug_rep == "bateria":
        if "tag-on" in nombre_low or "sin flex" in nombre_low:
            mejor_score -= 60
        if "foxconn" in nombre_low or "wuzip" in nombre_low:
            mejor_score += 5
    elif slug_rep == "pantalla":
        if any(k in nombre_low for k in ("con marco", "c/marco", "c/ marco")):
            mejor_score -= 25
        if "incell" in nombre_low:
            mejor_score -= 5

    return mejor_score


def calcular_reparaciones_modelo(modelo: str) -> list[dict]:
    modelo_limpio = (modelo or "").strip()
    if not modelo_limpio:
        return []

    modelo_lower = modelo_limpio.lower()
    raw_tokens = [t for t in re.findall(r"[a-z0-9]+", modelo_lower) if t]
    if not raw_tokens:
        return []

    brand_slug = None
    tokens_modelo = []
    for tok in raw_tokens:
        if tok in ALIASES_MARCA_COTIZADOR and brand_slug is None:
            brand_slug = ALIASES_MARCA_COTIZADOR[tok]
            if tok in ("iphone", "apple", "samsung", "galaxy", "motorola", "moto", "xiaomi", "lg", "tcl", "alcatel", "zte"):
                continue
        tokens_modelo.append(tok)

    if not tokens_modelo:
        tokens_modelo = raw_tokens

    variantes_pedidas = {t for t in tokens_modelo if t in VARIANTES_ESTRICTAS}
    pide_4g = "4g" in tokens_modelo
    pide_5g = "5g" in tokens_modelo

    tokens_sql = [t for t in tokens_modelo if len(t) >= 2 or t.isdigit()]
    if not tokens_sql:
        tokens_sql = tokens_modelo

    candidatos = []
    conexion = None
    cursor = None
    try:
        conexion = _obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        conds = ["categoria = 'repuestos'"]
        params = []
        for tok in tokens_sql:
            conds.append("LOWER(nombre) LIKE %s")
            params.append(f"%{tok}%")
        sql = (
            "SELECT id, nombre, precio_venta, subtipo, marca FROM productos "
            "WHERE " + " AND ".join(conds) + " ORDER BY precio_venta ASC"
        )
        cursor.execute(sql, tuple(params))
        candidatos = cursor.fetchall()
    except mysql.connector.Error:
        candidatos = []
    finally:
        if cursor is not None:
            cursor.close()
        if conexion is not None:
            conexion.close()

    opciones = []
    for idx_tipo, (slug_rep, titulo_rep, calidad_desc) in enumerate(TIPOS_REPARACION):
        mano_obra = MANO_DE_OBRA.get(slug_rep, 15000.0)

        coincidencias_validas = []
        for fila in candidatos:
            score = _evaluar_candidato_reparacion(
                fila=fila,
                slug_rep=slug_rep,
                brand_slug=brand_slug,
                tokens_modelo=tokens_modelo,
                variantes_pedidas=variantes_pedidas,
                pide_4g=pide_4g,
                pide_5g=pide_5g,
            )
            if score is not None:
                coincidencias_validas.append((score, float(fila.get("precio_venta") or 0.0), fila))

        coincidencias_validas.sort(key=lambda item: (-item[0], item[1]))

        if coincidencias_validas:
            _, precio_repuesto, repuesto_elegido = coincidencias_validas[0]
            total_rep = precio_repuesto + mano_obra
            extras = len(coincidencias_validas) - 1
            extra_txt = f" · (+{extras} opción/es en catálogo)" if extras > 0 else ""

            calidad_final = calidad_desc
            if slug_rep == "pantalla":
                nom_rep_low = (repuesto_elegido.get("nombre") or "").lower()
                if any(k in nom_rep_low for k in ("con marco", "c/marco", "c/ marco")):
                    calidad_final = "Repuesto con marco (única variante en stock) + Mano de obra incluida"

            detalle_rep = (
                f"Repuesto: {repuesto_elegido['nombre']} ({formato_ars(precio_repuesto)}) "
                f"+ Mano de obra ({formato_ars(mano_obra)}){extra_txt}"
            )
            estado_rep = "Repuesto en stock"
            item_id = int(f"900{repuesto_elegido['id']}{idx_tipo}")
        else:
            digest = int(hashlib.md5(f"{modelo_lower}:{slug_rep}".encode("utf-8")).hexdigest()[:6], 16)
            total_rep = mano_obra
            calidad_final = calidad_desc
            detalle_rep = (
                f"Mano de obra base ({formato_ars(mano_obra)}) · "
                f"A confirmar disponibilidad de repuesto para {modelo_limpio}"
            )
            estado_rep = "Mano de obra estimada"
            item_id = int(f"990{idx_tipo}{digest % 100000}")

        opciones.append(
            {
                "id": item_id,
                "titulo": f"{titulo_rep} — {modelo_limpio}",
                "modelo": modelo_limpio,
                "tipo": titulo_rep,
                "calidad": calidad_final,
                "estado": estado_rep,
                "total": total_rep,
                "total_fmt": formato_ars(total_rep),
                "detalle": detalle_rep,
            }
        )

    return opciones


def calcular_rango_paginas(pagina_actual: int, total_paginas: int, max_botones: int = 7) -> list[int | None]:
    if total_paginas <= max_botones:
        return list(range(1, total_paginas + 1))

    ventana = max_botones - 2
    inicio = max(2, pagina_actual - (ventana // 2))
    fin = inicio + ventana - 1

    if fin >= total_paginas:
        fin = total_paginas - 1
        inicio = max(2, fin - ventana + 1)

    rango: list[int | None] = [1]
    if inicio > 2:
        rango.append(None)
    rango.extend(range(inicio, fin + 1))
    if fin < total_paginas - 1:
        rango.append(None)
    rango.append(total_paginas)
    return rango


def construir_url_estado(categoria, subtipo, marca, busqueda, modelo, pagina=1, azar=False, semilla=""):
    params = {
        "categoria": categoria,
        "subtipo": subtipo,
        "marca": marca,
        "pagina": str(pagina),
    }
    if busqueda:
        params["q"] = busqueda
    if modelo:
        params["modelo"] = modelo
    if azar:
        params["azar"] = "1"
        if semilla:
            params["s"] = semilla
    return "/?" + urllib.parse.urlencode(params)


HEAD_Y_HEADER_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{{ page_title }}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg-base: #07070C;
      --bg-card: rgba(18, 17, 30, 0.80);
      --bg-card-solid: #12111E;
      --border-violeta: #2C254A;
      --violeta-primario: #8B5CF6;
      --violeta-oscuro: #7C3AED;
      --lila-claro: #C084FC;
      --fucsia-neon: #EC4899;
      --cian-neon: #22D3EE;
      --verde-neon: #34D399;
      --wsp-verde: #25D366;
      --texto-blanco: #FAFAFA;
      --texto-lavanda: #A1A1AA;
      --chip-bg: rgba(139, 92, 246, 0.16);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }

    body {
      min-height: 100vh;
      font-family: "Plus Jakarta Sans", system-ui, -apple-system, sans-serif;
      color: var(--texto-blanco);
      background-color: var(--bg-base);
      overflow-x: hidden;
      position: relative;
    }

    #bgParticulas {
      position: fixed;
      inset: 0;
      width: 100%;
      height: 100%;
      z-index: -3;
      pointer-events: none;
    }

    .bg-grid-animado {
      position: fixed;
      inset: -60px;
      z-index: -2;
      pointer-events: none;
      background-image:
        linear-gradient(rgba(139, 92, 246, 0.08) 1px, transparent 1px),
        linear-gradient(90deg, rgba(34, 211, 238, 0.06) 1px, transparent 1px);
      background-size: 42px 42px;
      animation: moverGrid 18s linear infinite;
      mask-image: radial-gradient(circle at 50% 40%, rgba(0,0,0,0.95) 20%, rgba(0,0,0,0.25) 85%);
      -webkit-mask-image: radial-gradient(circle at 50% 40%, rgba(0,0,0,0.95) 20%, rgba(0,0,0,0.25) 85%);
    }

    @keyframes moverGrid {
      0% { transform: translate3d(0, 0, 0); }
      100% { transform: translate3d(42px, 42px, 0); }
    }

    .bg-aurora {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: -4;
      overflow: hidden;
    }

    .orb {
      position: absolute;
      border-radius: 999px;
      filter: blur(105px);
      opacity: 0.45;
      animation: flotarOrb 14s ease-in-out infinite alternate;
    }

    .orb-1 { width: 480px; height: 480px; top: -120px; left: -100px; background: radial-gradient(circle, rgba(139, 92, 246, 0.72), transparent 70%); }
    .orb-2 { width: 440px; height: 440px; top: 15%; right: -110px; background: radial-gradient(circle, rgba(236, 72, 153, 0.55), transparent 70%); animation-delay: -4s; }
    .orb-3 { width: 420px; height: 420px; bottom: -100px; left: 26%; background: radial-gradient(circle, rgba(34, 211, 238, 0.40), transparent 70%); animation-delay: -8s; }
    .orb-4 { width: 300px; height: 300px; top: 55%; left: -60px; background: radial-gradient(circle, rgba(52, 211, 153, 0.28), transparent 70%); animation-delay: -11s; }

    @keyframes flotarOrb {
      0% { transform: translate(0, 0) scale(1); }
      50% { transform: translate(45px, -30px) scale(1.1); }
      100% { transform: translate(-30px, 35px) scale(0.94); }
    }

    /* PALMERITAS NEÓN CIRCULANDO POR EL FONDO */
    .bg-palmeras {
      position: fixed;
      inset: 0;
      z-index: -1;
      pointer-events: none;
      overflow: hidden;
    }

    .palmera-bg {
      position: absolute;
      animation: circularPalmera var(--dur, 18s) ease-in-out infinite alternate;
      animation-delay: var(--delay, 0s);
      filter: drop-shadow(0 0 10px currentColor);
    }

    @keyframes circularPalmera {
      0% { transform: translate(0px, 0px) rotate(-8deg) scale(0.95); }
      33% { transform: translate(48px, -28px) rotate(6deg) scale(1.06); }
      66% { transform: translate(-24px, -52px) rotate(-5deg) scale(1.02); }
      100% { transform: translate(36px, 24px) rotate(9deg) scale(0.98); }
    }

    .mono { font-family: "JetBrains Mono", monospace; }

    @keyframes pulsoCircuito {
      0%, 100% { opacity: 0.65; filter: drop-shadow(0 0 4px rgba(34, 211, 238, 0.55)); }
      50% { opacity: 1; filter: drop-shadow(0 0 12px rgba(192, 132, 252, 0.95)); }
    }

    @keyframes pulsoBadge {
      0%, 100% { transform: scale(1); }
      45% { transform: scale(1.26) rotate(-4deg); }
    }

    @keyframes gradienteTexto {
      0% { background-position: 0% 50%; }
      50% { background-position: 100% 50%; }
      100% { background-position: 0% 50%; }
    }

    @keyframes pulsoCian {
      0%, 100% { box-shadow: 0 0 12px rgba(34, 211, 238, 0.35), inset 0 0 8px rgba(34, 211, 238, 0.12); }
      50% { box-shadow: 0 0 24px rgba(34, 211, 238, 0.7), inset 0 0 12px rgba(236, 72, 153, 0.22); }
    }

    @keyframes anilloWsp {
      0% { transform: scale(1); opacity: 0.75; }
      100% { transform: scale(1.42); opacity: 0; }
    }

    @keyframes fadeInUp {
      from { opacity: 0; transform: translateY(18px) scale(0.985); }
      to { opacity: 1; transform: translateY(0) scale(1); }
    }

    @keyframes flotaSuave {
      0%, 100% { transform: translateY(0); }
      50% { transform: translateY(-4px); }
    }

    .circuito-pulso { animation: pulsoCircuito 2.4s ease-in-out infinite; }
    .badge-pulso { animation: pulsoBadge 0.4s ease; }

    .texto-gradiente {
      background: linear-gradient(90deg, #FAFAFA, #C084FC, #22D3EE, #EC4899, #FAFAFA);
      background-size: 240% auto;
      -webkit-background-clip: text;
      background-clip: text;
      color: transparent;
      animation: gradienteTexto 6.5s linear infinite;
    }

    /* FRANJA SUPERIOR CON UBICACIÓN VILLA GESELL + PLAYA NEÓN */
    .top-ubicacion-bar {
      background: linear-gradient(90deg, rgba(139, 92, 246, 0.18), rgba(34, 211, 238, 0.16), rgba(236, 72, 153, 0.16));
      border-bottom: 1px solid rgba(34, 211, 238, 0.26);
      padding: 6px 16px;
      text-align: center;
      font-size: 0.8rem;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .gesell-badge {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      color: #FFFFFF;
      background: rgba(10, 10, 18, 0.65);
      border: 1px solid rgba(34, 211, 238, 0.55);
      box-shadow: 0 0 14px rgba(34, 211, 238, 0.25);
      padding: 3px 12px;
      border-radius: 999px;
      letter-spacing: 0.02em;
    }

    .playa-icon {
      width: 20px;
      height: 20px;
      filter: drop-shadow(0 0 6px rgba(34, 211, 238, 0.8));
      animation: flotaSuave 3s ease-in-out infinite;
    }

    /* HEADER CON GRID DE 3 COLUMNAS */
    .navbar {
      position: sticky;
      top: 0;
      z-index: 50;
      background: rgba(7, 7, 12, 0.86);
      backdrop-filter: blur(18px);
      border-bottom: 1px solid var(--border-violeta);
    }

    .nav-top {
      max-width: 1320px;
      margin: 0 auto;
      padding: 12px 20px;
      display: grid;
      grid-template-columns: 1fr;
      align-items: center;
      gap: 12px;
    }

    .nav-left { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .brand-social-group { display: flex; align-items: center; gap: 12px; flex-wrap: nowrap; }

    .logo-aria { display: inline-flex; align-items: center; gap: 9px; text-decoration: none; flex-shrink: 0; }
    .logo-svg { width: 42px; height: 42px; filter: drop-shadow(0 0 10px rgba(139, 92, 246, 0.65)); transition: transform 0.3s cubic-bezier(0.22, 1, 0.36, 1); }
    .logo-aria:hover .logo-svg { transform: scale(1.1) rotate(-4deg); }
    .logo-texto { font-weight: 800; font-size: 1.48rem; letter-spacing: 0.08em; }

    /* ÍCONOS SOCIALES + PALMERITA AL LADO DE ARIA */
    .nav-sociales { display: inline-flex; align-items: center; gap: 8px; }

    .social-icon-btn {
      width: 36px; height: 36px; border-radius: 11px;
      display: inline-flex; align-items: center; justify-content: center;
      text-decoration: none;
      background: rgba(18, 17, 30, 0.9);
      border: 1px solid var(--border-violeta);
      transition: all 0.24s cubic-bezier(0.22, 1, 0.36, 1);
      flex-shrink: 0;
    }

    .social-icon-btn.wsp { color: var(--wsp-verde); border-color: rgba(37, 211, 102, 0.45); box-shadow: 0 0 10px rgba(37, 211, 102, 0.18); }
    .social-icon-btn.wsp:hover { background: rgba(37, 211, 102, 0.18); border-color: var(--wsp-verde); box-shadow: 0 0 18px rgba(37, 211, 102, 0.5); transform: translateY(-3px) scale(1.08); }

    .social-icon-btn.ig { color: var(--fucsia-neon); border-color: rgba(236, 72, 153, 0.45); box-shadow: 0 0 10px rgba(236, 72, 153, 0.18); }
    .social-icon-btn.ig:hover { background: rgba(236, 72, 153, 0.18); border-color: var(--fucsia-neon); box-shadow: 0 0 18px rgba(236, 72, 153, 0.55); transform: translateY(-3px) scale(1.08); }

    .social-icon-btn.palma {
      color: var(--cian-neon);
      border-color: rgba(34, 211, 238, 0.48);
      box-shadow: 0 0 12px rgba(34, 211, 238, 0.22);
    }
    .social-icon-btn.palma:hover {
      background: rgba(34, 211, 238, 0.16);
      border-color: var(--cian-neon);
      box-shadow: 0 0 18px rgba(34, 211, 238, 0.55);
      transform: translateY(-3px) scale(1.08);
    }

    .buscador-top {
      width: 100%;
      max-width: 560px;
      margin: 0 auto;
      display: flex; align-items: center; gap: 8px;
      background: rgba(18, 17, 30, 0.95);
      border: 1px solid rgba(139, 92, 246, 0.55);
      border-radius: 16px;
      padding: 5px 6px 5px 15px;
      box-shadow: 0 0 18px rgba(139, 92, 246, 0.18);
      transition: all 0.25s ease;
    }
    .buscador-top:focus-within { border-color: var(--cian-neon); box-shadow: 0 0 0 3px rgba(34, 211, 238, 0.22), 0 0 26px rgba(139, 92, 246, 0.42); }
    .buscador-top input { flex: 1; min-width: 0; background: transparent; border: none; outline: none; color: var(--texto-blanco); font-size: 0.93rem; font-family: inherit; }
    .buscador-top input::placeholder { color: var(--texto-lavanda); }

    .nav-right { display: flex; align-items: center; justify-content: flex-end; }

    .btn-presupuesto {
      flex-shrink: 0;
      background: linear-gradient(135deg, rgba(16, 22, 38, 0.96), rgba(31, 20, 52, 0.96));
      color: #FFFFFF;
      border: 2px solid var(--cian-neon);
      border-radius: 14px;
      padding: 10px 18px;
      font-size: 0.92rem; font-weight: 800;
      cursor: pointer;
      display: inline-flex; align-items: center; gap: 10px;
      animation: pulsoCian 2.8s ease-in-out infinite;
      transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease;
    }
    .btn-presupuesto:hover { border-color: var(--fucsia-neon); transform: translateY(-3px) scale(1.04); }

    .badge-cian {
      font-family: "JetBrains Mono", monospace;
      background: linear-gradient(135deg, var(--cian-neon), var(--lila-claro));
      color: #07070C;
      padding: 2px 9px; border-radius: 999px; font-size: 0.8rem; font-weight: 800;
    }

    @media (min-width: 1024px) {
      .nav-top { grid-template-columns: 1fr minmax(340px, 540px) 1fr; gap: 18px; }
      .nav-left { justify-content: flex-start; }
      .nav-right { justify-content: flex-end; }
      .buscador-top { justify-self: center; }
    }

    /* BARRA DE CATEGORÍAS + MEGA MENÚ DESPLEGABLE */
    .mega-nav-wrap { border-top: 1px solid rgba(44, 37, 74, 0.75); background: rgba(12, 11, 22, 0.80); }
    .mega-nav { max-width: 1320px; margin: 0 auto; padding: 8px 20px; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 6px; position: relative; }
    .mega-item { position: relative; }

    .mega-trigger {
      text-decoration: none;
      color: var(--texto-lavanda);
      background: rgba(18, 17, 30, 0.88);
      border: 1px solid var(--border-violeta);
      padding: 8px 13px; border-radius: 11px;
      font-size: 0.82rem; font-weight: 700;
      display: inline-flex; align-items: center; gap: 6px;
      white-space: nowrap; transition: all 0.22s ease;
    }
    .mega-item:hover .mega-trigger,
    .mega-trigger.activo {
      color: #FFFFFF; border-color: var(--lila-claro);
      background: linear-gradient(135deg, rgba(139, 92, 246, 0.88), rgba(236, 72, 153, 0.72));
      box-shadow: 0 4px 18px rgba(139, 92, 246, 0.4); transform: translateY(-2px);
    }

    .mega-caret { font-size: 0.65rem; opacity: 0.75; transition: transform 0.22s ease; }
    .mega-item:hover .mega-caret { transform: rotate(180deg); }

    .mega-dropdown {
      position: absolute; top: calc(100% + 8px); left: 0;
      min-width: 470px; max-width: min(560px, 92vw);
      background: rgba(14, 13, 25, 0.97); backdrop-filter: blur(18px);
      border: 1px solid rgba(34, 211, 238, 0.45);
      box-shadow: 0 18px 42px rgba(0, 0, 0, 0.76), 0 0 28px rgba(139, 92, 246, 0.34);
      border-radius: 16px; padding: 18px;
      display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px;
      opacity: 0; visibility: hidden; transform: translateY(10px) scale(0.98);
      transition: all 0.22s cubic-bezier(0.22, 1, 0.36, 1); z-index: 80;
    }
    .mega-item::after { content: ""; position: absolute; left: 0; right: 0; top: 100%; height: 12px; display: none; }
    .mega-item:hover::after { display: block; }
    .mega-item:hover .mega-dropdown, .mega-item.abierto .mega-dropdown { opacity: 1; visibility: visible; transform: translateY(0) scale(1); }
    .mega-item:nth-last-child(-n+3) .mega-dropdown { left: auto; right: 0; }

    .mega-col-titulo {
      font-family: "JetBrains Mono", monospace; font-size: 0.72rem;
      text-transform: uppercase; letter-spacing: 0.08em; color: var(--cian-neon);
      margin-bottom: 10px; padding-bottom: 6px; border-bottom: 1px solid var(--border-violeta);
    }
    .mega-lista { display: flex; flex-direction: column; gap: 4px; }
    .mega-marcas-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
    .mega-link {
      text-decoration: none; color: var(--texto-lavanda);
      font-size: 0.84rem; font-weight: 600; padding: 6px 10px; border-radius: 9px;
      transition: all 0.18s ease; display: flex; align-items: center; justify-content: space-between;
    }
    .mega-link:hover { color: #FFFFFF; background: rgba(139, 92, 246, 0.25); transform: translateX(4px); }
    .mega-marca-pill {
      text-decoration: none; color: var(--lila-claro);
      background: rgba(139, 92, 246, 0.12); border: 1px solid rgba(139, 92, 246, 0.28);
      font-size: 0.78rem; font-weight: 600; padding: 6px 8px; border-radius: 9px;
      text-align: center; transition: all 0.18s ease;
    }
    .mega-marca-pill:hover { color: #FFFFFF; border-color: var(--cian-neon); background: rgba(34, 211, 238, 0.18); transform: translateY(-2px); }

    /* BOTONES CON SHIMMER */
    .btn-neon {
      position: relative; overflow: hidden;
      background: linear-gradient(135deg, var(--violeta-primario), var(--fucsia-neon));
      color: #FFFFFF; border: 1px solid rgba(255, 255, 255, 0.22);
      border-radius: 14px; padding: 10px 18px;
      font-size: 0.88rem; font-weight: 700; cursor: pointer;
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      text-decoration: none; transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .btn-neon::before {
      content: ""; position: absolute; top: 0; left: -120%; width: 60%; height: 100%;
      background: linear-gradient(90deg, transparent, rgba(255,255,255,0.34), transparent);
      transform: skewX(-20deg); transition: left 0.55s ease;
    }
    .btn-neon:hover::before { left: 140%; }
    .btn-neon:hover { box-shadow: 0 0 24px rgba(236, 72, 153, 0.48), 0 0 16px rgba(139, 92, 246, 0.45); transform: translateY(-3px); }
    .btn-neon:active { transform: translateY(-1px) scale(0.97); }

    .contenedor { max-width: 1320px; margin: 0 auto; padding: 26px 20px 44px; display: flex; flex-direction: column; gap: 26px; }
    .alerta-db { background: rgba(236, 72, 153, 0.14); border: 1px solid rgba(236, 72, 153, 0.5); border-radius: 14px; padding: 14px 18px; font-size: 0.9rem; }

    .pasos-barra { display: grid; grid-template-columns: 1fr; gap: 12px; }
    .paso-card {
      background: var(--bg-card); backdrop-filter: blur(12px);
      border: 1px solid var(--border-violeta); border-radius: 16px;
      padding: 14px 18px; display: flex; align-items: center; gap: 12px;
      font-size: 0.9rem; color: var(--texto-lavanda); transition: all 0.25s ease;
    }
    .paso-card:hover { border-color: var(--cian-neon); color: var(--texto-blanco); transform: translateY(-3px); box-shadow: 0 8px 24px rgba(34, 211, 238, 0.16); }
    .paso-num {
      font-family: "JetBrains Mono", monospace;
      background: linear-gradient(135deg, rgba(139, 92, 246, 0.45), rgba(34, 211, 238, 0.35));
      color: #FFFFFF; border: 1px solid rgba(34, 211, 238, 0.5);
      width: 30px; height: 30px; border-radius: 999px; display: grid; place-items: center;
      font-weight: 800; font-size: 0.84rem; flex-shrink: 0;
    }

    .cotizador-panel {
      position: relative; background: var(--bg-card); backdrop-filter: blur(16px);
      border: 1px solid rgba(192, 132, 252, 0.38); border-radius: 22px;
      padding: 30px 22px; text-align: center;
      box-shadow: 0 14px 44px rgba(0, 0, 0, 0.48), 0 0 32px rgba(139, 92, 246, 0.14);
    }
    .live-pill {
      display: inline-flex; align-items: center; gap: 8px;
      font-family: "JetBrains Mono", monospace; font-size: 0.74rem; color: var(--verde-neon);
      background: rgba(52, 211, 153, 0.12); border: 1px solid rgba(52, 211, 153, 0.38);
      padding: 5px 13px; border-radius: 999px; margin-bottom: 12px;
    }
    .live-dot { width: 8px; height: 8px; border-radius: 999px; background: var(--verde-neon); box-shadow: 0 0 10px var(--verde-neon); animation: pulsoBadge 1.5s infinite; }

    .cotizador-titulo { font-size: 1.75rem; font-weight: 800; margin-bottom: 8px; }
    .cotizador-sub { color: var(--texto-lavanda); font-size: 0.96rem; max-width: 680px; margin: 0 auto 22px; }
    .buscador-central { max-width: 680px; margin: 0 auto; display: flex; flex-direction: column; gap: 12px; }

    .input-violeta {
      width: 100%; background: var(--bg-card-solid); color: var(--texto-blanco);
      border: 1px solid var(--border-violeta); border-radius: 16px;
      padding: 14px 18px; font-size: 1rem; outline: none; transition: all 0.25s ease;
    }
    .input-violeta::placeholder { color: var(--texto-lavanda); }
    .input-violeta:focus { border-color: var(--cian-neon); box-shadow: 0 0 0 4px rgba(34, 211, 238, 0.22), 0 0 24px rgba(139, 92, 246, 0.38); }

    .chips-modelos { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 16px; }
    .chip-modelo {
      text-decoration: none; background: var(--chip-bg); color: var(--lila-claro);
      border: 1px solid rgba(139, 92, 246, 0.38); border-radius: 999px;
      padding: 7px 14px; font-size: 0.84rem; font-weight: 600;
      transition: all 0.22s ease; display: inline-block;
    }
    .chip-modelo:hover { background: rgba(139, 92, 246, 0.34); border-color: var(--cian-neon); color: #FFFFFF; transform: translateY(-2px); }

    .grid-reparaciones { display: grid; grid-template-columns: 1fr; gap: 18px; margin-top: 24px; text-align: left; }
    .card-rep {
      background: var(--bg-card-solid); border: 1px solid var(--border-violeta);
      border-radius: 16px; padding: 20px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 14px;
      opacity: 0; animation: fadeInUp 0.38s ease forwards;
      transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .card-rep:hover { border-color: var(--cian-neon); box-shadow: 0 0 26px rgba(34, 211, 238, 0.24), 0 0 18px rgba(139, 92, 246, 0.3); transform: translateY(-5px); }

    .tag-estado {
      display: inline-block; font-family: "JetBrains Mono", monospace; font-size: 0.74rem; font-weight: 700;
      color: var(--verde-neon); background: rgba(52, 211, 153, 0.14);
      border: 1px solid rgba(52, 211, 153, 0.38); padding: 4px 10px; border-radius: 999px;
      align-self: flex-start; white-space: nowrap;
    }
    .tag-estado.estimada { color: var(--fucsia-neon); background: rgba(236, 72, 153, 0.14); border-color: rgba(236, 72, 153, 0.38); }

    .precio-mono {
      font-family: "JetBrains Mono", monospace; font-size: 1.45rem; font-weight: 700;
      color: var(--cian-neon); background: rgba(34, 211, 238, 0.1);
      border: 1px solid rgba(34, 211, 238, 0.32); padding: 8px 12px; border-radius: 12px; display: inline-block;
    }

    /* CATÁLOGO Y TARJETAS */
    .seccion-catalogo { background: var(--bg-card); backdrop-filter: blur(14px); border: 1px solid var(--border-violeta); border-radius: 22px; padding: 22px; }
    .catalogo-top { display: flex; flex-direction: column; gap: 10px; margin-bottom: 16px; }

    .filtros-bloque { display: flex; flex-direction: column; gap: 10px; margin-bottom: 18px; padding: 14px; border-radius: 14px; background: rgba(7, 7, 12, 0.58); border: 1px solid var(--border-violeta); }
    .fila-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .filtro-etiqueta { font-family: "JetBrains Mono", monospace; font-size: 0.74rem; color: var(--cian-neon); text-transform: uppercase; letter-spacing: 0.05em; margin-right: 4px; }
    .chip-sub {
      text-decoration: none; background: var(--bg-card-solid); color: var(--texto-lavanda);
      border: 1px solid var(--border-violeta); padding: 7px 13px; border-radius: 999px;
      font-size: 0.82rem; font-weight: 600; transition: all 0.22s ease;
    }
    .chip-sub:hover { color: #FFFFFF; border-color: var(--lila-claro); transform: translateY(-2px); }
    .chip-sub.activo { background: linear-gradient(135deg, rgba(139, 92, 246, 0.32), rgba(34, 211, 238, 0.25)); color: #FFFFFF; border-color: var(--cian-neon); }

    .grid-productos { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .card-prod {
      position: relative; overflow: hidden;
      background: var(--bg-card-solid); border: 1px solid var(--border-violeta);
      border-radius: 16px; padding: 16px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 12px;
      opacity: 0; animation: fadeInUp 0.38s ease forwards;
      transition: all 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .card-prod::before {
      content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
      background: linear-gradient(90deg, var(--violeta-primario), var(--cian-neon), var(--fucsia-neon));
      opacity: 0; transition: opacity 0.25s ease;
    }
    .card-prod:hover::before { opacity: 1; }
    .card-prod:hover { border-color: rgba(192, 132, 252, 0.65); box-shadow: 0 12px 28px rgba(139, 92, 246, 0.30), 0 0 18px rgba(34, 211, 238, 0.18); transform: translateY(-7px); }

    .img-box-link {
      text-decoration: none;
      display: block;
    }
    .img-box {
      height: 175px; border-radius: 12px;
      background: radial-gradient(circle at center, rgba(139, 92, 246, 0.09), #0A0A12 75%);
      border: 1px solid var(--border-violeta);
      display: flex; align-items: center; justify-content: center;
      padding: 10px; overflow: hidden;
    }
    .img-box img { max-width: 100%; max-height: 100%; object-fit: contain; transition: transform 0.38s cubic-bezier(0.22, 1, 0.36, 1); }
    .card-prod:hover .img-box img { transform: scale(1.09); }

    .tag-lila { font-family: "JetBrains Mono", monospace; font-size: 0.69rem; font-weight: 700; color: var(--lila-claro); background: rgba(139, 92, 246, 0.15); border: 1px solid rgba(192, 132, 252, 0.32); padding: 3px 8px; border-radius: 999px; display: inline-block; }
    .tag-cian { font-family: "JetBrains Mono", monospace; font-size: 0.69rem; font-weight: 700; color: var(--cian-neon); background: rgba(34, 211, 238, 0.12); border: 1px solid rgba(34, 211, 238, 0.32); padding: 3px 8px; border-radius: 999px; display: inline-block; }
    .tag-fucsia { font-family: "JetBrains Mono", monospace; font-size: 0.69rem; font-weight: 700; color: #F472B6; background: rgba(236, 72, 153, 0.12); border: 1px solid rgba(236, 72, 153, 0.32); padding: 3px 8px; border-radius: 999px; display: inline-block; }

    .prod-nombre-link {
      text-decoration: none;
      color: var(--texto-blanco);
      transition: color 0.2s ease;
    }
    .prod-nombre-link:hover { color: var(--cian-neon); }
    .prod-nombre { font-size: 0.95rem; font-weight: 700; line-height: 1.35; }
    .prod-precio { font-family: "JetBrains Mono", monospace; font-size: 1.18rem; font-weight: 700; color: var(--cian-neon); }

    /* PÁGINA DE DETALLE DEL PRODUCTO */
    .breadcrumb {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      font-size: 0.84rem;
      color: var(--texto-lavanda);
    }
    .breadcrumb a { color: var(--lila-claro); text-decoration: none; font-weight: 600; }
    .breadcrumb a:hover { color: var(--cian-neon); }

    .detalle-card {
      background: var(--bg-card);
      backdrop-filter: blur(16px);
      border: 1px solid rgba(192, 132, 252, 0.38);
      border-radius: 22px;
      padding: 24px;
      display: grid;
      grid-template-columns: 1fr;
      gap: 28px;
      box-shadow: 0 16px 46px rgba(0, 0, 0, 0.5);
      animation: fadeInUp 0.35s ease forwards;
    }

    .detalle-img-box {
      min-height: 300px;
      max-height: 440px;
      border-radius: 18px;
      background: radial-gradient(circle at center, rgba(139, 92, 246, 0.14), #090910 78%);
      border: 1px solid var(--border-violeta);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      overflow: hidden;
    }
    .detalle-img-box img {
      max-width: 100%;
      max-height: 390px;
      object-fit: contain;
      transition: transform 0.35s ease;
    }
    .detalle-img-box:hover img { transform: scale(1.06); }

    .detalle-info {
      display: flex;
      flex-direction: column;
      gap: 16px;
      justify-content: center;
    }

    .detalle-lista {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 8px;
      background: rgba(7, 7, 12, 0.55);
      border: 1px solid var(--border-violeta);
      border-radius: 14px;
      padding: 14px 16px;
      font-size: 0.88rem;
      color: var(--texto-lavanda);
    }
    .detalle-lista li { display: flex; gap: 8px; align-items: flex-start; }

    /* PAGINACIÓN MÁXIMO 7 BOTONES */
    .paginacion { margin-top: 24px; padding-top: 18px; border-top: 1px solid var(--border-violeta); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
    .paginacion-botones { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
    .btn-pag {
      text-decoration: none; font-family: "JetBrains Mono", monospace; font-size: 0.84rem; font-weight: 700;
      color: var(--texto-lavanda); background: var(--bg-card-solid); border: 1px solid var(--border-violeta);
      min-width: 38px; height: 38px; padding: 0 12px; border-radius: 11px;
      display: inline-flex; align-items: center; justify-content: center; transition: all 0.2s ease;
    }
    .btn-pag:hover { color: #FFFFFF; border-color: var(--cian-neon); transform: translateY(-2px); }
    .btn-pag.activa { color: #FFFFFF; background: linear-gradient(135deg, var(--violeta-primario), var(--fucsia-neon)); border-color: rgba(255,255,255,0.4); box-shadow: 0 0 14px rgba(139, 92, 246, 0.45); }
    .btn-pag.deshabilitada { opacity: 0.35; pointer-events: none; }
    .pag-puntos { font-family: "JetBrains Mono", monospace; color: var(--texto-lavanda); padding: 0 6px; user-select: none; }

    /* FOOTER COMPLETO */
    .footer-completo {
      background: rgba(12, 11, 22, 0.92); backdrop-filter: blur(16px);
      border-top: 1px solid rgba(139, 92, 246, 0.38);
      margin-top: 20px; padding: 42px 20px 26px;
    }
    .footer-grid { max-width: 1320px; margin: 0 auto; display: grid; grid-template-columns: 1fr; gap: 28px; }
    .footer-col-titulo {
      font-family: "JetBrains Mono", monospace; font-size: 0.78rem;
      text-transform: uppercase; letter-spacing: 0.08em; color: var(--cian-neon);
      margin-bottom: 14px; padding-bottom: 6px; border-bottom: 1px solid var(--border-violeta);
    }
    .footer-links-lista { list-style: none; display: flex; flex-direction: column; gap: 8px; }
    .footer-link { text-decoration: none; color: var(--texto-lavanda); font-size: 0.86rem; display: inline-flex; align-items: center; gap: 8px; transition: all 0.2s ease; }
    .footer-link:hover { color: #FFFFFF; transform: translateX(4px); }

    .pagos-grid { display: flex; flex-wrap: wrap; gap: 8px; }
    .pago-badge {
      display: inline-flex; align-items: center; gap: 6px;
      font-family: "JetBrains Mono", monospace; font-size: 0.74rem; font-weight: 700;
      color: var(--texto-blanco); background: rgba(18, 17, 30, 0.95);
      border: 1px solid var(--border-violeta); padding: 6px 10px; border-radius: 10px;
      transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .pago-badge:hover { border-color: var(--cian-neon); transform: translateY(-2px); }

    .footer-bottom {
      max-width: 1320px; margin: 28px auto 0; padding-top: 18px;
      border-top: 1px solid var(--border-violeta);
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
      font-size: 0.8rem; color: var(--texto-lavanda);
    }

    /* BOTÓN FLOTANTE DE WHATSAPP */
    .wsp-flotante-wrap { position: fixed; bottom: 22px; right: 22px; z-index: 82; display: flex; align-items: center; gap: 12px; }
    .wsp-tooltip {
      background: rgba(14, 13, 25, 0.96); color: #FFFFFF;
      border: 1px solid rgba(37, 211, 102, 0.55); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
      padding: 8px 14px; border-radius: 12px; font-size: 0.82rem; font-weight: 700; white-space: nowrap;
      opacity: 0; transform: translateX(10px); pointer-events: none; transition: all 0.24s ease;
    }
    .wsp-flotante-wrap:hover .wsp-tooltip { opacity: 1; transform: translateX(0); }

    .wsp-flotante {
      position: relative; width: 64px; height: 64px; border-radius: 999px;
      background: linear-gradient(135deg, #25D366, #10B981); color: #FFFFFF;
      border: 2px solid rgba(255, 255, 255, 0.4);
      box-shadow: 0 8px 28px rgba(37, 211, 102, 0.5), 0 0 18px rgba(34, 211, 238, 0.28);
      display: flex; align-items: center; justify-content: center; text-decoration: none;
      transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.25s ease;
    }
    .wsp-flotante::before { content: ""; position: absolute; inset: -4px; border-radius: 999px; border: 2px solid #25D366; animation: anilloWsp 2.2s ease-out infinite; }
    .wsp-flotante:hover { transform: translateY(-4px) scale(1.08); box-shadow: 0 12px 34px rgba(37, 211, 102, 0.72), 0 0 24px rgba(34, 211, 238, 0.45); }
    .wsp-flotante svg { width: 34px; height: 34px; }

    .btn-arriba {
      position: fixed; bottom: 22px; left: 22px; z-index: 80;
      width: 44px; height: 44px; border-radius: 12px;
      background: rgba(18, 17, 30, 0.92); color: var(--cian-neon);
      border: 1px solid rgba(34, 211, 238, 0.45); box-shadow: 0 6px 20px rgba(0, 0, 0, 0.45);
      cursor: pointer; display: grid; place-items: center; font-size: 1.1rem; font-weight: 800;
      opacity: 0; transform: translateY(14px); pointer-events: none; transition: all 0.25s ease;
    }
    .btn-arriba.visible { opacity: 1; transform: translateY(0); pointer-events: auto; }
    .btn-arriba:hover { border-color: var(--fucsia-neon); color: #FFFFFF; transform: translateY(-3px); }

    .modal-backdrop { position: fixed; inset: 0; background: rgba(7, 7, 12, 0.8); backdrop-filter: blur(8px); z-index: 95; display: none; align-items: center; justify-content: center; padding: 16px; }
    .modal-backdrop.abierto { display: flex; }
    .modal-box {
      width: 100%; max-width: 480px; background: var(--bg-card-solid);
      border: 1px solid var(--cian-neon); box-shadow: 0 0 32px rgba(34, 211, 238, 0.28);
      border-radius: 16px; padding: 22px; display: flex; flex-direction: column; gap: 14px;
      animation: fadeInUp 0.25s ease forwards;
    }
    .mensaje-box {
      width: 100%; min-height: 110px; background: var(--bg-base); color: var(--texto-blanco);
      border: 1px solid var(--border-violeta); border-radius: 12px; padding: 12px;
      font-family: "JetBrains Mono", monospace; font-size: 0.84rem; line-height: 1.45; resize: vertical;
    }

    .drawer-backdrop { position: fixed; inset: 0; background: rgba(7, 7, 12, 0.76); backdrop-filter: blur(6px); z-index: 90; display: none; justify-content: flex-end; }
    .drawer-backdrop.abierto { display: flex; }
    .drawer-panel {
      width: 100%; max-width: 430px; height: 100%;
      background: var(--bg-card-solid); border-left: 1px solid var(--cian-neon);
      padding: 22px; display: flex; flex-direction: column; gap: 14px; animation: fadeInUp 0.25s ease forwards;
    }
    .drawer-lista { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
    .drawer-item { background: var(--bg-base); border: 1px solid var(--border-violeta); border-radius: 12px; padding: 12px; display: flex; flex-direction: column; gap: 8px; }
    .input-nota { width: 100%; background: var(--bg-card-solid); color: var(--texto-blanco); border: 1px solid var(--border-violeta); border-radius: 8px; padding: 7px 10px; font-size: 0.8rem; outline: none; }
    .input-nota:focus { border-color: var(--cian-neon); }

    .btn-mini {
      background: var(--bg-card-solid); color: var(--texto-blanco);
      border: 1px solid var(--border-violeta); border-radius: 10px;
      padding: 6px 10px; font-family: "JetBrains Mono", monospace;
      font-size: 0.8rem; font-weight: 700; cursor: pointer; text-decoration: none; transition: all 0.2s ease;
    }
    .btn-mini:hover { border-color: var(--cian-neon); color: var(--cian-neon); }
    .estado-copiado { font-family: "JetBrains Mono", monospace; font-size: 0.78rem; color: var(--verde-neon); min-height: 18px; }

    .toast-aria {
      position: fixed; bottom: 102px; right: 24px; z-index: 96;
      background: rgba(18, 17, 30, 0.96); border: 1px solid var(--cian-neon);
      box-shadow: 0 8px 28px rgba(34, 211, 238, 0.35); color: #FFFFFF;
      padding: 12px 18px; border-radius: 14px; font-size: 0.86rem; font-weight: 700;
      opacity: 0; transform: translateY(20px); pointer-events: none; transition: all 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .toast-aria.visible { opacity: 1; transform: translateY(0); }

    /* REGLAS EXCLUSIVAS PARA CELULAR Y TABLET (SIN TOCAR LA COMPUTADORA) */
    @media (max-width: 1023px) {
      .nav-top {
        grid-template-columns: 1fr auto;
        padding: 10px 14px;
        gap: 10px 8px;
      }
      .nav-left { grid-column: 1; grid-row: 1; justify-content: flex-start; min-width: 0; }
      .nav-right { grid-column: 2; grid-row: 1; justify-content: flex-end; }
      .buscador-top { grid-column: 1 / -1; grid-row: 2; max-width: 100%; }

      .mega-nav { justify-content: flex-start; flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; padding: 8px 12px; }
      .mega-nav::-webkit-scrollbar { display: none; }
      .mega-dropdown { display: none !important; }
      .mega-caret { display: none; }
    }

    @media (max-width: 639px) {
      .top-ubicacion-bar { padding: 5px 10px; font-size: 0.72rem; gap: 6px; }
      .nav-top { padding: 8px 12px; gap: 8px 6px; }
      .brand-social-group { gap: 6px; }
      .logo-aria { gap: 5px; }
      .logo-svg { width: 28px; height: 28px; }
      .logo-texto { font-size: 1.08rem; letter-spacing: 0.04em; }
      .nav-sociales { gap: 4px; }
      .social-icon-btn { width: 28px; height: 28px; border-radius: 8px; }
      .social-icon-btn svg { width: 15px; height: 15px; }
      .btn-presupuesto { padding: 6px 9px; font-size: 0.75rem; gap: 5px; border-radius: 11px; }
      .badge-cian { padding: 1px 6px; font-size: 0.7rem; }

      .buscador-top { padding: 4px 5px 4px 11px; border-radius: 13px; }
      .buscador-top input { font-size: 0.84rem; }
      .buscador-top .btn-neon { padding: 7px 12px !important; font-size: 0.78rem !important; border-radius: 10px !important; }

      .contenedor { padding: 16px 12px 36px; gap: 18px; }
      .cotizador-panel { padding: 20px 14px; border-radius: 18px; }
      .cotizador-titulo { font-size: 1.38rem; }
      .cotizador-sub { font-size: 0.86rem; margin-bottom: 16px; }

      .seccion-catalogo { padding: 14px 10px; border-radius: 18px; }
      .grid-productos { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
      .card-prod { padding: 10px; gap: 8px; border-radius: 13px; }
      .img-box { height: 116px; padding: 6px; border-radius: 10px; }
      .tag-lila, .tag-cian, .tag-fucsia { font-size: 0.6rem; padding: 2px 6px; }
      .prod-nombre { font-size: 0.79rem; line-height: 1.26; }
      .prod-precio { font-size: 0.96rem; }
      .card-prod .btn-neon { padding: 7px 8px !important; font-size: 0.72rem !important; border-radius: 10px !important; }
      .card-prod .btn-mini { padding: 0 8px !important; font-size: 0.72rem !important; border-radius: 10px !important; }

      .detalle-card { padding: 16px; gap: 18px; }
      .detalle-img-box { min-height: 220px; padding: 14px; }

      .wsp-flotante { width: 56px; height: 56px; }
      .wsp-flotante svg { width: 29px; height: 29px; }
      .wsp-tooltip { display: none; }
    }

    @media (min-width: 640px) {
      .pasos-barra { grid-template-columns: repeat(3, 1fr); }
      .buscador-central { flex-direction: row; }
      .grid-reparaciones, .grid-productos { grid-template-columns: repeat(2, 1fr); gap: 18px; }
      .footer-grid { grid-template-columns: repeat(2, 1fr); }
    }

    @media (min-width: 1024px) {
      .cotizador-titulo { font-size: 2.15rem; }
      .catalogo-top { flex-direction: row; justify-content: space-between; align-items: center; }
      .grid-reparaciones { grid-template-columns: repeat(2, 1fr); }
      .grid-productos { grid-template-columns: repeat(4, 1fr); gap: 18px; }
      .footer-grid { grid-template-columns: 1.25fr 1fr 1.15fr 1.15fr; }
      .detalle-card { grid-template-columns: 1fr 1.15fr; padding: 30px; }
    }

    @media (prefers-reduced-motion: reduce) {
      html { scroll-behavior: auto; }
      .palmera-bg, .bg-grid-animado, .orb, .texto-gradiente, .playa-icon, .btn-presupuesto, .live-dot, .circuito-pulso, .badge-pulso, .wsp-flotante::before, .card-rep, .card-prod, .modal-box, .drawer-panel {
        animation: none !important;
        opacity: 1 !important;
      }
      .btn-neon:hover, .btn-presupuesto:hover, .card-rep:hover, .card-prod:hover, .chip-sub:hover, .chip-modelo:hover, .btn-pag:hover, .paso-card:hover, .wsp-flotante:hover {
        transform: none !important;
      }
    }
  </style>
</head>
<body>
  <div class="bg-aurora" aria-hidden="true">
    <div class="orb orb-1"></div>
    <div class="orb orb-2"></div>
    <div class="orb orb-3"></div>
    <div class="orb orb-4"></div>
  </div>
  <div class="bg-grid-animado" aria-hidden="true"></div>

  <!-- PALMERITAS NEÓN CIRCULANDO POR EL FONDO -->
  <div class="bg-palmeras" aria-hidden="true">
    {% for palm in palmeras_fondo %}
      <svg
        class="palmera-bg"
        style="top:{{ palm.top }}; left:{{ palm.left }}; width:{{ palm.size }}px; height:{{ palm.size }}px; color:{{ palm.color }}; opacity:{{ palm.op }}; --delay:{{ palm.delay }}; --dur:{{ palm.dur }};"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <circle cx="17.5" cy="6.5" r="2.6" stroke="#EC4899" stroke-width="1.6" />
        <path d="M9.5 17C9.5 12.8 10.6 9.5 11.8 7.5" stroke="#C084FC" stroke-width="1.8" stroke-linecap="round" />
        <path d="M11.8 7.5C9.5 6.4 6.8 6.8 5.2 8.4M11.8 7.5C13.6 5.6 15.8 5.2 17.5 6.1M11.8 7.5C10.2 5.2 8.2 4.3 6.3 4.8M11.8 7.5C13.8 8.3 15.2 9.8 15.6 11.7" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
        <path d="M3 19.5C5 18.2 7 18.2 9 19.5C11 20.8 13 20.8 15 19.5C17 18.2 19 18.2 21 19.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
      </svg>
    {% endfor %}
  </div>

  <canvas id="bgParticulas" aria-hidden="true"></canvas>

  <!-- FRANJA SUPERIOR: VILLA GESELL CON ICONO PLAYA NEÓN -->
  <div class="top-ubicacion-bar">
    <span class="gesell-badge">
      <svg class="playa-icon" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <circle cx="17.5" cy="6.5" r="2.6" stroke="#EC4899" stroke-width="1.8" fill="rgba(236,72,153,0.22)" />
        <path d="M9.5 17C9.5 12.8 10.6 9.5 11.8 7.5" stroke="#C084FC" stroke-width="1.9" stroke-linecap="round" />
        <path d="M11.8 7.5C9.5 6.4 6.8 6.8 5.2 8.4M11.8 7.5C13.6 5.6 15.8 5.2 17.5 6.1M11.8 7.5C10.2 5.2 8.2 4.3 6.3 4.8M11.8 7.5C13.8 8.3 15.2 9.8 15.6 11.7" stroke="#22D3EE" stroke-width="1.7" stroke-linecap="round" />
        <path d="M3 19.5C5 18.2 7 18.2 9 19.5C11 20.8 13 20.8 15 19.5C17 18.2 19 18.2 21 19.5" stroke="#22D3EE" stroke-width="1.9" stroke-linecap="round" />
      </svg>
      <span>{{ ubicacion_local }}</span>
    </span>
    <span style="color:var(--texto-lavanda);">Servicio Técnico Especializado · Repuestos y Accesorios</span>
  </div>

  <header class="navbar">
    <div class="nav-top">
      <div class="nav-left">
        <div class="brand-social-group">
          <a href="/?azar=1" class="logo-aria" aria-label="ARIA Inicio">
            <svg class="logo-svg" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="11" y="4" width="26" height="40" rx="6" stroke="#22D3EE" stroke-width="2.4" fill="#12111E" />
              <path d="M24 12L17 31H20.8L22.2 26.8H25.8L27.2 31H31L24 12ZM23.1 23.6L24 20.6L24.9 23.6H23.1Z" fill="#FAFAFA" />
              <g class="circuito-pulso" stroke="#C084FC" stroke-width="1.6" stroke-linecap="round">
                <path d="M5 17H11M5 24H11M5 31H11" />
                <path d="M37 17H43M37 24H43M37 31H43" />
                <circle cx="5" cy="17" r="1.8" fill="#EC4899" stroke="none" />
                <circle cx="43" cy="24" r="1.8" fill="#22D3EE" stroke="none" />
              </g>
            </svg>
            <span class="logo-texto texto-gradiente">ARIA</span>
          </a>

          <!-- WHATSAPP + INSTAGRAM + PALMERITA NEÓN AL LADO DE ARIA -->
          <div class="nav-sociales" aria-label="Redes de contacto y ubicación">
            <a
              href="https://wa.me/{{ whatsapp_wa }}?text={{ 'Hola ARIA, quiero hacer una consulta!' | urlencode }}"
              target="_blank"
              rel="noopener noreferrer"
              class="social-icon-btn wsp"
              title="WhatsApp: {{ whatsapp_num }}"
              aria-label="WhatsApp"
            >
              <svg width="19" height="19" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38c1.45.79 3.08 1.21 4.74 1.21 5.46 0 9.91-4.45 9.91-9.91C21.95 6.45 17.5 2 12.04 2zm5.79 14.12c-.24.68-1.41 1.3-1.95 1.38-.5.08-1.13.11-1.82-.11-.42-.13-.96-.31-1.65-.61-2.9-1.25-4.79-4.18-4.93-4.37-.14-.19-1.18-1.57-1.18-3 0-1.43.75-2.13 1.01-2.42.26-.29.58-.36.77-.36.19 0 .39 0 .56.01.18.01.42-.07.66.5.24.58.82 2 .89 2.15.07.15.12.32.02.51-.1.19-.15.31-.29.48-.15.17-.31.38-.44.51-.15.14-.3.3-.13.59.17.29.76 1.26 1.64 2.04 1.13 1.01 2.08 1.32 2.38 1.47.3.14.47.12.64-.07.17-.2.74-.86.94-1.16.2-.3.4-.25.67-.15.27.1 1.72.81 2.01.96.3.15.49.22.56.34.08.12.08.7-.16 1.38z"/>
              </svg>
            </a>

            <a
              href="{{ instagram_url }}"
              target="_blank"
              rel="noopener noreferrer"
              class="social-icon-btn ig"
              title="Instagram: @{{ instagram_user }}"
              aria-label="Instagram"
            >
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="2" y="2" width="20" height="20" rx="5" ry="5"></rect>
                <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"></path>
                <line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line>
              </svg>
            </a>

            <a
              href="/#cotizador"
              class="social-icon-btn palma"
              title="{{ ubicacion_local }}"
              aria-label="{{ ubicacion_local }}"
            >
              <svg class="playa-icon" style="width:20px; height:20px;" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                <circle cx="17.5" cy="6.5" r="2.6" stroke="#EC4899" stroke-width="1.8" fill="rgba(236,72,153,0.22)" />
                <path d="M9.5 17C9.5 12.8 10.6 9.5 11.8 7.5" stroke="#C084FC" stroke-width="1.9" stroke-linecap="round" />
                <path d="M11.8 7.5C9.5 6.4 6.8 6.8 5.2 8.4M11.8 7.5C13.6 5.6 15.8 5.2 17.5 6.1M11.8 7.5C10.2 5.2 8.2 4.3 6.3 4.8M11.8 7.5C13.8 8.3 15.2 9.8 15.6 11.7" stroke="#22D3EE" stroke-width="1.7" stroke-linecap="round" />
                <path d="M3 19.5C5 18.2 7 18.2 9 19.5C11 20.8 13 20.8 15 19.5C17 18.2 19 18.2 21 19.5" stroke="#22D3EE" stroke-width="1.9" stroke-linecap="round" />
              </svg>
            </a>
          </div>
        </div>
      </div>

      <!-- BUSCADOR CENTRADO -->
      <form class="buscador-top" method="get" action="/#catalogo">
        <input type="hidden" name="categoria" value="todas" />
        {% if modelo_consulta %}
          <input type="hidden" name="modelo" value="{{ modelo_consulta }}" />
        {% endif %}
        <span aria-hidden="true" style="color:var(--cian-neon); font-size:1.05rem;">⌕</span>
        <input
          type="text"
          name="q"
          value="{{ busqueda }}"
          placeholder="Buscar cualquier producto (ej: modulo motorola e22, auriculares, iphone)..."
          autocomplete="off"
        />
        {% if busqueda %}
          <a href="/?azar=1" class="btn-mini" style="border:none; padding:4px 8px;" title="Limpiar búsqueda">✕</a>
        {% endif %}
        <button type="submit" class="btn-neon" style="padding:8px 16px; border-radius:12px; font-size:0.84rem;">
          Buscar
        </button>
      </form>

      <!-- BOTÓN PRESUPUESTO EN LA ESQUINA DERECHA (EN CELU AL LADO DE LA PALMERITA) -->
      <div class="nav-right">
        <button type="button" class="btn-presupuesto" onclick="abrirPresupuesto()">
          <span>Presupuesto</span>
          <span class="badge-cian" id="contadorPresupuesto">0</span>
        </button>
      </div>
    </div>

    <!-- BARRA DE CATEGORÍAS CON MEGA-MENÚ DESPLEGABLE -->
    <nav class="mega-nav-wrap" aria-label="Categorías y filtros">
      <div class="mega-nav">
        <div class="mega-item">
          <a href="/?azar=1" class="mega-trigger {% if es_aleatorio and not busqueda %}activo{% endif %}">
            Inicio
          </a>
        </div>

        {% for slug, etiqueta in categorias %}
          <div class="mega-item">
            <a
              href="/?categoria={{ slug }}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
              class="mega-trigger {% if not es_aleatorio and categoria_actual == slug %}activo{% endif %}"
            >
              <span>{{ etiqueta }}</span>
              <span class="mega-caret">▾</span>
            </a>

            <div class="mega-dropdown" role="menu">
              <div>
                <div class="mega-col-titulo">Subcategorías</div>
                <div class="mega-lista">
                  {% for sub_slug, sub_label in subtipos_por_categoria.get(slug, ()) %}
                    <a
                      href="/?categoria={{ slug }}&subtipo={{ sub_slug }}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
                      class="mega-link"
                    >
                      <span>{{ sub_label }}</span>
                      <span style="opacity:0.45;">›</span>
                    </a>
                  {% endfor %}
                </div>
              </div>

              <div>
                <div class="mega-col-titulo">Marcas</div>
                <div class="mega-marcas-grid">
                  {% for m_slug, m_label in marcas_por_categoria.get(slug, ()) %}
                    <a
                      href="/?categoria={{ slug }}&marca={{ m_slug }}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
                      class="mega-marca-pill"
                    >
                      {{ m_label }}
                    </a>
                  {% endfor %}
                </div>
              </div>
            </div>
          </div>
        {% endfor %}
      </div>
    </nav>
  </header>
"""

FOOTER_Y_SCRIPTS_HTML = """
  <!-- FOOTER COMPLETO -->
  <footer class="footer-completo">
    <div class="footer-grid">
      <div>
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px;">
          <span class="logo-texto texto-gradiente" style="font-size:1.35rem;">ARIA</span>
          <span class="gesell-badge" style="font-size:0.74rem; padding:2px 9px;">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="17.5" cy="6.5" r="2.5" stroke="#EC4899" stroke-width="2" />
              <path d="M9.5 17C9.5 12.8 10.6 9.5 11.8 7.5M11.8 7.5C9.5 6.4 6.8 6.8 5.2 8.4M11.8 7.5C13.6 5.6 15.8 5.2 17.5 6.1M3 19.5C5 18.2 7 18.2 9 19.5C11 20.8 13 20.8 15 19.5C17 18.2 19 18.2 21 19.5" stroke="#22D3EE" stroke-width="1.9" stroke-linecap="round"/>
            </svg>
            {{ ubicacion_local }}
          </span>
        </div>
        <p style="font-size:0.86rem; color:var(--texto-lavanda); line-height:1.55;">
          Servicio técnico especializado en reparación de celulares, cambio de módulos, baterías, pines de carga y venta de accesorios en <strong style="color:#FAFAFA;">Villa Gesell</strong>.
        </p>
        <div style="margin-top:14px; display:flex; flex-wrap:wrap; gap:8px;">
          <span class="tag-cian">Presupuestos sin cargo</span>
          <span class="tag-fucsia">Garantía escrita</span>
        </div>
      </div>

      <div>
        <h3 class="footer-col-titulo">Categorías</h3>
        <ul class="footer-links-lista">
          <li><a href="/?azar=1" class="footer-link">Inicio / Destacados</a></li>
          {% for slug, etiqueta in categorias %}
            <li>
              <a href="/?categoria={{ slug }}#catalogo" class="footer-link">
                <span>›</span>
                <span>{{ etiqueta }}</span>
              </a>
            </li>
          {% endfor %}
        </ul>
      </div>

      <div>
        <h3 class="footer-col-titulo">Contacto y Redes</h3>
        <ul class="footer-links-lista">
          <li>
            <a
              href="https://wa.me/{{ whatsapp_wa }}?text={{ 'Hola ARIA, quiero consultar por una reparación o repuesto.' | urlencode }}"
              target="_blank"
              rel="noopener noreferrer"
              class="footer-link"
            >
              <span style="color:var(--wsp-verde); font-weight:800;">●</span>
              <span>WhatsApp: <strong class="mono" style="color:#FAFAFA;">{{ whatsapp_num }}</strong></span>
            </a>
          </li>
          <li>
            <a
              href="{{ instagram_url }}"
              target="_blank"
              rel="noopener noreferrer"
              class="footer-link"
            >
              <span style="color:var(--fucsia-neon); font-weight:800;">●</span>
              <span>Instagram: <strong class="mono" style="color:#FAFAFA;">@{{ instagram_user }}</strong></span>
            </a>
          </li>
          <li>
            <a href="mailto:{{ email_contacto }}" class="footer-link">
              <span style="color:var(--cian-neon); font-weight:800;">●</span>
              <span>Gmail: <strong class="mono" style="color:#FAFAFA;">{{ email_contacto }}</strong></span>
            </a>
          </li>
          <li class="footer-link" style="cursor:default;">
            <span style="color:var(--lila-claro); font-weight:800;">●</span>
            <span>{{ ubicacion_local }} · Lun a Sáb</span>
          </li>
          <li>
            <a href="/info-legal" class="footer-link">
              <span style="color:var(--verde-neon); font-weight:800;">●</span>
              <span>Privacidad, Términos y Garantía</span>
            </a>
          </li>
        </ul>
      </div>

      <div>
        <h3 class="footer-col-titulo">Medios de Pago</h3>
        <div class="pagos-grid">
          <span class="pago-badge">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#34D399" stroke-width="2" aria-hidden="true"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/></svg>
            Efectivo
          </span>
          <span class="pago-badge">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#22D3EE" stroke-width="2" aria-hidden="true"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
            Transferencia
          </span>
          <span class="pago-badge">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#38BDF8" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M8 12h8M12 8v8"/></svg>
            Mercado Pago
          </span>
          <span class="pago-badge">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#C084FC" stroke-width="2" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>
            Débito / Crédito
          </span>
          <span class="pago-badge">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#EC4899" stroke-width="2" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
            Cuenta DNI
          </span>
        </div>
        <p style="font-size:0.78rem; color:var(--texto-lavanda); margin-top:12px; line-height:1.45;">
          Consultá por cuotas y promociones vigentes al momento de coordinar tu turno.
        </p>
      </div>
    </div>

    <div class="footer-bottom">
      <span>© 2026 <strong style="color:#FAFAFA;">ARIA</strong> · {{ ubicacion_local }} — Todos los derechos reservados.</span>
      <span class="mono" style="color:var(--lila-claro);">Reparación de Celulares · Repuestos · Accesorios</span>
    </div>
  </footer>

  <!-- BOTÓN SUBIR ARRIBA -->
  <button type="button" id="btnArriba" class="btn-arriba" onclick="window.scrollTo({top: 0, behavior: 'smooth'})" title="Volver arriba" aria-label="Volver arriba">
    ↑
  </button>

  <!-- BOTÓN FLOTANTE DE WHATSAPP (ESQUINA INFERIOR DERECHA, TAMAÑO MEDIANO) -->
  <div class="wsp-flotante-wrap">
    <div class="wsp-tooltip">¿Consultás por WhatsApp?</div>
    <a
      href="https://wa.me/{{ whatsapp_wa }}?text={{ 'Hola ARIA! Estaba viendo la web y quiero hacer una consulta.' | urlencode }}"
      target="_blank"
      rel="noopener noreferrer"
      class="wsp-flotante"
      aria-label="Chatear por WhatsApp con ARIA"
      title="Chatear por WhatsApp ({{ whatsapp_num }})"
    >
      <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path d="M12.04 2C6.58 2 2.13 6.45 2.13 11.91c0 1.75.46 3.45 1.32 4.95L2.05 22l5.25-1.38c1.45.79 3.08 1.21 4.74 1.21 5.46 0 9.91-4.45 9.91-9.91C21.95 6.45 17.5 2 12.04 2zm5.79 14.12c-.24.68-1.41 1.3-1.95 1.38-.5.08-1.13.11-1.82-.11-.42-.13-.96-.31-1.65-.61-2.9-1.25-4.79-4.18-4.93-4.37-.14-.19-1.18-1.57-1.18-3 0-1.43.75-2.13 1.01-2.42.26-.29.58-.36.77-.36.19 0 .39 0 .56.01.18.01.42-.07.66.5.24.58.82 2 .89 2.15.07.15.12.32.02.51-.1.19-.15.31-.29.48-.15.17-.31.38-.44.51-.15.14-.3.3-.13.59.17.29.76 1.26 1.64 2.04 1.13 1.01 2.08 1.32 2.38 1.47.3.14.47.12.64-.07.17-.2.74-.86.94-1.16.2-.3.4-.25.67-.15.27.1 1.72.81 2.01.96.3.15.49.22.56.34.08.12.08.7-.16 1.38z"/>
      </svg>
    </a>
  </div>

  <!-- TOAST DE CONFIRMACIÓN -->
  <div id="toastAria" class="toast-aria" role="status" aria-live="polite"></div>

  <!-- MODAL RÁPIDO DE TURNO / CONSULTA -->
  <div class="modal-backdrop" id="modalTurno" onclick="cerrarModalFondo(event)">
    <div class="modal-box" role="dialog" aria-modal="true" aria-labelledby="modalTitulo">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h2 id="modalTitulo" style="font-size:1.15rem; font-weight:800;">Pedir turno / Consultar</h2>
        <button type="button" class="btn-mini" onclick="cerrarTurnoModal()">✕</button>
      </div>
      <p style="font-size:0.84rem; color:var(--texto-lavanda);">
        WhatsApp: <span class="mono" style="color:var(--cian-neon);">{{ whatsapp_num }}</span> · Instagram: <span class="mono" style="color:var(--cian-neon);">@{{ instagram_user }}</span>
      </p>
      <textarea id="textoConsulta" class="mensaje-box"></textarea>
      <div class="estado-copiado" id="estadoCopiaModal"></div>
      <div style="display:flex; flex-wrap:wrap; gap:10px; justify-content:flex-end;">
        <button type="button" class="btn-mini" onclick="copiarTextoElemento('textoConsulta', 'estadoCopiaModal')">Copiar mensaje</button>
        <a href="{{ instagram_url }}" target="_blank" rel="noopener noreferrer" class="btn-mini" style="padding:9px 14px; border-radius:12px;">Instagram</a>
        <a id="enlaceWhatsApp" href="#" target="_blank" rel="noopener noreferrer" class="btn-neon" style="padding:9px 16px; border-radius:12px; font-size:0.86rem;">
          WhatsApp ({{ whatsapp_num }})
        </a>
      </div>
    </div>
  </div>

  <!-- PANEL LATERAL DE PRESUPUESTO -->
  <div class="drawer-backdrop" id="drawerPresupuesto" onclick="cerrarDrawerFondo(event)">
    <aside class="drawer-panel" aria-label="Presupuesto">
      <div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:12px; border-bottom:1px solid var(--border-violeta);">
        <h2 style="font-size:1.15rem; font-weight:800;">Presupuesto — ARIA</h2>
        <button type="button" class="btn-mini" onclick="cerrarPresupuesto()">✕</button>
      </div>

      <div class="drawer-lista" id="listaPresupuesto"></div>

      <div style="border-top:1px solid var(--border-violeta); padding-top:14px; display:flex; flex-direction:column; gap:10px;">
        <div style="display:flex; justify-content:space-between; align-items:center; font-weight:700;">
          <span>Total estimado</span>
          <span class="mono" style="color:var(--cian-neon); font-size:1.2rem;" id="totalPresupuesto">$ 0,00</span>
        </div>
        <div class="estado-copiado" id="estadoCopiaPresupuesto"></div>
        <button type="button" class="btn-mini" style="padding:9px;" onclick="copiarResumenPresupuesto()">
          Copiar presupuesto en texto
        </button>
        <a id="btnEnviarPresupuestoWsp" href="#" target="_blank" rel="noopener noreferrer" class="btn-neon" style="padding:10px; border-radius:12px; font-size:0.88rem;">
          Enviar presupuesto por WhatsApp ({{ whatsapp_num }})
        </a>
        <a href="{{ instagram_url }}" target="_blank" rel="noopener noreferrer" class="btn-mini" style="padding:9px; text-align:center;">
          Instagram: @{{ instagram_user }}
        </a>
        <button type="button" class="btn-mini" style="padding:10px;" onclick="limpiarPresupuesto()">Vaciar presupuesto</button>
      </div>
    </aside>
  </div>

  <script>
    const WSP_NUMERO_LINK = {{ whatsapp_wa | tojson }};
    let toastTimer = null;

    (function iniciarFondoParticulas() {
      if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const canvas = document.getElementById("bgParticulas");
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      const colores = ["#8B5CF6", "#22D3EE", "#EC4899", "#C084FC", "#34D399"];
      let ancho = 0;
      let alto = 0;
      let particulas = [];

      function redimensionar() {
        ancho = canvas.width = window.innerWidth;
        alto = canvas.height = window.innerHeight;
        const cantidad = Math.min(48, Math.max(22, Math.floor((ancho * alto) / 36000)));
        particulas = Array.from({ length: cantidad }, () => ({
          x: Math.random() * ancho,
          y: Math.random() * alto,
          vx: (Math.random() - 0.5) * 0.45,
          vy: (Math.random() - 0.5) * 0.45,
          r: Math.random() * 2.1 + 1.0,
          color: colores[Math.floor(Math.random() * colores.length)],
          fase: Math.random() * Math.PI * 2
        }));
      }

      function animar() {
        ctx.clearRect(0, 0, ancho, alto);

        for (let i = 0; i < particulas.length; i++) {
          const p = particulas[i];
          p.x += p.vx;
          p.y += p.vy;
          p.fase += 0.025;

          if (p.x < 0 || p.x > ancho) p.vx *= -1;
          if (p.y < 0 || p.y > alto) p.vy *= -1;

          const alpha = 0.38 + Math.sin(p.fase) * 0.22;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          ctx.fillStyle = p.color;
          ctx.globalAlpha = alpha;
          ctx.fill();

          for (let j = i + 1; j < particulas.length; j++) {
            const q = particulas[j];
            const dx = p.x - q.x;
            const dy = p.y - q.y;
            const dist = Math.hypot(dx, dy);
            if (dist < 130) {
              ctx.beginPath();
              ctx.moveTo(p.x, p.y);
              ctx.lineTo(q.x, q.y);
              ctx.strokeStyle = p.color;
              ctx.globalAlpha = (1 - dist / 130) * 0.14;
              ctx.lineWidth = 1;
              ctx.stroke();
            }
          }
        }
        ctx.globalAlpha = 1;
        requestAnimationFrame(animar);
      }

      redimensionar();
      window.addEventListener("resize", redimensionar);
      requestAnimationFrame(animar);
    })();

    const btnArriba = document.getElementById("btnArriba");
    window.addEventListener("scroll", () => {
      if (!btnArriba) return;
      if (window.scrollY > 360) {
        btnArriba.classList.add("visible");
      } else {
        btnArriba.classList.remove("visible");
      }
    }, { passive: true });

    function mostrarToast(texto) {
      const el = document.getElementById("toastAria");
      if (!el) return;
      el.textContent = texto;
      el.classList.add("visible");
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => {
        el.classList.remove("visible");
      }, 2400);
    }

    const inputModelo = document.getElementById("inputModelo");
    if (inputModelo) {
      inputModelo.addEventListener("input", () => {
        const cards = document.querySelectorAll("#gridReparaciones .card-rep");
        if (!cards.length) return;
        const terms = inputModelo.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
        cards.forEach((card) => {
          const txt = card.dataset.tituloRep || "";
          const match = terms.every((t) => txt.includes(t));
          card.style.display = match ? "flex" : "none";
        });
      });
    }

    function abrirTurnoModal(modelo, tipo, totalFmt) {
      const msg = `Hola ARIA, quiero consultar / pedir turno por *${modelo}* — ${tipo} (Presupuesto estimado: ${totalFmt}).`;
      const area = document.getElementById("textoConsulta");
      const wa = document.getElementById("enlaceWhatsApp");
      const estado = document.getElementById("estadoCopiaModal");
      if (estado) estado.textContent = "";
      area.value = msg;
      wa.href = "https://wa.me/" + WSP_NUMERO_LINK + "?text=" + encodeURIComponent(msg);
      document.getElementById("modalTurno").classList.add("abierto");
    }

    function cerrarTurnoModal() {
      document.getElementById("modalTurno").classList.remove("abierto");
    }

    function cerrarModalFondo(ev) {
      if (ev.target.id === "modalTurno") cerrarTurnoModal();
    }

    function copiarTextoSeguro(texto, idEstado) {
      const elEstado = document.getElementById(idEstado);
      const confirmar = () => {
        if (elEstado) elEstado.textContent = "Copiado al portapapeles.";
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(texto).then(confirmar).catch(() => {
          copiarConTextareaTemporal(texto);
          confirmar();
        });
      } else {
        copiarConTextareaTemporal(texto);
        confirmar();
      }
    }

    function copiarConTextareaTemporal(texto) {
      const aux = document.createElement("textarea");
      aux.value = texto;
      aux.setAttribute("readonly", "");
      aux.style.position = "absolute";
      aux.style.left = "-9999px";
      document.body.appendChild(aux);
      aux.select();
      document.execCommand("copy");
      document.body.removeChild(aux);
    }

    function copiarTextoElemento(idTextarea, idEstado) {
      const area = document.getElementById(idTextarea);
      if (!area) return;
      copiarTextoSeguro(area.value, idEstado);
    }

    const CLAVE_STORAGE = "aria_presupuesto_v1";
    let itemsPresupuesto = [];

    try {
      itemsPresupuesto = JSON.parse(localStorage.getItem(CLAVE_STORAGE) || "[]");
      if (!Array.isArray(itemsPresupuesto)) itemsPresupuesto = [];
    } catch (_) {
      itemsPresupuesto = [];
    }

    function formatoARS(valor) {
      return "$ " + Number(valor || 0).toLocaleString("es-AR", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      });
    }

    function animarBadge() {
      const badge = document.getElementById("contadorPresupuesto");
      if (!badge) return;
      badge.classList.remove("badge-pulso");
      void badge.offsetWidth;
      badge.classList.add("badge-pulso");
    }

    function guardarEstado() {
      localStorage.setItem(CLAVE_STORAGE, JSON.stringify(itemsPresupuesto));
      renderizarPresupuesto();
      animarBadge();
    }

    function agregarAlPresupuesto(id, nombre, precio) {
      const existente = itemsPresupuesto.find((it) => it.id === id);
      if (existente) {
        existente.cantidad += 1;
      } else {
        itemsPresupuesto.push({
          id: id,
          nombre: nombre,
          precio: Number(precio) || 0,
          cantidad: 1,
          nota: ""
        });
      }
      guardarEstado();
      mostrarToast("Agregado al presupuesto: " + nombre);
      abrirPresupuesto();
    }

    function actualizarNota(id, valorNota) {
      const item = itemsPresupuesto.find((it) => it.id === id);
      if (!item) return;
      item.nota = valorNota;
      localStorage.setItem(CLAVE_STORAGE, JSON.stringify(itemsPresupuesto));
      actualizarEnlacePresupuesto();
    }

    function cambiarCantidad(id, delta) {
      const idx = itemsPresupuesto.findIndex((it) => it.id === id);
      if (idx === -1) return;
      itemsPresupuesto[idx].cantidad += delta;
      if (itemsPresupuesto[idx].cantidad <= 0) {
        itemsPresupuesto.splice(idx, 1);
      }
      guardarEstado();
    }

    function quitarItem(id) {
      itemsPresupuesto = itemsPresupuesto.filter((it) => it.id !== id);
      guardarEstado();
    }

    function limpiarPresupuesto() {
      itemsPresupuesto = [];
      guardarEstado();
    }

    function construirTextoPresupuesto() {
      if (!itemsPresupuesto.length) {
        return "Hola ARIA, quiero consultar un presupuesto.";
      }
      const totalMonto = itemsPresupuesto.reduce((acc, it) => acc + (it.precio * it.cantidad), 0);
      const detalleLineas = itemsPresupuesto.map((it) => {
        const notaTxt = it.nota && it.nota.trim() ? ` [${it.nota.trim()}]` : "";
        return `- ${it.nombre}${notaTxt} x${it.cantidad}: ${formatoARS(it.precio * it.cantidad)}`;
      }).join("\\n");
      return `Hola ARIA, te envío mi presupuesto:\\n${detalleLineas}\\nTotal estimado: ${formatoARS(totalMonto)}`;
    }

    function actualizarEnlacePresupuesto() {
      const btnWsp = document.getElementById("btnEnviarPresupuestoWsp");
      if (!btnWsp) return;
      btnWsp.href = "https://wa.me/" + WSP_NUMERO_LINK + "?text=" + encodeURIComponent(construirTextoPresupuesto());
    }

    function copiarResumenPresupuesto() {
      copiarTextoSeguro(construirTextoPresupuesto(), "estadoCopiaPresupuesto");
    }

    function escaparHtml(texto) {
      return String(texto || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function renderizarPresupuesto() {
      const cont = document.getElementById("listaPresupuesto");
      const badge = document.getElementById("contadorPresupuesto");
      const totalEl = document.getElementById("totalPresupuesto");

      const totalUnidades = itemsPresupuesto.reduce((acc, it) => acc + it.cantidad, 0);
      const totalMonto = itemsPresupuesto.reduce((acc, it) => acc + (it.precio * it.cantidad), 0);

      badge.textContent = String(totalUnidades);
      totalEl.textContent = formatoARS(totalMonto);
      actualizarEnlacePresupuesto();

      if (!itemsPresupuesto.length) {
        cont.innerHTML = '<p style="text-align:center; padding:24px; color:var(--texto-lavanda);">Todavía no agregaste ítems al presupuesto.</p>';
        return;
      }

      cont.innerHTML = itemsPresupuesto.map((it) => {
        const idJson = JSON.stringify(it.id);
        return `
          <div class="drawer-item">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
              <div>
                <strong style="display:block; font-size:0.88rem; color:var(--texto-blanco);">${escaparHtml(it.nombre)}</strong>
                <span class="mono" style="font-size:0.78rem; color:var(--cian-neon);">${formatoARS(it.precio)} c/u · ${formatoARS(it.precio * it.cantidad)}</span>
              </div>
              <div style="display:flex; align-items:center; gap:6px; flex-shrink:0;">
                <button type="button" class="btn-mini" onclick='cambiarCantidad(${idJson}, -1)'>-</button>
                <span class="mono" style="min-width:18px; text-align:center; font-weight:700;">${it.cantidad}</span>
                <button type="button" class="btn-mini" onclick='cambiarCantidad(${idJson}, 1)'>+</button>
                <button type="button" class="btn-mini" onclick='quitarItem(${idJson})'>✕</button>
              </div>
            </div>
            <input
              type="text"
              class="input-nota"
              value="${escaparHtml(it.nota || "")}"
              placeholder="Nota opcional (ej: urgencia, color, detalle)..."
              oninput='actualizarNota(${idJson}, this.value)'
            />
          </div>
        `;
      }).join("");
    }

    function abrirPresupuesto() {
      const estado = document.getElementById("estadoCopiaPresupuesto");
      if (estado) estado.textContent = "";
      document.getElementById("drawerPresupuesto").classList.add("abierto");
    }

    function cerrarPresupuesto() {
      document.getElementById("drawerPresupuesto").classList.remove("abierto");
    }

    function cerrarDrawerFondo(ev) {
      if (ev.target.id === "drawerPresupuesto") cerrarPresupuesto();
    }

    renderizarPresupuesto();
  </script>
</body>
</html>
"""

HTML_HOME = (
    HEAD_Y_HEADER_HTML
    + """
  <main class="contenedor">
    {% if error_db %}
      <div class="alerta-db" role="alert">
        <strong>Aviso del sistema:</strong> {{ error_db }}
      </div>
    {% endif %}

    <section class="pasos-barra" aria-label="Cómo funciona">
      <div class="paso-card">
        <span class="paso-num">1</span>
        <span>Buscá tu modelo de celular o repuesto</span>
      </div>
      <div class="paso-card">
        <span class="paso-num">2</span>
        <span>Revisá el precio exacto con mano de obra</span>
      </div>
      <div class="paso-card">
        <span class="paso-num">3</span>
        <span>Pedí turno o armá tu presupuesto</span>
      </div>
    </section>

    <section class="cotizador-panel" id="cotizador">
      <div class="live-pill">
        <span class="live-dot"></span>
        <span>VILLA GESELL · COTIZADOR EN VIVO</span>
      </div>
      <h1 class="cotizador-titulo texto-gradiente">Cotizá el arreglo de tu equipo</h1>
      <p class="cotizador-sub">
        Escribí tu modelo exacto (ej. <span class="mono" style="color:var(--cian-neon);">iPhone 11</span>, <span class="mono" style="color:var(--cian-neon);">Motorola E22</span>, <span class="mono" style="color:var(--cian-neon);">Samsung A51</span>) y calculamos módulo, batería, pin de carga o tapa.
      </p>

      <form class="buscador-central" method="get" action="/#cotizador">
        <input type="hidden" name="categoria" value="{{ categoria_actual }}" />
        <input type="hidden" name="subtipo" value="{{ subtipo_actual }}" />
        <input type="hidden" name="marca" value="{{ marca_actual }}" />
        {% if busqueda %}
          <input type="hidden" name="q" value="{{ busqueda }}" />
        {% endif %}
        <input
          type="text"
          id="inputModelo"
          name="modelo"
          class="input-violeta"
          value="{{ modelo_consulta }}"
          placeholder="Ej: iPhone 11, Motorola E22, Samsung A51..."
          autocomplete="off"
        />
        <button type="submit" class="btn-neon">Cotizar</button>
        {% if modelo_consulta %}
          <a
            href="/?azar=1"
            class="btn-mini"
            style="display:inline-flex; align-items:center; padding:0 14px; border-radius:14px;"
          >Limpiar</a>
        {% endif %}
      </form>

      <div class="chips-modelos" aria-label="Modelos populares">
        {% for mod in modelos_sugeridos %}
          <a
            href="/?modelo={{ mod | urlencode }}&azar=1#cotizador"
            class="chip-modelo"
          >
            {{ mod }}
          </a>
        {% endfor %}
      </div>

      {% if reparaciones_modelo %}
        <div class="grid-reparaciones" id="gridReparaciones">
          {% for r in reparaciones_modelo %}
            <article class="card-rep" style="animation-delay: {{ [loop.index0 * 75, 300] | min }}ms;" data-titulo-rep="{{ r.titulo | lower }}">
              <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:10px;">
                <div>
                  <h2 style="font-size:1.08rem; font-weight:700; color:var(--texto-blanco);">{{ r.titulo }}</h2>
                  <p style="font-size:0.84rem; color:var(--texto-lavanda); margin-top:4px;">{{ r.calidad }}</p>
                </div>
                <span class="tag-estado {% if r.estado != 'Repuesto en stock' %}estimada{% endif %}">{{ r.estado }}</span>
              </div>

              <p style="font-size:0.82rem; color:var(--texto-lavanda);">{{ r.detalle }}</p>

              <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; margin-top:4px;">
                <span class="precio-mono">{{ r.total_fmt }}</span>

                <div style="display:flex; gap:8px;">
                  <button
                    type="button"
                    class="btn-mini"
                    onclick='agregarAlPresupuesto({{ r.id }}, {{ r.titulo | tojson }}, {{ r.total }})'
                  >
                    + Presupuesto
                  </button>
                  <button
                    type="button"
                    class="btn-neon"
                    style="padding:9px 14px; border-radius:12px; font-size:0.84rem;"
                    onclick='abrirTurnoModal({{ r.modelo | tojson }}, {{ r.tipo | tojson }}, {{ r.total_fmt | tojson }})'
                  >
                    Pedir turno / Consultar
                  </button>
                </div>
              </div>
            </article>
          {% endfor %}
        </div>
      {% endif %}
    </section>

    <section class="seccion-catalogo" id="catalogo">
      <div class="catalogo-top">
        <div>
          <h2 style="font-size:1.35rem; font-weight:800;">{{ titulo_seccion }}</h2>
          <p style="font-size:0.88rem; color:var(--texto-lavanda); margin-top:3px;">
            {% if es_aleatorio %}
              Tocá cualquier producto para ver su ficha completa. Pasá el cursor por las categorías de arriba para elegir subcategoría o marca.
            {% elif busqueda %}
              Elegí una categoría abajo si querés separar los resultados de tu búsqueda.
            {% else %}
              Mostrando productos de <strong style="color:var(--cian-neon);">{{ nombre_categoria_actual }}</strong>. Tocá cualquiera para ver detalles.
            {% endif %}
          </p>
        </div>

        <div style="display:flex; flex-wrap:wrap; gap:10px; align-items:center; font-size:0.85rem; color:var(--texto-lavanda);">
          <span>
            <strong class="mono" style="color:var(--cian-neon);">{{ productos | length }}</strong> de
            <strong class="mono" style="color:var(--cian-neon);">{{ total_filtrados }}</strong> · Pág.
            <strong class="mono" style="color:var(--cian-neon);">{{ pagina_actual }}</strong>/{{ total_paginas }}
          </span>
          <a href="/?azar=1" class="btn-mini">Mezclar al azar</a>
        </div>
      </div>

      {% if busqueda and conteo_categorias_busqueda %}
        <div class="filtros-bloque" aria-label="Separar resultados de búsqueda por categoría">
          <div class="fila-chips">
            <span class="filtro-etiqueta">Encontrados en:</span>
            <a
              href="/?categoria=todas&q={{ busqueda | urlencode }}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
              class="chip-sub {% if categoria_actual == 'todas' %}activo{% endif %}"
            >
              Todas
            </a>
            {% for c_slug, c_label, c_cant in conteo_categorias_busqueda %}
              <a
                href="/?categoria={{ c_slug }}&q={{ busqueda | urlencode }}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
                class="chip-sub {% if categoria_actual == c_slug %}activo{% endif %}"
              >
                {{ c_label }} ({{ c_cant }})
              </a>
            {% endfor %}
          </div>
        </div>
      {% endif %}

      {% if not es_aleatorio and categoria_actual != 'todas' %}
        <div class="filtros-bloque" aria-label="Filtros activos">
          <div class="fila-chips">
            <span class="filtro-etiqueta">Marca:</span>
            <a
              href="/?categoria={{ categoria_actual }}&subtipo={{ subtipo_actual }}&marca=todas{% if busqueda %}&q={{ busqueda | urlencode }}{% endif %}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
              class="chip-sub {% if marca_actual == 'todas' %}activo{% endif %}"
            >Todas</a>
            {% for m_slug, m_etiqueta in marcas_categoria_actual %}
              <a
                href="/?categoria={{ categoria_actual }}&subtipo={{ subtipo_actual }}&marca={{ m_slug }}{% if busqueda %}&q={{ busqueda | urlencode }}{% endif %}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
                class="chip-sub {% if marca_actual == m_slug %}activo{% endif %}"
              >
                {{ m_etiqueta }}
              </a>
            {% endfor %}
          </div>

          {% if subtipos %}
            <div class="fila-chips">
              <span class="filtro-etiqueta">Tipo:</span>
              {% for sub_slug, sub_etiqueta in subtipos %}
                <a
                  href="/?categoria={{ categoria_actual }}&subtipo={{ sub_slug }}&marca={{ marca_actual }}{% if busqueda %}&q={{ busqueda | urlencode }}{% endif %}{% if modelo_consulta %}&modelo={{ modelo_consulta | urlencode }}{% endif %}#catalogo"
                  class="chip-sub {% if subtipo_actual == sub_slug %}activo{% endif %}"
                >
                  {{ sub_etiqueta }}
                </a>
              {% endfor %}
            </div>
          {% endif %}
        </div>
      {% endif %}

      {% if productos %}
        <div class="grid-productos">
          {% for p in productos %}
            <article class="card-prod" style="animation-delay: {{ [loop.index0 * 40, 260] | min }}ms;">
              <div>
                <a href="/producto/{{ p.id }}" class="img-box-link" aria-label="Ver {{ p.nombre }}">
                  <div class="img-box">
                    {% if p.img_url %}
                      <img src="{{ p.img_url }}" alt="{{ p.nombre }}" loading="lazy" />
                    {% else %}
                      <span style="font-size:0.82rem; color:var(--texto-lavanda);">Sin imagen</span>
                    {% endif %}
                  </div>
                </a>

                <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:10px;">
                  <span class="tag-lila">{{ p.categoria_label }}</span>
                  <span class="tag-cian">{{ p.marca_label }}</span>
                  <span class="tag-fucsia">{{ p.subtipo_label }}</span>
                </div>

                <h3 class="prod-nombre" style="margin-top:8px;">
                  <a href="/producto/{{ p.id }}" class="prod-nombre-link">{{ p.nombre }}</a>
                </h3>
              </div>

              <div>
                <div class="prod-precio">{{ p.precio_formateado }}</div>
                <div style="display:flex; gap:6px; margin-top:10px;">
                  <button
                    type="button"
                    class="btn-neon"
                    style="flex:1; padding:9px 12px; border-radius:12px; font-size:0.84rem;"
                    onclick='agregarAlPresupuesto({{ p.id }}, {{ p.nombre | tojson }}, {{ p.precio_venta }})'
                  >
                    + Presupuesto
                  </button>
                  <a
                    href="/producto/{{ p.id }}"
                    class="btn-mini"
                    style="display:grid; place-items:center; padding:0 12px;"
                    title="Ver producto completo"
                  >Ver</a>
                </div>
              </div>
            </article>
          {% endfor %}
        </div>

        {% if total_paginas > 1 %}
          <nav class="paginacion" aria-label="Paginación">
            <span class="mono" style="font-size:0.8rem; color:var(--texto-lavanda);">
              Mostrando {{ por_pagina }} por página
            </span>

            <div class="paginacion-botones">
              <a
                href="{{ url_anterior }}#catalogo"
                class="btn-pag {% if pagina_actual <= 1 %}deshabilitada{% endif %}"
              >← Anterior</a>

              {% for item_p in rango_paginas %}
                {% if item_p is none %}
                  <span class="pag-puntos">...</span>
                {% else %}
                  <a
                    href="{{ urls_paginas[item_p] }}#catalogo"
                    class="btn-pag {% if item_p == pagina_actual %}activa{% endif %}"
                  >{{ item_p }}</a>
                {% endif %}
              {% endfor %}

              <a
                href="{{ url_siguiente }}#catalogo"
                class="btn-pag {% if pagina_actual >= total_paginas %}deshabilitada{% endif %}"
              >Siguiente →</a>
            </div>
          </nav>
        {% endif %}
      {% else %}
        <div style="text-align:center; padding:36px 14px; color:var(--texto-lavanda); border:1px dashed var(--border-violeta); border-radius:16px;">
          No se encontraron productos para esta búsqueda o filtro.
        </div>
      {% endif %}
    </section>
  </main>
"""
    + FOOTER_Y_SCRIPTS_HTML
)

HTML_DETALLE = (
    HEAD_Y_HEADER_HTML
    + """
  <main class="contenedor">
    {% if error_db %}
      <div class="alerta-db" role="alert">
        <strong>Aviso del sistema:</strong> {{ error_db }}
      </div>
    {% endif %}

    {% if producto %}
      <nav class="breadcrumb" aria-label="Ruta">
        <a href="/?azar=1">Inicio</a>
        <span>›</span>
        <a href="/?categoria={{ producto.categoria_slug }}#catalogo">{{ producto.categoria_label }}</a>
        <span>›</span>
        <a href="/?categoria={{ producto.categoria_slug }}&marca={{ producto.marca_slug }}#catalogo">{{ producto.marca_label }}</a>
        <span>›</span>
        <span style="color:var(--texto-blanco);">{{ producto.nombre }}</span>
      </nav>

      <section class="detalle-card">
        <div class="detalle-img-box">
          {% if producto.img_url %}
            <img src="{{ producto.img_url }}" alt="{{ producto.nombre }}" />
          {% else %}
            <span style="color:var(--texto-lavanda);">Sin imagen disponible</span>
          {% endif %}
        </div>

        <div class="detalle-info">
          <div style="display:flex; flex-wrap:wrap; gap:8px;">
            <span class="tag-lila">{{ producto.categoria_label }}</span>
            <span class="tag-cian">{{ producto.marca_label }}</span>
            <span class="tag-fucsia">{{ producto.subtipo_label }}</span>
          </div>

          <h1 style="font-size:1.65rem; font-weight:800; line-height:1.25; color:var(--texto-blanco);">
            {{ producto.nombre }}
          </h1>

          <div style="display:flex; flex-wrap:wrap; align-items:center; gap:14px;">
            <span class="precio-mono" style="font-size:1.8rem;">{{ producto.precio_formateado }}</span>
            <span class="tag-estado">Disponible · {{ ubicacion_local }}</span>
          </div>

          <p style="font-size:0.95rem; color:var(--texto-lavanda); line-height:1.6;">
            {{ producto.descripcion }}
          </p>

          <ul class="detalle-lista">
            {% for punto in producto.puntos %}
              <li>
                <span style="color:var(--cian-neon); font-weight:800;">✔</span>
                <span>{{ punto }}</span>
              </li>
            {% endfor %}
          </ul>

          <div style="display:flex; flex-wrap:wrap; gap:10px; margin-top:4px;">
            <button
              type="button"
              class="btn-neon"
              style="padding:12px 22px; font-size:0.95rem;"
              onclick='agregarAlPresupuesto({{ producto.id }}, {{ producto.nombre | tojson }}, {{ producto.precio_venta }})'
            >
              + Agregar al Presupuesto
            </button>
            <a
              href="https://wa.me/{{ whatsapp_wa }}?text={{ ('Hola ARIA! Quiero consultar por este producto: ' + producto.nombre + ' (' + producto.precio_formateado + ')') | urlencode }}"
              target="_blank"
              rel="noopener noreferrer"
              class="btn-mini"
              style="padding:12px 18px; border-radius:14px; display:inline-flex; align-items:center; border-color:rgba(37,211,102,0.55); color:#25D366;"
            >
              Consultar por WhatsApp
            </a>
            <a
              href="/?categoria={{ producto.categoria_slug }}#catalogo"
              class="btn-mini"
              style="padding:12px 16px; border-radius:14px; display:inline-flex; align-items:center;"
            >
              ← Volver a {{ producto.categoria_label }}
            </a>
          </div>
        </div>
      </section>

      {% if relacionados %}
        <section class="seccion-catalogo">
          <h2 style="font-size:1.25rem; font-weight:800; margin-bottom:16px;">Productos relacionados</h2>
          <div class="grid-productos">
            {% for p in relacionados %}
              <article class="card-prod" style="animation-delay: {{ [loop.index0 * 50, 200] | min }}ms;">
                <div>
                  <a href="/producto/{{ p.id }}" class="img-box-link">
                    <div class="img-box">
                      {% if p.img_url %}
                        <img src="{{ p.img_url }}" alt="{{ p.nombre }}" loading="lazy" />
                      {% else %}
                        <span style="font-size:0.82rem; color:var(--texto-lavanda);">Sin imagen</span>
                      {% endif %}
                    </div>
                  </a>
                  <div style="display:flex; flex-wrap:wrap; gap:6px; margin-top:10px;">
                    <span class="tag-lila">{{ p.categoria_label }}</span>
                    <span class="tag-cian">{{ p.marca_label }}</span>
                  </div>
                  <h3 class="prod-nombre" style="margin-top:8px;">
                    <a href="/producto/{{ p.id }}" class="prod-nombre-link">{{ p.nombre }}</a>
                  </h3>
                </div>
                <div>
                  <div class="prod-precio">{{ p.precio_formateado }}</div>
                  <div style="display:flex; gap:6px; margin-top:10px;">
                    <button
                      type="button"
                      class="btn-neon"
                      style="flex:1; padding:9px 12px; border-radius:12px; font-size:0.84rem;"
                      onclick='agregarAlPresupuesto({{ p.id }}, {{ p.nombre | tojson }}, {{ p.precio_venta }})'
                    >
                      + Presupuesto
                    </button>
                    <a href="/producto/{{ p.id }}" class="btn-mini" style="display:grid; place-items:center; padding:0 12px;">Ver</a>
                  </div>
                </div>
              </article>
            {% endfor %}
          </div>
        </section>
      {% endif %}
    {% else %}
      <section class="seccion-catalogo" style="text-align:center; padding:48px 20px;">
        <h1 style="font-size:1.5rem; font-weight:800; margin-bottom:10px;">Producto no encontrado</h1>
        <p style="color:var(--texto-lavanda); margin-bottom:20px;">El producto que buscás ya no está disponible o cambió de catálogo.</p>
        <a href="/?azar=1" class="btn-neon">Volver al inicio de ARIA</a>
      </section>
    {% endif %}
  </main>
"""
    + FOOTER_Y_SCRIPTS_HTML
)

HTML_LEGAL = (
    HEAD_Y_HEADER_HTML
    + """
  <main class="contenedor">
    <section class="seccion-catalogo" style="max-width:900px; margin:0 auto; width:100%; display:flex; flex-direction:column; gap:18px;">
      <h1 class="texto-gradiente" style="font-size:1.7rem; font-weight:800;">Privacidad, Términos y Garantía — ARIA</h1>
      <p style="color:var(--texto-lavanda); line-height:1.6;">
        En <strong style="color:#FAFAFA;">ARIA ({{ ubicacion_local }})</strong> cuidamos la transparencia de tus presupuestos y tus datos:
      </p>
      <ul class="detalle-lista">
        <li><span style="color:var(--cian-neon); font-weight:800;">1.</span><span><strong>Privacidad:</strong> Este sitio no solicita contraseñas ni datos bancarios online. Los ítems que sumás al presupuesto se guardan únicamente en tu propio navegador (localStorage) y vos elegís si enviarlos por WhatsApp o Instagram.</span></li>
        <li><span style="color:var(--cian-neon); font-weight:800;">2.</span><span><strong>Presupuestos y Repuestos:</strong> Los precios publicados son orientativos y están sujetos a confirmación de stock y diagnóstico físico del equipo (por ejemplo, si el marco del equipo está doblado o dañado al cambiar un módulo).</span></li>
        <li><span style="color:var(--cian-neon); font-weight:800;">3.</span><span><strong>Garantía de Reparaciones:</strong> Las reparaciones cuentan con garantía escrita sobre la falla/repuesto intervenido, siempre que el equipo no presente nuevos golpes, humedad ni manipulación externa.</span></li>
      </ul>
      <div>
        <a href="/?azar=1" class="btn-neon">Volver al catálogo</a>
      </div>
    </section>
  </main>
"""
    + FOOTER_Y_SCRIPTS_HTML
)


def _contexto_base(marcas_por_categoria, **extra):
    base = {
        "page_title": "ARIA — Servicio Técnico y Repuestos en Villa Gesell",
        "categorias": CATEGORIAS,
        "subtipos_por_categoria": SUBTIPOS_POR_CATEGORIA,
        "marcas_por_categoria": marcas_por_categoria,
        "marcas_categoria_actual": (),
        "subtipos": (),
        "modelos_sugeridos": MODELOS_SUGERIDOS,
        "categoria_actual": "todas",
        "nombre_categoria_actual": "Toda la tienda",
        "marca_actual": "todas",
        "subtipo_actual": "todos",
        "busqueda": "",
        "modelo_consulta": "",
        "es_aleatorio": False,
        "error_db": None,
        "ubicacion_local": UBICACION_LOCAL,
        "whatsapp_num": WHATSAPP_NUMERO,
        "whatsapp_wa": WHATSAPP_WA_NUMERO,
        "instagram_user": INSTAGRAM_USER,
        "instagram_url": INSTAGRAM_URL,
        "email_contacto": EMAIL_CONTACTO,
        "palmeras_fondo": PALMERAS_FONDO,
    }
    base.update(extra)
    return base


@app.route("/")
def inicio():
    tiene_param_categoria = "categoria" in request.args
    tiene_param_subtipo = "subtipo" in request.args
    tiene_param_marca = "marca" in request.args
    busqueda = (request.args.get("q") or "").strip()
    modelo_consulta = (request.args.get("modelo") or "").strip()
    azar_param = (request.args.get("azar") or "").strip()

    categoria_raw = (request.args.get("categoria") or "").strip().lower()
    subtipo = (request.args.get("subtipo") or "todos").strip().lower()
    marca = (request.args.get("marca") or "todas").strip().lower()

    if categoria_raw == "todas":
        categoria = "todas"
    elif categoria_raw in CATEGORIAS_VALIDAS:
        categoria = categoria_raw
    elif busqueda and not tiene_param_categoria:
        categoria = "todas"
    else:
        categoria = "repuestos"

    if marca not in MARCAS_VALIDAS:
        marca = "todas"

    if categoria != "todas":
        subtipos_disponibles = SUBTIPOS_POR_CATEGORIA.get(categoria, SUBTIPOS_POR_CATEGORIA["repuestos"])
        subtipos_validos = {s_slug for s_slug, _ in subtipos_disponibles}
        if subtipo not in subtipos_validos:
            subtipo = "todos"
    else:
        subtipos_disponibles = ()
        subtipo = "todos"

    es_aleatorio = (
        (not busqueda and marca == "todas" and subtipo == "todos")
        and (azar_param == "1" or not (tiene_param_categoria or tiene_param_subtipo or tiene_param_marca))
    )
    if es_aleatorio:
        categoria = "todas"

    semilla = (request.args.get("s") or "").strip()
    if es_aleatorio and not semilla:
        semilla = str(random.randint(100000, 999999))

    try:
        pagina_solicitada = int(request.args.get("pagina") or "1")
    except ValueError:
        pagina_solicitada = 1
    if pagina_solicitada < 1:
        pagina_solicitada = 1

    marcas_por_categoria = obtener_marcas_por_categoria()

    (
        productos_pagina,
        total_filtrados,
        total_paginas,
        pagina_actual,
        conteo_categorias_busqueda,
        error_db,
    ) = consultar_productos_db(
        categoria=categoria,
        subtipo=subtipo,
        marca=marca,
        busqueda=busqueda,
        aleatorio=es_aleatorio,
        semilla=semilla,
        pagina=pagina_solicitada,
        por_pagina=PRODUCTOS_POR_PAGINA,
    )

    nombre_categoria_actual = MAPA_TITULOS_CATEGORIAS.get(categoria, "Toda la tienda")

    if es_aleatorio:
        titulo_seccion = "Destacados al azar"
    elif busqueda and categoria == "todas":
        titulo_seccion = f'Resultados para "{busqueda}"'
    elif busqueda:
        titulo_seccion = f'"{busqueda}" en {nombre_categoria_actual}'
    else:
        titulo_seccion = nombre_categoria_actual

    rango_paginas = calcular_rango_paginas(pagina_actual, total_paginas, max_botones=7)
    urls_paginas = {
        p: construir_url_estado(
            categoria=categoria,
            subtipo=subtipo,
            marca=marca,
            busqueda=busqueda,
            modelo=modelo_consulta,
            pagina=p,
            azar=es_aleatorio,
            semilla=semilla,
        )
        for p in rango_paginas
        if p is not None
    }
    url_anterior = construir_url_estado(
        categoria=categoria,
        subtipo=subtipo,
        marca=marca,
        busqueda=busqueda,
        modelo=modelo_consulta,
        pagina=max(1, pagina_actual - 1),
        azar=es_aleatorio,
        semilla=semilla,
    )
    url_siguiente = construir_url_estado(
        categoria=categoria,
        subtipo=subtipo,
        marca=marca,
        busqueda=busqueda,
        modelo=modelo_consulta,
        pagina=min(total_paginas, pagina_actual + 1),
        azar=es_aleatorio,
        semilla=semilla,
    )

    reparaciones_modelo = calcular_reparaciones_modelo(modelo_consulta)

    ctx = _contexto_base(
        marcas_por_categoria,
        marcas_categoria_actual=marcas_por_categoria.get(categoria, ()),
        subtipos=subtipos_disponibles,
        categoria_actual=categoria,
        nombre_categoria_actual=nombre_categoria_actual,
        marca_actual=marca,
        subtipo_actual=subtipo,
        titulo_seccion=titulo_seccion,
        busqueda=busqueda,
        modelo_consulta=modelo_consulta,
        reparaciones_modelo=reparaciones_modelo,
        productos=productos_pagina,
        total_filtrados=total_filtrados,
        pagina_actual=pagina_actual,
        total_paginas=total_paginas,
        por_pagina=PRODUCTOS_POR_PAGINA,
        rango_paginas=rango_paginas,
        urls_paginas=urls_paginas,
        url_anterior=url_anterior,
        url_siguiente=url_siguiente,
        conteo_categorias_busqueda=conteo_categorias_busqueda,
        es_aleatorio=es_aleatorio,
        error_db=error_db,
    )
    return Response(render_template_string(HTML_HOME, **ctx), mimetype="text/html")


@app.route("/producto/<int:prod_id>")
def detalle_producto(prod_id: int):
    marcas_por_categoria = obtener_marcas_por_categoria()
    producto, relacionados, error_db = obtener_producto_detalle(prod_id)
    titulo = f"{producto['nombre']} — ARIA" if producto else "Producto no encontrado — ARIA"

    ctx = _contexto_base(
        marcas_por_categoria,
        page_title=titulo,
        categoria_actual=producto["categoria_slug"] if producto else "todas",
        producto=producto,
        relacionados=relacionados,
        error_db=error_db,
    )
    status_code = 200 if producto or error_db else 404
    return Response(render_template_string(HTML_DETALLE, **ctx), status=status_code, mimetype="text/html")


@app.route("/info-legal")
def info_legal():
    marcas_por_categoria = obtener_marcas_por_categoria()
    ctx = _contexto_base(
        marcas_por_categoria,
        page_title="Privacidad, Términos y Garantía — ARIA",
    )
    return Response(render_template_string(HTML_LEGAL, **ctx), mimetype="text/html")


@app.route("/imagenes/<path:filename>")
def servir_imagen(filename):
    ruta_segura = os.path.realpath(os.path.join(CARPETA_IMAGENES, filename))
    if not ruta_segura.startswith(CARPETA_IMAGENES + os.sep):
        return Response("Acceso no permitido", status=403)
    return send_from_directory(CARPETA_IMAGENES, filename)


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    puerto = int(os.environ.get("PORT", os.environ.get("APP_PORT", "5000")))
    modo_debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(host=host, port=puerto, debug=modo_debug)



