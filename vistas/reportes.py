import calendar
from datetime import datetime
import os
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk

from config.configuracion import (
    COLOR_AZUL,
    COLOR_AZUL_HOVER,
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
)
from controladores.barcode_controller import BarcodeController
from controladores.excel_controller import ExcelController
from controladores.inventario_controller import InventarioController
from controladores.pdf_controller import PDFController
from modelos.equipo import Equipo
from vistas.estilos import (
    FUENTE_FAMILIA,
    FUENTE_SECCION,
    FUENTE_SUBTITULO,
    FUENTE_TITULO,
    estilo_boton_primario,
    estilo_boton_secundario,
)


class _ArrastreSeleccionTreeview:
    """Permite seleccionar filas arrastrando con clic izquierdo sostenido y auto-scroll en los bordes."""

    def __init__(self, tree: ttk.Treeview, on_fin_arrastre=None):
        self.tree = tree
        self.on_fin_arrastre = on_fin_arrastre
        self._inicio_iid: str | None = None
        self._arrastrando: bool = False
        self._ultimo_y: int = 0
        self._after_scroll_id: str | None = None

        self.tree.bind("<ButtonPress-1>", self._on_press, add="+")
        self.tree.bind("<B1-Motion>", self._on_motion)
        self.tree.bind("<ButtonRelease-1>", self._on_release, add="+")

    def _on_press(self, event) -> None:
        self._detener_autoscroll()
        self._inicio_iid = None
        self._arrastrando = False

        if (event.state & 0x0004) or (event.state & 0x0001):
            return

        if self.tree.identify("region", event.x, event.y) != "cell":
            return

        row_id = self.tree.identify_row(event.y)
        if row_id:
            self._inicio_iid = row_id
            self._ultimo_y = event.y

    def _on_motion(self, event):
        if not self._inicio_iid:
            return

        self._arrastrando = True
        self._ultimo_y = event.y
        self._seleccionar_hasta_y(event.y)

        alto = self.tree.winfo_height()
        if event.y < 24 or event.y > (alto - 12):
            self._iniciar_autoscroll()
        else:
            self._detener_autoscroll()

        return "break"

    def _seleccionar_hasta_y(self, y: int) -> None:
        if not self._inicio_iid:
            return

        orden = self.tree.get_children()
        if not orden or self._inicio_iid not in orden:
            return

        alto = max(self.tree.winfo_height(), 30)
        y_clamped = max(24, min(y, alto - 6))
        target_iid = self.tree.identify_row(y_clamped)

        if not target_iid:
            if y < 24:
                target_iid = orden[0]
            elif y > alto - 6:
                target_iid = orden[-1]
            else:
                return

        if target_iid not in orden:
            return

        idx1 = orden.index(self._inicio_iid)
        idx2 = orden.index(target_iid)
        i_min, i_max = min(idx1, idx2), max(idx1, idx2)
        rango = orden[i_min : i_max + 1]

        self.tree.selection_set(rango)
        self.tree.focus(target_iid)
        self.tree.see(target_iid)

    def _iniciar_autoscroll(self) -> None:
        if self._after_scroll_id is None:
            self._tick_autoscroll()

    def _detener_autoscroll(self) -> None:
        if self._after_scroll_id is not None:
            try:
                self.tree.after_cancel(self._after_scroll_id)
            except Exception:
                pass
            self._after_scroll_id = None

    def _tick_autoscroll(self) -> None:
        self._after_scroll_id = None
        if not self._inicio_iid or not self._arrastrando:
            return

        alto = self.tree.winfo_height()
        if self._ultimo_y < 24:
            self.tree.yview_scroll(-1, "units")
            self._seleccionar_hasta_y(24)
            self._after_scroll_id = self.tree.after(55, self._tick_autoscroll)
        elif self._ultimo_y > (alto - 12):
            self.tree.yview_scroll(1, "units")
            self._seleccionar_hasta_y(alto - 8)
            self._after_scroll_id = self.tree.after(55, self._tick_autoscroll)

    def _on_release(self, event) -> None:
        self._detener_autoscroll()
        hubo_arrastre = self._arrastrando
        self._inicio_iid = None
        self._arrastrando = False
        if hubo_arrastre and self.on_fin_arrastre:
            self.on_fin_arrastre(self.tree.selection())


class SelectorEquiposDialog(ctk.CTkToplevel):
    """Ventana para elegir equipos manualmente mediante calendario de fecha, arrastre o Ctrl/Shift."""

    MESES_ES = (
        "",
        "Enero",
        "Febrero",
        "Marzo",
        "Abril",
        "Mayo",
        "Junio",
        "Julio",
        "Agosto",
        "Septiembre",
        "Octubre",
        "Noviembre",
        "Diciembre",
    )

    def __init__(
        self,
        parent,
        inventario: InventarioController,
        formato_inicial: str = "PNG",
        prefijo_inicial: str | None = None,
    ):
        super().__init__(parent)
        self.inventario = inventario
        self.formato_inicial = formato_inicial
        self.prefijo_inicial = prefijo_inicial

        hoy = datetime.now()
        self.cal_anio = hoy.year
        self.cal_mes = hoy.month
        self.fecha_filtrada: str | None = None
        self.ids_marcados: set[int] = set()
        self.equipos_visibles: dict[int, Equipo] = {}

        self.title("Seleccionar equipos para exportar códigos")
        self.geometry("1060x660")
        self.minsize(920, 580)
        self.configure(fg_color=COLOR_FONDO)
        self.transient(parent)
        self.grab_set()

        self._construir_ui()
        self.update_idletasks()
        self._dibujar_calendario()
        self._cargar_lista()

    def _construir_ui(self) -> None:
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 10))

        ctk.CTkLabel(
            top,
            text="Selección Manual de Códigos (Por Fecha o Marcado Múltiple)",
            font=FUENTE_SECCION,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w")

        ctk.CTkLabel(
            top,
            text="Mantén aplastado el clic izquierdo y arrastra para marcar varios (baja solo al llegar al borde), haz clic en [  ] o usa Ctrl / Shift.",
            font=(FUENTE_FAMILIA, 11),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w")

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=20, pady=4)
        cuerpo.grid_columnconfigure(1, weight=1)
        cuerpo.grid_rowconfigure(0, weight=1)

        # Panel izquierdo: Calendario por día
        panel_cal = ctk.CTkFrame(
            cuerpo,
            fg_color=COLOR_BLANCO,
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDE,
            width=265,
        )
        panel_cal.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        panel_cal.grid_propagate(False)

        ctk.CTkLabel(
            panel_cal,
            text="Filtrar por día (Calendario)",
            font=(FUENTE_FAMILIA, 13, "bold"),
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(pady=(14, 4))

        self.lbl_fecha_activa = ctk.CTkLabel(
            panel_cal,
            text="Mostrando: Todas las fechas",
            font=(FUENTE_FAMILIA, 11, "bold"),
            text_color=COLOR_AZUL,
        )
        self.lbl_fecha_activa.pack(pady=(0, 8))

        nav_cal = ctk.CTkFrame(panel_cal, fg_color=COLOR_BLANCO)
        nav_cal.pack(fill="x", padx=12, pady=4)

        ctk.CTkButton(
            nav_cal,
            text="◀",
            width=36,
            command=self._mes_anterior,
            **estilo_boton_secundario(),
        ).pack(side="left")

        self.lbl_mes_anio = ctk.CTkLabel(
            nav_cal,
            text="",
            font=(FUENTE_FAMILIA, 12, "bold"),
            text_color=COLOR_TEXTO,
        )
        self.lbl_mes_anio.pack(side="left", expand=True)

        ctk.CTkButton(
            nav_cal,
            text="▶",
            width=36,
            command=self._mes_siguiente,
            **estilo_boton_secundario(),
        ).pack(side="right")

        self.grid_dias = ctk.CTkFrame(panel_cal, fg_color=COLOR_BLANCO)
        self.grid_dias.pack(padx=10, pady=8)

        ctk.CTkButton(
            panel_cal,
            text="Ver todas las fechas",
            command=self._limpiar_fecha,
            **estilo_boton_secundario(),
        ).pack(fill="x", padx=14, pady=(8, 6))

        ctk.CTkLabel(
            panel_cal,
            text="Nota: Los días resaltados en azul tienen códigos exportados o añadidos en esa fecha.",
            font=(FUENTE_FAMILIA, 10),
            text_color=COLOR_TEXTO_SECUNDARIO,
            wraplength=230,
            justify="left",
        ).pack(padx=14, pady=(6, 12))

        # Panel derecho: Tabla multi-selección
        panel_tabla = ctk.CTkFrame(
            cuerpo,
            fg_color=COLOR_BLANCO,
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        panel_tabla.grid(row=0, column=1, sticky="nsew")
        panel_tabla.grid_rowconfigure(1, weight=1)
        panel_tabla.grid_columnconfigure(0, weight=1)

        filtros_der = ctk.CTkFrame(panel_tabla, fg_color="transparent")
        filtros_der.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=10)

        self.var_buscar = ctk.StringVar()
        self.var_buscar.trace_add("write", lambda *_: self._cargar_lista())

        ctk.CTkEntry(
            filtros_der,
            textvariable=self.var_buscar,
            placeholder_text="Buscar equipo, serie o código...",
            height=36,
            width=240,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            filtros_der,
            text="Marcar / Desmarcar",
            width=150,
            command=self._alternar_seleccionados,
            **estilo_boton_primario(COLOR_AZUL, COLOR_AZUL_HOVER),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            filtros_der,
            text="Marcar todos",
            width=110,
            command=self._marcar_todos_visibles,
            **estilo_boton_secundario(),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            filtros_der,
            text="Limpiar",
            width=80,
            command=self._desmarcar_todos,
            **estilo_boton_secundario(),
        ).pack(side="left", padx=4)

        cols = ("marcado", "numero", "equipo", "codigo", "fecha", "estado")
        self.tree = ttk.Treeview(
            panel_tabla,
            columns=cols,
            show="headings",
            selectmode="extended",
        )
        self.tree.heading("marcado", text="Elegido")
        self.tree.heading("numero", text="Nº")
        self.tree.heading("equipo", text="Equipo")
        self.tree.heading("codigo", text="Código de Barra")
        self.tree.heading("fecha", text="Fecha")
        self.tree.heading("estado", text="Estado")

        self.tree.column("marcado", width=65, anchor="center", stretch=False)
        self.tree.column("numero", width=45, anchor="center", stretch=False)
        self.tree.column("equipo", width=230, anchor="w")
        self.tree.column("codigo", width=165, anchor="center")
        self.tree.column("fecha", width=90, anchor="center", stretch=False)
        self.tree.column("estado", width=115, anchor="center", stretch=False)

        scroll_y = ttk.Scrollbar(panel_tabla, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll_y.set)
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(10, 0), pady=(0, 10))
        scroll_y.grid(row=1, column=1, sticky="ns", padx=(0, 6), pady=(0, 10))

        self._arrastre_ctrl = _ArrastreSeleccionTreeview(
            self.tree,
            on_fin_arrastre=self._marcar_rango_arrastrado,
        )
        self.tree.bind("<ButtonRelease-1>", self._on_click_celda, add="+")
        self.tree.bind("<Double-1>", lambda _: self._alternar_seleccionados())

        # Barra inferior de exportación
        pie = ctk.CTkFrame(self, fg_color="transparent")
        pie.pack(fill="x", padx=20, pady=(10, 16))

        self.lbl_conteo_marcados = ctk.CTkLabel(
            pie,
            text="0 equipo(s) marcado(s) para exportar",
            font=(FUENTE_FAMILIA, 13, "bold"),
            text_color=COLOR_PRIMARIO_OSCURO,
        )
        self.lbl_conteo_marcados.pack(side="left")

        ctk.CTkButton(
            pie,
            text="Cerrar",
            width=95,
            command=self.destroy,
            **estilo_boton_secundario(),
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            pie,
            text="Exportar marcados en PDF",
            width=195,
            command=lambda: self._exportar("PDF"),
            **estilo_boton_primario(COLOR_MORADO, "#6D28D9"),
        ).pack(side="right", padx=6)

        ctk.CTkButton(
            pie,
            text="Exportar marcados en PNG Conjunto",
            width=235,
            command=lambda: self._exportar("PNG"),
            **estilo_boton_primario(COLOR_VERDE, "#15803D"),
        ).pack(side="right", padx=6)

    def _fechas_con_actividad(self) -> set[str]:
        return {
            getattr(eq, "fecha_registro", "")
            for eq in self.inventario.equipos
            if getattr(eq, "fecha_registro", "")
        }

    def _dibujar_calendario(self) -> None:
        for widget in self.grid_dias.winfo_children():
            widget.destroy()

        self.lbl_mes_anio.configure(text=f"{self.MESES_ES[self.cal_mes]} {self.cal_anio}")
        fechas_activas = self._fechas_con_actividad()

        dias_sem = ("Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do")
        for col, d_nom in enumerate(dias_sem):
            ctk.CTkLabel(
                self.grid_dias,
                text=d_nom,
                font=(FUENTE_FAMILIA, 10, "bold"),
                text_color=COLOR_TEXTO_SECUNDARIO,
                width=30,
                height=20,
            ).grid(row=0, column=col, padx=1, pady=2)

        matriz = calendar.monthcalendar(self.cal_anio, self.cal_mes)
        for fila_idx, semana in enumerate(matriz, start=1):
            for col_idx, dia in enumerate(semana):
                if dia == 0:
                    continue
                fecha_str = f"{dia:02d}/{self.cal_mes:02d}/{self.cal_anio}"
                es_seleccionada = self.fecha_filtrada == fecha_str
                tiene_datos = fecha_str in fechas_activas

                if es_seleccionada:
                    fg = COLOR_VERDE
                    txt_c = COLOR_BLANCO
                elif tiene_datos:
                    fg = "#DBEAFE"
                    txt_c = COLOR_AZUL
                else:
                    fg = "#F1F5F9"
                    txt_c = COLOR_TEXTO

                ctk.CTkButton(
                    self.grid_dias,
                    text=str(dia),
                    width=30,
                    height=26,
                    corner_radius=6,
                    fg_color=fg,
                    hover_color="#BFDBFE",
                    text_color=txt_c,
                    font=(FUENTE_FAMILIA, 11, "bold" if (tiene_datos or es_seleccionada) else "normal"),
                    command=lambda f=fecha_str: self._seleccionar_dia(f),
                ).grid(row=fila_idx, column=col_idx, padx=1, pady=1)

    def _mes_anterior(self) -> None:
        if self.cal_mes == 1:
            self.cal_mes = 12
            self.cal_anio -= 1
        else:
            self.cal_mes -= 1
        self._dibujar_calendario()

    def _mes_siguiente(self) -> None:
        if self.cal_mes == 12:
            self.cal_mes = 1
            self.cal_anio += 1
        else:
            self.cal_mes += 1
        self._dibujar_calendario()

    def _seleccionar_dia(self, fecha_str: str) -> None:
        self.fecha_filtrada = fecha_str
        self.lbl_fecha_activa.configure(text=f"Día elegido: {fecha_str}")
        self._dibujar_calendario()
        self._cargar_lista()

    def _limpiar_fecha(self) -> None:
        self.fecha_filtrada = None
        self.lbl_fecha_activa.configure(text="Mostrando: Todas las fechas")
        self._dibujar_calendario()
        self._cargar_lista()

    def _cargar_lista(self) -> None:
        pos_scroll = self.tree.yview()
        seleccion_previa = set(self.tree.selection())

        for item in self.tree.get_children():
            self.tree.delete(item)

        equipos = self.inventario.obtener_equipos(
            prefijo=self.prefijo_inicial,
            texto_busqueda=self.var_buscar.get(),
        )
        self.equipos_visibles.clear()

        for eq in equipos:
            if eq.id is None:
                continue
            fecha_eq = getattr(eq, "fecha_registro", "")
            if self.fecha_filtrada and fecha_eq != self.fecha_filtrada:
                continue

            self.equipos_visibles[eq.id] = eq
            marca = "[ ✓ ]" if eq.id in self.ids_marcados else "[    ]"
            estado_txt = (
                "Exportado (Verde)"
                if (eq.png_exportado or eq.es_codigo_base)
                else ("Pendiente (Azul)" if eq.tiene_codigo else "Sin código (Morado)")
            )
            iid = str(eq.id)
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    marca,
                    eq.numero_item or "",
                    eq.equipo or "[SIN NOMBRE]",
                    eq.codigo_barra or "— SIN CÓDIGO —",
                    fecha_eq or "Base inicial",
                    estado_txt,
                ),
            )
            if iid in seleccion_previa:
                self.tree.selection_add(iid)

        if pos_scroll:
            self.tree.yview_moveto(pos_scroll[0])
        self._actualizar_conteo()

    def _on_click_celda(self, event) -> None:
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) == "#1":
            row_id = self.tree.identify_row(event.y)
            if row_id:
                eq_id = int(row_id)
                if eq_id in self.ids_marcados:
                    self.ids_marcados.remove(eq_id)
                else:
                    self.ids_marcados.add(eq_id)
                self._cargar_lista()

    def _marcar_rango_arrastrado(self, seleccion_iids: tuple[str, ...]) -> None:
        for rid in seleccion_iids:
            self.ids_marcados.add(int(rid))
        self._cargar_lista()

    def _alternar_seleccionados(self) -> None:
        seleccion = self.tree.selection()
        if not seleccion:
            return
        for rid in seleccion:
            eq_id = int(rid)
            if eq_id in self.ids_marcados:
                self.ids_marcados.remove(eq_id)
            else:
                self.ids_marcados.add(eq_id)
        self._cargar_lista()

    def _marcar_todos_visibles(self) -> None:
        self.ids_marcados.update(self.equipos_visibles.keys())
        self._cargar_lista()

    def _desmarcar_todos(self) -> None:
        self.ids_marcados.clear()
        self._cargar_lista()

    def _actualizar_conteo(self) -> None:
        self.lbl_conteo_marcados.configure(
            text=f"{len(self.ids_marcados)} equipo(s) marcado(s) para exportar"
        )

    def _exportar(self, formato: str) -> None:
        if not self.ids_marcados:
            messagebox.showwarning(
                "Ningún equipo marcado",
                "Arrastra con el clic izquierdo sobre los equipos que quieras, haz clic en [  ] o usa 'Marcar todos'.",
                parent=self,
            )
            return

        elegidos = [
            eq for eq in self.inventario.obtener_equipos()
            if eq.id in self.ids_marcados
        ]
        try:
            if formato == "PNG":
                bc = BarcodeController(self.inventario)
                archivos = bc.generar_png_conjunto(equipos_personalizados=elegidos)
                abrir = messagebox.askyesno(
                    "PNG Conjunto generado",
                    f"Se exportaron {len(elegidos)} código(s) en:\n{archivos[0]}\n\n¿Deseas abrir la imagen ahora?",
                    parent=self,
                )
                if abrir and archivos and hasattr(os, "startfile"):
                    os.startfile(str(archivos[0]))
            else:
                pdf_ctrl = PDFController(self.inventario)
                ruta_pdf = pdf_ctrl.generar_pdf_etiquetas(equipos_personalizados=elegidos)
                abrir = messagebox.askyesno(
                    "PDF generado",
                    f"Se exportaron {len(elegidos)} código(s) en:\n{ruta_pdf}\n\n¿Deseas abrir el PDF ahora?",
                    parent=self,
                )
                if abrir and hasattr(os, "startfile"):
                    os.startfile(str(ruta_pdf))
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Error al exportar", str(exc), parent=self)


class VistaReportes(ctk.CTkFrame):
    def __init__(self, parent, inventario: InventarioController):
        super().__init__(parent, fg_color=COLOR_FONDO, corner_radius=0)
        self.inventario = inventario
        self.categorias = self.inventario.obtener_categorias()
        self._construir_ui()

    def _construir_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(22, 14))

        ctk.CTkLabel(
            header,
            text="Reportes, Etiquetas y Sincronización Excel",
            font=FUENTE_TITULO,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Exporta códigos nuevos pendientes, elige equipos por fecha/selección o guarda el Excel actualizado en Documentos.",
            font=FUENTE_SUBTITULO,
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(3, 0))

        grid_cards = ctk.CTkFrame(self, fg_color="transparent")
        grid_cards.pack(fill="x", padx=28, pady=6)
        grid_cards.grid_columnconfigure((0, 1), weight=1, uniform="rep")

        # TARJETA 1: HOJAS DE CÓDIGOS (PNG CONJUNTO Y PDF)
        card_pdf = ctk.CTkFrame(
            grid_cards,
            fg_color=COLOR_BLANCO,
            corner_radius=12,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        card_pdf.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=4)

        ctk.CTkLabel(
            card_pdf,
            text="1. Códigos para Imprimir (PNG Conjunto / PDF)",
            font=FUENTE_SECCION,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            card_pdf,
            text=f"Destino: {DIR_DOCUMENTOS}",
            font=(FUENTE_FAMILIA, 11),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            card_pdf,
            text="Categoría a incluir:",
            font=(FUENTE_FAMILIA, 12, "bold"),
            text_color=COLOR_TEXTO,
        ).pack(anchor="w", padx=20, pady=(4, 4))

        opciones_cat = ["Todas las categorías"] + [c["nombre"] for c in self.categorias]
        self.var_cat_pdf = ctk.StringVar(value="Todas las categorías")
        ctk.CTkOptionMenu(
            card_pdf,
            values=opciones_cat,
            variable=self.var_cat_pdf,
            fg_color=COLOR_FONDO,
            button_color=COLOR_AZUL,
            text_color=COLOR_TEXTO,
            height=36,
        ).pack(fill="x", padx=20, pady=(0, 12))

        self.var_alcance_pdf = ctk.StringVar(value="Solo nuevos pendientes (Morados y Azules)")
        ctk.CTkOptionMenu(
            card_pdf,
            values=[
                "Solo nuevos pendientes (Morados y Azules)",
                "Elegir equipos manualmente (Marcar / Calendario)",
                "Todos los equipos con código",
            ],
            variable=self.var_alcance_pdf,
            fg_color=COLOR_FONDO,
            button_color=COLOR_AZUL,
            text_color=COLOR_TEXTO,
            height=36,
        ).pack(fill="x", padx=20, pady=(0, 14))

        ctk.CTkButton(
            card_pdf,
            text="Generar PNG Conjunto de Códigos",
            command=self._generar_png_conjunto,
            **estilo_boton_primario(COLOR_AZUL, COLOR_AZUL_HOVER),
        ).pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkButton(
            card_pdf,
            text="Generar PDF de Códigos",
            command=self._generar_pdf,
            **estilo_boton_primario(COLOR_MORADO, "#6D28D9"),
        ).pack(fill="x", padx=20, pady=(0, 20))

        # TARJETA 2: EXPORTACIÓN Y ACTUALIZACIÓN DE EXCEL
        card_excel = ctk.CTkFrame(
            grid_cards,
            fg_color=COLOR_BLANCO,
            corner_radius=12,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        card_excel.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=4)

        ctk.CTkLabel(
            card_excel,
            text="2. Exportación y Actualización de Excel",
            font=FUENTE_SECCION,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w", padx=20, pady=(18, 4))

        ctk.CTkLabel(
            card_excel,
            text=f"Carpeta destino: {DIR_DOCUMENTOS}",
            font=(FUENTE_FAMILIA, 11),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", padx=20, pady=(0, 14))

        ctk.CTkLabel(
            card_excel,
            text="Modalidad A (Recomendada): Guarda una única copia con el mismo nombre del original + '(AC)' en Documentos.",
            font=(FUENTE_FAMILIA, 12),
            text_color=COLOR_TEXTO,
            wraplength=420,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 10))

        ctk.CTkButton(
            card_excel,
            text="Guardar Copia Actualizada (AC)",
            command=self._exportar_copia_excel,
            **estilo_boton_primario(COLOR_VERDE, "#15803D"),
        ).pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            card_excel,
            text="Modalidad B: Actualiza el Excel original previo respaldo de seguridad y confirmación.",
            font=(FUENTE_FAMILIA, 12),
            text_color=COLOR_TEXTO,
            wraplength=420,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 10))

        ctk.CTkButton(
            card_excel,
            text="Actualizar Archivo Original (Con Respaldo)",
            command=self._actualizar_original_excel,
            **estilo_boton_primario(COLOR_NARANJA, "#C2410C"),
        ).pack(fill="x", padx=20, pady=(0, 20))

        # Sección inferior: Exportación masiva de PNG individuales
        card_lote = ctk.CTkFrame(
            self,
            fg_color=COLOR_BLANCO,
            corner_radius=12,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        card_lote.pack(fill="x", padx=28, pady=14)

        info_lote = ctk.CTkFrame(card_lote, fg_color="transparent")
        info_lote.pack(side="left", padx=20, pady=16)

        ctk.CTkLabel(
            info_lote,
            text="Generación masiva de imágenes PNG individuales (Code 128)",
            font=FUENTE_SECCION,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(anchor="w")

        ctk.CTkLabel(
            info_lote,
            text="Exporta por separado en codigos_generados/ todos los equipos nuevos sin imagen.",
            font=(FUENTE_FAMILIA, 12),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            card_lote,
            text="Exportar todos los PNG pendientes",
            width=240,
            command=self._exportar_todos_png,
            **estilo_boton_primario(COLOR_AZUL, COLOR_AZUL_HOVER),
        ).pack(side="right", padx=20, pady=16)

    def _obtener_filtros_etiquetas(self) -> tuple[str | None, str]:
        cat_sel = self.var_cat_pdf.get()
        prefijo = None
        if cat_sel != "Todas las categorías":
            for c in self.categorias:
                if c["nombre"] == cat_sel:
                    prefijo = c["prefijo"]
                    break
        alcance = self.var_alcance_pdf.get()
        return prefijo, alcance

    def _obtener_ruta_excel_base(self, titulo_dialogo: str) -> str | None:
        if self.inventario.ruta_excel_actual and self.inventario.ruta_excel_actual.is_file():
            return str(self.inventario.ruta_excel_actual)

        return filedialog.askopenfilename(
            title=titulo_dialogo,
            initialdir=str(DIR_DOCUMENTOS) if DIR_DOCUMENTOS.is_dir() else None,
            filetypes=[("Archivos Excel", "*.xlsx")],
        )

    def _generar_png_conjunto(self) -> None:
        prefijo, alcance = self._obtener_filtros_etiquetas()
        if alcance == "Elegir equipos manualmente (Marcar / Calendario)":
            SelectorEquiposDialog(self, self.inventario, formato_inicial="PNG", prefijo_inicial=prefijo)
            return

        try:
            bc = BarcodeController(self.inventario)
            solo_nuevos = alcance == "Solo nuevos pendientes (Morados y Azules)"
            archivos = bc.generar_png_conjunto(
                prefijo_categoria=prefijo,
                solo_nuevos_sin_codigo=solo_nuevos,
            )
            lista_rutas = "\n".join(str(p) for p in archivos)
            abrir = messagebox.askyesno(
                "PNG Conjunto Generado",
                f"Se creó la hoja de códigos en Documentos:\n{lista_rutas}\n\n"
                "¿Deseas abrir la imagen ahora?",
            )
            if abrir and archivos and hasattr(os, "startfile"):
                os.startfile(str(archivos[0]))
        except Exception as exc:
            messagebox.showerror("Error al generar PNG conjunto", str(exc))

    def _generar_pdf(self) -> None:
        prefijo, alcance = self._obtener_filtros_etiquetas()
        if alcance == "Elegir equipos manualmente (Marcar / Calendario)":
            SelectorEquiposDialog(self, self.inventario, formato_inicial="PDF", prefijo_inicial=prefijo)
            return

        try:
            pdf_ctrl = PDFController(self.inventario)
            solo_nuevos = alcance == "Solo nuevos pendientes (Morados y Azules)"
            ruta_pdf = pdf_ctrl.generar_pdf_etiquetas(
                prefijo_categoria=prefijo,
                solo_nuevos_sin_codigo=solo_nuevos,
            )
            abrir = messagebox.askyesno(
                "PDF Generado",
                f"Documento de códigos creado en Documentos:\n{ruta_pdf}\n\n"
                "¿Deseas abrir el PDF ahora?",
            )
            if abrir and hasattr(os, "startfile"):
                os.startfile(str(ruta_pdf))
        except Exception as exc:
            messagebox.showerror("Error al generar PDF", str(exc))

    def _exportar_copia_excel(self) -> None:
        if not self.inventario.equipos:
            messagebox.showwarning("Sin datos", "Primero importa el archivo Excel de inventario.")
            return

        ruta_base = self._obtener_ruta_excel_base("Selecciona el Excel plantilla (GAF-RGT-008)")
        if not ruta_base:
            return

        try:
            excel_ctrl = ExcelController(self.inventario)
            ruta_salida = excel_ctrl.exportar_copia_actualizada(ruta_base)
            abrir = messagebox.askyesno(
                "Copia exportada",
                f"Archivo guardado en Documentos:\n{ruta_salida}\n\n¿Deseas abrir el archivo Excel ahora?",
            )
            if abrir and hasattr(os, "startfile"):
                os.startfile(str(ruta_salida))
        except Exception as exc:
            messagebox.showerror("Error al exportar Excel", str(exc))

    def _actualizar_original_excel(self) -> None:
        if not self.inventario.equipos:
            messagebox.showwarning("Sin datos", "Primero importa el archivo Excel de inventario.")
            return

        ruta_original = self._obtener_ruta_excel_base("Selecciona el archivo Excel original a actualizar")
        if not ruta_original:
            return

        confirmar = messagebox.askyesno(
            "Confirmar actualización del archivo original",
            f"Se creará primero una copia de seguridad en Documentos:\n{DIR_DOCUMENTOS}\n\n"
            f"¿Deseas sobrescribir con los datos actualizados el archivo:\n{ruta_original}?",
        )
        if not confirmar:
            return

        try:
            excel_ctrl = ExcelController(self.inventario)
            ruta_respaldo = excel_ctrl.actualizar_excel_original(ruta_original)
            messagebox.showinfo(
                "Excel original actualizado",
                f"Archivo actualizado con éxito.\nRespaldo creado en:\n{ruta_respaldo}",
            )
        except Exception as exc:
            messagebox.showerror("Error al actualizar Excel", str(exc))

    def _exportar_todos_png(self) -> None:
        try:
            bc = BarcodeController(self.inventario)
            cantidad = bc.exportar_pendientes()
            messagebox.showinfo(
                "Exportación masiva completada",
                f"Se generaron {cantidad} imágenes PNG en la carpeta codigos_generados/.",
            )
        except Exception as exc:
            messagebox.showerror("Error en exportación masiva", str(exc))