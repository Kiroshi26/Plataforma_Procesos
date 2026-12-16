# -*- coding: utf-8 -*-
"""Adaptador de Inversiones para Plataforma de Procesos."""
from pathlib import Path
from nucleo.contrato_proyecto import ContratoProyecto
from nucleo.resultados import ResultadoEjecucion
from nucleo.seguridad_salidas import bloquear_publicacion_corporativa


class AdaptadorInversiones(ContratoProyecto):
    def __init__(self, ruta_proyecto):
        self.ruta_proyecto = Path(ruta_proyecto)

    def obtener_metadatos(self):
        return {
            "id": "inversiones",
            "nombre": "Inversiones",
            "descripcion": "Conciliacion de inversiones fiduciarias entre Nacional y F351.",
            "estado": "INTEGRADO",
        }

    def obtener_campos_configuracion(self):
        return [
            {"id": "periodo", "etiqueta": "Periodo (AAAA-MM)", "tipo": "periodo", "requerido": True},
            {"id": "usuario_nacional", "etiqueta": "Usuario Nacional (Optima)", "tipo": "texto", "requerido": True, "sensible": True},
            {"id": "clave", "etiqueta": "Contrasena Nacional", "tipo": "password", "requerido": True, "sensible": True},
            {"id": "publicar_corporativo", "etiqueta": "Publicar corporativamente", "tipo": "booleano", "requerido": False, "bloqueado": True},
        ]

    def validar_disponibilidad(self):
        if not self.ruta_proyecto.is_dir():
            return {"disponible": False, "mensaje": f"No existe el proyecto: {self.ruta_proyecto}"}
        requeridos = [
            self.ruta_proyecto / "config.yaml",
            self.ruta_proyecto / "src" / "configuracion.py",
            self.ruta_proyecto / "src" / "insumos.py",
            self.ruta_proyecto / "src" / "proceso_inversiones.py",
            self.ruta_proyecto / "src" / "parametros.py",
            self.ruta_proyecto / "mejorar_reporte_inversiones.py",
        ]
        faltantes = [str(p) for p in requeridos if not p.is_file()]
        if faltantes:
            return {"disponible": False, "mensaje": "Faltan componentes: " + "; ".join(faltantes)}
        return {"disponible": True, "mensaje": "Motor de Inversiones disponible."}

    def validar_parametros(self, parametros):
        errores = []
        periodo = str(parametros.get("periodo", "")).strip()
        usuario = str(parametros.get("usuario_nacional", "")).strip()
        clave = str(parametros.get("clave", ""))
        try:
            anio_texto, mes_texto = periodo.split("-")
            anio, mes = int(anio_texto), int(mes_texto)
            if len(anio_texto) != 4 or len(mes_texto) != 2 or not 2020 <= anio <= 2035 or not 1 <= mes <= 12:
                raise ValueError
        except (ValueError, TypeError):
            errores.append("El periodo debe tener formato AAAA-MM y contener un mes valido.")
        if not usuario:
            errores.append("Ingrese el Usuario Nacional.")
        if not clave:
            errores.append("Ingrese la Contrasena Nacional.")
        try:
            bloquear_publicacion_corporativa(bool(parametros.get("publicar_corporativo", False)))
        except Exception as error:
            errores.append(str(error))
        return errores

    def ejecutar(self, parametros, reportar_evento):
        try:
            errores = self.validar_parametros(parametros)
            if errores:
                raise ValueError("; ".join(errores))
            from integraciones.inversiones.proceso import ejecutar as ejecutar_inversiones
            anio_texto, mes_texto = str(parametros["periodo"]).strip().split("-")
            reportar_evento("INICIO", "Preparando ejecucion de Inversiones.", 5)
            resultado = ejecutar_inversiones(
                anio=int(anio_texto),
                mes=int(mes_texto),
                usuario=str(parametros.get("usuario_nacional", "")).strip().upper(),
                clave=str(parametros.get("clave", "")),
                ruta_proyecto=str(self.ruta_proyecto),
                reportar_evento=reportar_evento,
            )
            return ResultadoEjecucion(
                exitoso=resultado.exitoso,
                estado="FINALIZADO",
                mensaje="Proceso de Inversiones ejecutado correctamente.",
                archivos_generados=[str(resultado.archivo_saldos)],
                carpeta_salida=str(Path(resultado.archivo_saldos).parent),
                metricas={
                    "periodo": resultado.periodo,
                    "cantidad_saldos": resultado.cantidad_saldos,
                    "cantidad_subcuentas": resultado.cantidad_subcuentas,
                    "cantidad_baseneg": resultado.cantidad_baseneg,
                    "total_saldo_contable": resultado.total_saldo_contable,
                    "total_saldo_f351": resultado.total_saldo_f351,
                    "total_diferencias": resultado.total_diferencias,
                    "registros_con_diferencia": resultado.registros_con_diferencia,
                },
            ).como_diccionario()
        except Exception as error:
            reportar_evento("ERROR", str(error), 100)
            return ResultadoEjecucion(
                exitoso=False,
                estado="ERROR",
                mensaje=str(error),
                errores=[str(error)],
            ).como_diccionario()
