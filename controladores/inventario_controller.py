from datetime import datetime
from pathlib import Path
import re
from typing import Optional

from config.configuracion import (
    CATEGORIAS_CONFIG,
    DIR_CODIGOS,
    PREFIJO_EMPRESARIAL,
    inicializar_directorios,
)
from modelos.equipo import Equipo


class InventarioController:
    def __init__(self):
        inicializar_directorios()
        self.categorias: list[dict] = []
        for idx, cat in enumerate(CATEGORIAS_CONFIG, start=1):
            item = dict(cat)
            item["id"] = idx
            self.categorias.append(item)

        self.equipos: list[Equipo] = []
        self._siguiente_id: int = 1
        self.ruta_excel_actual: Optional[Path] = None

    def obtener_categorias(self) -> list[dict]:
        return list(self.categorias)

    def obtener_categoria_por_id(self, categoria_id: int) -> Optional[dict]:
        for cat in self.categorias:
            if cat["id"] == categoria_id:
                return cat
        return None

    def obtener_categoria_por_hoja(self, hoja_excel: str) -> Optional[dict]:
        objetivo = hoja_excel.strip().upper()
        for cat in self.categorias:
            if cat["hoja_excel"].upper() == objetivo:
                return cat
        return None

    def obtener_categoria_por_prefijo(self, prefijo: str) -> Optional[dict]:
        objetivo = prefijo.strip().upper()
        for cat in self.categorias:
            if cat["prefijo"].upper() == objetivo:
                return cat
        return None

    def _obtener_ultimo_base_excel(self, prefijo: str) -> int:
        cat = self.obtener_categoria_por_prefijo(prefijo)
        return int(cat.get("ultimo_numero_excel", 0)) if cat else 0

    def es_codigo_base_original(self, prefijo: str, codigo_barra: str) -> bool:
        codigo = (codigo_barra or "").strip().upper()
        pref = (prefijo or "").strip().upper()
        if not codigo or not pref:
            return False
        patron = re.compile(rf"^{re.escape(PREFIJO_EMPRESARIAL)}{re.escape(pref)}-(\d+)$")
        match = patron.match(codigo)
        if not match:
            return False
        numero = int(match.group(1))
        return numero <= self._obtener_ultimo_base_excel(pref)

    def verificar_png_existente(self, prefijo: str, codigo_barra: str) -> tuple[bool, str]:
        codigo = (codigo_barra or "").strip()
        if not codigo or not prefijo:
            return False, ""
        ruta = DIR_CODIGOS / prefijo.strip().upper() / f"{codigo}.png"
        if ruta.is_file():
            return True, str(ruta)
        return False, ""

    def existe_codigo(
        self, codigo_barra: str, excluir_id: Optional[int] = None
    ) -> bool:
        codigo_limpio = (codigo_barra or "").strip().upper()
        if not codigo_limpio:
            return False

        for eq in self.equipos:
            if excluir_id is not None and eq.id == excluir_id:
                continue
            if (eq.codigo_barra or "").strip().upper() == codigo_limpio:
                return True
        return False

    def obtener_siguiente_numero(self, prefijo: str) -> int:
        pref = prefijo.strip().upper()
        patron = re.compile(rf"^{re.escape(PREFIJO_EMPRESARIAL)}{re.escape(pref)}-(\d+)$")
        maximo = self._obtener_ultimo_base_excel(pref)

        for eq in self.equipos:
            codigo = (eq.codigo_barra or "").strip().upper()
            match = patron.match(codigo)
            if match:
                numero = int(match.group(1))
                if numero > maximo:
                    maximo = numero

        return maximo + 1

    def obtener_siguiente_item_categoria(self, categoria_id: int) -> int:
        cat = self.obtener_categoria_por_id(categoria_id)
        base_excel = int(cat.get("ultimo_numero_excel", 0)) if cat else 0
        max_item = base_excel
        for eq in self.equipos:
            if eq.categoria_id == categoria_id and eq.numero_item:
                if eq.numero_item > max_item:
                    max_item = eq.numero_item
        return max_item + 1

    def limpiar_inventario(self) -> None:
        self.equipos.clear()
        self._siguiente_id = 1

    def _sincronizar_estado_codigo(self, eq: Equipo) -> None:
        codigo = (eq.codigo_barra or "").strip().upper()
        eq.codigo_barra = codigo
        fecha_actual = getattr(eq, "fecha_registro", "")

        if not codigo:
            eq.es_codigo_base = False
            eq.es_nuevo_codigo = True
            eq.png_exportado = False
            eq.ruta_png = ""
            if not fecha_actual:
                eq.fecha_registro = datetime.now().strftime("%d/%m/%Y")
            return

        eq.es_codigo_base = self.es_codigo_base_original(eq.prefijo, codigo)
        eq.es_nuevo_codigo = not eq.es_codigo_base
        existe_png, ruta_png = self.verificar_png_existente(eq.prefijo, codigo)

        if existe_png:
            eq.png_exportado = True
            eq.ruta_png = ruta_png
            try:
                ts = Path(ruta_png).stat().st_mtime
                eq.fecha_registro = datetime.fromtimestamp(ts).strftime("%d/%m/%Y")
            except Exception:
                eq.fecha_registro = fecha_actual or datetime.now().strftime("%d/%m/%Y")
        else:
            if not eq.png_exportado:
                eq.ruta_png = ""
            if not eq.es_codigo_base and not fecha_actual:
                eq.fecha_registro = datetime.now().strftime("%d/%m/%Y")
            elif eq.es_codigo_base and not fecha_actual:
                eq.fecha_registro = ""

    def insertar_equipo(self, eq: Equipo, desde_excel: bool = False) -> int:
        codigo = (eq.codigo_barra or "").strip().upper()
        if codigo and self.existe_codigo(codigo):
            raise ValueError(f"El código de barras '{codigo}' ya existe en el inventario.")

        cat = self.obtener_categoria_por_id(eq.categoria_id)
        if cat:
            eq.categoria_nombre = cat["nombre"]
            eq.prefijo = cat["prefijo"]
            if not eq.hoja_origen:
                eq.hoja_origen = cat["hoja_excel"]

        if not eq.numero_item:
            eq.numero_item = self.obtener_siguiente_item_categoria(eq.categoria_id)

        eq.codigo_barra = codigo
        self._sincronizar_estado_codigo(eq)

        eq.evaluar_completitud()
        eq.id = self._siguiente_id
        self._siguiente_id += 1
        self.equipos.append(eq)
        return eq.id

    def actualizar_equipo(self, eq: Equipo) -> bool:
        if eq.id is None:
            raise ValueError("El equipo debe tener un ID válido.")

        actual = self.obtener_equipo_por_id(eq.id)
        if not actual:
            return False

        codigo_nuevo = (eq.codigo_barra or "").strip().upper()
        if codigo_nuevo and self.existe_codigo(codigo_nuevo, excluir_id=eq.id):
            raise ValueError(f"El código '{codigo_nuevo}' ya está asignado a otro equipo.")

        cat = self.obtener_categoria_por_id(eq.categoria_id)
        if cat:
            eq.categoria_nombre = cat["nombre"]
            eq.prefijo = cat["prefijo"]
            eq.hoja_origen = cat["hoja_excel"]

        eq.codigo_barra = codigo_nuevo
        self._sincronizar_estado_codigo(eq)
        eq.evaluar_completitud()
        return True

    def eliminar_equipo(self, equipo_id: int) -> bool:
        for idx, eq in enumerate(self.equipos):
            if eq.id == equipo_id:
                self.equipos.pop(idx)
                return True
        return False

    def marcar_png_exportado(
        self, equipo_id: int, codigo_barra: str, ruta_png: str
    ) -> None:
        eq = self.obtener_equipo_por_id(equipo_id)
        if eq:
            eq.codigo_barra = codigo_barra.strip().upper()
            eq.png_exportado = True
            eq.ruta_png = ruta_png
            eq.fecha_registro = datetime.now().strftime("%d/%m/%Y")

    def obtener_equipo_por_id(self, equipo_id: int) -> Optional[Equipo]:
        for eq in self.equipos:
            if eq.id == equipo_id:
                return eq
        return None

    def obtener_equipos(
        self,
        categoria_id: Optional[int] = None,
        prefijo: Optional[str] = None,
        texto_busqueda: str = "",
        filtro_estado: str = "TODOS",
    ) -> list[Equipo]:
        resultado: list[Equipo] = []
        busqueda = (texto_busqueda or "").strip().lower()

        for eq in self.equipos:
            if categoria_id is not None and eq.categoria_id != categoria_id:
                continue

            if prefijo and eq.prefijo.upper() != prefijo.strip().upper():
                continue

            if busqueda:
                campos = (
                    eq.equipo,
                    eq.marca_modelo,
                    eq.serial_imei,
                    eq.codigo_barra,
                    eq.color,
                    eq.observacion,
                )
                if not any(busqueda in (c or "").lower() for c in campos):
                    continue

            if filtro_estado == "CON_CODIGO" and not eq.tiene_codigo:
                continue
            elif filtro_estado == "SIN_CODIGO" and eq.tiene_codigo:
                continue
            elif filtro_estado == "NUEVOS_SIN_CODIGO" and not eq.es_nuevo_codigo:
                continue
            elif filtro_estado == "NUEVOS_PENDIENTES" and (
                eq.es_codigo_base or eq.png_exportado
            ):
                continue
            elif filtro_estado == "EXPORTADOS" and not eq.png_exportado:
                continue
            elif filtro_estado == "PENDIENTES_PNG" and not (
                eq.tiene_codigo and not eq.es_codigo_base and not eq.png_exportado
            ):
                continue
            elif filtro_estado == "INCOMPLETOS" and not eq.registro_incompleto:
                continue

            resultado.append(eq)

        resultado.sort(
            key=lambda e: (
                e.categoria_id,
                e.numero_item if e.numero_item is not None else 999999,
                e.id or 0,
            )
        )
        return resultado

    def obtener_estadisticas(self) -> dict:
        total = len(self.equipos)
        con_codigo = sum(1 for e in self.equipos if e.tiene_codigo)
        sin_codigo = total - con_codigo
        png_exportados = sum(1 for e in self.equipos if e.png_exportado)
        incompletos = sum(1 for e in self.equipos if e.registro_incompleto)

        por_categoria = []
        for cat in self.categorias:
            eqs_cat = [e for e in self.equipos if e.categoria_id == cat["id"]]
            c_cod = sum(1 for e in eqs_cat if e.tiene_codigo)
            por_categoria.append(
                {
                    "id": cat["id"],
                    "nombre": cat["nombre"],
                    "prefijo": cat["prefijo"],
                    "total": len(eqs_cat),
                    "con_codigo": c_cod,
                    "sin_codigo": len(eqs_cat) - c_cod,
                    "png_exportados": sum(1 for e in eqs_cat if e.png_exportado),
                }
            )

        return {
            "total_equipos": total,
            "con_codigo": con_codigo,
            "sin_codigo": sin_codigo,
            "png_exportados": png_exportados,
            "incompletos": incompletos,
            "por_categoria": por_categoria,
        }