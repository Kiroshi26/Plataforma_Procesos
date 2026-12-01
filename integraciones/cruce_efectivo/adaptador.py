# -*- coding: utf-8 -*-
"""Adaptador para integrar el motor de Cruce de Efectivo a la plataforma central."""

import inspect
import sys
from pathlib import Path
from typing import Any, Dict, List

from nucleo.contrato_proyecto import ContratoProyecto
from nucleo.resultados import ResultadoEjecucion

PERIODOS_DISPONIBLES = [
    "01_ENE", "02_FEB", "03_MAR", "04_ABR",
    "05_MAY", "06_JUN", "07_JUL", "08_AGO",
    "09_SEP", "10_OCT", "11_NOV", "12_DIC",
]

NEGOCIOS_DISPONIBLES = [
    "Actual",
    "FCP",
    "FIC",
    "ME",
    "Portafolios",
    "Todos",
]


class AdaptadorCruceEfectivo(ContratoProyecto):
    """Conecta Plataforma_Procesos con el motor de Cruce de Efectivo con compatibilidad hacia atrás."""

    def __init__(self, ruta_proyecto: str) -> None:
        self.ruta_base = Path(ruta_proyecto)

    @property
    def ruta_proyecto(self) -> Path:
        """
        Resuelve la ruta efectiva del proyecto, manejando anidaciones de repositorio,
        diferencias de nombrado ('Cruce_Efectivo' vs 'Cruce_Efectivo-main') y versiones anteriores.
        """
        candidatos = [
            self.ruta_base,
            self.ruta_base / "Cruce_Efectivo-main",
            self.ruta_base.parent / "Cruce_Efectivo-main" / "Cruce_Efectivo-main",
            self.ruta_base.parent / "Cruce_Efectivo-main",
            self.ruta_base.parent / "Cruce_Efectivo",
            self.ruta_base.parent / (self.ruta_base.name + "-main"),
        ]

        for cand in candidatos:
            if (cand / "procesos" / "proceso_principal.py").exists() or (cand / "app.py").exists():
                return cand

        return self.ruta_base

    def obtener_metadatos(self) -> Dict[str, Any]:
        return {
            "id": "cruce_efectivo",
            "nombre": "Cruce de Efectivo",
            "descripcion": (
                "Búsqueda y extracción masiva de extractos PDF fiduciarios "
                "y cruce con el maestro de cuentas bancarias."
            ),
            "estado": "INTEGRADO",
        }

    def obtener_campos_configuracion(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "negocio",
                "etiqueta": "Negocio",
                "tipo": "opcion",
                "opciones": NEGOCIOS_DISPONIBLES,
                "requerido": True,
            },
            {
                "id": "criterio",
                "etiqueta": "Criterio de Búsqueda",
                "tipo": "texto",
                "requerido": True,
                "ayuda": "Código o sufijo del negocio/extracto (ej. FID, FND, o código específico).",
            },
            {
                "id": "anio",
                "etiqueta": "Año",
                "tipo": "entero",
                "requerido": True,
            },
            {
                "id": "periodo",
                "etiqueta": "Periodo / Mes",
                "tipo": "opcion",
                "opciones": PERIODOS_DISPONIBLES,
                "requerido": True,
            },
            {
                "id": "archivo_ctasbanc",
                "etiqueta": "Archivo de Cuentas Bancarias",
                "tipo": "archivo_excel",
                "requerido": False,
                "ayuda": "Excel con columnas: CUENTA CONTABLE, DESCRIPCION, NOMBRE ENTIDAD, MONEDA.",
            },
            {
                "id": "carpeta_salida",
                "etiqueta": "Carpeta Local de Salida",
                "tipo": "carpeta",
                "requerido": False,
            },
            {
                "id": "modo_masivo",
                "etiqueta": "Procesamiento Masivo (todos los criterios)",
                "tipo": "booleano",
                "requerido": False,
            },
        ]

    def validar_disponibilidad(self) -> Dict[str, Any]:
        ruta = self.ruta_proyecto
        if not ruta.exists() or not ruta.is_dir():
            return {
                "disponible": False,
                "mensaje": f"No se encontró la carpeta del proyecto Cruce de Efectivo: {ruta}",
            }

        requeridos = [
            ruta / "procesos" / "proceso_principal.py",
            ruta / "procesos" / "extractor_pdf.py",
            ruta / "procesos" / "exportador_excel.py",
            ruta / "procesos" / "lector_carpetas.py",
        ]
        faltantes = [str(p) for p in requeridos if not p.exists()]
        if faltantes:
            return {
                "disponible": False,
                "mensaje": "Faltan componentes del motor: " + ", ".join(faltantes),
            }

        return {
            "disponible": True,
            "mensaje": "Motor de Cruce de Efectivo disponible.",
        }

    def validar_parametros(self, parametros: Dict[str, Any]) -> List[str]:
        errores = []
        # Soporte para modo_masivo (booleano) y modo ("MASIVO" / "INDIVIDUAL")
        modo_masivo = bool(parametros.get("modo_masivo", False)) or str(parametros.get("modo", "")).upper() == "MASIVO"
        criterio = str(parametros.get("criterio", "")).strip()
        anio_texto = str(parametros.get("anio", "")).strip()
        periodo = str(parametros.get("periodo", "")).strip() or str(parametros.get("mes", "")).strip()
        archivo_ctasbanc = str(parametros.get("archivo_ctasbanc", "")).strip()

        if not modo_masivo and not criterio:
            errores.append("Debe ingresar un Criterio de búsqueda (o activar el Modo Masivo).")

        if anio_texto:
            try:
                anio = int(anio_texto)
                if anio < 2000 or anio > 2100:
                    errores.append("El año debe ser un valor válido entre 2000 y 2100.")
            except (ValueError, TypeError):
                errores.append("El año debe ser numérico (ej. 2026).")

        if not periodo:
            errores.append("Seleccione un Periodo / Mes.")

        if archivo_ctasbanc:
            ruta_ctas = Path(archivo_ctasbanc)
            if not ruta_ctas.exists() or not ruta_ctas.is_file():
                errores.append(f"El archivo de cuentas bancarias no existe: {archivo_ctasbanc}")

        return errores

    def ejecutar(
        self,
        parametros: Dict[str, Any],
        reportar_evento,
    ) -> Dict[str, Any]:
        ruta_str = str(self.ruta_proyecto.resolve())
        if ruta_str not in sys.path:
            sys.path.insert(0, ruta_str)

        # Normalización retrocompatible de parámetros
        criterio = str(parametros.get("criterio", "")).strip()
        anio = str(parametros.get("anio", "2026")).strip()
        periodo = str(parametros.get("periodo", "")).strip() or str(parametros.get("mes", "01_ENE")).strip()
        archivo_ctasbanc = str(parametros.get("archivo_ctasbanc", "")).strip() or None
        carpeta_salida = str(parametros.get("carpeta_salida", "")).strip() or None
        modo_masivo = bool(parametros.get("modo_masivo", False)) or str(parametros.get("modo", "")).upper() == "MASIVO"
        negocio = str(parametros.get("negocio", "Actual")).strip()

        negocios_base = ["Actual", "FCP", "FIC", "ME", "Portafolios"]
        negocios_a_procesar = negocios_base if negocio == "Todos" else [negocio]

        try:
            reportar_evento("INICIO", "Inicializando motor de Cruce de Efectivo...", 5)
            archivos_generados = []

            if modo_masivo:
                from procesos.proceso_masivo import ejecutar_masivo

                reportar_evento("BUSQUEDA", f"Iniciando escaneo masivo para el periodo {periodo}...", 10)
                sig_masivo = inspect.signature(ejecutar_masivo)

                for idx, neg in enumerate(negocios_a_procesar, start=1):
                    pct = int(10 + (idx / len(negocios_a_procesar)) * 80)
                    reportar_evento("PROCESO", f"Procesando negocio {neg} ({idx}/{len(negocios_a_procesar)})...", pct)

                    kwargs = {
                        "anio": anio,
                        "periodo": periodo,
                        "archivo_ctasbanc": archivo_ctasbanc,
                        "reportar_evento": reportar_evento,
                    }
                    if "negocio" in sig_masivo.parameters:
                        kwargs["negocio"] = neg
                    if "carpeta_salida" in sig_masivo.parameters:
                        kwargs["carpeta_salida"] = carpeta_salida

                    archivos = ejecutar_masivo(**kwargs)
                    if archivos:
                        if isinstance(archivos, list):
                            archivos_generados.extend([str(a) for a in archivos])
                        else:
                            archivos_generados.append(str(archivos))

                mensaje = f"Proceso masivo finalizado. Generados {len(archivos_generados)} archivos."

            else:
                from procesos.proceso_principal import ejecutar as ejecutar_cruce
                sig_cruce = inspect.signature(ejecutar_cruce)

                for idx, neg in enumerate(negocios_a_procesar, start=1):
                    pct = int(15 + (idx / len(negocios_a_procesar)) * 75)
                    reportar_evento("PROCESO", f"Procesando negocio {neg} para criterio '{criterio}'...", pct)

                    kwargs = {
                        "criterio": criterio,
                        "anio": anio,
                        "periodo": periodo,
                        "archivo_ctasbanc": archivo_ctasbanc,
                        "reportar_evento": reportar_evento,
                    }
                    if "negocio" in sig_cruce.parameters:
                        kwargs["negocio"] = neg
                    if "carpeta_salida" in sig_cruce.parameters:
                        kwargs["carpeta_salida"] = carpeta_salida

                    archivo = ejecutar_cruce(**kwargs)
                    if archivo:
                        archivos_generados.append(str(archivo))

                mensaje = f"Cruce de Efectivo generado exitosamente para '{criterio}'."

            carpeta_final = ""
            if archivos_generados:
                primer_archivo = Path(archivos_generados[0])
                carpeta_final = (
                    str(primer_archivo.parent.parent)
                    if negocio == "Todos"
                    else str(primer_archivo.parent)
                )
            elif carpeta_salida:
                carpeta_final = carpeta_salida

            return ResultadoEjecucion(
                exitoso=bool(archivos_generados),
                estado="FINALIZADO" if archivos_generados else "SIN_RESULTADOS",
                mensaje=mensaje,
                archivos_generados=archivos_generados,
                carpeta_salida=carpeta_final,
                metricas={
                    "criterio": "MASIVO" if modo_masivo else criterio,
                    "negocio": negocio,
                    "periodo": f"{anio} - {periodo}",
                    "total_archivos": len(archivos_generados),
                    "archivo_principal": Path(archivos_generados[0]).name if archivos_generados else "Ninguno",
                },
            ).como_diccionario()

        except Exception as error:
            reportar_evento("ERROR", str(error), 100)
            return ResultadoEjecucion(
                exitoso=False,
                estado="ERROR",
                mensaje=f"Error en Cruce de Efectivo: {error}",
                errores=[str(error)],
            ).como_diccionario()
