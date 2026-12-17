from tkinter import filedialog, messagebox
import customtkinter as ctk

from config.configuracion import (
    COLOR_AZUL,
    COLOR_BLANCO,
    COLOR_BORDE,
    COLOR_FONDO,
    COLOR_MORADO,
    COLOR_NARANJA,
    COLOR_PRIMARIO_OSCURO,
    COLOR_TEXTO,
    COLOR_TEXTO_SECUNDARIO,
    COLOR_VERDE,
    DIR_DOCUMENTOS,
    EMPRESA,
    inicializar_directorios,
)
from controladores.excel_controller import ExcelController
from controladores.inventario_controller import InventarioController
from vistas.estilos import (
    FUENTE_CARD_NUMERO,
    FUENTE_CARD_TITULO,
    FUENTE_FAMILIA,
    FUENTE_MENU,
    FUENTE_SECCION,
    FUENTE_SUBTITULO,
    FUENTE_TITULO,
    estilo_boton_primario,
    estilo_boton_secundario,
)
from vistas.inventario import VistaInventario
from vistas.reportes import VistaReportes


class VentanaPrincipal(ctk.CTk):
    def __init__(self):
        super().__init__()
        inicializar_directorios()
        self.inventario = InventarioController()

        self.title(f"{EMPRESA} | Gestión de Inventario")
        self.geometry("1280x760")
        self.minsize(1120, 680)
        self.configure(fg_color=COLOR_FONDO)

        self.botones_menu: dict[str, ctk.CTkButton] = {}
        self.vista_actual: ctk.CTkFrame | None = None

        self._construir_layout()
        self.mostrar_vista("panel")

    def _construir_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(
            self,
            width=250,
            fg_color=COLOR_PRIMARIO_OSCURO,
            corner_radius=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)

        marca_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        marca_frame.pack(fill="x", padx=22, pady=(28, 24))

        ctk.CTkLabel(
            marca_frame,
            text="INTUITO S.A.",
            font=(FUENTE_FAMILIA, 22, "bold"),
            text_color=COLOR_BLANCO,
        ).pack(anchor="w")

        ctk.CTkLabel(
            marca_frame,
            text="GESTIÓN DE ACTIVOS",
            font=(FUENTE_FAMILIA, 11, "bold"),
            text_color="#94A3B8",
        ).pack(anchor="w", pady=(2, 0))

        opciones_menu = [
            ("panel", "Panel principal"),
            ("inventario", "Inventario general"),
            ("ACC", "Accesorios y utilidades"),
            ("MUE", "Muebles de oficina"),
            ("EQC", "Computación"),
            ("CEL", "Celulares y tablets"),
            ("RDI", "Redes e infraestructura"),
            ("reportes", "Reportes y Excel"),
        ]

        for clave, texto in opciones_menu:
            btn = ctk.CTkButton(
                sidebar,
                text=texto,
                anchor="w",
                height=40,
                corner_radius=8,
                font=FUENTE_MENU,
                fg_color="transparent",
                hover_color="#253D66",
                text_color="#E2E8F0",
                command=lambda k=clave: self.mostrar_vista(k),
            )
            btn.pack(fill="x", padx=14, pady=3)
            self.botones_menu[clave] = btn

        ctk.CTkLabel(
            sidebar,
            text="Modo directo Excel (Sin BD)\nDoc: GAF-RGT-008 • v00\nElaborado por Kleber Alvarado :)",
            font=(FUENTE_FAMILIA, 11),
            text_color="#64748B",
            justify="center",
        ).pack(side="bottom", pady=16)

        self.contenedor_vistas = ctk.CTkFrame(self, fg_color=COLOR_FONDO, corner_radius=0)
        self.contenedor_vistas.grid(row=0, column=1, sticky="nsew")
        self.contenedor_vistas.grid_rowconfigure(0, weight=1)
        self.contenedor_vistas.grid_columnconfigure(0, weight=1)

    def _actualizar_estilo_menu(self, clave_activa: str) -> None:
        for clave, btn in self.botones_menu.items():
            if clave == clave_activa:
                btn.configure(fg_color=COLOR_AZUL, text_color=COLOR_BLANCO, font=(FUENTE_FAMILIA, 13, "bold"))
            else:
                btn.configure(fg_color="transparent", text_color="#E2E8F0", font=FUENTE_MENU)

    def mostrar_vista(self, clave: str) -> None:
        self._actualizar_estilo_menu(clave)

        if self.vista_actual is not None:
            self.vista_actual.destroy()

        if clave == "panel":
            self.vista_actual = self._crear_panel_principal()
        elif clave == "inventario":
            self.vista_actual = VistaInventario(
                self.contenedor_vistas,
                self.inventario,
                prefijo_categoria=None,
                titulo_vista="Inventario General",
                subtitulo_vista="Todos los activos cargados desde Excel en esta sesión",
            )
        elif clave in ("ACC", "MUE", "EQC", "CEL", "RDI"):
            titulos_cat = {
                "ACC": ("Accesorios y Utilidades", "Hoja ACCESORIOS UTILIDADES • Prefijo 786352618956ACC"),
                "MUE": ("Muebles de Oficina", "Hoja MUEBLES DE OFIC • Prefijo 786352618956MUE"),
                "EQC": ("Equipos de Computación", "Hoja EQUIPOS COMPUTO • Prefijo 786352618956EQC"),
                "CEL": ("Celulares y Tablets", "Hoja BASES CELULARES • Prefijo 786352618956CEL"),
                "RDI": ("Redes e Infraestructura", "Hoja REDES INFRAESTRUCTURA • Prefijo 786352618956RDI"),
            }
            titulo, subtitulo = titulos_cat[clave]
            self.vista_actual = VistaInventario(
                self.contenedor_vistas,
                self.inventario,
                prefijo_categoria=clave,
                titulo_vista=titulo,
                subtitulo_vista=subtitulo,
            )
        elif clave == "reportes":
            self.vista_actual = VistaReportes(self.contenedor_vistas, self.inventario)

        if self.vista_actual is not None:
            self.vista_actual.grid(row=0, column=0, sticky="nsew")

    def _crear_panel_principal(self) -> ctk.CTkFrame:
        panel = ctk.CTkFrame(self.contenedor_vistas, fg_color=COLOR_FONDO, corner_radius=0)
        stats = self.inventario.obtener_estadisticas()

        top = ctk.CTkFrame(panel, fg_color="transparent")
        top.pack(fill="x", padx=28, pady=(24, 16))

        izquierda = ctk.CTkFrame(top, fg_color="transparent")
        izquierda.pack(side="left")

        ctk.CTkLabel(
            izquierda,
            text="Panel principal",
            font=FUENTE_TITULO,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w")

        archivo_texto = (
            f"Archivo Excel activo: {self.inventario.ruta_excel_actual.name}"
            if self.inventario.ruta_excel_actual
            else "Ningún archivo Excel importado aún — pulsa 'Importar Excel (.xlsx)' para comenzar"
        )
        color_archivo = COLOR_VERDE if self.inventario.ruta_excel_actual else COLOR_NARANJA

        ctk.CTkLabel(
            izquierda,
            text=archivo_texto,
            font=(FUENTE_FAMILIA, 13, "bold"),
            text_color=color_archivo,
        ).pack(anchor="w", pady=(3, 0))

        botones_panel = ctk.CTkFrame(top, fg_color="transparent")
        botones_panel.pack(side="right")

        ctk.CTkButton(
            botones_panel,
            text="Importar Excel (.xlsx)",
            width=165,
            command=self._importar_desde_panel,
            **estilo_boton_primario(COLOR_AZUL),
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            botones_panel,
            text="Ver Inventario",
            width=140,
            command=lambda: self.mostrar_vista("inventario"),
            **estilo_boton_secundario(),
        ).pack(side="left")

        kpi_grid = ctk.CTkFrame(panel, fg_color="transparent")
        kpi_grid.pack(fill="x", padx=28, pady=6)
        kpi_grid.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")

        tarjetas = [
            ("Equipos registrados", stats["total_equipos"], COLOR_AZUL),
            ("Con código asignado", stats["con_codigo"], COLOR_VERDE),
            ("PNG exportados", stats["png_exportados"], COLOR_MORADO),
            ("Equipos sin código", stats["sin_codigo"], COLOR_NARANJA),
        ]

        for idx, (titulo_kpi, valor_kpi, color_num) in enumerate(tarjetas):
            card = ctk.CTkFrame(
                kpi_grid,
                fg_color=COLOR_BLANCO,
                corner_radius=12,
                border_width=1,
                border_color=COLOR_BORDE,
                height=120,
            )
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0 if idx == 3 else 8))
            card.pack_propagate(False)

            ctk.CTkLabel(
                card,
                text=titulo_kpi,
                font=FUENTE_CARD_TITULO,
                text_color=COLOR_TEXTO_SECUNDARIO,
            ).pack(pady=(20, 4))

            ctk.CTkLabel(
                card,
                text=str(valor_kpi),
                font=FUENTE_CARD_NUMERO,
                text_color=color_num,
            ).pack()

        resumen_card = ctk.CTkFrame(
            panel,
            fg_color=COLOR_BLANCO,
            corner_radius=12,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        resumen_card.pack(fill="both", expand=True, padx=28, pady=(18, 24))

        ctk.CTkLabel(
            resumen_card,
            text="Resumen por categoría del inventario",
            font=FUENTE_SECCION,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w", padx=22, pady=(18, 12))

        for cat in stats["por_categoria"]:
            fila = ctk.CTkFrame(
                resumen_card,
                fg_color=COLOR_FONDO,
                corner_radius=8,
                height=48,
            )
            fila.pack(fill="x", padx=22, pady=5)
            fila.pack_propagate(False)

            ctk.CTkLabel(
                fila,
                text=f"{cat['nombre']}  ({cat['prefijo']})",
                font=(FUENTE_FAMILIA, 13, "bold"),
                text_color=COLOR_TEXTO,
            ).pack(side="left", padx=16)

            ctk.CTkButton(
                fila,
                text="Abrir →",
                width=85,
                height=30,
                fg_color=COLOR_PRIMARIO_OSCURO,
                hover_color=COLOR_AZUL,
                font=(FUENTE_FAMILIA, 11, "bold"),
                command=lambda p=cat["prefijo"]: self.mostrar_vista(p),
            ).pack(side="right", padx=12)

            ctk.CTkLabel(
                fila,
                text=(
                    f"Total: {cat['total']}   |   "
                    f"Con código: {cat['con_codigo'] or 0}   |   "
                    f"PNG exportados: {cat['png_exportados'] or 0}   |   "
                    f"Sin código: {cat['sin_codigo'] or 0}"
                ),
                font=(FUENTE_FAMILIA, 12),
                text_color=COLOR_TEXTO_SECUNDARIO,
            ).pack(side="right", padx=14)

        return panel

    def _importar_desde_panel(self) -> None:
        carpeta_inicial = str(DIR_DOCUMENTOS) if DIR_DOCUMENTOS.is_dir() else None
        ruta = filedialog.askopenfilename(
            title="Seleccionar archivo Excel de inventario (Intuito S.A.)",
            initialdir=carpeta_inicial,
            filetypes=[("Archivos Excel", "*.xlsx")],
        )
        if not ruta:
            return

        try:
            excel_ctrl = ExcelController(self.inventario)
            resumen = excel_ctrl.importar_excel(ruta)
            self.mostrar_vista("panel")
            messagebox.showinfo("Importación completada", resumen)
        except Exception as exc:
            messagebox.showerror("Error al importar", str(exc))