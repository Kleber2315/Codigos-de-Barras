import os
import sys
from pathlib import Path


def _obtener_carpeta_documentos() -> Path:
    """Obtiene la ruta real de la carpeta Documentos del usuario en Windows."""
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as key:
                valor, _ = winreg.QueryValueEx(key, "Personal")
                ruta = Path(os.path.expandvars(valor))
                if ruta.is_dir():
                    return ruta
        except Exception:
            pass
    return Path.home() / "Documents"


# Rutas principales del proyecto (compatible con script .py y ejecutable .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

DIR_CODIGOS = BASE_DIR / "codigos_generados"
DIR_DOCUMENTOS = _obtener_carpeta_documentos()

# Información institucional (GAF-RGT-008)
EMPRESA = "Intuito S.A."
CODIGO_DOCUMENTO = "GAF-RGT-008"
PREFIJO_EMPRESARIAL = "786352618956"

# Paleta de colores empresarial
COLOR_PRIMARIO_OSCURO = "#172B4D"
COLOR_AZUL = "#2563EB"
COLOR_AZUL_HOVER = "#1D4ED8"
COLOR_FONDO = "#F3F6FA"
COLOR_BLANCO = "#FFFFFF"
COLOR_VERDE = "#16A34A"
COLOR_VERDE_HOVER = "#15803D"
COLOR_NARANJA = "#EA580C"
COLOR_NARANJA_HOVER = "#C2410C"
COLOR_MORADO = "#7C3AED"
COLOR_MORADO_HOVER = "#6D28D9"
COLOR_ROJO = "#DC2626"
COLOR_TEXTO = "#1E293B"
COLOR_TEXTO_SECUNDARIO = "#64748B"
COLOR_BORDE = "#CBD5E1"

# Hojas que no corresponden a categorías de inventario
HOJAS_IGNORAR = ["INDICACIONES"]

# Definición real de categorías basada en GAF-RGT-008_Inventario de Equipos v00.xlsx
CATEGORIAS_CONFIG = [
    {
        "nombre": "Accesorios y utilidades",
        "prefijo": "ACC",
        "hoja_excel": "ACCESORIOS UTILIDADES",
        "fila_encabezado": 14,
        "fila_inicio_datos": 15,
        "ultimo_numero_excel": 40,
        "columnas_excel": {
            "numero_item": 1,
            "equipo": 2,
            "color": 3,
            "marca_modelo": 4,
            "codigo_barra": 5,
            "observacion": 6,
        },
    },
    {
        "nombre": "Muebles de oficina",
        "prefijo": "MUE",
        "hoja_excel": "MUEBLES DE OFIC",
        "fila_encabezado": 15,
        "fila_inicio_datos": 16,
        "ultimo_numero_excel": 45,
        "columnas_excel": {
            "numero_item": 1,
            "equipo": 2,
            "color": 3,
            "tipo_material": 4,
            "codigo_barra": 5,
            "observacion": 6,
        },
    },
    {
        "nombre": "Computación",
        "prefijo": "EQC",
        "hoja_excel": "EQUIPOS COMPUTO",
        "fila_encabezado": 14,
        "fila_inicio_datos": 16,
        "ultimo_numero_excel": 136,
        "columnas_excel": {
            "numero_item": 1,
            "equipo": 2,
            "marca_modelo": 3,
            "serial_imei": 4,
            "codigo_barra": 5,
            "observacion": 6,
        },
    },
    {
        "nombre": "Celulares y tablets",
        "prefijo": "CEL",
        "hoja_excel": "BASES CELULARES",
        "fila_encabezado": 14,
        "fila_inicio_datos": 15,
        "ultimo_numero_excel": 15,
        "columnas_excel": {
            "numero_item": 1,
            "equipo": 2,
            "marca_modelo": 3,
            "color": 4,
            "procesador": 5,
            "serial_imei": 6,
            "codigo_barra": 7,
        },
    },
    {
        "nombre": "Redes e infraestructura",
        "prefijo": "RDI",
        "hoja_excel": "REDES INFRAESTRUCTURA",
        "fila_encabezado": 14,
        "fila_inicio_datos": 15,
        "ultimo_numero_excel": 40,
        "columnas_excel": {
            "numero_item": 1,
            "equipo": 2,
            "color": 3,
            "marca_modelo": 4,
            "codigo_barra": 5,
            "observacion": 6,
        },
    },
]


def inicializar_directorios() -> None:
    """Crea la carpeta local de códigos de barras si aún no existe."""
    DIR_CODIGOS.mkdir(parents=True, exist_ok=True)
    for cat in CATEGORIAS_CONFIG:
        (DIR_CODIGOS / cat["prefijo"]).mkdir(parents=True, exist_ok=True)