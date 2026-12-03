import re
import mysql.connector
from mysql.connector import Error
import streamlit as st

st.set_page_config(page_title="Service Celulares - Acceso", page_icon="📱", layout="centered")

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "2809",
    "database": "taller_celulares",
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def validar_registro(nombre: str, apellido: str, gmail: str, contrasena: str) -> list[str]:
    errores = []

    nombre_limpio = nombre.strip()
    apellido_limpio = apellido.strip()
    gmail_limpio = gmail.strip().lower()

    if len(nombre_limpio) < 2 or not re.fullmatch(r"[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+", nombre_limpio):
        errores.append("El nombre debe tener al menos 2 letras y solo contener caracteres alfabéticos.")

    if len(apellido_limpio) < 2 or not re.fullmatch(r"[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+", apellido_limpio):
        errores.append("El apellido debe tener al menos 2 letras y solo contener caracteres alfabéticos.")

    if not re.fullmatch(r"[a-z0-9._%+-]+@gmail\.com", gmail_limpio):
        errores.append("Ingresa un correo Gmail válido (ejemplo: usuario@gmail.com).")

    # Regla de 8 caracteres; si exigen solo 8 dígitos numéricos, usa r"^\d{8}$"
    if len(contrasena) != 8:
        errores.append("La contraseña debe tener exactamente 8 caracteres.")

    return errores


def correo_existe(gmail: str) -> bool:
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM usuarios WHERE gmail = %s LIMIT 1", (gmail,))
        return cursor.fetchone() is not None
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def registrar_usuario(nombre: str, apellido: str, gmail: str, contrasena: str) -> tuple[bool, str]:
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        sql = """
            INSERT INTO usuarios (nombre, apellido, gmail, contrasena)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(sql, (nombre.strip(), apellido.strip(), gmail.strip().lower(), contrasena))
        conn.commit()
        return True, "Usuario registrado correctamente en la base de datos."
    except Error as err:
        if err.errno == 1062:
            return False, "Ese correo Gmail ya se encuentra registrado."
        return False, f"Error de base de datos: {err}"
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


st.title("📱 Taller de Reparación de Celulares")
st.caption("Sistema de gestión — Módulo de acceso y registro")

apartado = st.radio(
    "Selecciona un apartado:",
    ["Iniciar sesión", "Registrarse"],
    horizontal=True,
)

st.divider()

if apartado == "Iniciar sesión":
    st.subheader("Iniciar sesión")
    st.info("Este apartado es solo ilustrativo para la entrega del parcial; utiliza **Registrarse**.")

    with st.form("form_login"):
        login_gmail = st.text_input("Correo Gmail", placeholder="tecnico@gmail.com")
        login_pass = st.text_input("Contraseña", type="password", max_chars=8)
        submitted_login = st.form_submit_button("Ingresar")

    if submitted_login:
        st.warning("Inicio de sesión deshabilitado en esta versión del trabajo práctico.")

else:
    st.subheader("Registrarse")
    st.write("Completa los datos obligatorios. La contraseña debe tener **8 caracteres** y el Gmail debe ser **único**.")

    with st.form("form_registro", clear_on_submit=False):
        col1, col2 = st.columns(2)
        with col1:
            nombre = st.text_input("Nombre", placeholder="Ej. Lucas")
        with col2:
            apellido = st.text_input("Apellido", placeholder="Ej. Gómez")

        gmail = st.text_input("Gmail", placeholder="Ej. lucas.gomez@gmail.com")
        contrasena = st.text_input("Contraseña (8 caracteres)", type="password", max_chars=8)

        submitted_registro = st.form_submit_button("Crear cuenta")

    if submitted_registro:
        errores = validar_registro(nombre, apellido, gmail, contrasena)

        if not errores:
            try:
                if correo_existe(gmail.strip().lower()):
                    errores.append("El correo Gmail ingresado ya está registrado.")
            except Error as err:
                errores.append(f"No se pudo verificar el correo en MySQL: {err}")

        if errores:
            for error in errores:
                st.error(error)
        else:
            ok, mensaje = registrar_usuario(nombre, apellido, gmail, contrasena)
            if ok:
                st.success(mensaje)
            else:
                st.error(mensaje)