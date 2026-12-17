from tkinter import messagebox
from typing import Callable, Optional
import customtkinter as ctk

from config.configuracion import (
    COLOR_AZUL,
    COLOR_BLANCO,
    COLOR_BORDE,
    COLOR_FONDO,
    COLOR_NARANJA,
    COLOR_PRIMARIO_OSCURO,
    COLOR_TEXTO,
    COLOR_TEXTO_SECUNDARIO,
    COLOR_VERDE,
    PREFIJO_EMPRESARIAL,
)
from controladores.inventario_controller import InventarioController
from modelos.equipo import Equipo
from vistas.estilos import (
    FUENTE_FAMILIA,
    FUENTE_SECCION,
    estilo_boton_primario,
    estilo_boton_secundario,
)


class FormularioEquipo(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        inventario: InventarioController,
        equipo: Optional[Equipo] = None,
        prefijo_default: Optional[str] = None,
        on_save: Optional[Callable[[], None]] = None,
    ):
        super().__init__(parent)
        self.inventario = inventario
        self.equipo = equipo
        self.on_save = on_save
        self.categorias = self.inventario.obtener_categorias()
        self.mapa_categorias = {c["nombre"]: c for c in self.categorias}

        es_edicion = self.equipo is not None
        self.title("Editar Equipo" if es_edicion else "Registrar Nuevo Equipo")
        self.geometry("620x660")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_FONDO)

        self.transient(parent)
        self.grab_set()

        self._construir_ui(es_edicion, prefijo_default)
        self._centrar_ventana(parent)

    def _centrar_ventana(self, parent) -> None:
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.winfo_width() // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{max(x, 40)}+{max(y, 40)}")

    def _construir_ui(self, es_edicion: bool, prefijo_default: Optional[str]) -> None:
        header = ctk.CTkFrame(self, fg_color=COLOR_PRIMARIO_OSCURO, corner_radius=0, height=58)
        header.pack(fill="x")
        header.pack_propagate(False)

        titulo = (
            f"Editar Equipo #{self.equipo.numero_item or self.equipo.id}"
            if es_edicion
            else "Registrar Nuevo Equipo en Inventario"
        )
        ctk.CTkLabel(
            header,
            text=titulo,
            font=FUENTE_SECCION,
            text_color=COLOR_BLANCO,
        ).pack(side="left", padx=20)

        contenedor = ctk.CTkScrollableFrame(
            self,
            fg_color=COLOR_BLANCO,
            corner_radius=10,
            border_width=1,
            border_color=COLOR_BORDE,
        )
        contenedor.pack(fill="both", expand=True, padx=18, pady=15)
        contenedor.grid_columnconfigure(1, weight=1)

        nombres_cat = [c["nombre"] for c in self.categorias]
        cat_inicial = nombres_cat[0] if nombres_cat else ""

        if es_edicion and self.equipo.categoria_nombre in self.mapa_categorias:
            cat_inicial = self.equipo.categoria_nombre
        elif prefijo_default:
            for c in self.categorias:
                if c["prefijo"].upper() == prefijo_default.upper():
                    cat_inicial = c["nombre"]
                    break

        self._crear_label(contenedor, "Categoría *:", 0)
        self.var_categoria = ctk.StringVar(value=cat_inicial)
        self.combo_categoria = ctk.CTkOptionMenu(
            contenedor,
            values=nombres_cat,
            variable=self.var_categoria,
            fg_color=COLOR_FONDO,
            button_color=COLOR_AZUL,
            text_color=COLOR_TEXTO,
            font=(FUENTE_FAMILIA, 12),
        )
        self.combo_categoria.grid(row=0, column=1, sticky="ew", padx=10, pady=7)
        if es_edicion and self.equipo.tiene_codigo:
            self.combo_categoria.configure(state="disabled")

        self._crear_label(contenedor, "Equipo / Descripción *:", 1)
        self.entry_equipo = self._crear_entry(
            contenedor, 1, self.equipo.equipo if es_edicion else "", "Ej: LAPTOP, ESCRITORIO, ROUTER..."
        )

        self._crear_label(contenedor, "Marca / Modelo:", 2)
        self.entry_marca = self._crear_entry(
            contenedor, 2, self.equipo.marca_modelo if es_edicion else "", "Ej: HP / ELITEBOOK, TP-LINK..."
        )

        self._crear_label(contenedor, "Color:", 3)
        self.entry_color = self._crear_entry(
            contenedor, 3, self.equipo.color if es_edicion else "", "Ej: NEGRO, BLANCO, GRIS..."
        )

        self._crear_label(contenedor, "Tipo / Material:", 4)
        self.entry_material = self._crear_entry(
            contenedor, 4, self.equipo.tipo_material if es_edicion else "", "Ej: MADERA, METAL, PLÁSTICO..."
        )

        self._crear_label(contenedor, "Procesador:", 5)
        self.entry_procesador = self._crear_entry(
            contenedor, 5, self.equipo.procesador if es_edicion else "", "Solo para celulares/tablets"
        )

        self._crear_label(contenedor, "Serial / IMEI:", 6)
        self.entry_serial = self._crear_entry(
            contenedor, 6, self.equipo.serial_imei if es_edicion else "", "Número de serie o IMEI"
        )

        self._crear_label(contenedor, "Código de Barra:", 7)
        frame_codigo = ctk.CTkFrame(contenedor, fg_color="transparent")
        frame_codigo.grid(row=7, column=1, sticky="ew", padx=10, pady=7)
        frame_codigo.grid_columnconfigure(0, weight=1)

        codigo_actual = self.equipo.codigo_barra if es_edicion else ""
        self.entry_codigo = ctk.CTkEntry(
            frame_codigo,
            placeholder_text="Dejar vacío o generar automático",
            font=(FUENTE_FAMILIA, 12, "bold"),
            height=34,
        )
        self.entry_codigo.grid(row=0, column=0, sticky="ew")
        if codigo_actual:
            self.entry_codigo.insert(0, codigo_actual)
            self.entry_codigo.configure(state="disabled")
        else:
            btn_gen = ctk.CTkButton(
                frame_codigo,
                text="Asignar siguiente",
                width=130,
                height=34,
                fg_color=COLOR_NARANJA,
                hover_color="#C2410C",
                font=(FUENTE_FAMILIA, 11, "bold"),
                command=self._sugerir_codigo,
            )
            btn_gen.grid(row=0, column=1, padx=(8, 0))

        nota_texto = (
            "Código existente bloqueado por política de integridad."
            if codigo_actual
            else "Continúa automáticamente tras el último código del Excel."
        )
        ctk.CTkLabel(
            contenedor,
            text=nota_texto,
            font=(FUENTE_FAMILIA, 11),
            text_color=COLOR_TEXTO_SECUNDARIO,
        ).grid(row=8, column=1, sticky="w", padx=12, pady=(0, 6))

        self._crear_label(contenedor, "Observación:", 9)
        self.entry_obs = self._crear_entry(
            contenedor, 9, self.equipo.observacion if es_edicion else "", "Ej: DE BAJA, EN USO, GARANTÍA..."
        )

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=18, pady=(0, 15))

        ctk.CTkButton(
            footer,
            text="Cancelar",
            width=120,
            command=self.destroy,
            **estilo_boton_secundario(),
        ).pack(side="right", padx=(10, 0))

        ctk.CTkButton(
            footer,
            text="Guardar Cambios",
            width=160,
            command=self._guardar,
            **estilo_boton_primario(COLOR_VERDE, "#15803D"),
        ).pack(side="right")

    def _crear_label(self, parent, texto: str, fila: int) -> None:
        ctk.CTkLabel(
            parent,
            text=texto,
            font=(FUENTE_FAMILIA, 12, "bold"),
            text_color=COLOR_TEXTO,
        ).grid(row=fila, column=0, sticky="w", padx=12, pady=7)

    def _crear_entry(self, parent, fila: int, valor: str, placeholder: str) -> ctk.CTkEntry:
        entry = ctk.CTkEntry(
            parent,
            placeholder_text=placeholder,
            font=(FUENTE_FAMILIA, 12),
            height=34,
        )
        entry.grid(row=fila, column=1, sticky="ew", padx=10, pady=7)
        if valor:
            entry.insert(0, valor)
        return entry

    def _sugerir_codigo(self) -> None:
        cat_info = self.mapa_categorias.get(self.var_categoria.get())
        if not cat_info:
            return
        prefijo = cat_info["prefijo"]
        siguiente = self.inventario.obtener_siguiente_numero(prefijo)
        codigo_nuevo = f"{PREFIJO_EMPRESARIAL}{prefijo}-{siguiente}"
        self.entry_codigo.delete(0, "end")
        self.entry_codigo.insert(0, codigo_nuevo)

    def _guardar(self) -> None:
        nombre_equipo = self.entry_equipo.get().strip()
        if not nombre_equipo:
            messagebox.showwarning(
                "Campo obligatorio",
                "Debes ingresar el nombre o descripción del equipo.",
                parent=self,
            )
            self.entry_equipo.focus()
            return

        cat_info = self.mapa_categorias.get(self.var_categoria.get())
        if not cat_info:
            messagebox.showerror("Error", "Selecciona una categoría válida.", parent=self)
            return

        codigo_ingresado = self.entry_codigo.get().strip().upper()

        try:
            if self.equipo is None:
                nuevo = Equipo(
                    categoria_id=cat_info["id"],
                    categoria_nombre=cat_info["nombre"],
                    prefijo=cat_info["prefijo"],
                    hoja_origen=cat_info["hoja_excel"],
                    equipo=nombre_equipo,
                    marca_modelo=self.entry_marca.get().strip(),
                    color=self.entry_color.get().strip(),
                    tipo_material=self.entry_material.get().strip(),
                    procesador=self.entry_procesador.get().strip(),
                    serial_imei=self.entry_serial.get().strip(),
                    codigo_barra=codigo_ingresado,
                    observacion=self.entry_obs.get().strip(),
                )
                self.inventario.insertar_equipo(nuevo)
            else:
                self.equipo.categoria_id = cat_info["id"]
                self.equipo.equipo = nombre_equipo
                self.equipo.marca_modelo = self.entry_marca.get().strip()
                self.equipo.color = self.entry_color.get().strip()
                self.equipo.tipo_material = self.entry_material.get().strip()
                self.equipo.procesador = self.entry_procesador.get().strip()
                self.equipo.serial_imei = self.entry_serial.get().strip()
                if not self.equipo.tiene_codigo:
                    self.equipo.codigo_barra = codigo_ingresado
                self.equipo.observacion = self.entry_obs.get().strip()
                self.inventario.actualizar_equipo(self.equipo)

            if self.on_save:
                self.on_save()
            self.destroy()

        except ValueError as err:
            messagebox.showerror("Validación de código", str(err), parent=self)
        except Exception as exc:
            messagebox.showerror("Error al guardar", f"Ocurrió un problema: {exc}", parent=self)