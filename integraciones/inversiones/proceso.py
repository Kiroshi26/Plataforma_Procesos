# -*- coding: utf-8 -*-
"""Puente de Plataforma de Procesos al motor de Inversiones."""
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class ErrorModuloInversiones(Exception):
    """Error funcional o de integracion del modulo Inversiones."""


@dataclass
class ResultadoModuloInversiones:
    exitoso: bool
    periodo: str
    archivo_saldos: Path
    cantidad_saldos: int
    cantidad_subcuentas: int
    cantidad_baseneg: int
    total_saldo_contable: float
    total_saldo_f351: float
    total_diferencias: float
    registros_con_diferencia: int


def validar_periodo_f351(ruta_f351, anio, mes):
    """Valida la fecha AAAAMMDD del nombre del F351 contra el corte solicitado.

    Falla de manera segura si el nombre no permite determinar el periodo.
    """
    nombre = Path(ruta_f351).name
    fechas = re.findall(r"(?<!\d)(\d{8})(?!\d)", nombre)
    if len(fechas) != 1:
        raise ErrorModuloInversiones(
            "No se pudo identificar una fecha unica AAAAMMDD en el nombre "
            f"del F351: {nombre}. Renombra o selecciona el archivo correcto."
        )
    try:
        fecha = datetime.strptime(fechas[0], "%Y%m%d")
    except ValueError as error:
        raise ErrorModuloInversiones(
            f"La fecha {fechas[0]} del archivo F351 no es valida."
        ) from error

    esperado = f"{int(anio):04d}-{int(mes):02d}"
    detectado = f"{fecha.year:04d}-{fecha.month:02d}"
    if esperado != detectado:
        raise ErrorModuloInversiones(
            f"PERIODO INCORRECTO: seleccionaste {esperado}, pero el F351 "
            f"'{nombre}' corresponde a {detectado}. Carga el F351 de {esperado}."
        )
    return fecha


def ejecutar(
    anio,
    mes,
    usuario,
    clave,
    ruta_proyecto,
    reportar_evento=None,
    saldos_override=None,
):
    raiz = Path(ruta_proyecto).resolve()
    carpeta_src = raiz / "src"
    ruta_config = raiz / "config.yaml"
    if not raiz.is_dir():
        raise ErrorModuloInversiones(f"No existe el proyecto de Inversiones: {raiz}")
    if not carpeta_src.is_dir():
        raise ErrorModuloInversiones(f"No existe la carpeta src: {carpeta_src}")
    if not ruta_config.is_file():
        raise ErrorModuloInversiones(f"No existe config.yaml: {ruta_config}")

    if str(raiz) not in sys.path:
        sys.path.insert(0, str(raiz))
    try:
        from src.configuracion import cargar_configuracion, validar_carpetas
        from src.insumos import cargar_insumos
        from src.parametros import crear_parametros
        from src.proceso_inversiones import ejecutar_proceso_inversiones
    except ImportError as error:
        raise ErrorModuloInversiones(
            f"No fue posible importar el motor de Inversiones desde {raiz}: {error}"
        ) from error

    def evento(estado, mensaje, porcentaje):
        if reportar_evento:
            reportar_evento(estado, mensaje, porcentaje)

    evento("CONFIGURACION", "Cargando configuracion de Inversiones.", 10)
    configuracion = cargar_configuracion(str(ruta_config))
    # Resolver rutas relativas respecto al proyecto de Inversiones, no a la
    # carpeta desde la que se inicio la Plataforma de Procesos.
    rutas_cfg = configuracion.setdefault("rutas", {})
    rutas_cfg["proyecto"] = str(raiz)
    for clave_ruta in ("insumos", "salidas", "logs"):
        ruta = Path(rutas_cfg.get(clave_ruta, clave_ruta))
        if not ruta.is_absolute():
            ruta = raiz / ruta
        rutas_cfg[clave_ruta] = str(ruta.resolve())
    validar_carpetas(configuracion)
    parametros = crear_parametros(anio=int(anio), mes=int(mes))

    evento("INSUMOS", "Leyendo BASE NEGOCIOS y Formato 351.", 25)
    insumos = cargar_insumos(configuracion)
    if not hasattr(insumos, "ruta_f351"):
        raise ErrorModuloInversiones(
            "El motor de Inversiones no expone insumos.ruta_f351. "
            "Actualiza src/insumos.py antes de ejecutar desde la plataforma."
        )

    evento("VALIDACION", "Validando el periodo del Formato 351.", 35)
    validar_periodo_f351(insumos.ruta_f351, parametros.anio, parametros.mes)
    evento("VALIDADO", f"F351 corresponde al periodo {parametros.periodo}.", 40)

    evento("PROCESO", "Consultando Optima y ejecutando conciliacion.", 55)
    resultado = ejecutar_proceso_inversiones(
        configuracion=configuracion,
        parametros=parametros,
        insumos=insumos,
        usuario=usuario,
        clave=clave,
        saldos_nacional_override=saldos_override,
    )
    archivo = Path(resultado.ruta_archivo)
    if not archivo.is_file():
        raise ErrorModuloInversiones(f"No se genero el reporte esperado: {archivo}")
    evento("FINALIZADO", "Conciliacion de Inversiones completada.", 100)
    return ResultadoModuloInversiones(
        exitoso=True,
        periodo=parametros.periodo,
        archivo_saldos=archivo,
        cantidad_saldos=resultado.cantidad_saldos,
        cantidad_subcuentas=resultado.cantidad_subcuentas,
        cantidad_baseneg=resultado.cantidad_baseneg,
        total_saldo_contable=resultado.total_saldo_contable,
        total_saldo_f351=resultado.total_saldo_f351,
        total_diferencias=resultado.total_diferencias,
        registros_con_diferencia=resultado.registros_con_diferencia,
    )
