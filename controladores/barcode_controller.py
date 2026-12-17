from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Optional

from barcode import Code128
from barcode.writer import ImageWriter
from PIL import Image, ImageChops, ImageDraw

from config.configuracion import (
    DIR_CODIGOS,
    DIR_DOCUMENTOS,
    PREFIJO_EMPRESARIAL,
    inicializar_directorios,
)
from controladores.inventario_controller import InventarioController
from modelos.equipo import Equipo


class BarcodeController:
    DPI_IMPRESION = 300
    ANCHO_ETIQUETA_PX = 545
    ALTO_ETIQUETA_PX = 350

    def __init__(self, inventario: InventarioController):
        inicializar_directorios()
        self.inventario = inventario

    def generar_png_equipo(self, eq: Equipo) -> Path:
        if not eq.tiene_codigo:
            raise ValueError("El equipo no tiene un código de barras asignado.")

        prefijo = (eq.prefijo or "GEN").strip().upper()
        codigo = eq.codigo_barra.strip().upper()

        carpeta_destino = DIR_CODIGOS / prefijo
        carpeta_destino.mkdir(parents=True, exist_ok=True)
        ruta_png = carpeta_destino / f"{codigo}.png"

        buffer = BytesIO()
        opciones_writer = {
            "module_width": 0.18,
            "module_height": 13.0,
            "quiet_zone": 1.0,
            "font_size": 9,
            "text_distance": 4.0,
            "background": "white",
            "foreground": "black",
            "write_text": True,
            "dpi": self.DPI_IMPRESION,
        }

        codigo_barras = Code128(codigo, writer=ImageWriter())
        codigo_barras.write(buffer, options=opciones_writer)
        buffer.seek(0)

        with Image.open(buffer) as img_raw:
            img_rgb = img_raw.convert("RGB")
            img_final = self._ajustar_tamano_etiqueta(img_rgb)
            img_final.save(ruta_png, format="PNG", dpi=(self.DPI_IMPRESION, self.DPI_IMPRESION))

        if eq.id is not None:
            self.inventario.marcar_png_exportado(eq.id, codigo, str(ruta_png))

        return ruta_png

    def _ajustar_tamano_etiqueta(self, img: Image.Image) -> Image.Image:
        fondo = Image.new("RGB", img.size, "white")
        diff = ImageChops.difference(img, fondo)
        bbox = diff.getbbox()
        recortada = img.crop(bbox) if bbox else img

        margen_interno = 10
        max_w = self.ANCHO_ETIQUETA_PX - (2 * margen_interno)
        max_h = self.ALTO_ETIQUETA_PX - (2 * margen_interno)

        escala = min(max_w / recortada.width, max_h / recortada.height)
        nuevo_w = max(1, int(recortada.width * escala))
        nuevo_h = max(1, int(recortada.height * escala))

        redimensionada = recortada.resize((nuevo_w, nuevo_h), Image.Resampling.LANCZOS)

        lienzo = Image.new("RGB", (self.ANCHO_ETIQUETA_PX, self.ALTO_ETIQUETA_PX), "white")
        pos_x = (self.ANCHO_ETIQUETA_PX - nuevo_w) // 2
        pos_y = (self.ALTO_ETIQUETA_PX - nuevo_h) // 2
        lienzo.paste(redimensionada, (pos_x, pos_y))
        return lienzo

    def exportar_pendientes(self) -> int:
        pendientes = self.inventario.obtener_equipos(filtro_estado="PENDIENTES_PNG")
        contador = 0
        for eq in pendientes:
            self.generar_png_equipo(eq)
            contador += 1
        return contador

    def generar_png_conjunto(
        self,
        prefijo_categoria: Optional[str] = None,
        solo_nuevos_sin_codigo: bool = True,
        equipos_personalizados: Optional[list[Equipo]] = None,
    ) -> list[Path]:
        """Genera una o más hojas PNG (300 DPI) con los códigos elegidos o los nuevos pendientes."""
        DIR_DOCUMENTOS.mkdir(parents=True, exist_ok=True)

        if equipos_personalizados is not None:
            equipos = list(equipos_personalizados)
            if not equipos:
                raise ValueError("No seleccionaste ningún equipo para exportar.")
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
            raise ValueError("No hay equipos con código disponible para generar el PNG conjunto.")

        rutas_codigos: list[Path] = []
        for eq in equipos:
            if not eq.tiene_codigo:
                siguiente = self.inventario.obtener_siguiente_numero(eq.prefijo)
                eq.codigo_barra = f"{PREFIJO_EMPRESARIAL}{eq.prefijo}-{siguiente}"
                self.inventario.actualizar_equipo(eq)

            ruta_png = self.generar_png_equipo(eq)
            rutas_codigos.append(ruta_png)

        ancho_hoja = 2550
        alto_hoja = 3300
        margen_x = 118
        margen_y = 118
        espacio_x = 35
        espacio_y = 35

        columnas = 5
        filas = 10
        por_hoja = columnas * filas

        ancho_celda = (ancho_hoja - (2 * margen_x) - ((columnas - 1) * espacio_x)) // columnas
        alto_celda = (alto_hoja - (2 * margen_y) - ((filas - 1) * espacio_y)) // filas

        if equipos_personalizados is not None:
            etiqueta_cat = "SELECCION"
        else:
            etiqueta_cat = prefijo_categoria.upper() if prefijo_categoria else "NUEVOS"

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        total_hojas = (len(rutas_codigos) + por_hoja - 1) // por_hoja
        archivos_generados: list[Path] = []

        for num_hoja in range(total_hojas):
            inicio = num_hoja * por_hoja
            lote = rutas_codigos[inicio : inicio + por_hoja]

            hoja = Image.new("RGB", (ancho_hoja, alto_hoja), "white")
            draw = ImageDraw.Draw(hoja)

            for idx, ruta_item in enumerate(lote):
                fila = idx // columnas
                col = idx % columnas

                x1 = margen_x + col * (ancho_celda + espacio_x)
                y1 = margen_y + fila * (alto_celda + espacio_y)
                x2 = x1 + ancho_celda
                y2 = y1 + alto_celda

                self._dibujar_borde_recorte(draw, x1, y1, x2, y2)

                with Image.open(ruta_item) as img_cod:
                    img_rgb = img_cod.convert("RGB")
                    pad = 8
                    max_w = ancho_celda - (2 * pad)
                    max_h = alto_celda - (2 * pad)
                    escala = min(max_w / img_rgb.width, max_h / img_rgb.height)
                    nw = max(1, int(img_rgb.width * escala))
                    nh = max(1, int(img_rgb.height * escala))
                    redim = img_rgb.resize((nw, nh), Image.Resampling.LANCZOS)

                    px = x1 + (ancho_celda - nw) // 2
                    py = y1 + (alto_celda - nh) // 2
                    hoja.paste(redim, (px, py))

            sufijo_pag = f"_Pag{num_hoja + 1}" if total_hojas > 1 else ""
            ruta_salida = DIR_DOCUMENTOS / f"Codigos_Barras_{etiqueta_cat}_{timestamp}{sufijo_pag}.png"
            hoja.save(ruta_salida, format="PNG", dpi=(self.DPI_IMPRESION, self.DPI_IMPRESION))
            archivos_generados.append(ruta_salida)

        return archivos_generados

    def _dibujar_borde_recorte(
        self,
        draw: ImageDraw.ImageDraw,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        largo_raya: int = 18,
        espacio: int = 12,
        color: str = "#1C1C1D",
        grosor: int = 2,
    ) -> None:
        paso = largo_raya + espacio

        for x in range(x1, x2, paso):
            fin_x = min(x + largo_raya, x2)
            draw.line([(x, y1), (fin_x, y1)], fill=color, width=grosor)
            draw.line([(x, y2), (fin_x, y2)], fill=color, width=grosor)

        for y in range(y1, y2, paso):
            fin_y = min(y + largo_raya, y2)
            draw.line([(x1, y), (x1, fin_y)], fill=color, width=grosor)
            draw.line([(x2, y), (x2, fin_y)], fill=color, width=grosor)