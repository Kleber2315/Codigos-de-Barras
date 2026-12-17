from copy import copy
from datetime import datetime
from pathlib import Path
import re
import shutil
import openpyxl
from openpyxl.cell.cell import MergedCell

from config.configuracion import (
    CATEGORIAS_CONFIG,
    DIR_DOCUMENTOS,
    inicializar_directorios,
)
from controladores.inventario_controller import InventarioController
from modelos.equipo import Equipo


class ExcelController:
    def __init__(self, inventario: InventarioController):
        inicializar_directorios()
        self.inventario = inventario

    def importar_excel(self, ruta_excel: str | Path) -> str:
        ruta = Path(ruta_excel)
        if not ruta.is_file():
            raise FileNotFoundError(f"No se encontró el archivo: {ruta}")

        wb = openpyxl.load_workbook(ruta, data_only=True)
        hojas_esperadas = {c["hoja_excel"] for c in CATEGORIAS_CONFIG}
        coincidencias = hojas_esperadas.intersection(set(wb.sheetnames))

        if not coincidencias:
            raise ValueError(
                "El archivo Excel seleccionado no contiene las hojas esperadas de Intuito S.A. "
                "(ACCESORIOS UTILIDADES, MUEBLES DE OFIC, EQUIPOS COMPUTO, BASES CELULARES, REDES INFRAESTRUCTURA)."
            )

        self.inventario.limpiar_inventario()

        total_importados = 0
        total_incompletos = 0
        duplicados: list[str] = []
        detalle_categorias: list[str] = []

        for cat_cfg in CATEGORIAS_CONFIG:
            nombre_hoja = cat_cfg["hoja_excel"]
            if nombre_hoja not in wb.sheetnames:
                continue

            cat_mem = self.inventario.obtener_categoria_por_hoja(nombre_hoja)
            if not cat_mem:
                continue

            ws = wb[nombre_hoja]
            cols = cat_cfg["columnas_excel"]
            max_col = max(cols.values())
            fila_inicio = cat_cfg["fila_inicio_datos"]
            contador_hoja = 0
            ultimo_num_visto = 0

            for fila in range(fila_inicio, ws.max_row + 1):
                valores = [ws.cell(fila, c).value for c in range(1, max_col + 1)]
                if not any(v is not None and str(v).strip() != "" for v in valores):
                    continue

                def obtener_texto(clave: str) -> str:
                    col_idx = cols.get(clave)
                    if not col_idx:
                        return ""
                    val = ws.cell(fila, col_idx).value
                    return str(val).strip() if val is not None else ""

                texto_equipo = obtener_texto("equipo")
                texto_codigo = obtener_texto("codigo_barra").upper()

                if not texto_codigo and any(
                    palabra in texto_equipo.upper()
                    for palabra in ("ELABORADO POR", "REVISADO POR", "APROBADO POR")
                ):
                    continue

                raw_num = ws.cell(fila, cols["numero_item"]).value
                try:
                    numero_item = int(float(raw_num)) if raw_num is not None else None
                except (ValueError, TypeError):
                    numero_item = None

                if numero_item is None and ultimo_num_visto > 0:
                    numero_item = ultimo_num_visto + 1

                if numero_item is not None and numero_item > ultimo_num_visto:
                    ultimo_num_visto = numero_item

                if texto_codigo and self.inventario.existe_codigo(texto_codigo):
                    duplicados.append(f"{texto_codigo} (Hoja {nombre_hoja}, fila {fila})")
                    continue

                eq = Equipo(
                    categoria_id=cat_mem["id"],
                    categoria_nombre=cat_mem["nombre"],
                    prefijo=cat_mem["prefijo"],
                    hoja_origen=nombre_hoja,
                    fila_excel=fila,
                    numero_item=numero_item,
                    equipo=texto_equipo,
                    marca_modelo=obtener_texto("marca_modelo"),
                    color=obtener_texto("color"),
                    tipo_material=obtener_texto("tipo_material"),
                    procesador=obtener_texto("procesador"),
                    serial_imei=obtener_texto("serial_imei"),
                    codigo_barra=texto_codigo,
                    observacion=obtener_texto("observacion"),
                )
                eq.evaluar_completitud()
                if eq.registro_incompleto:
                    total_incompletos += 1

                self.inventario.insertar_equipo(eq, desde_excel=True)
                contador_hoja += 1
                total_importados += 1

            rango_txt = f" (hasta Nº {ultimo_num_visto})" if ultimo_num_visto else ""
            detalle_categorias.append(f"• {cat_cfg['nombre']}: {contador_hoja} registros{rango_txt}")

        self.inventario.ruta_excel_actual = ruta

        resumen = (
            f"Se cargaron {total_importados} equipos desde:\n{ruta}\n\n"
            + "\n".join(detalle_categorias)
        )
        if total_incompletos:
            resumen += f"\n\nAviso: {total_incompletos} registro(s) sin nombre de equipo marcados como incompletos."
        if duplicados:
            resumen += f"\nCódigos duplicados omitidos: {', '.join(duplicados)}"

        return resumen

    def _aplicar_cambios_en_workbook(self, ruta_plantilla: Path, ruta_destino: Path) -> int:
        wb = openpyxl.load_workbook(ruta_plantilla)
        registros_escritos = 0
        actualizaciones_fila_memoria: list[tuple[Equipo, int]] = []
        palabras_firma = ("ELABORADO POR", "REVISADO POR", "APROBADO POR")

        for cat_cfg in CATEGORIAS_CONFIG:
            nombre_hoja = cat_cfg["hoja_excel"]
            if nombre_hoja not in wb.sheetnames:
                continue

            ws = wb[nombre_hoja]
            cols = cat_cfg["columnas_excel"]
            fila_inicio = cat_cfg["fila_inicio_datos"]
            max_col = max(cols.values())

            if ws.cell(10, 1).value and "ACTUALIZACI" in str(ws.cell(10, 1).value).upper():
                ws.cell(10, 3).value = datetime.now()

            filas_datos: list[int] = []
            mapa_filas_codigo: dict[str, int] = {}
            ultima_fila_original_ws = fila_inicio - 1

            for r in range(fila_inicio, ws.max_row + 1):
                valores = [ws.cell(r, c).value for c in range(1, max_col + 1)]
                if not any(v is not None and str(v).strip() != "" for v in valores):
                    continue

                texto_eq = str(ws.cell(r, cols["equipo"]).value or "").upper()
                texto_col1 = str(ws.cell(r, 1).value or "").upper()
                cod_celda = ws.cell(r, cols["codigo_barra"]).value
                if not cod_celda and (
                    any(p in texto_eq for p in palabras_firma)
                    or (not texto_eq and any(p in texto_col1 for p in palabras_firma))
                ):
                    break

                filas_datos.append(r)
                ultima_fila_original_ws = r
                if cod_celda and str(cod_celda).strip():
                    mapa_filas_codigo[str(cod_celda).strip().upper()] = r

            estilo_base_fila = (
                self._capturar_estilo_fila(ws, filas_datos[-1], max_col)
                if filas_datos
                else None
            )

            filas_datos_set = set(filas_datos)
            filas_conservadas: set[int] = set()
            equipos_emparejados: list[tuple[Equipo, int]] = []
            equipos_sin_fila: list[Equipo] = []

            equipos_cat = self.inventario.obtener_equipos(prefijo=cat_cfg["prefijo"])

            # Pasada 1: emparejar por código de barras
            pendientes_pasada2: list[Equipo] = []
            for eq in equipos_cat:
                codigo_upper = (eq.codigo_barra or "").strip().upper()
                if codigo_upper and codigo_upper in mapa_filas_codigo:
                    fila_match = mapa_filas_codigo[codigo_upper]
                    if fila_match not in filas_conservadas:
                        filas_conservadas.add(fila_match)
                        equipos_emparejados.append((eq, fila_match))
                        continue
                pendientes_pasada2.append(eq)

            # Pasada 2: emparejar por fila original (equipos sin código o con código recién asignado)
            for eq in pendientes_pasada2:
                if (
                    eq.fila_excel is not None
                    and eq.fila_excel in filas_datos_set
                    and eq.fila_excel not in filas_conservadas
                ):
                    filas_conservadas.add(eq.fila_excel)
                    equipos_emparejados.append((eq, eq.fila_excel))
                else:
                    equipos_sin_fila.append(eq)

            # 1) Escribir cambios en las filas que siguen existiendo
            for eq, fila_objetivo in equipos_emparejados:
                self._escribir_equipo_en_fila(ws, fila_objetivo, cols, eq)
                registros_escritos += 1

            # 2) Eliminar de abajo hacia arriba las filas removidas del inventario
            filas_a_eliminar = sorted(filas_datos_set - filas_conservadas, reverse=True)
            for fila_del in filas_a_eliminar:
                self._eliminar_fila_preservando_combinadas(ws, fila_del)

            # Recalcular filas finales de equipos conservados tras el borrado
            ultima_fila_tabla = ultima_fila_original_ws - len(filas_a_eliminar)
            for eq, fila_vieja in equipos_emparejados:
                desplazamiento = sum(1 for fd in filas_a_eliminar if fd < fila_vieja)
                actualizaciones_fila_memoria.append((eq, fila_vieja - desplazamiento))

            # 3) Insertar los equipos nuevos al final de la tabla
            for eq in equipos_sin_fila:
                if ultima_fila_tabla < fila_inicio - 1:
                    ultima_fila_tabla = fila_inicio - 1
                ultima_fila_tabla += 1
                fila_objetivo = ultima_fila_tabla
                self._insertar_fila_preservando_combinadas(ws, fila_objetivo)
                if fila_objetivo - 1 >= fila_inicio:
                    self._copiar_estilo_fila(ws, fila_objetivo - 1, fila_objetivo, max_col)
                elif estilo_base_fila is not None:
                    self._aplicar_estilo_fila(ws, fila_objetivo, max_col, estilo_base_fila)
                self._escribir_equipo_en_fila(ws, fila_objetivo, cols, eq)
                actualizaciones_fila_memoria.append((eq, fila_objetivo))
                registros_escritos += 1

            delta_filas = len(equipos_sin_fila) - len(filas_a_eliminar)
            self._actualizar_rango_autofilter(ws, ultima_fila_tabla, fila_inicio)
            self._actualizar_print_area(ws, ultima_fila_tabla, delta_filas)

        wb.save(ruta_destino)
        if not ruta_destino.is_file():
            raise IOError("No se pudo verificar el archivo Excel generado.")

        if ruta_plantilla.resolve() == ruta_destino.resolve():
            for eq, nueva_fila in actualizaciones_fila_memoria:
                eq.fila_excel = nueva_fila

        return registros_escritos

    def _insertar_fila_preservando_combinadas(self, ws, fila_insercion: int) -> None:
        rangos_a_mover = []
        for rango in list(ws.merged_cells.ranges):
            if rango.min_row >= fila_insercion:
                rangos_a_mover.append(
                    (rango.min_col, rango.min_row, rango.max_col, rango.max_row)
                )
                ws.unmerge_cells(str(rango))

        ws.insert_rows(fila_insercion)

        for min_col, min_row, max_col, max_row in rangos_a_mover:
            ws.merge_cells(
                start_row=min_row + 1,
                start_column=min_col,
                end_row=max_row + 1,
                end_column=max_col,
            )

    def _eliminar_fila_preservando_combinadas(self, ws, fila_eliminada: int) -> None:
        rangos_a_restaurar = []
        for rango in list(ws.merged_cells.ranges):
            if rango.max_row < fila_eliminada:
                continue

            min_col, min_row, max_col, max_row = (
                rango.min_col,
                rango.min_row,
                rango.max_col,
                rango.max_row,
            )
            ws.unmerge_cells(str(rango))

            if min_row > fila_eliminada:
                rangos_a_restaurar.append((min_col, min_row - 1, max_col, max_row - 1))
            elif min_row == fila_eliminada and max_row == fila_eliminada:
                continue
            else:
                nuevo_min = min_row
                nuevo_max = max_row - 1
                if nuevo_max > nuevo_min or max_col > min_col:
                    rangos_a_restaurar.append((min_col, nuevo_min, max_col, nuevo_max))

        ws.delete_rows(fila_eliminada)

        for min_col, min_row, max_col, max_row in rangos_a_restaurar:
            ws.merge_cells(
                start_row=min_row,
                start_column=min_col,
                end_row=max_row,
                end_column=max_col,
            )

    def _actualizar_rango_autofilter(self, ws, ultima_fila: int, fila_inicio: int) -> None:
        if not ws.auto_filter or not ws.auto_filter.ref:
            return
        match = re.match(r"^(\$?[A-Z]+\$?)(\d+):(\$?[A-Z]+\$?)(\d+)$", ws.auto_filter.ref)
        if match:
            col_ini, fila_ini, col_fin, _ = match.groups()
            nuevo_fin = max(int(fila_ini), ultima_fila)
            if nuevo_fin >= fila_inicio - 1:
                ws.auto_filter.ref = f"{col_ini}{fila_ini}:{col_fin}{nuevo_fin}"

    def _actualizar_print_area(self, ws, ultima_fila: int, delta_filas: int) -> None:
        if not ws.print_area:
            return
        area = str(ws.print_area)
        prefijo_hoja = ""
        rango = area
        if "!" in area:
            prefijo_hoja, rango = area.rsplit("!", 1)
            prefijo_hoja += "!"
        rango_limpio = rango.replace("$", "")
        match = re.match(r"^([A-Z]+)(\d+):([A-Z]+)(\d+)$", rango_limpio)
        if match:
            col_ini, fila_ini, col_fin, fila_fin_actual = match.groups()
            nuevo_fin = max(int(fila_ini), int(fila_fin_actual) + delta_filas)
            if ultima_fila > nuevo_fin:
                nuevo_fin = ultima_fila
            ws.print_area = f"{prefijo_hoja}{col_ini}{fila_ini}:{col_fin}{nuevo_fin}"

    def _escribir_equipo_en_fila(
        self, ws, fila: int, cols: dict[str, int], eq: Equipo
    ) -> None:
        if "numero_item" in cols and eq.numero_item is not None:
            celda_num = ws.cell(fila, cols["numero_item"])
            if not isinstance(celda_num, MergedCell):
                celda_num.value = int(eq.numero_item)

        mapeo_valores = {
            "equipo": eq.equipo or None,
            "marca_modelo": eq.marca_modelo or None,
            "color": eq.color or None,
            "tipo_material": eq.tipo_material or None,
            "procesador": eq.procesador or None,
            "serial_imei": eq.serial_imei or None,
            "codigo_barra": eq.codigo_barra or None,
            "observacion": eq.observacion or None,
        }
        for campo, valor in mapeo_valores.items():
            if campo in cols:
                celda = ws.cell(fila, cols[campo])
                if not isinstance(celda, MergedCell):
                    celda.value = valor

    def _capturar_estilo_fila(
        self, ws, fila: int, max_col: int
    ) -> tuple[float | None, list[dict | None]]:
        altura = ws.row_dimensions[fila].height
        estilos: list[dict | None] = []
        for col in range(1, max_col + 1):
            celda = ws.cell(fila, col)
            if isinstance(celda, MergedCell) or not celda.has_style:
                estilos.append(None)
            else:
                estilos.append(
                    {
                        "font": copy(celda.font),
                        "fill": copy(celda.fill),
                        "border": copy(celda.border),
                        "alignment": copy(celda.alignment),
                        "number_format": celda.number_format,
                    }
                )
        return altura, estilos

    def _aplicar_estilo_fila(
        self,
        ws,
        fila_destino: int,
        max_col: int,
        estilo_guardado: tuple[float | None, list[dict | None]],
    ) -> None:
        altura, estilos = estilo_guardado
        ws.row_dimensions[fila_destino].height = altura
        for idx, estilo in enumerate(estilos[:max_col], start=1):
            destino = ws.cell(fila_destino, idx)
            if isinstance(destino, MergedCell) or estilo is None:
                continue
            destino.font = copy(estilo["font"])
            destino.fill = copy(estilo["fill"])
            destino.border = copy(estilo["border"])
            destino.alignment = copy(estilo["alignment"])
            destino.number_format = estilo["number_format"]

    def _copiar_estilo_fila(self, ws, fila_origen: int, fila_destino: int, max_col: int) -> None:
        if fila_origen < 1:
            return
        ws.row_dimensions[fila_destino].height = ws.row_dimensions[fila_origen].height
        for col in range(1, max_col + 1):
            origen = ws.cell(fila_origen, col)
            destino = ws.cell(fila_destino, col)
            if isinstance(destino, MergedCell):
                continue
            if origen.has_style:
                destino.font = copy(origen.font)
                destino.fill = copy(origen.fill)
                destino.border = copy(origen.border)
                destino.alignment = copy(origen.alignment)
                destino.number_format = origen.number_format

    def exportar_copia_actualizada(self, ruta_plantilla: str | Path) -> Path:
        """Guarda directamente en Documentos una copia con el nombre del original + ' (AC)'."""
        DIR_DOCUMENTOS.mkdir(parents=True, exist_ok=True)
        plantilla = Path(ruta_plantilla)
        nombre_base = plantilla.stem
        if nombre_base.endswith(" (AC)"):
            nombre_salida = f"{nombre_base}{plantilla.suffix}"
        else:
            nombre_salida = f"{nombre_base} (AC){plantilla.suffix}"

        ruta_salida = DIR_DOCUMENTOS / nombre_salida
        try:
            self._aplicar_cambios_en_workbook(plantilla, ruta_salida)
        except PermissionError:
            raise PermissionError(
                f"No se pudo guardar '{nombre_salida}' porque está abierto en Excel.\n"
                "Ciérralo e intenta guardar nuevamente."
            )
        return ruta_salida

    def actualizar_excel_original(self, ruta_original: str | Path) -> Path:
        original = Path(ruta_original)
        if not original.is_file():
            raise FileNotFoundError(f"No se encontró el archivo original: {original}")

        DIR_DOCUMENTOS.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta_respaldo = DIR_DOCUMENTOS / f"{original.stem}_RESPALDO_{timestamp}.xlsx"
        shutil.copy2(original, ruta_respaldo)

        if not ruta_respaldo.is_file():
            raise IOError("No se pudo crear el respaldo previo. Operación cancelada por seguridad.")

        try:
            self._aplicar_cambios_en_workbook(original, original)
        except PermissionError:
            raise PermissionError(
                f"No se pudo guardar '{original.name}' porque está abierto en Excel.\n"
                "Ciérralo e intenta guardar nuevamente."
            )
        return ruta_respaldo