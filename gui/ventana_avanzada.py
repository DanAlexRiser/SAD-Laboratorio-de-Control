import os
import pandas as pd
import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QPushButton, 
                             QMessageBox, QHBoxLayout, QComboBox, QFileDialog, QCheckBox)
from PyQt6.QtCore import Qt
from gui.ventana_base import OsciloscopioBase
from core.matematicas import calcular_desfase_exacto, analizar_subamortiguado, analizar_sobreamortiguado


class VentanaAnalizadorCSV(QDialog):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.setWindowTitle("Analizador y Reproductor de Registros CSV")
        self.resize(950, 740)
        
        self.df = None
        self.t = None
        self.ch1_raw = None
        self.ch2_raw = None
        self.ch1 = None
        self.ch2 = None
        self.analisis_ejecutado = False

        layout = QVBoxLayout()
        
        # --- Controles de Carga y Análisis ---
        controles_layout = QHBoxLayout()
        
        self.btn_cargar = QPushButton("📂 Cargar Archivo CSV")
        self.btn_cargar.clicked.connect(self.cargar_csv)
        
        self.combo_analisis = QComboBox()
        self.combo_analisis.addItems([
            "1. Calcular Desfase (Señales AC)",
            "2. Análisis Planta Subamortiguada",
            "3. Análisis Planta Amortiguada (1er Orden)"
        ])
        
        self.btn_analizar = QPushButton("⚡ Ejecutar Análisis Automático")
        self.btn_analizar.clicked.connect(self.ejecutar_analisis)
        self.btn_analizar.setEnabled(False)

        controles_layout.addWidget(self.btn_cargar)
        controles_layout.addWidget(self.combo_analisis)
        controles_layout.addWidget(self.btn_analizar)
        layout.addLayout(controles_layout)

        # --- Controles de Polaridad (Inversión) ---
        inversion_layout = QHBoxLayout()
        inversion_layout.addWidget(QLabel("<b>Polaridad de Señales:</b>"))

        self.check_inv_ch1 = QCheckBox("Invertir CH1 (Entrada)")
        self.check_inv_ch1.setStyleSheet("color: #00FFFF; font-weight: bold;")
        self.check_inv_ch1.setEnabled(False)
        self.check_inv_ch1.toggled.connect(self.aplicar_inversion)

        self.check_inv_ch2 = QCheckBox("Invertir CH2 (Salida)")
        self.check_inv_ch2.setStyleSheet("color: #FF00FF; font-weight: bold;")
        self.check_inv_ch2.setEnabled(False)
        self.check_inv_ch2.toggled.connect(self.aplicar_inversion)

        inversion_layout.addWidget(self.check_inv_ch1)
        inversion_layout.addWidget(self.check_inv_ch2)
        inversion_layout.addStretch()
        layout.addLayout(inversion_layout)

        # --- Controles de Rango de Cálculo (Marcadores de Límite) ---
        rango_layout = QHBoxLayout()
        rango_layout.addWidget(QLabel("<b>Ventana de Cálculo:</b>"))

        self.check_rango_analisis = QCheckBox("Delimitar rango con marcadores")
        self.check_rango_analisis.setStyleSheet("color: #38BDF8; font-weight: bold;")
        self.check_rango_analisis.setEnabled(False)
        self.check_rango_analisis.toggled.connect(self.alternar_rango_analisis)

        self.btn_ajustar_rango = QPushButton("🎯 Ajustar a vista")
        self.btn_ajustar_rango.setToolTip("Ubica los marcadores de inicio y fin dentro del zoom horizontal actual")
        self.btn_ajustar_rango.setEnabled(False)
        self.btn_ajustar_rango.clicked.connect(self.ajustar_rango_a_vista)

        self.lbl_rango = QLabel("Rango completo")
        self.lbl_rango.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: bold; padding-left: 8px;")

        rango_layout.addWidget(self.check_rango_analisis)
        rango_layout.addWidget(self.btn_ajustar_rango)
        rango_layout.addWidget(self.lbl_rango)
        rango_layout.addStretch()
        layout.addLayout(rango_layout)

        # --- Controles de Cursores de Medición Manual ---
        cursores_layout = QHBoxLayout()
        
        self.combo_cursores = QComboBox()
        self.combo_cursores.addItems([
            "Cursores: Apagados", "1 Cursor (Medir Tiempo)", "1 Cursor (Medir Voltaje)",
            "2 Cursores (\u0394T)", "2 Cursores (\u0394V)", "Cruz (1T + 1V)", "Cuadrícula (2T + 2V)"
        ])
        self.combo_cursores.currentIndexChanged.connect(self.cambiar_modo_cursores)
        
        self.lbl_cursores = QLabel("Seleccione un modo de cursor")
        self.lbl_cursores.setStyleSheet("color: #00FF00; font-size: 13px; font-weight: bold; padding-left: 15px;")
        self.lbl_cursores.hide()

        cursores_layout.addWidget(QLabel("<b>Cursores de Medición:</b>"))
        cursores_layout.addWidget(self.combo_cursores)
        cursores_layout.addWidget(self.lbl_cursores)
        cursores_layout.addStretch()
        layout.addLayout(cursores_layout)

        # --- Gráfica ---
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.addLegend()
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.curva_ch1 = self.plot_widget.plot(pen=pg.mkPen('#00FFFF', width=2), name="CH1 (Entrada)")
        self.curva_ch2 = self.plot_widget.plot(pen=pg.mkPen('#FF00FF', width=2), name="CH2 (Salida)")
        
        # Marcadores de límite para el cálculo (capa inferior para no bloquear cursores manuales)
        self.region_analisis = pg.LinearRegionItem(
            values=(0, 1),
            orientation='vertical',
            movable=True,
            swapMode='sort',
            brush=pg.mkBrush(56, 189, 248, 35),
            hoverBrush=pg.mkBrush(56, 189, 248, 55),
            pen=pg.mkPen('#38BDF8', width=2.2, style=Qt.PenStyle.SolidLine),
            hoverPen=pg.mkPen('#FFFFFF', width=2.5)
        )
        self.region_analisis.setZValue(-10)
        pg.InfLineLabel(
            self.region_analisis.lines[0], "Inicio",
            position=0.95, color='#38BDF8', fill=(20, 20, 20, 190)
        )
        pg.InfLineLabel(
            self.region_analisis.lines[1], "Fin",
            position=0.95, color='#38BDF8', fill=(20, 20, 20, 190)
        )
        self.region_analisis.sigRegionChanged.connect(self.actualizar_lbl_rango)
        self.region_analisis.sigRegionChangeFinished.connect(self._al_soltar_rango)

        # Inicialización de los cursores de medición manual (capa superior)
        self.cursor_t1 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFFF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_t2 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFA500', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v1 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v2 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FFFF', width=1.5, style=Qt.PenStyle.DashLine))
        
        for c in (self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2):
            c.setZValue(20)
            c.sigPositionChanged.connect(self.actualizar_text_cursores)
        
        self.todos_los_cursores = [self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2]

        layout.addWidget(self.plot_widget)

        # --- Panel de Resultados ---
        self.lbl_resultados = QLabel("Cargue un archivo CSV para comenzar.")
        self.lbl_resultados.setStyleSheet("font-size: 14px; background-color: #1e1e1e; color: #00FF00; padding: 10px;")
        layout.addWidget(self.lbl_resultados)

        self.setLayout(layout)

    # --- LÓGICA DE INVERSIÓN Y REDIBUJO ---
    def _calcular_senales_activas(self):
        s1 = -1.0 if self.check_inv_ch1.isChecked() else 1.0
        s2 = -1.0 if self.check_inv_ch2.isChecked() else 1.0
        self.ch1 = self.ch1_raw * s1
        self.ch2 = self.ch2_raw * s2

    def _reiniciar_grafica(self, mantener_vista=False):
        vista_previa = self.plot_widget.viewRange() if mantener_vista else None
        self.plot_widget.clear()

        nombre_ch1 = "CH1 (Entrada - Inv.)" if self.check_inv_ch1.isChecked() else "CH1 (Entrada)"
        nombre_ch2 = "CH2 (Salida - Inv.)" if self.check_inv_ch2.isChecked() else "CH2 (Salida)"
        self.curva_ch1 = self.plot_widget.plot(self.t, self.ch1, pen=pg.mkPen('#00FFFF', width=2), name=nombre_ch1)
        self.curva_ch2 = self.plot_widget.plot(self.t, self.ch2, pen=pg.mkPen('#FF00FF', width=2), name=nombre_ch2)

        # Restaurar región de límites si está activa
        if self.check_rango_analisis.isChecked():
            self.plot_widget.addItem(self.region_analisis)

        # Restaurar cursores manuales respetando su posición actual
        if self.combo_cursores.currentIndex() > 0:
            self._restaurar_cursores_medicion()

        if vista_previa is not None:
            self.plot_widget.setXRange(vista_previa[0][0], vista_previa[0][1], padding=0)
            self.plot_widget.setYRange(vista_previa[1][0], vista_previa[1][1], padding=0)

    def _restaurar_cursores_medicion(self):
        idx = self.combo_cursores.currentIndex()
        mapa = {
            1: [self.cursor_t1],
            2: [self.cursor_v1],
            3: [self.cursor_t1, self.cursor_t2],
            4: [self.cursor_v1, self.cursor_v2],
            5: [self.cursor_t1, self.cursor_v1],
            6: [self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2],
        }
        for c in mapa.get(idx, []):
            self.plot_widget.addItem(c)
        self.actualizar_text_cursores()

    def aplicar_inversion(self):
        if self.t is None or self.ch1_raw is None or self.ch2_raw is None:
            return
        self._calcular_senales_activas()
        if self.analisis_ejecutado:
            self.ejecutar_analisis()
        else:
            self._reiniciar_grafica(mantener_vista=True)

    # --- LÓGICA DE MARCADORES DE RANGO DE CÁLCULO ---
    def alternar_rango_analisis(self, activo):
        if self.t is None:
            return

        self.btn_ajustar_rango.setEnabled(activo)

        if activo:
            self.plot_widget.addItem(self.region_analisis)
            self.actualizar_lbl_rango()
        else:
            try:
                self.plot_widget.removeItem(self.region_analisis)
            except Exception:
                pass
            self.lbl_rango.setText(f"Rango completo ({len(self.t):,} pts)")

        if self.analisis_ejecutado:
            self.ejecutar_analisis()

    def ajustar_rango_a_vista(self):
        if self.t is None or not self.check_rango_analisis.isChecked():
            return
        x_min, x_max = self.plot_widget.viewRange()[0]
        x_min = max(float(self.t[0]), x_min)
        x_max = min(float(self.t[-1]), x_max)
        if x_max <= x_min:
            x_min, x_max = float(self.t[0]), float(self.t[-1])

        margen = (x_max - x_min) * 0.05
        self.region_analisis.setRegion((x_min + margen, x_max - margen))
        self.actualizar_lbl_rango()
        if self.analisis_ejecutado:
            self.ejecutar_analisis()

    def actualizar_lbl_rango(self):
        if self.t is None or not self.check_rango_analisis.isChecked():
            return
        t_ini, t_fin = self.region_analisis.getRegion()
        mask = (self.t >= t_ini) & (self.t <= t_fin)
        n_pts = int(np.sum(mask))
        self.lbl_rango.setText(
            f"[{t_ini:.4f} s → {t_fin:.4f} s]  |  \u0394T: {t_fin - t_ini:.4f} s  |  {n_pts:,} pts"
        )

    def _al_soltar_rango(self):
        if self.analisis_ejecutado and self.check_rango_analisis.isChecked():
            self.ejecutar_analisis()

    def _obtener_datos_rango(self):
        if not self.check_rango_analisis.isChecked():
            return self.t, self.ch1, self.ch2, f"Registro completo ({len(self.t):,} pts)"

        t_ini, t_fin = self.region_analisis.getRegion()
        mask = (self.t >= t_ini) & (self.t <= t_fin)
        n_pts = int(np.sum(mask))
        if n_pts < 10:
            return None, None, None, None

        etiqueta = f"Rango [{t_ini:.4f} s → {t_fin:.4f} s] ({n_pts:,} pts)"
        return self.t[mask], self.ch1[mask], self.ch2[mask], etiqueta

    # --- LÓGICA DE CURSORES DE MEDICIÓN MANUAL ---
    def cambiar_modo_cursores(self, index):
        for c in self.todos_los_cursores:
            try: self.plot_widget.removeItem(c)
            except: pass
            
        if index == 0:
            self.lbl_cursores.hide()
            return
            
        self.lbl_cursores.show()
        
        if self.t is not None and len(self.t) > 0:
            x_min, x_max = self.plot_widget.viewRange()[0]
            ct = (x_min + x_max) / 2.0
            mg = (x_max - x_min) * 0.1
        else:
            ct, mg = 0, 1
            
        cfg = {
            1: [(self.cursor_t1, ct)],
            2: [(self.cursor_v1, 0.0)],
            3: [(self.cursor_t1, ct - mg), (self.cursor_t2, ct + mg)],
            4: [(self.cursor_v1, 2.0),     (self.cursor_v2, -2.0)],
            5: [(self.cursor_t1, ct),       (self.cursor_v1, 0.0)],
            6: [(self.cursor_t1, ct - mg),  (self.cursor_t2, ct + mg),
                (self.cursor_v1, 2.0),      (self.cursor_v2, -2.0)],
        }
        
        for cursor, pos in cfg.get(index, []):
            cursor.setPos(pos)
            self.plot_widget.addItem(cursor)
            
        self.actualizar_text_cursores()

    def actualizar_text_cursores(self):
        idx = self.combo_cursores.currentIndex()
        if idx == 1: self.lbl_cursores.setText(f"T: {self.cursor_t1.value():.4f} s")
        elif idx == 2: self.lbl_cursores.setText(f"V: {self.cursor_v1.value():.2f} V")
        elif idx == 3:
            t1, t2 = self.cursor_t1.value(), self.cursor_t2.value()
            dt = abs(t2 - t1)
            freq = f"{1/dt:.1f} Hz" if dt > 0 else "—"
            self.lbl_cursores.setText(f"T1: {t1:.4f}s | T2: {t2:.4f}s | \u0394T: {dt:.4f}s ({freq})")
        elif idx == 4:
            v1, v2 = self.cursor_v1.value(), self.cursor_v2.value()
            self.lbl_cursores.setText(f"V1: {v1:.2f}V | V2: {v2:.2f}V | \u0394V: {abs(v2-v1):.2f}V")
        elif idx == 5:
            self.lbl_cursores.setText(f"T: {self.cursor_t1.value():.4f}s | V: {self.cursor_v1.value():.2f}V")
        elif idx == 6:
            dt = abs(self.cursor_t2.value() - self.cursor_t1.value())
            dv = abs(self.cursor_v2.value() - self.cursor_v1.value())
            freq = f"{1/dt:.1f}Hz" if dt > 0 else "—"
            self.lbl_cursores.setText(f"\u0394T: {dt:.4f}s ({freq})  |  \u0394V: {dv:.2f}V")

    # --- LÓGICA DE ARCHIVOS Y ANÁLISIS ---
    def cargar_csv(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Abrir Grabación", "", "CSV (*.csv)")
        if ruta:
            try:
                self.df = pd.read_csv(ruta)
                self.t = self.df['Tiempo(s)'].values
                self.ch1_raw = self.df['V_CH1'].values
                self.ch2_raw = self.df['V_CH2'].values
                self.analisis_ejecutado = False

                for chk in (self.check_inv_ch1, self.check_inv_ch2, self.check_rango_analisis):
                    chk.blockSignals(True)
                    chk.setChecked(False)
                    chk.setEnabled(True)
                    chk.blockSignals(False)

                self.btn_ajustar_rango.setEnabled(False)

                # Configurar límites iniciales de la región dentro del archivo
                t0, t1 = float(self.t[0]), float(self.t[-1])
                margen = (t1 - t0) * 0.1
                self.region_analisis.setBounds([t0, t1])
                self.region_analisis.setRegion((t0 + margen, t1 - margen))
                self.lbl_rango.setText(f"Rango completo ({len(self.t):,} pts)")

                self._calcular_senales_activas()
                self._reiniciar_grafica(mantener_vista=False)

                self.btn_analizar.setEnabled(True)
                self.lbl_resultados.setText(f"Archivo cargado exitosamente: {os.path.basename(ruta)}")
                self.plot_widget.autoRange()

                if self.combo_cursores.currentIndex() > 0:
                    self.cambiar_modo_cursores(self.combo_cursores.currentIndex())
                    
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo leer el archivo.\n{e}")

    def ejecutar_analisis(self):
        if self.t is None:
            return

        modo = self.combo_analisis.currentIndex()
        self._calcular_senales_activas()
        self._reiniciar_grafica(mantener_vista=True)
        self.analisis_ejecutado = True

        t_calc, ch1_calc, ch2_calc, info_rango = self._obtener_datos_rango()
        if t_calc is None:
            self.lbl_resultados.setText("El rango delimitado contiene muy pocos puntos (< 10). Amplíe los marcadores.")
            return

        if modo == 0: # Desfase
            f, deg = calcular_desfase_exacto(t_calc, ch1_calc, ch2_calc)
            self.lbl_resultados.setText(
                f"► {info_rango}\n"
                f"► Frecuencia Exacta: {f:.4f} Hz\n"
                f"► Desfase: {deg:.2f}°"
            )
            
        elif modo == 1: # Subamortiguado
            res = analizar_subamortiguado(t_calc, ch1_calc, ch2_calc)
            if res:
                texto = (f"► {info_rango}\n"
                         f"► Sobreimpulso (Mp): {res['Mp']:.2f}%\n"
                         f"► Tiempo de subida (tr): {res['tr']:.4f} s\n"
                         f"► Tiempo pico (tp): {res['tp']:.4f} s\n"
                         f"► Tiempo de asentamiento (ts 2%): {res['ts']:.4f} s\n"
                         f"► Factor de amortiguamiento (ζ): {res['zeta']:.4f}\n"
                         f"► Frecuencia natural (ωn): {res['wn']:.4f} rad/s")
                self.lbl_resultados.setText(texto)
                
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['y0'], angle=0, pen='r'))
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['yss'], angle=0, pen='g'))
                self.plot_widget.plot([res['t_step'] + res['tp']], [res['ymax']], pen=None, symbol='o', symbolBrush='y')
                self.plot_widget.plot([res['t_step'] + res['tr']], [res['yss']], pen=None, symbol='x', symbolBrush='c', symbolSize=10)
            else:
                self.lbl_resultados.setText(f"{info_rango}\nNo se detectó una respuesta subamortiguada válida en este segmento.")

        elif modo == 2: # Amortiguado / 1er Orden
            res = analizar_sobreamortiguado(t_calc, ch1_calc, ch2_calc)
            if res:
                texto = (f"► {info_rango}\n"
                         f"► Constante de tiempo (τ): {res['tau']:.4f} s\n"
                         f"► Tiempo de asentamiento (4τ): {res['ts']:.4f} s\n"
                         f"► Ganancia Estática (K): {res['K']:.4f}")
                self.lbl_resultados.setText(texto)
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['y0'], angle=0, pen='r'))
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['yss'], angle=0, pen='g'))
                self.plot_widget.plot([res['t_step'] + res['tau']], [res['y0'] + 0.632*(res['yss']-res['y0'])], pen=None, symbol='x', symbolBrush='y', symbolSize=14)
            else:
                self.lbl_resultados.setText(f"{info_rango}\nNo se detectó un escalón válido en este segmento.")


class OsciloscopioInvestigador(OsciloscopioBase):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SAD - Modo Investigador (Cálculo Avanzado)")
        
        self.ventana_csv = VentanaAnalizadorCSV(main_window=self)
        
        self.btn_abrir_csv = QPushButton("📈 Abrir Analizador de Grabaciones CSV")
        self.btn_abrir_csv.setStyleSheet("background-color: #2b5797; color: white; font-weight: bold; padding: 5px;")
        self.btn_abrir_csv.clicked.connect(self.mostrar_ventana_csv)
        
        self.btn_cerrar_sesion = QPushButton("🔒 Cerrar Sesión Segura")
        self.btn_cerrar_sesion.setStyleSheet("background-color: #8B0000; color: white; font-weight: bold;")
        self.btn_cerrar_sesion.clicked.connect(self.cerrar_sesion_segura)

        self.p_herramientas.addRow(self.btn_abrir_csv)
        self.p_herramientas.addRow(self.btn_cerrar_sesion)

    def mostrar_ventana_csv(self):
        self.ventana_csv.show()
        self.ventana_csv.raise_()
        self.ventana_csv.activateWindow()

    def cerrar_sesion_segura(self):
        archivo_sesion = ".sad_session"
        respuesta = QMessageBox.question(
            self, "Cerrar Sesión", "¿Está seguro que desea cerrar la sesión guardada?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if respuesta == QMessageBox.StandardButton.Yes:
            if os.path.exists(archivo_sesion):
                try: os.remove(archivo_sesion)
                except Exception: pass
            QMessageBox.information(self, "Sesión Cerrada", "La sesión segura ha sido eliminada.")
            self.close()