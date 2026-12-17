from tkinter import ttk
from config.configuracion import (
    COLOR_AZUL,
    COLOR_BLANCO,
    COLOR_BORDE,
    COLOR_FONDO,
    COLOR_PRIMARIO_OSCURO,
    COLOR_TEXTO,
    COLOR_TEXTO_SECUNDARIO,
)

FUENTE_FAMILIA = "Segoe UI"

FUENTE_TITULO = (FUENTE_FAMILIA, 22, "bold")
FUENTE_SUBTITULO = (FUENTE_FAMILIA, 13)
FUENTE_SECCION = (FUENTE_FAMILIA, 15, "bold")
FUENTE_CARD_TITULO = (FUENTE_FAMILIA, 12)
FUENTE_CARD_NUMERO = (FUENTE_FAMILIA, 30, "bold")
FUENTE_BOTON = (FUENTE_FAMILIA, 13, "bold")
FUENTE_MENU = (FUENTE_FAMILIA, 13)
FUENTE_TABLA = (FUENTE_FAMILIA, 10)
FUENTE_TABLA_HEADER = (FUENTE_FAMILIA, 10, "bold")


def configurar_estilos_treeview() -> None:
    """Configura el estilo empresarial de ttk.Treeview para Windows."""
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "Inventario.Treeview",
        background=COLOR_BLANCO,
        foreground=COLOR_TEXTO,
        fieldbackground=COLOR_BLANCO,
        rowheight=32,
        font=FUENTE_TABLA,
        bordercolor=COLOR_BORDE,
        borderwidth=1,
    )

    style.map(
        "Inventario.Treeview",
        background=[("selected", "#DBEAFE")],
        foreground=[("selected", COLOR_PRIMARIO_OSCURO)],
    )

    style.configure(
        "Inventario.Treeview.Heading",
        background=COLOR_PRIMARIO_OSCURO,
        foreground=COLOR_BLANCO,
        font=FUENTE_TABLA_HEADER,
        relief="flat",
        padding=(8, 8),
    )

    style.map(
        "Inventario.Treeview.Heading",
        background=[("active", COLOR_AZUL)],
    )


def estilo_boton_primario(color: str = COLOR_AZUL, hover: str = "#1D4ED8") -> dict:
    return {
        "fg_color": color,
        "hover_color": hover,
        "text_color": COLOR_BLANCO,
        "font": FUENTE_BOTON,
        "corner_radius": 8,
        "height": 36,
    }


def estilo_boton_secundario() -> dict:
    return {
        "fg_color": COLOR_FONDO,
        "hover_color": "#E2E8F0",
        "text_color": COLOR_TEXTO,
        "border_width": 1,
        "border_color": COLOR_BORDE,
        "font": (FUENTE_FAMILIA, 12, "bold"),
        "corner_radius": 8,
        "height": 36,
    }