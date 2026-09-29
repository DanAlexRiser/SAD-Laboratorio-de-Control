# gui/ventana_base.py
import pyqtgraph as pg
from PyQt6.QtWidgets import (QMainWindow, QVBoxLayout, QWidget, QHBoxLayout, 
                             QFileDialog, QMessageBox, QTabWidget, QStatusBar, QLabel)
from PyQt6.QtCore import QTimer, Qt
import csv
import numpy as np

from config import *
from core.adquisicion import LectorSerial
from core.matematicas import calcular_fft
from gui.componentes import PanelConexion, PanelAjustes, PanelHerramientas
from gui.ventana_calibracion import VentanaCalibracion

class OsciloscopioBase(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SAD - Osciloscopio Base (Estudiante)")
        self.resize(1150, 750)
        
        self.lector = LectorSerial()
        self.pantalla_pausada = False
        self.tiempo_pantalla_actual = 0.1
        self.ch1_invertido = False
        self.ch2_invertido = False
        
        self.init_ui()
        
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

        self.timer_fft = QTimer()
        self.timer_fft.timeout.connect(self._actualizar_fft)
        self.timer_fft.start(250)

    def init_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        
        # Usamos un layout horizontal: Izquierda (Pestañas) | Derecha (Gráfica)
        layout_principal = QHBoxLayout(widget_central)
        layout_principal.setContentsMargins(10, 10, 10, 10)

        # --- PANEL LATERAL CON PESTAÑAS (Mejora UX) ---
        self.tabs_lateral = QTabWidget()
        self.tabs_lateral.setFixedWidth(320)
        
        # Pestaña 1: Configuración
        tab_config = QWidget()
        layout_config = QVBoxLayout(tab_config)
        self.p_conexion = PanelConexion(self.conectar_desconectar, self.actualizar_puertos)
        self.p_ajustes = PanelAjustes(self.cambiar_rango, self.cambiar_canales, 
                                      self.cambiar_tiempo, self.alternar_inversion_ch1, 
                                      self.alternar_inversion_ch2)
        layout_config.addWidget(self.p_conexion)
        layout_config.addWidget(self.p_ajustes)
        layout_config.addStretch()
        
        # Pestaña 2: Herramientas y Análisis
        tab_herramientas = QWidget()
        layout_herr = QVBoxLayout(tab_herramientas)
        self.p_herramientas = PanelHerramientas(self.alternar_pausa, self.cambiar_modo_cursores, 
                                                self.alternar_grabacion, self.abrir_ventana_calibracion)
        
        # Como PanelHerramientas hereda de QFormLayout, lo envolvemos en un QWidget
        widget_form_herr = QWidget()
        widget_form_herr.setLayout(self.p_herramientas)
        layout_herr.addWidget(widget_form_herr)
        layout_herr.addStretch()

        self.tabs_lateral.addTab(tab_config, "Configuración")
        self.tabs_lateral.addTab(tab_herramientas, "Herramientas")
        
        layout_principal.addWidget(self.tabs_lateral)

        # --- ÁREA DE LA GRÁFICA ---
        layout_grafica = QVBoxLayout()
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setLabel('bottom', 'Tiempo', units='s')
        self.plot_widget.setLabel('left',   'Voltaje', units='V')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setYRange(-15.36, 15.36)
        self.plot_widget.setXRange(-self.tiempo_pantalla_actual, 0, padding=0)
        self.plot_widget.setLimits(xMin=-self.tiempo_pantalla_actual, xMax=0)

        self.curva_ch1 = self.plot_widget.plot(pen=pg.mkPen('#00FFFF', width=2), name="CH1", clipToView=True, skipFiniteCheck=True)
        self.curva_ch2 = self.plot_widget.plot(pen=pg.mkPen('#FF00FF', width=2), name="CH2", clipToView=True, skipFiniteCheck=True)

        # Configuración de Cursores
        self.cursor_t1 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFFF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_t2 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFA500', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v1 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v2 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FFFF', width=1.5, style=Qt.PenStyle.DashLine))
        
        for c in (self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2):
            c.sigPositionChanged.connect(self.actualizar_text_cursores)
        
        self.todos_los_cursores = [self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2]
        
        layout_grafica.addWidget(self.plot_widget)

        self.panel_mediciones = QHBoxLayout()
        
        estilo_medidor = """
            QLabel { background-color: #1e1e1e; border: 1px solid #333; 
                     border-radius: 4px; padding: 5px; font-family: monospace; font-size: 13px; }
        """
        
        self.lbl_med_ch1 = QLabel("CH1: Esperando datos...")
        self.lbl_med_ch1.setStyleSheet(estilo_medidor + "color: #00FFFF;") # Cyan
        
        self.lbl_med_ch2 = QLabel("CH2: Esperando datos...")
        self.lbl_med_ch2.setStyleSheet(estilo_medidor + "color: #FF00FF;") # Magenta
        
        self.panel_mediciones.addWidget(self.lbl_med_ch1)
        self.panel_mediciones.addWidget(self.lbl_med_ch2)
        
        layout_grafica.addLayout(self.panel_mediciones)

        layout_principal.addLayout(layout_grafica)
        
        # --- BARRA DE ESTADO (Feedback Pasivo UX) ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Listo. Seleccione un puerto en la pestaña de Configuración para comenzar.", 8000)

        # ---> NUEVO: Indicador permanente de Tasa de Muestreo (SPS) <---
        self.lbl_sps = QLabel("SPS: Desconectado")
        self.lbl_sps.setStyleSheet("color: #4da6ff; font-weight: bold; padding-right: 15px;")
        self.status_bar.addPermanentWidget(self.lbl_sps)

        # Inicializar puertos al cargar
        self.actualizar_puertos()

    # --- MÉTODOS DE UI A CORE ---
    
    def actualizar_puertos(self):
        self.p_conexion.combo_puertos.clear()
        puertos = self.lector.obtener_puertos()
        self.p_conexion.combo_puertos.addItems(puertos if puertos else ["Ningún puerto encontrado"])
        self.status_bar.showMessage("Lista de puertos seriales actualizada.", 3000)

    def conectar_desconectar(self):
        if self.lector.ser is None or not self.lector.ser.is_open:
            puerto = self.p_conexion.combo_puertos.currentText()
            if self.lector.conectar(puerto):
                self.lector.enviar_comando(f"G:{self.p_ajustes.combo_rango.currentIndex()}\n")
                self.lector.enviar_comando(f"C:{self.p_ajustes.combo_canales.currentIndex()}\n")
                self.lector.medir_tiempo_muestreo()
                
                # ---> NUEVO: Calcular y mostrar SPS al conectar <---
                if self.lector.tiempo_muestreo > 0:
                    sps = int(1.0 / self.lector.tiempo_muestreo)
                    self.lbl_sps.setText(f"Tasa de Muestreo: {sps} SPS")
                
                self.p_conexion.btn_conectar.setText("Desconectar")
                self.p_conexion.btn_conectar.setStyleSheet("background-color: #8B0000; color: white;")
                self.p_conexion.combo_puertos.setEnabled(False)
                self.status_bar.showMessage(f"Conectado exitosamente a {puerto}.", 5000)
            else:
                QMessageBox.critical(self, "Error de Conexión", f"No se pudo abrir el puerto {puerto}. Verifique que el equipo esté conectado y no esté en uso.")
        else:
            self.lector.desconectar()
            self.p_conexion.btn_conectar.setText("Conectar")
            self.p_conexion.btn_conectar.setStyleSheet("")
            self.p_conexion.combo_puertos.setEnabled(True)
            self.status_bar.showMessage("Equipo desconectado.", 4000)
            
            # ---> NUEVO: Restablecer el texto al desconectar <---
            self.lbl_sps.setText("SPS: Desconectado")

    def alternar_pausa(self):
        self.pantalla_pausada = not self.pantalla_pausada
        if self.pantalla_pausada:
            self.p_herramientas.btn_pausa.setText("Reanudar Pantalla")
            self.p_herramientas.btn_pausa.setStyleSheet("background-color: #DAA520; color: black;")
            self.status_bar.showMessage("Pantalla pausada.", 3000)
        else:
            self.p_herramientas.btn_pausa.setText("Pausar Pantalla")
            self.p_herramientas.btn_pausa.setStyleSheet("")
            self.status_bar.showMessage("Pantalla reanudada.", 3000)

    def alternar_inversion_ch1(self, s): self.ch1_invertido = (s == Qt.CheckState.Checked.value)
    def alternar_inversion_ch2(self, s): self.ch2_invertido = (s == Qt.CheckState.Checked.value)

    def cambiar_rango(self, i):
        self.lector.enviar_comando(f"G:{i}\n")
        self.plot_widget.setYRange(*(-LIMITES_ESCALA[i], LIMITES_ESCALA[i]))
        self.status_bar.showMessage(f"Escala vertical actualizada a rango {i+1}.", 3000)

    def cambiar_tiempo(self, i):
        self.tiempo_pantalla_actual = TIEMPOS_PANTALLA[i]
        self.plot_widget.setLimits(xMin=-self.tiempo_pantalla_actual, xMax=0)
        self.plot_widget.setXRange(-self.tiempo_pantalla_actual, 0, padding=0)

    def cambiar_canales(self, i):
        self.lector.modo_canales = i
        self.lector.enviar_comando(f"C:{i}\n")
        
        # ---> NUEVO: Volver a medir y actualizar SPS si el equipo está conectado <---
        if self.lector.ser and self.lector.ser.is_open:
            self.lector.medir_tiempo_muestreo()
            if self.lector.tiempo_muestreo > 0:
                sps = int(1.0 / self.lector.tiempo_muestreo)
                self.lbl_sps.setText(f"Tasa de Muestreo: {sps} SPS")
                
        self.lector.resetear_buffers()
        if i == 1: self.curva_ch2.setData([], [])
        if i == 2: self.curva_ch1.setData([], [])

    def alternar_grabacion(self):
        if not self.lector.grabando:
            self.lector.datos_grabados = []
            self.lector.grabando = True
            self.p_herramientas.btn_grabar.setText("Detener Grabación")
            self.p_herramientas.btn_grabar.setStyleSheet("background-color: #8B0000; color: white;")
            self.status_bar.showMessage("Grabación iniciada. Recolectando datos...", 5000)
        else:
            self.lector.grabando = False
            self.p_herramientas.btn_grabar.setText("Iniciar Grabación")
            self.p_herramientas.btn_grabar.setStyleSheet("")
            
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Grabación", "", "CSV (*.csv)")
            if ruta:
                with open(ruta, 'w', newline='') as f:
                    w = csv.writer(f)
                    w.writerow(["Tiempo(s)", "V_CH1", "V_CH2"])
                    w.writerows(self.lector.datos_grabados)
                self.status_bar.showMessage(f"Grabación guardada con éxito en: {ruta}", 6000)
            else:
                self.status_bar.showMessage("Grabación descartada.", 4000)

    def cambiar_modo_cursores(self, index):
        for c in self.todos_los_cursores:
            try: self.plot_widget.removeItem(c)
            except: pass
        
        if index == 0:
            self.p_herramientas.lbl_cursores.hide()
            return
            
        self.p_herramientas.lbl_cursores.show()
        ct, mg = -self.tiempo_pantalla_actual / 2.0, self.tiempo_pantalla_actual * 0.1
        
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
        idx = self.p_herramientas.combo_cursores.currentIndex()
        lbl = self.p_herramientas.lbl_cursores
        if idx == 1: lbl.setText(f"T: {self.cursor_t1.value():.4f} s")
        elif idx == 2: lbl.setText(f"V: {self.cursor_v1.value():.2f} V")
        elif idx == 3:
            t1, t2 = self.cursor_t1.value(), self.cursor_t2.value()
            dt = abs(t2 - t1)
            freq = f"{1/dt:.1f} Hz" if dt > 0 else "—"
            lbl.setText(f"T1:{t1:.4f}s | T2:{t2:.4f}s | \u0394T:{dt:.4f}s ({freq})")
        elif idx == 4:
            v1, v2 = self.cursor_v1.value(), self.cursor_v2.value()
            lbl.setText(f"V1:{v1:.2f}V | V2:{v2:.2f}V | \u0394V:{abs(v2-v1):.2f}V")
        elif idx == 5:
            lbl.setText(f"T:{self.cursor_t1.value():.4f}s | V:{self.cursor_v1.value():.2f}V")
        elif idx == 6:
            dt = abs(self.cursor_t2.value() - self.cursor_t1.value())
            dv = abs(self.cursor_v2.value() - self.cursor_v1.value())
            freq = f"{1/dt:.1f}Hz" if dt > 0 else "—"
            lbl.setText(f"\u0394T:{dt:.4f}s ({freq})  |  \u0394V:{dv:.2f}V")

    def _sub(self, t, y, max_pts=MAX_PUNTOS_DISPLAY):
        if len(t) <= max_pts: return t, y
        p = max(1, len(t) // max_pts)
        return t[::p], y[::p]

    def _tick(self):
        hay_nuevos = self.lector.leer_puerto()
        if self.pantalla_pausada or not hay_nuevos: return

        n_vis = min(int((self.tiempo_pantalla_actual / self.lector.tiempo_muestreo) * 1.15), MUESTRAS_MAXIMAS)
        t_rec = self.lector.extraer_ventana(self.lector.array_t_mcu, self.lector._ptr, self.lector._buf_lleno, n_vis)
        if len(t_rec) < 2: return
        t_vis = (t_rec - t_rec[-1]) / 1_000_000.0

        modo = self.lector.modo_canales
        
        # Función auxiliar para cálculos matemáticos rápidos en la onda actual
        def calcular_mediciones(y):
            if len(y) == 0: return 0, 0, 0, 0, 0
            vmax, vmin = np.max(y), np.min(y)
            return vmax, vmin, vmax - vmin, np.mean(y), np.sqrt(np.mean(y**2))

        # Procesamiento CH1
        if modo in (0, 1):
            y1 = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, n_vis)
            if self.ch1_invertido: y1 = -y1
            t_ds, y_ds = self._sub(t_vis, y1)
            self.curva_ch1.setData(t_ds, y_ds)
            
            # Actualizar barra de estado CH1
            vmax, vmin, vpp, vavg, vrms = calcular_mediciones(y_ds)
            self.lbl_med_ch1.setText(f"CH1 ► Vpp: {vpp:.2f}V | Vrms: {vrms:.2f}V | Vavg: {vavg:.2f}V | Max: {vmax:.2f}V | Min: {vmin:.2f}V")
        else:
            self.lbl_med_ch1.setText("CH1: Apagado")

        # Procesamiento CH2
        if modo in (0, 2):
            y2 = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, n_vis)
            if self.ch2_invertido: y2 = -y2
            t_ds, y_ds = self._sub(t_vis, y2)
            self.curva_ch2.setData(t_ds, y_ds)
            
            # Actualizar barra de estado CH2
            vmax, vmin, vpp, vavg, vrms = calcular_mediciones(y_ds)
            self.lbl_med_ch2.setText(f"CH2 ► Vpp: {vpp:.2f}V | Vrms: {vrms:.2f}V | Vavg: {vavg:.2f}V | Max: {vmax:.2f}V | Min: {vmin:.2f}V")
        else:
            self.lbl_med_ch2.setText("CH2: Apagado")

    def _actualizar_fft(self):
        modo = self.lector.modo_canales
        dt = self.lector.tiempo_muestreo
        texto_frec = ""

        # Cálculo de frecuencia para CH1
        if modo in (0, 1):
            y1 = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, MUESTRAS_FFT)
            f1, _ = calcular_fft(y1, dt)
            texto_frec += f"CH1: {f1:.2f} Hz"

        # Cálculo de frecuencia para CH2
        if modo in (0, 2):
            y2 = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, MUESTRAS_FFT)
            f2, _ = calcular_fft(y2, dt)
            if texto_frec:
                texto_frec += " | "
            texto_frec += f"CH2: {f2:.2f} Hz"

        # Mostrar resultados o mensaje de apagado
        if not texto_frec:
            texto_frec = "FFT Apagada"
            
        self.p_herramientas.lbl_frec.setText(texto_frec)

    def closeEvent(self, event):
        self.timer.stop()
        self.timer_fft.stop()
        self.lector.desconectar()
        event.accept()

    def abrir_ventana_calibracion(self):
        self.ventana_cal = VentanaCalibracion(self.lector, self)
        self.ventana_cal.show()