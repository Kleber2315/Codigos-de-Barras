import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional
import customtkinter as ctk

from config.configuracion import (
    COLOR_AZUL,
    COLOR_AZUL_HOVER,
    COLOR_BLANCO,
    COLOR_BORDE,
    COLOR_FONDO,
    COLOR_MORADO,
    COLOR_PRIMARIO_OSCURO,
    COLOR_ROJO,
    COLOR_TEXTO,
    COLOR_TEXTO_SECUNDARIO,
    COLOR_VERDE,
    COLOR_VERDE_HOVER,
    DIR_DOCUMENTOS,
    PREFIJO_EMPRESARIAL,
)
from controladores.barcode_controller import BarcodeController
from controladores.excel_controller import ExcelController
from controladores.inventario_controller import InventarioController
from controladores.pdf_controller import PDFController
from modelos.equipo import Equipo
from vistas.estilos import (
    FUENTE_FAMILIA,
    FUENTE_SUBTITULO,
    FUENTE_TITULO,
    configurar_estilos_treeview,
    estilo_boton_primario,
    estilo_boton_secundario,
)
from vistas.formulario_equipo import FormularioEquipo


class _ArrastreSeleccionInventario:
    """Permite marcar varias filas manteniendo el clic izquierdo aplastado y bajando/subiendo solo."""

    def __init__(self, tree: ttk.Treeview, columnas_ignorar: tuple[str, ...] = ("#10",)):
        self.tree = tree
        self.columnas_ignorar = columnas_ignorar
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

        if self.tree.identify_column(event.x) in self.columnas_ignorar:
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
        if event.y < 28 or event.y > (alto - 12):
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

        alto = max(self.tree.winfo_height(), 35)
        y_clamped = max(28, min(y, alto - 6))
        target_iid = self.tree.identify_row(y_clamped)

        if not target_iid:
            if y < 28:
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
        if self._ultimo_y < 28:
            self.tree.yview_scroll(-1, "units")
            self._seleccionar_hasta_y(28)
            self._after_scroll_id = self.tree.after(55, self._tick_autoscroll)
        elif self._ultimo_y > (alto - 12):
            self.tree.yview_scroll(1, "units")
            self._seleccionar_hasta_y(alto - 8)
            self._after_scroll_id = self.tree.after(55, self._tick_autoscroll)

    def _on_release(self, event) -> None:
        self._detener_autoscroll()
        self._inicio_iid = None
        self._arrastrando = False


class VistaInventario(ctk.CTkFrame):
    COLUMNAS = (
        "id",
        "numero",
        "categoria",
        "equipo",
        "marca_modelo",
        "color",
        "serial_imei",
        "codigo_barra",
        "observacion",
        "accion",
    )

    CAMPOS_EDITABLES = {
        "equipo": "equipo",
        "marca_modelo": "marca_modelo",
        "color": "color",
        "serial_imei": "serial_imei",
        "observacion": "observacion",
    }

    def __init__(
        self,
        parent,
        inventario: InventarioController,
        prefijo_categoria: Optional[str] = None,
        titulo_vista: str = "Inventario General",
        subtitulo_vista: str = "Consulta, edición en línea y generación de códigos por equipo",
        on_data_changed: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent, fg_color=COLOR_FONDO, corner_radius=0)
        self.inventario = inventario
        self.prefijo_categoria = prefijo_categoria
        self.titulo_vista = titulo_vista
        self.subtitulo_vista = subtitulo_vista
        self.on_data_changed = on_data_changed

        self.equipos_actuales: dict[int, Equipo] = {}
        self.editor_celda: Optional[ctk.CTkEntry] = None

        configurar_estilos_treeview()
        self._construir_ui()
        self.cargar_datos()

    def _construir_ui(self) -> None:
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=24, pady=(20, 10))

        titulo_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        titulo_frame.pack(side="left")

        fila_titulo = ctk.CTkFrame(titulo_frame, fg_color="transparent")
        fila_titulo.pack(anchor="w")

        ctk.CTkLabel(
            fila_titulo,
            text=self.titulo_vista,
            font=FUENTE_TITULO,
            text_color=COLOR_PRIMARIO_OSCURO,
        ).pack(side="left")

        self.lbl_contador = ctk.CTkLabel(
            fila_titulo,
            text="0 registros",
            font=(FUENTE_FAMILIA, 12, "bold"),
            text_color=COLOR_AZUL,
            fg_color="#DBEAFE",
            corner_radius=12,
            padx=12,
            pady=3,
        )
        self.lbl_contador.pack(side="left", padx=12)

        ctk.CTkLabel(
            titulo_frame,
            text=self.subtitulo_vista,
            font=FUENTE_SUBTITULO,
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", pady=(2, 0))

        acciones_top = ctk.CTkFrame(top_bar, fg_color="transparent")
        acciones_top.pack(side="right")

        ctk.CTkButton(
            acciones_top,
            text="Importar Excel",
            width=115,
            command=self._accion_importar_excel,
            **estilo_boton_secundario(),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            acciones_top,
            text="Guardar Excel",
            width=115,
            command=self._accion_exportar_excel,
            **estilo_boton_primario(COLOR_VERDE, COLOR_VERDE_HOVER),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            acciones_top,
            text="Exportar marcados",
            width=135,
            command=self._exportar_seleccionados_tabla,
            **estilo_boton_primario(COLOR_MORADO, "#6D28D9"),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            acciones_top,
            text="+ Añadir equipo",
            width=125,
            command=self._abrir_nuevo_equipo,
            **estilo_boton_primario(COLOR_AZUL, COLOR_AZUL_HOVER),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            acciones_top,
            text="Editar",
            width=70,
            command=self._abrir_editar_seleccionado,
            **estilo_boton_secundario(),
        ).pack(side="left", padx=3)

        ctk.CTkButton(
            acciones_top,
            text="Eliminar",
            width=75,
            command=self._eliminar_seleccionado,
            **estilo_boton_primario(COLOR_ROJO, "#B91C1C"),
        ).pack(side="left", padx=(3, 0))

        barra_filtros = ctk.CTkFrame(
            self,
            fg_color=COLOR_BLANCO,
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        barra_filtros.pack(fill="x", padx=24, pady=(4, 12))

        self.var_busqueda = ctk.StringVar()
        self.var_busqueda.trace_add("write", lambda *_: self.cargar_datos())

        ctk.CTkEntry(
            barra_filtros,
            textvariable=self.var_busqueda,
            placeholder_text="Buscar por equipo, marca, modelo, serial/IMEI o código de barra...",
            font=(FUENTE_FAMILIA, 12),
            height=36,
            width=340,
        ).pack(side="left", padx=12, pady=10)

        self.var_filtro_cat = ctk.StringVar(value="Todas las categorías")
        if self.prefijo_categoria is None:
            categorias = ["Todas las categorías"] + [
                c["nombre"] for c in self.inventario.obtener_categorias()
            ]
            ctk.CTkOptionMenu(
                barra_filtros,
                values=categorias,
                variable=self.var_filtro_cat,
                command=lambda _: self.cargar_datos(),
                fg_color=COLOR_FONDO,
                button_color=COLOR_PRIMARIO_OSCURO,
                text_color=COLOR_TEXTO,
                font=(FUENTE_FAMILIA, 12),
                height=36,
                width=180,
            ).pack(side="left", padx=6, pady=10)

        self.var_filtro_estado = ctk.StringVar(value="Todos los estados")
        opciones_estado = [
            "Todos los estados",
            "Con código asignado",
            "Sin código asignado",
            "Pendiente exportar PNG",
            "Nuevos pendientes (Sin exportar)",
            "Registros incompletos",
        ]
        ctk.CTkOptionMenu(
            barra_filtros,
            values=opciones_estado,
            variable=self.var_filtro_estado,
            command=lambda _: self.cargar_datos(),
            fg_color=COLOR_FONDO,
            button_color=COLOR_PRIMARIO_OSCURO,
            text_color=COLOR_TEXTO,
            font=(FUENTE_FAMILIA, 12),
            height=36,
            width=210,
        ).pack(side="left", padx=6, pady=10)

        leyenda = ctk.CTkFrame(barra_filtros, fg_color="transparent")
        leyenda.pack(side="right", padx=12)

        for texto_l, color_l in [
            ("● Volver a exportar", COLOR_VERDE),
            ("● Exportar a PNG", COLOR_AZUL),
            ("● Sin código", COLOR_MORADO),
        ]:
            ctk.CTkLabel(
                leyenda,
                text=texto_l,
                font=(FUENTE_FAMILIA, 11, "bold"),
                text_color=color_l,
            ).pack(side="left", padx=6)

        tabla_card = ctk.CTkFrame(
            self,
            fg_color=COLOR_BLANCO,
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        tabla_card.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        tabla_card.grid_rowconfigure(0, weight=1)
        tabla_card.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tabla_card,
            columns=self.COLUMNAS,
            show="headings",
            style="Inventario.Treeview",
            selectmode="extended",
        )

        encabezados = {
            "id": ("ID", 0, "center"),
            "numero": ("Nº", 48, "center"),
            "categoria": ("Categoría", 150, "w"),
            "equipo": ("Equipo / Descripción", 230, "w"),
            "marca_modelo": ("Marca / Modelo", 160, "w"),
            "color": ("Color", 100, "center"),
            "serial_imei": ("Serial / IMEI", 145, "w"),
            "codigo_barra": ("Código de Barra", 165, "center"),
            "observacion": ("Observación", 130, "w"),
            "accion": ("Acción Rápida", 185, "center"),
        }

        for col, (texto, ancho, ancla) in encabezados.items():
            self.tree.heading(col, text=texto)
            if col == "id":
                self.tree.column(col, width=0, minwidth=0, stretch=False)
            else:
                self.tree.column(
                    col,
                    width=ancho,
                    minwidth=45,
                    anchor=ancla,
                    stretch=(col in ("equipo", "marca_modelo")),
                )

        self.tree.tag_configure("CON_CODIGO_VERDE", foreground=COLOR_VERDE)
        self.tree.tag_configure("PENDIENTE_PNG", foreground=COLOR_AZUL)
        self.tree.tag_configure("SIN_CODIGO", foreground=COLOR_MORADO)
        self.tree.tag_configure("INCOMPLETO", background="#FEF2F2", foreground=COLOR_ROJO)

        scroll_y = ttk.Scrollbar(tabla_card, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(tabla_card, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=(6, 0))
        scroll_y.grid(row=0, column=1, sticky="ns", pady=(6, 0))
        scroll_x.grid(row=1, column=0, sticky="ew", padx=(6, 0))

        self._arrastre_inv = _ArrastreSeleccionInventario(self.tree, columnas_ignorar=("#10",))
        self.tree.bind("<ButtonRelease-1>", self._on_click_tabla, add="+")
        self.tree.bind("<Double-1>", self._on_doble_clic_celda)
        self.tree.bind("<Button-3>", self._on_clic_derecho)

        ctk.CTkLabel(
            self,
            text="Tip: Mantén el clic izquierdo aplastado y arrastra (o usa 'Ctrl' / 'Shift') para marcar varios equipos y pulsa 'Exportar marcados'.",
            font=(FUENTE_FAMILIA, 11),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).pack(anchor="w", padx=26, pady=(0, 12))

    def _mapear_filtro_estado(self) -> str:
        mapa = {
            "Todos los estados": "TODOS",
            "Con código asignado": "CON_CODIGO",
            "Sin código asignado": "SIN_CODIGO",
            "Pendiente exportar PNG": "PENDIENTES_PNG",
            "Nuevos pendientes (Sin exportar)": "NUEVOS_PENDIENTES",
            "Registros incompletos": "INCOMPLETOS",
        }
        return mapa.get(self.var_filtro_estado.get(), "TODOS")

    def cargar_datos(self, ir_al_final: bool = False) -> None:
        self._cerrar_editor_celda(guardar=False)
        for item in self.tree.get_children():
            self.tree.delete(item)

        categoria_id = None
        if self.prefijo_categoria is None:
            cat_sel = self.var_filtro_cat.get()
            if cat_sel != "Todas las categorías":
                for c in self.inventario.obtener_categorias():
                    if c["nombre"] == cat_sel:
                        categoria_id = c["id"]
                        break

        equipos = self.inventario.obtener_equipos(
            categoria_id=categoria_id,
            prefijo=self.prefijo_categoria,
            texto_busqueda=self.var_busqueda.get(),
            filtro_estado=self._mapear_filtro_estado(),
        )

        self.equipos_actuales = {eq.id: eq for eq in equipos if eq.id is not None}
        self.lbl_contador.configure(text=f"{len(equipos)} registros")

        ultimo_iid = None
        for eq in equipos:
            etiqueta_accion, _, clave_estado = eq.estado_accion
            tag = "INCOMPLETO" if eq.registro_incompleto else clave_estado
            codigo_mostrar = eq.codigo_barra if eq.tiene_codigo else "— SIN CÓDIGO —"
            ultimo_iid = str(eq.id)

            self.tree.insert(
                "",
                "end",
                iid=ultimo_iid,
                values=(
                    eq.id,
                    eq.numero_item or "",
                    eq.categoria_nombre,
                    eq.equipo or "[REGISTRO INCOMPLETO]",
                    eq.marca_modelo or eq.tipo_material or "",
                    eq.color,
                    eq.serial_imei,
                    codigo_mostrar,
                    eq.observacion,
                    f"[ {etiqueta_accion} ]",
                ),
                tags=(tag,),
            )

        if ir_al_final and ultimo_iid:
            self.tree.selection_set(ultimo_iid)
            self.tree.see(ultimo_iid)

    def _on_click_tabla(self, event) -> None:
        self._cerrar_editor_celda(guardar=True)
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        col_id = self.tree.identify_column(event.x)
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return

        if col_id == "#10":
            self._ejecutar_accion_fila(int(row_id))

    def _ejecutar_accion_fila(self, equipo_id: int, solo_asignar_codigo: bool = False) -> None:
        eq = self.equipos_actuales.get(equipo_id)
        if not eq:
            return

        try:
            if not eq.tiene_codigo:
                siguiente = self.inventario.obtener_siguiente_numero(eq.prefijo)
                eq.codigo_barra = f"{PREFIJO_EMPRESARIAL}{eq.prefijo}-{siguiente}"
                self.inventario.actualizar_equipo(eq)

            if solo_asignar_codigo:
                self.cargar_datos()
                self._notificar_cambio()
                messagebox.showinfo(
                    "Código asignado",
                    f"Se asignó el código {eq.codigo_barra} al equipo '{eq.equipo}'.",
                )
                return

            bc = BarcodeController(self.inventario)
            ruta_png = bc.generar_png_equipo(eq)
            self.cargar_datos()
            self._notificar_cambio()
            messagebox.showinfo(
                "Código de barras exportado",
                f"Imagen PNG generada correctamente:\n{ruta_png}",
            )

        except Exception as exc:
            messagebox.showerror("Error en acción", str(exc))

    def _exportar_seleccionados_tabla(self, formato: Optional[str] = None) -> None:
        seleccion = self.tree.selection()
        if not seleccion:
            messagebox.showinfo(
                "Sin selección",
                "Arrastra con el clic izquierdo sobre los equipos que quieras (o usa 'Ctrl' / 'Shift') y vuelve a pulsar 'Exportar marcados'.",
            )
            return

        elegidos = [
            self.equipos_actuales[int(rid)]
            for rid in seleccion
            if int(rid) in self.equipos_actuales
        ]
        if not elegidos:
            return

        if formato is None:
            resp = messagebox.askyesnocancel(
                f"Exportar {len(elegidos)} equipo(s) marcado(s)",
                f"Has marcado {len(elegidos)} equipo(s).\n\n"
                "• Pulsa SÍ para generar hoja PNG Conjunto\n"
                "• Pulsa NO para generar documento PDF\n"
                "• Pulsa CANCELAR para volver",
            )
            if resp is None:
                return
            formato = "PNG" if resp else "PDF"

        try:
            if formato == "PNG":
                bc = BarcodeController(self.inventario)
                archivos = bc.generar_png_conjunto(equipos_personalizados=elegidos)
                self.cargar_datos()
                self._notificar_cambio()
                abrir = messagebox.askyesno(
                    "PNG Conjunto generado",
                    f"Se exportaron {len(elegidos)} código(s) en:\n{archivos[0]}\n\n¿Deseas abrir la imagen ahora?",
                )
                if abrir and archivos and hasattr(os, "startfile"):
                    os.startfile(str(archivos[0]))
            else:
                pdf_ctrl = PDFController(self.inventario)
                ruta_pdf = pdf_ctrl.generar_pdf_etiquetas(equipos_personalizados=elegidos)
                self.cargar_datos()
                self._notificar_cambio()
                abrir = messagebox.askyesno(
                    "PDF generado",
                    f"Se exportaron {len(elegidos)} código(s) en:\n{ruta_pdf}\n\n¿Deseas abrir el PDF ahora?",
                )
                if abrir and hasattr(os, "startfile"):
                    os.startfile(str(ruta_pdf))
        except Exception as exc:
            messagebox.showerror("Error al exportar marcados", str(exc))

    def _on_doble_clic_celda(self, event) -> None:
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not row_id or not col_id:
            return

        col_idx = int(col_id.replace("#", "")) - 1
        nombre_col = self.COLUMNAS[col_idx]

        if nombre_col == "codigo_barra":
            eq = self.equipos_actuales.get(int(row_id))
            if eq and eq.tiene_codigo:
                messagebox.showwarning(
                    "Código protegido",
                    f"El código '{eq.codigo_barra}' ya existe y no puede modificarse.",
                )
            return

        if nombre_col not in self.CAMPOS_EDITABLES:
            return

        bbox = self.tree.bbox(row_id, col_id)
        if not bbox:
            return

        x, y, width, height = bbox
        valor_actual = self.tree.set(row_id, nombre_col)
        if valor_actual == "[REGISTRO INCOMPLETO]":
            valor_actual = ""

        self._cerrar_editor_celda(guardar=False)

        self.editor_celda = ctk.CTkEntry(
            self.tree,
            width=width,
            height=height,
            font=(FUENTE_FAMILIA, 11),
            corner_radius=2,
            border_width=2,
            border_color=COLOR_AZUL,
        )
        self.editor_celda.place(x=x, y=y)
        self.editor_celda.insert(0, valor_actual)
        self.editor_celda.select_range(0, "end")
        self.editor_celda.focus()

        self.editor_celda._meta_edicion = (int(row_id), nombre_col)
        self.editor_celda.bind("<Return>", lambda _: self._cerrar_editor_celda(guardar=True))
        self.editor_celda.bind("<Escape>", lambda _: self._cerrar_editor_celda(guardar=False))
        self.editor_celda.bind("<FocusOut>", lambda _: self._cerrar_editor_celda(guardar=True))

    def _cerrar_editor_celda(self, guardar: bool = True) -> None:
        if not self.editor_celda:
            return

        editor = self.editor_celda
        self.editor_celda = None

        try:
            if guardar and hasattr(editor, "_meta_edicion"):
                equipo_id, nombre_col = editor._meta_edicion
                nuevo_valor = editor.get().strip()
                eq = self.equipos_actuales.get(equipo_id)
                campo_modelo = self.CAMPOS_EDITABLES.get(nombre_col)

                if eq and campo_modelo:
                    setattr(eq, campo_modelo, nuevo_valor)
                    self.inventario.actualizar_equipo(eq)
                    self.cargar_datos()
                    self._notificar_cambio()
        except Exception as exc:
            messagebox.showerror("Error al actualizar celda", str(exc))
        finally:
            if editor.winfo_exists():
                editor.destroy()

    def _on_clic_derecho(self, event) -> None:
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return

        seleccion_actual = self.tree.selection()
        if row_id not in seleccion_actual:
            self.tree.selection_set(row_id)
            seleccion_actual = (row_id,)

        menu = tk.Menu(self, tearoff=0)

        if len(seleccion_actual) > 1:
            menu.add_command(
                label=f"Exportar {len(seleccion_actual)} marcados en PNG Conjunto",
                command=lambda: self._exportar_seleccionados_tabla("PNG"),
            )
            menu.add_command(
                label=f"Exportar {len(seleccion_actual)} marcados en PDF",
                command=lambda: self._exportar_seleccionados_tabla("PDF"),
            )
            menu.tk_popup(event.x_root, event.y_root)
            return

        equipo_id = int(row_id)
        eq = self.equipos_actuales.get(equipo_id)
        if not eq:
            return

        if not eq.tiene_codigo:
            menu.add_command(
                label="Añadir código y exportar PNG (Morado)",
                command=lambda: self._ejecutar_accion_fila(equipo_id, solo_asignar_codigo=False),
            )
            menu.add_command(
                label="Solo añadir código sin PNG (Azul)",
                command=lambda: self._ejecutar_accion_fila(equipo_id, solo_asignar_codigo=True),
            )
        else:
            texto_menu = (
                "Exportar a PNG"
                if (not eq.png_exportado and not eq.es_codigo_base)
                else "Volver a exportar PNG"
            )
            menu.add_command(
                label=texto_menu,
                command=lambda: self._ejecutar_accion_fila(equipo_id, solo_asignar_codigo=False),
            )

        menu.add_separator()
        menu.add_command(
            label="Editar en formulario completo...",
            command=self._abrir_editar_seleccionado,
        )
        menu.add_command(
            label="Eliminar equipo",
            command=self._eliminar_seleccionado,
        )
        menu.tk_popup(event.x_root, event.y_root)

    def _abrir_nuevo_equipo(self) -> None:
        FormularioEquipo(
            self,
            self.inventario,
            equipo=None,
            prefijo_default=self.prefijo_categoria,
            on_save=lambda: self._tras_guardar_formulario(es_nuevo=True),
        )

    def _abrir_editar_seleccionado(self) -> None:
        seleccion = self.tree.selection()
        if not seleccion:
            messagebox.showinfo("Selección requerida", "Selecciona un equipo de la tabla para editar.")
            return

        eq = self.equipos_actuales.get(int(seleccion[0]))
        if eq:
            FormularioEquipo(
                self,
                self.inventario,
                equipo=eq,
                on_save=lambda: self._tras_guardar_formulario(es_nuevo=False),
            )

    def _eliminar_seleccionado(self) -> None:
        seleccion = self.tree.selection()
        if not seleccion:
            messagebox.showinfo("Selección requerida", "Selecciona un equipo de la tabla para eliminar.")
            return

        eq = self.equipos_actuales.get(int(seleccion[0]))
        if not eq:
            return

        confirmar = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Deseas eliminar el equipo '{eq.equipo}' ({eq.codigo_barra or 'SIN CÓDIGO'})?",
        )
        if confirmar:
            self.inventario.eliminar_equipo(eq.id)
            self.cargar_datos()
            self._notificar_cambio()

    def _accion_importar_excel(self) -> None:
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
            self.cargar_datos()
            self._notificar_cambio()
            messagebox.showinfo("Importación completada", resumen)
        except Exception as exc:
            messagebox.showerror("Error al importar Excel", str(exc))

    def _accion_exportar_excel(self) -> None:
        if not self.inventario.equipos:
            messagebox.showwarning("Inventario vacío", "Primero importa o registra equipos antes de exportar.")
            return

        ruta_base = self.inventario.ruta_excel_actual
        if not ruta_base or not ruta_base.is_file():
            ruta_sel = filedialog.askopenfilename(
                title="Selecciona el Excel base GAF-RGT-008 para generar la copia",
                initialdir=str(DIR_DOCUMENTOS) if DIR_DOCUMENTOS.is_dir() else None,
                filetypes=[("Archivos Excel", "*.xlsx")],
            )
            if not ruta_sel:
                return
            ruta_base = ruta_sel

        try:
            excel_ctrl = ExcelController(self.inventario)
            ruta_salida = excel_ctrl.exportar_copia_actualizada(ruta_base)
            abrir = messagebox.askyesno(
                "Excel actualizado exportado",
                f"Se guardó la copia actualizada en Documentos:\n{ruta_salida}\n\n"
                "¿Deseas abrir el archivo Excel ahora?",
            )
            if abrir and hasattr(os, "startfile"):
                os.startfile(str(ruta_salida))
        except Exception as exc:
            messagebox.showerror("Error al exportar Excel", str(exc))

    def _tras_guardar_formulario(self, es_nuevo: bool = False) -> None:
        self.cargar_datos(ir_al_final=es_nuevo)
        self._notificar_cambio()

    def _notificar_cambio(self) -> None:
        if self.on_data_changed:
            self.on_data_changed()