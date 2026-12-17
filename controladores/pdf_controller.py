from datetime import datetime
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from config.configuracion import (
    DIR_DOCUMENTOS,
    PREFIJO_EMPRESARIAL,
    inicializar_directorios,
)
from controladores.barcode_controller import BarcodeController
from controladores.inventario_controller import InventarioController
from modelos.equipo import Equipo


class PDFController:
    def __init__(self, inventario: InventarioController):
        inicializar_directorios()
        self.inventario = inventario
        self.barcode_ctrl = BarcodeController(inventario)

    def generar_pdf_etiquetas(
        self,
        prefijo_categoria: Optional[str] = None,
        solo_nuevos_sin_codigo: bool = True,
        equipos_personalizados: Optional[list[Equipo]] = None,
    ) -> Path:
        DIR_DOCUMENTOS.mkdir(parents=True, exist_ok=True)

        if equipos_personalizados is not None:
            equipos = list(equipos_personalizados)
            if not equipos:
                raise ValueError("No seleccionaste ningún equipo para exportar al PDF.")
        else:
            filtro = "NUEVOS_PENDIENTES" if solo_nuevos_sin_codigo else "CON_CODIGO"
            equipos = self.inventario.obtener_equipos(
                prefijo=prefijo_categoria,
                filtro_estado=filtro,
            )

        if not equipos:
            if solo_nuevos_sin_codigo:
                raise ValueError(
                    "No hay equipos nuevos pendientes de exportar (todos los añadidos ya están en verde).\n"
                    "Si quieres reimprimir alguno ya en verde, usa 'Elegir equipos manualmente' o márcalos en la tabla."
                )
            raise ValueError("No hay equipos con código disponible para generar el PDF.")

        for eq in equipos:
            if not eq.tiene_codigo:
                siguiente = self.inventario.obtener_siguiente_numero(eq.prefijo)
                eq.codigo_barra = f"{PREFIJO_EMPRESARIAL}{eq.prefijo}-{siguiente}"
                self.inventario.actualizar_equipo(eq)

            self.barcode_ctrl.generar_png_equipo(eq)

        if equipos_personalizados is not None:
            etiqueta_cat = "SELECCION"
        else:
            etiqueta_cat = prefijo_categoria.upper() if prefijo_categoria else "NUEVOS"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta_pdf = DIR_DOCUMENTOS / f"Codigos_Barras_{etiqueta_cat}_{timestamp}.pdf"

        self._dibujar_documento_pdf(ruta_pdf, equipos)

        if not ruta_pdf.is_file():
            raise IOError(f"No se pudo verificar la creación del PDF: {ruta_pdf}")

        return ruta_pdf

    def _dibujar_documento_pdf(self, ruta_pdf: Path, equipos: list[Equipo]) -> None:
        c = canvas.Canvas(str(ruta_pdf), pagesize=letter)
        ancho_pagina, alto_pagina = letter

        margen_x = 10 * mm
        margen_y = 10 * mm
        espacio_x = 3 * mm
        espacio_y = 3 * mm

        columnas = 5
        filas = 10
        etiquetas_por_pagina = columnas * filas

        ancho_util = ancho_pagina - (2 * margen_x) - ((columnas - 1) * espacio_x)
        alto_util = alto_pagina - (2 * margen_y) - ((filas - 1) * espacio_y)

        ancho_etiqueta = ancho_util / columnas
        alto_etiqueta = alto_util / filas

        for idx, eq in enumerate(equipos):
            pos_en_pagina = idx % etiquetas_por_pagina
            if pos_en_pagina == 0 and idx > 0:
                c.showPage()

            fila = pos_en_pagina // columnas
            columna = pos_en_pagina % columnas

            x = margen_x + columna * (ancho_etiqueta + espacio_x)
            y_superior = alto_pagina - margen_y - fila * (alto_etiqueta + espacio_y)
            y = y_superior - alto_etiqueta

            self._dibujar_etiqueta_individual(c, x, y, ancho_etiqueta, alto_etiqueta, eq)

        c.save()

    def _dibujar_etiqueta_individual(
        self,
        c: canvas.Canvas,
        x: float,
        y: float,
        ancho: float,
        alto: float,
        eq: Equipo,
    ) -> None:
        ruta_img = Path(eq.ruta_png)
        if ruta_img.is_file():
            pad = 0.6 * mm
            c.drawImage(
                str(ruta_img),
                x + pad,
                y + pad,
                width=ancho - (2 * pad),
                height=alto - (2 * pad),
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )

        c.saveState()
        c.setStrokeColor(colors.HexColor("#1C1C1D"))
        c.setLineWidth(0.6)
        c.setDash(4, 3)
        c.rect(x, y, ancho, alto, stroke=1, fill=0)
        c.restoreState()