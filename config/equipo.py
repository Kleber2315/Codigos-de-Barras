from dataclasses import dataclass
from typing import Optional
from modelos.equipo import Equipo

__all__ = ["Equipo"]
from config.configuracion import (
    COLOR_VERDE,
    COLOR_NARANJA,
    COLOR_MORADO,
)


@dataclass
class Equipo:
    id: Optional[int] = None
    categoria_id: int = 0
    categoria_nombre: str = ""
    prefijo: str = ""
    hoja_origen: str = ""
    fila_excel: Optional[int] = None
    numero_item: Optional[int] = None
    equipo: str = ""
    marca_modelo: str = ""
    color: str = ""
    tipo_material: str = ""
    procesador: str = ""
    serial_imei: str = ""
    codigo_barra: str = ""
    observacion: str = ""
    png_exportado: bool = False
    ruta_png: str = ""
    registro_incompleto: bool = False
    es_nuevo_codigo: bool = False

    @property
    def tiene_codigo(self) -> bool:
        return bool(self.codigo_barra and self.codigo_barra.strip())

    @property
    def estado_accion(self) -> tuple[str, str, str]:
        if self.tiene_codigo:
            etiqueta = "Volver a exportar PNG" if self.png_exportado else "Exportar PNG"
            return (etiqueta, COLOR_VERDE, "CON_CODIGO_VERDE")
        return ("Añadir código y exportar", COLOR_MORADO, "SIN_CODIGO")

    @property
    def etiqueta_boton_secundario(self) -> tuple[str, str]:
        return ("Añadir código", COLOR_NARANJA)

    def evaluar_completitud(self) -> bool:
        self.registro_incompleto = not bool(self.equipo and self.equipo.strip())
        return not self.registro_incompleto