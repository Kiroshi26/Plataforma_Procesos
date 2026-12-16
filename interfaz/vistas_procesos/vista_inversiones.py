# -*- coding: utf-8 -*-
"""Vista de Inversiones para Plataforma de Procesos.

Reconoce F351 .xls/.xlsx/.xlsm y valida su periodo antes de ejecutar.
"""
import re
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from interfaz.estilos import COLORES, FUENTE
from interfaz.vistas_procesos.vista_base import (
    BadgePill, TarjetaSeccion, abrir_archivo_o_carpeta,
)

MESES = [
    '01_ENE', '02_FEB', '03_MAR', '04_ABR', '05_MAY', '06_JUN',
    '07_JUL', '08_AGO', '09_SEP', '10_OCT', '11_NOV', '12_DIC',
]
EXTENSIONES_F351 = {'.xls', '.xlsx', '.xlsm'}


class VistaInversiones(ctk.CTkFrame):
    """Interfaz de conciliacion entre Nacional, F351 y Base Negocios."""

    def __init__(self, parent, modulo, on_ejecutar, on_consola):
        super().__init__(parent, fg_color='transparent')
        self.modulo = modulo
        self.on_ejecutar = on_ejecutar
        self.on_consola = on_consola
        hoy = datetime.now()
        self.var_anio = ctk.StringVar(value=str(hoy.year))
        self.var_mes = ctk.StringVar(value=MESES[hoy.month - 1])
        self.var_usuario = ctk.StringVar()
        self.var_clave = ctk.StringVar()
        self.var_mostrar_clave = ctk.BooleanVar(value=False)
        self.var_modo = ctk.StringVar(value='produccion')
        self.resultado_actual = None
        self.ruta_f351_validada = None
        self._construir_ui()
        self.var_anio.trace_add('write', lambda *_: self._verificar_insumos())
        self._verificar_insumos()

    def _construir_ui(self):
        cabecera = ctk.CTkFrame(self, fg_color='transparent')
        cabecera.pack(fill='x', padx=28, pady=(24, 12))
        fila_top = ctk.CTkFrame(cabecera, fg_color='transparent')
        fila_top.pack(fill='x')
        ctk.CTkLabel(
            fila_top, text='📊', width=54, height=54, corner_radius=12,
            fg_color=COLORES['fondo_modulo'], font=(FUENTE, 26),
        ).pack(side='left', padx=(0, 16))
        titulos = ctk.CTkFrame(fila_top, fg_color='transparent')
        titulos.pack(side='left', fill='both', expand=True)
        ctk.CTkLabel(
            titulos, text='Inversiones Fiduciarias', text_color=COLORES['texto'],
            font=(FUENTE, 24, 'bold'),
        ).pack(anchor='w')
        ctk.CTkLabel(
            titulos,
            text='Conciliación entre base de datos Óptima (Nacional), Formato 351 y Base de Negocios.',
            text_color=COLORES['texto_secundario'], font=(FUENTE, 13),
        ).pack(anchor='w', pady=(2, 0))
        BadgePill(fila_top, 'CONCILIACIÓN FIDUCIARIA', 'azul').pack(side='right', padx=6)

        card_param = TarjetaSeccion(
            self, '1. Parámetros y Credenciales',
            'Periodo contable y acceso a base de datos Óptima (DSN NACIONALET01).',
        )
        fila_p = ctk.CTkFrame(card_param.cuerpo, fg_color='transparent')
        fila_p.pack(fill='x', pady=4)
        ctk.CTkLabel(fila_p, text='Año:', text_color=COLORES['texto'],
                     font=(FUENTE, 13, 'bold')).pack(side='left', padx=(0, 8))
        self.entry_anio = ctk.CTkEntry(
            fila_p, textvariable=self.var_anio, width=90,
            fg_color=COLORES['panel_suave'], text_color=COLORES['texto'],
        )
        self.entry_anio.pack(side='left', padx=(0, 16))
        ctk.CTkLabel(fila_p, text='Período / Carpeta:', text_color=COLORES['texto'],
                     font=(FUENTE, 13, 'bold')).pack(side='left', padx=(0, 8))
        self.combo_mes = ctk.CTkComboBox(
            fila_p, values=MESES, variable=self.var_mes, state='readonly',
            width=135, fg_color=COLORES['panel_suave'],
            text_color=COLORES['texto'], button_color='#FFD21A',
            button_hover_color='#E8BD00',
            command=lambda _: self._verificar_insumos(),
        )
        self.combo_mes.pack(side='left', padx=(0, 16))
        ctk.CTkLabel(fila_p, text='Usuario Nacional:', text_color=COLORES['texto'],
                     font=(FUENTE, 13, 'bold')).pack(side='left', padx=(0, 8))
        self.entry_usuario = ctk.CTkEntry(
            fila_p, textvariable=self.var_usuario, width=130,
            placeholder_text='USR_FIDU', fg_color=COLORES['panel_suave'],
            text_color=COLORES['texto'],
        )
        self.entry_usuario.pack(side='left', padx=(0, 16))
        ctk.CTkLabel(fila_p, text='Contraseña:', text_color=COLORES['texto'],
                     font=(FUENTE, 13, 'bold')).pack(side='left', padx=(0, 8))
        self.entry_clave = ctk.CTkEntry(
            fila_p, textvariable=self.var_clave, show='*', width=130,
            fg_color=COLORES['panel_suave'], text_color=COLORES['texto'],
        )
        self.entry_clave.pack(side='left', padx=(0, 8))
        self.btn_ver_clave = ctk.CTkButton(
            fila_p, text='👁', width=32, height=30,
            command=self._toggle_ver_clave, fg_color=COLORES['panel_suave'],
            text_color=COLORES['texto'], hover_color=COLORES['borde'],
        )
        self.btn_ver_clave.pack(side='left')

        card_insumos = TarjetaSeccion(
            self, '2. Verificación de Insumos Fiduciarios',
            'Archivos requeridos en la carpeta insumos del motor.',
        )
        self.frame_insumos_status = ctk.CTkFrame(card_insumos.cuerpo, fg_color='transparent')
        self.frame_insumos_status.pack(fill='x', pady=4)

        card_accion = TarjetaSeccion(
            self, '3. Ejecución del Proceso',
            'Consulta los saldos, genera las subcuentas y concilia contra Formato 351.',
        )
        fila_btn = ctk.CTkFrame(card_accion.cuerpo, fg_color='transparent')
        fila_btn.pack(fill='x', pady=4)
        self.btn_ejecutar = ctk.CTkButton(
            fila_btn, text='▶  Ejecutar Conciliación de Inversiones',
            command=self._iniciar_ejecucion, fg_color=COLORES['primario'],
            text_color=COLORES['texto_boton'], hover_color=COLORES['primario_hover'],
            font=(FUENTE, 14, 'bold'), height=40,
        )
        self.btn_ejecutar.pack(side='left', padx=(0, 12))
        self.btn_abrir_resultado = ctk.CTkButton(
            fila_btn, text='📊  Abrir Saldos_Inversiones.xlsx',
            command=self._abrir_informe, state='disabled',
            fg_color=COLORES['panel_suave'], text_color=COLORES['texto'],
            hover_color=COLORES['borde'], font=(FUENTE, 13, 'bold'), height=40,
        )
        self.btn_abrir_resultado.pack(side='left')
        self.progreso = ctk.CTkProgressBar(
            card_accion.cuerpo, mode='determinate',
            progress_color=COLORES['verde'], height=10,
        )
        self.progreso.set(0)
        self.progreso.pack(fill='x', pady=(14, 6))
        self.lbl_estado = ctk.CTkLabel(
            card_accion.cuerpo, text='Listo para conectar con Óptima.',
            text_color=COLORES['texto_secundario'], font=(FUENTE, 12),
        )
        self.lbl_estado.pack(anchor='w')
        self.card_kpis = TarjetaSeccion(
            self, '4. Resultados Financieros y Conciliación',
            'Métricas y resumen de descuadres detectados.',
        )
        self.card_kpis.pack_forget()

    def _toggle_ver_clave(self):
        mostrar = not self.var_mostrar_clave.get()
        self.var_mostrar_clave.set(mostrar)
        self.entry_clave.configure(show='' if mostrar else '*')

    @staticmethod
    def _periodo_archivo_f351(ruta):
        fechas = re.findall(r'(?<!\d)(\d{8})(?!\d)', Path(ruta).stem)
        if len(fechas) != 1:
            return None
        try:
            return datetime.strptime(fechas[0], '%Y%m%d').strftime('%Y-%m')
        except ValueError:
            return None

    def _periodo_seleccionado(self):
        anio_texto = self.var_anio.get().strip()
        mes_texto = self.var_mes.get().strip()
        if not re.fullmatch(r'\d{4}', anio_texto) or not 2020 <= int(anio_texto) <= 2035:
            raise ValueError('Introduce un año válido entre 2020 y 2035.')
        if mes_texto not in MESES:
            raise ValueError('Selecciona un mes válido.')
        return f'{anio_texto}-{int(mes_texto[:2]):02d}'

    def _verificar_insumos(self):
        for widget in self.frame_insumos_status.winfo_children():
            widget.destroy()
        ruta_insumos = Path(self.modulo.ruta_proyecto) / 'insumos'
        base_neg = ruta_insumos / 'BASE_NEGOCIOS_FIDUCIARIOS.xlsx'
        f351_encontrado = sorted(
            (archivo for archivo in ruta_insumos.glob('Formato351_Fiduciaria*')
             if archivo.is_file() and archivo.suffix.lower() in EXTENSIONES_F351),
            key=lambda archivo: archivo.name,
        )
        try:
            periodo = self._periodo_seleccionado()
        except ValueError:
            periodo = None
        coincidentes = [p for p in f351_encontrado
                        if self._periodo_archivo_f351(p) == periodo] if periodo else []
        self.ruta_f351_validada = coincidentes[0] if len(coincidentes) == 1 else None
        fila = ctk.CTkFrame(self.frame_insumos_status, fg_color='transparent')
        fila.pack(fill='x')
        tiene_bn = base_neg.is_file()
        BadgePill(
            fila,
            '✓ BASE NEGOCIOS FIDUCIARIOS' if tiene_bn else '✗ Falta BASE_NEGOCIOS_FIDUCIARIOS.xlsx',
            'verde' if tiene_bn else 'rojo',
        ).pack(side='left', padx=4)
        if not f351_encontrado:
            txt_f351 = '✗ Falta Formato 351 (.xls, .xlsx o .xlsm)'
        elif periodo is None:
            txt_f351 = '✗ Selecciona año y mes válidos'
        elif len(coincidentes) > 1:
            txt_f351 = f'✗ Hay varios F351 del período {periodo}; deja uno solo'
        elif not coincidentes:
            disponibles = ', '.join(sorted({self._periodo_archivo_f351(p) or 'sin fecha'
                                           for p in f351_encontrado}))
            txt_f351 = f'✗ No hay F351 para {periodo} (disponibles: {disponibles})'
        else:
            txt_f351 = f'✓ FORMATO 351 ({coincidentes[0].name})'
        BadgePill(fila, txt_f351,
                  'verde' if self.ruta_f351_validada else 'rojo').pack(side='left', padx=4)
        ctk.CTkButton(
            fila, text='Abrir Carpeta Insumos',
            command=lambda: abrir_archivo_o_carpeta(str(ruta_insumos)),
            fg_color=COLORES['panel_suave'], text_color=COLORES['texto'],
            hover_color=COLORES['borde'], font=(FUENTE, 11), height=24,
        ).pack(side='right')

    def recoger_parametros(self):
        return {
            'periodo': self._periodo_seleccionado(),
            'usuario_nacional': self.var_usuario.get().strip(),
            'clave': self.var_clave.get(),
            'publicar_corporativo': False,
        }

    def _iniciar_ejecucion(self):
        try:
            parametros = self.recoger_parametros()
        except ValueError as error:
            messagebox.showwarning('Período incorrecto', str(error))
            return
        self._verificar_insumos()
        if self.ruta_f351_validada is None:
            messagebox.showwarning(
                'F351 del período incorrecto',
                f'No hay un único Formato 351 para {parametros["periodo"]}. '
                'Selecciona el archivo correcto antes de ejecutar.',
            )
            return
        errores = self.modulo.validar_parametros(parametros)
        if errores:
            messagebox.showwarning('Parámetros requeridos', '\n'.join(f'• {e}' for e in errores))
            return
        self.btn_ejecutar.configure(state='disabled')
        self.btn_abrir_resultado.configure(state='disabled')
        self.progreso.set(0)
        self.lbl_estado.configure(text='Conectando con base de datos Óptima...')
        self.on_ejecutar(parametros, self._actualizar_progreso, self._finalizar)

    def _actualizar_progreso(self, estado, mensaje, porcentaje):
        self.progreso.set(porcentaje / 100.0)
        self.lbl_estado.configure(text=f'[{estado}] {mensaje}')

    def _finalizar(self, resultado):
        self.resultado_actual = resultado
        self.btn_ejecutar.configure(state='normal')
        archivos = resultado.get('archivos_generados', [])
        if archivos:
            self.btn_abrir_resultado.configure(state='normal')
            self.progreso.set(1.0)
            self.lbl_estado.configure(text='¡Conciliación completada exitosamente!')
            self._mostrar_kpis_financieros(resultado)
        else:
            self.lbl_estado.configure(text=resultado.get('mensaje', 'Proceso finalizado.'))

    def _mostrar_kpis_financieros(self, resultado):
        self.card_kpis.pack(fill='x', padx=28, pady=8)
        for widget in self.card_kpis.cuerpo.winfo_children():
            widget.destroy()
        metricas = resultado.get('metricas', {}) or {}
        saldo_contable = float(metricas.get('total_saldo_contable', 0.0) or 0.0)
        saldo_f351 = float(metricas.get('total_saldo_f351', 0.0) or 0.0)
        diferencias = float(metricas.get('total_diferencias', 0.0) or 0.0)
        partidas_dif = int(metricas.get('registros_con_diferencia', 0) or 0)
        fila = ctk.CTkFrame(self.card_kpis.cuerpo, fg_color='transparent')
        fila.pack(fill='x', pady=6)
        for columna in range(4):
            fila.grid_columnconfigure(columna, weight=1)
        tarjetas = [
            ('Total Saldo Contable', f'${saldo_contable:,.2f}', COLORES['texto']),
            ('Total Saldo Formato 351', f'${saldo_f351:,.2f}', COLORES['texto']),
            ('Diferencia Neta', f'${diferencias:,.2f}',
             COLORES['verde'] if abs(diferencias) < 0.01 else COLORES['rojo']),
            ('Partidas con Descuadre', str(partidas_dif),
             COLORES['verde'] if abs(diferencias) < 0.01 else COLORES['rojo']),
        ]
        for i, (titulo, valor, color) in enumerate(tarjetas):
            tarjeta = ctk.CTkFrame(fila, fg_color=COLORES['panel_suave'],
                                   corner_radius=8, padx=14, pady=10)
            tarjeta.grid(row=0, column=i, sticky='nsew', padx=4)
            ctk.CTkLabel(tarjeta, text=titulo, text_color=COLORES['texto_secundario'],
                         font=(FUENTE, 11)).pack(anchor='w')
            ctk.CTkLabel(tarjeta, text=valor, text_color=color,
                         font=(FUENTE, 16, 'bold')).pack(anchor='w')

    def _abrir_informe(self):
        if self.resultado_actual and self.resultado_actual.get('archivos_generados'):
            abrir_archivo_o_carpeta(self.resultado_actual['archivos_generados'][0])
