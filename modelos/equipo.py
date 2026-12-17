from dataclasses import dataclass
from typing import Optional
from config.configuracion import (
    COLOR_AZUL,
    COLOR_MORADO,
    COLOR_NARANJA,
    COLOR_VERDE,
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
    es_codigo_base: bool = False
    fecha_registro: str = ""

    @property
    def tiene_codigo(self) -> bool:
        return bool(self.codigo_barra and self.codigo_barra.strip())

    @property
    def estado_accion(self) -> tuple[str, str, str]:
        if not self.tiene_codigo:
            return ("Añadir código y exportar", COLOR_MORADO, "SIN_CODIGO")

        if self.png_exportado or self.es_codigo_base:
            return ("Volver a exportar", COLOR_VERDE, "CON_CODIGO_VERDE")

        return ("Exportar a PNG", COLOR_AZUL, "PENDIENTE_PNG")

    @property
    def etiqueta_boton_secundario(self) -> tuple[str, str]:
        return ("Añadir código", COLOR_NARANJA)

    def evaluar_completitud(self) -> bool:
        self.registro_incompleto = not bool(self.equipo and self.equipo.strip())
        return not self.registro_incompleto