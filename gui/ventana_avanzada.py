import os
import pandas as pd
import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QPushButton, 
                             QMessageBox, QHBoxLayout, QComboBox, QFileDialog)
from PyQt6.QtCore import Qt
from gui.ventana_base import OsciloscopioBase
from core.matematicas import calcular_desfase_exacto, analizar_subamortiguado, analizar_sobreamortiguado

class VentanaAnalizadorCSV(QDialog):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.setWindowTitle("Analizador y Reproductor de Registros CSV")
        self.resize(900, 700)
        
        self.df = None
        self.t = None
        self.ch1 = None
        self.ch2 = None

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

        # --- Controles de Cursores (NUEVO) ---
        cursores_layout = QHBoxLayout()
        
        self.combo_cursores = QComboBox()
        self.combo_cursores.addItems([
            "Cursores: Apagados", "1 Cursor (Medir Tiempo)", "1 Cursor (Medir Voltaje)",
            "2 Cursores (\u0394T)", "2 Cursores (\u0394V)", "Cruz (1T + 1V)", "Cuadrícula (2T + 2V)"
        ])
        self.combo_cursores.currentIndexChanged.connect(self.cambiar_modo_cursores)
        
        self.lbl_cursores = QLabel("Seleccione un modo de cursor")
        self.lbl_cursores.setStyleSheet("color: #00FF00; font-size: 14px; font-weight: bold; padding-left: 15px;")
        self.lbl_cursores.hide()

        cursores_layout.addWidget(QLabel("<b>Herramientas Manuales:</b>"))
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
        
        # Inicialización de los cursores
        self.cursor_t1 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFFF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_t2 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFA500', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v1 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v2 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FFFF', width=1.5, style=Qt.PenStyle.DashLine))
        
        for c in (self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2):
            c.sigPositionChanged.connect(self.actualizar_text_cursores)
        
        self.todos_los_cursores = [self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2]

        layout.addWidget(self.plot_widget)

        # --- Panel de Resultados ---
        self.lbl_resultados = QLabel("Cargue un archivo CSV para comenzar.")
        self.lbl_resultados.setStyleSheet("font-size: 14px; background-color: #1e1e1e; color: #00FF00; padding: 10px;")
        layout.addWidget(self.lbl_resultados)

        self.setLayout(layout)

    # --- LÓGICA DE CURSORES PARA EL REPRODUCTOR ---
    def cambiar_modo_cursores(self, index):
        for c in self.todos_los_cursores:
            try: self.plot_widget.removeItem(c)
            except: pass
            
        if index == 0:
            self.lbl_cursores.hide()
            return
            
        self.lbl_cursores.show()
        
        # Calcular el centro dinámicamente según la longitud del archivo CSV
        if self.t is not None and len(self.t) > 0:
            ct = np.mean(self.t)
            mg = (self.t[-1] - self.t[0]) * 0.1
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
                self.ch1 = self.df['V_CH1'].values
                self.ch2 = self.df['V_CH2'].values
                
                self.curva_ch1.setData(self.t, self.ch1)
                self.curva_ch2.setData(self.t, self.ch2)
                
                self.btn_analizar.setEnabled(True)
                self.lbl_resultados.setText(f"Archivo cargado exitosamente: {os.path.basename(ruta)}")
                self.plot_widget.autoRange()
                
                # Reubicar cursores si estaban activos
                if self.combo_cursores.currentIndex() > 0:
                    self.cambiar_modo_cursores(self.combo_cursores.currentIndex())
                    
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo leer el archivo.\n{e}")

    def ejecutar_analisis(self):
        modo = self.combo_analisis.currentIndex()
        
        # Limpiar la gráfica de marcadores anteriores pero mantener cursores
        elementos = self.plot_widget.listDataItems()
        self.plot_widget.clear()
        
        # Volver a dibujar las ondas
        self.curva_ch1 = self.plot_widget.plot(self.t, self.ch1, pen=pg.mkPen('#00FFFF', width=2), name="CH1")
        self.curva_ch2 = self.plot_widget.plot(self.t, self.ch2, pen=pg.mkPen('#FF00FF', width=2), name="CH2")
        
        # Volver a poner los cursores si estaban
        if self.combo_cursores.currentIndex() > 0:
            self.cambiar_modo_cursores(self.combo_cursores.currentIndex())

        if modo == 0: # Desfase
            f, deg = calcular_desfase_exacto(self.t, self.ch1, self.ch2)
            self.lbl_resultados.setText(f"► Frecuencia Exacta: {f:.4f} Hz\n► Desfase: {deg:.2f}°")
            
        elif modo == 1: # Subamortiguado
            res = analizar_subamortiguado(self.t, self.ch1, self.ch2)
            if res:
                texto = (f"► Sobreimpulso (Mp): {res['Mp']:.2f}%\n"
                         f"► Tiempo de subida (tr): {res['tr']:.4f} s\n"
                         f"► Tiempo pico (tp): {res['tp']:.4f} s\n"
                         f"► Tiempo de asentamiento (ts 2%): {res['ts']:.4f} s\n"
                         f"► Factor de amortiguamiento (ζ): {res['zeta']:.4f}\n"
                         f"► Frecuencia natural (ωn): {res['wn']:.4f} rad/s")
                self.lbl_resultados.setText(texto)
                
                # Líneas de estado estable y punto inicial
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['y0'], angle=0, pen='r'))
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['yss'], angle=0, pen='g'))
                
                # Marcar el pico máximo con un punto amarillo
                self.plot_widget.plot([res['t_step'] + res['tp']], [res['ymax']], pen=None, symbol='o', symbolBrush='y')
                
                # Opcional: Marcar el tiempo de subida con una pequeña X cyan sobre la línea de estado estable
                self.plot_widget.plot([res['t_step'] + res['tr']], [res['yss']], pen=None, symbol='x', symbolBrush='c', symbolSize=10)
            else:
                self.lbl_resultados.setText("No se detectó una respuesta subamortiguada válida.")

        elif modo == 2: # Amortiguado / 1er Orden
            res = analizar_sobreamortiguado(self.t, self.ch1, self.ch2)
            if res:
                texto = (f"► Constante de tiempo (τ): {res['tau']:.4f} s\n"
                         f"► Tiempo de asentamiento (4τ): {res['ts']:.4f} s\n"
                         f"► Ganancia Estática (K): {res['K']:.4f}")
                self.lbl_resultados.setText(texto)
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['y0'], angle=0, pen='r'))
                self.plot_widget.addItem(pg.InfiniteLine(pos=res['yss'], angle=0, pen='g'))
                self.plot_widget.plot([res['t_step'] + res['tau']], [res['y0'] + 0.632*(res['yss']-res['y0'])], pen=None, symbol='x', symbolBrush='y', symbolSize=14)
            else:
                self.lbl_resultados.setText("No se detectó un escalón válido.")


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