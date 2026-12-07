import pyqtgraph as pg
from PyQt6.QtWidgets import (QMainWindow, QVBoxLayout, QWidget, QHBoxLayout, 
                             QFileDialog, QMessageBox, QTabWidget, QStatusBar, QLabel)
from PyQt6.QtCore import QTimer, Qt
import csv
import numpy as np
import qtawesome as qta

from config import *
from core.adquisicion import LectorSerial
from core.matematicas import calcular_fft
from gui.componentes import PanelConexion, PanelAjustes, PanelHerramientas
from gui.ventana_calibracion import VentanaCalibracion


class ViewBoxCentro(pg.ViewBox):
    def wheelEvent(self, ev, axis=None):
        try:
            delta = ev.delta()
        except AttributeError:
            delta = 0 
            
        if delta == 0:
            return
        
        factor = 1.02 ** (-delta / 120.0)
        sx = factor if self.state['mouseEnabled'][0] else 1.0
        sy = factor if self.state['mouseEnabled'][1] else 1.0
        
        if sx == 1.0 and sy == 1.0:
            ev.ignore()
            return

        self.scaleBy(x=sx, y=sy, center=self.viewRect().center())
        ev.accept()


class ViewBoxSecundario(pg.ViewBox):
    """ViewBox de CH2: delega la rueda del ratón a CH1 y no intercepta clics ni arrastre."""
    def __init__(self, vb_principal=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.vb_principal = vb_principal

    def wheelEvent(self, ev, axis=None):
        if self.vb_principal is not None:
            self.vb_principal.wheelEvent(ev, axis)
        else:
            ev.ignore()

    def mouseDragEvent(self, ev, axis=None):
        ev.ignore()

    def mouseClickEvent(self, ev):
        ev.ignore()


class OsciloscopioBase(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ControlDAQ C3 - Sistema de Adquisición de Datos")
        self.resize(1150, 750)
        
        self.lector = LectorSerial()
        self.pantalla_pausada = False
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
        
        layout_principal = QHBoxLayout(widget_central)
        layout_principal.setContentsMargins(10, 10, 10, 10)

        # --- PANEL LATERAL CON PESTAÑAS ---
        self.tabs_lateral = QTabWidget()
        self.tabs_lateral.setFixedWidth(320)
        
        tab_config = QWidget()
        layout_config = QVBoxLayout(tab_config)
        self.p_conexion = PanelConexion(self.conectar_desconectar, self.actualizar_puertos)
        self.p_ajustes = PanelAjustes(self.cambiar_rango_ch1, self.cambiar_rango_ch2, 
                                      self.cambiar_canales, self.cambiar_tiempo, 
                                      self.alternar_inversion_ch1, self.alternar_inversion_ch2)
        layout_config.addWidget(self.p_conexion)
        layout_config.addWidget(self.p_ajustes)
        layout_config.addStretch()
        
        tab_herramientas = QWidget()
        layout_herr = QVBoxLayout(tab_herramientas)
        self.p_herramientas = PanelHerramientas(self.alternar_pausa, self.cambiar_modo_cursores, 
                                                self.alternar_grabacion, self.abrir_ventana_calibracion)
        
        widget_form_herr = QWidget()
        widget_form_herr.setLayout(self.p_herramientas)
        layout_herr.addWidget(widget_form_herr)
        layout_herr.addStretch()

        self.tabs_lateral.addTab(tab_config, "Configuración")
        self.tabs_lateral.addTab(tab_herramientas, "Herramientas")
        
        layout_principal.addWidget(self.tabs_lateral)

        # --- ÁREA DE LA GRÁFICA (DOBLE EJE Y) ---
        layout_grafica = QVBoxLayout()
        
        self.vb_ch1 = ViewBoxCentro()
        self.plot_widget = pg.PlotWidget(viewBox=self.vb_ch1)
        plot_item = self.plot_widget.getPlotItem()
        plot_item.layout.setContentsMargins(10, 10, 10, 25)
        self.plot_widget.setLabel('bottom', 'Tiempo', units='s')
        self.plot_widget.setLabel('left', 'Voltaje CH1', units='V', color='#00FFFF')
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setMouseEnabled(x=False, y=False)
        plot_item.setMenuEnabled(False)
        
        # ViewBox Dedicado para CH2 (Eje Derecho) vinculado a CH1
        self.vb_ch2 = ViewBoxSecundario(self.vb_ch1)
        self.vb_ch2.setMouseEnabled(x=False, y=False)
        self.vb_ch2.setMenuEnabled(False)
        plot_item.showAxis('right')
        plot_item.scene().addItem(self.vb_ch2)
        self.axis_right = plot_item.getAxis('right')
        self.axis_right.linkToView(self.vb_ch2)
        self.vb_ch2.setXLink(plot_item.vb)
        self.axis_right.setLabel('Voltaje CH2', units='V', color='#FF00FF')
        
        def sync_views():
            self.vb_ch2.setGeometry(plot_item.vb.sceneBoundingRect())
            self.vb_ch2.linkedViewChanged(plot_item.vb, self.vb_ch2.XAxis)
        sync_views()
        plot_item.vb.sigResized.connect(sync_views)
        self.vb_ch1.sigYRangeChanged.connect(lambda *_: self.sincronizar_eje_y_ch2())

        self.curva_ch1 = self.plot_widget.plot(pen=pg.mkPen('#00FFFF', width=2), name="CH1", clipToView=True, skipFiniteCheck=True)
        self.curva_ch2 = pg.PlotCurveItem(pen=pg.mkPen('#FF00FF', width=2), name="CH2", clipToView=True, skipFiniteCheck=True)
        self.vb_ch2.addItem(self.curva_ch2)

        self.cursor_t1 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFFF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_t2 = pg.InfiniteLine(angle=90, movable=True, pen=pg.mkPen('#FFA500', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v1 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FF00', width=1.5, style=Qt.PenStyle.DashLine))
        self.cursor_v2 = pg.InfiniteLine(angle=0,  movable=True, pen=pg.mkPen('#00FFFF', width=1.5, style=Qt.PenStyle.DashLine))
        
        for c in (self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2):
            c.sigPositionChanged.connect(self.actualizar_text_cursores)
        
        self.todos_los_cursores = [self.cursor_t1, self.cursor_t2, self.cursor_v1, self.cursor_v2]
        
        layout_grafica.addWidget(self.plot_widget)

        # --- BARRA DE MEDICIONES ---
        self.panel_mediciones = QHBoxLayout()
        estilo_medidor = """
            QLabel { background-color: #1e1e1e; border: 1px solid #333; 
                     border-radius: 4px; padding: 5px; font-family: monospace; font-size: 13px; }
        """
        
        self.lbl_med_ch1 = QLabel("CH1: Esperando datos...")
        self.lbl_med_ch1.setStyleSheet(estilo_medidor + "color: #00FFFF;")
        
        self.lbl_med_ch2 = QLabel("CH2: Esperando datos...")
        self.lbl_med_ch2.setStyleSheet(estilo_medidor + "color: #FF00FF;")
        
        self.panel_mediciones.addWidget(self.lbl_med_ch1)
        self.panel_mediciones.addWidget(self.lbl_med_ch2)
        
        layout_grafica.addLayout(self.panel_mediciones)
        layout_principal.addLayout(layout_grafica)
        
        # --- BARRA DE ESTADO ---
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Bienvenido a ControlDAQ C3. Seleccione un puerto COM para comenzar.", 8000)

        self.lbl_sps = QLabel("SPS: Desconectado")
        self.lbl_sps.setStyleSheet("color: #4da6ff; font-weight: bold; padding-right: 15px;")
        self.status_bar.addPermanentWidget(self.lbl_sps)

        # Inicialización de conexiones de Zoom
        self.p_ajustes.check_zoom_x.toggled.connect(self.actualizar_permisos_raton)
        self.p_ajustes.check_zoom_y.toggled.connect(self.actualizar_permisos_raton)
        self.p_ajustes.btn_reset_x.clicked.connect(lambda: self.cambiar_tiempo(self.p_ajustes.combo_tiempo.currentIndex()))
        self.p_ajustes.btn_reset_y.clicked.connect(self.resetear_zoom_y)

        self.actualizar_puertos()
        
        # Forzar valores por defecto al cargar gráfica
        self.cambiar_tiempo(self.p_ajustes.combo_tiempo.currentIndex())
        self.cambiar_rango_ch1(self.p_ajustes.combo_rango_ch1.currentIndex())
        self.cambiar_rango_ch2(self.p_ajustes.combo_rango_ch2.currentIndex())

    # --- MÉTODOS DE UI A CORE ---

    def sincronizar_eje_y_ch2(self):
        if not hasattr(self, 'vb_ch2'):
            return
        v_div_ch1 = ESCALAS_V_DIV[self.p_ajustes.combo_rango_ch1.currentIndex()]
        v_div_ch2 = ESCALAS_V_DIV[self.p_ajustes.combo_rango_ch2.currentIndex()]
        if v_div_ch1 <= 0:
            return
        factor = v_div_ch2 / v_div_ch1
        y1_min, y1_max = self.vb_ch1.viewRange()[1]
        self.vb_ch2.setYRange(y1_min * factor, y1_max * factor, padding=0)

    def actualizar_permisos_raton(self):
        zx = self.p_ajustes.check_zoom_x.isChecked()
        zy = self.p_ajustes.check_zoom_y.isChecked()
        self.plot_widget.setMouseEnabled(x=zx, y=zy)
        # vb_ch2 sigue automáticamente a vb_ch1 en X (setXLink) y en Y (sigYRangeChanged)
        self.vb_ch2.setMouseEnabled(x=False, y=False)

    def resetear_zoom_y(self):
        self.cambiar_rango_ch1(self.p_ajustes.combo_rango_ch1.currentIndex())
        self.cambiar_rango_ch2(self.p_ajustes.combo_rango_ch2.currentIndex())

    def actualizar_puertos(self):
        self.p_conexion.combo_puertos.clear()
        puertos = self.lector.obtener_puertos()
        self.p_conexion.combo_puertos.addItems(puertos if puertos else ["Ningún puerto encontrado"])
        self.status_bar.showMessage("Lista de puertos seriales actualizada.", 3000)

    def actualizar_hardware_pga(self):
        if self.lector.ser and self.lector.ser.is_open:
            idx1 = self.p_ajustes.combo_rango_ch1.currentIndex()
            idx2 = self.p_ajustes.combo_rango_ch2.currentIndex()
            comando_pga_seguro = min(MAPA_PGA[idx1], MAPA_PGA[idx2])
            self.lector.enviar_comando(f"G:{comando_pga_seguro}\n")

    def conectar_desconectar(self):
        if self.lector.ser is None or not self.lector.ser.is_open:
            puerto = self.p_conexion.combo_puertos.currentText()
            if self.lector.conectar(puerto):
                self.actualizar_hardware_pga()
                self.lector.enviar_comando(f"C:{self.p_ajustes.combo_canales.currentIndex()}\n")
                self.lector.medir_tiempo_muestreo()
                
                if self.lector.tiempo_muestreo > 0:
                    sps = int(1.0 / self.lector.tiempo_muestreo)
                    self.lbl_sps.setText(f"Tasa de Muestreo: {sps} SPS - Frecuencia Máxima de Adquisición: {sps/20:.1f} Hz")
                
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
            self.lbl_sps.setText("SPS: Desconectado")

    def alternar_pausa(self):
        self.pantalla_pausada = not self.pantalla_pausada
        if self.pantalla_pausada:
            self.p_herramientas.btn_pausa.setText("Reanudar Pantalla")
            self.p_herramientas.btn_pausa.setIcon(qta.icon('fa5s.play', color='black'))
            self.p_herramientas.btn_pausa.setStyleSheet("background-color: #DAA520; color: black;")
            self.status_bar.showMessage("Pantalla pausada.", 3000)
        else:
            self.p_herramientas.btn_pausa.setText("Pausar Pantalla")
            self.p_herramientas.btn_pausa.setIcon(qta.icon('fa5s.pause', color='white'))
            self.p_herramientas.btn_pausa.setStyleSheet("")
            self.status_bar.showMessage("Pantalla reanudada.", 3000)

    def alternar_inversion_ch1(self, s): self.ch1_invertido = (s == Qt.CheckState.Checked.value)
    def alternar_inversion_ch2(self, s): self.ch2_invertido = (s == Qt.CheckState.Checked.value)

    def cambiar_rango_ch1(self, index):
        v_div = ESCALAS_V_DIV[index]
        v_max = v_div * 4.0
        rango_total = v_max * 2.0
        self.vb_ch1.setLimits(yMin=-v_max, yMax=v_max, minYRange=rango_total * 0.5, maxYRange=rango_total)
        self.plot_widget.setYRange(-v_max, v_max, padding=0)
        self.sincronizar_eje_y_ch2()
        self.actualizar_hardware_pga()
        self.status_bar.showMessage(f"Escala CH1 configurada a {v_div} V/div", 3000)

    def cambiar_rango_ch2(self, index):
        v_div = ESCALAS_V_DIV[index]
        v_max = v_div * 4.0 
        rango_total = v_max * 2.0
        self.vb_ch2.setLimits(yMin=-v_max, yMax=v_max, minYRange=rango_total * 0.5, maxYRange=rango_total)
        self.sincronizar_eje_y_ch2()
        self.actualizar_hardware_pga()
        self.status_bar.showMessage(f"Escala CH2 configurada a {v_div} V/div", 3000)

    def cambiar_tiempo(self, index):
        t_div = ESCALAS_T_DIV[index]
        t_max = t_div * 10.0
        self.tiempo_pantalla_actual = t_max
        
        self.plot_widget.getViewBox().setLimits(
            xMin=0, xMax=t_max, 
            minXRange=t_max * 0.5, maxXRange=t_max
        )
        self.plot_widget.setXRange(0, t_max, padding=0)
        self.status_bar.showMessage(f"Base de tiempo configurada a {t_div} s/div", 3000)
        
        ct = t_max / 2.0
        self.cursor_t1.setPos(ct - (t_max * 0.1))
        self.cursor_t2.setPos(ct + (t_max * 0.1))

    def cambiar_canales(self, i):
        self.lector.modo_canales = i
        self.lector.enviar_comando(f"C:{i}\n")
        
        if self.lector.ser and self.lector.ser.is_open:
            self.lector.medir_tiempo_muestreo()
            if self.lector.tiempo_muestreo > 0:
                sps = int(1.0 / self.lector.tiempo_muestreo)
                self.lbl_sps.setText(f"Tasa de Muestreo: {sps} SPS - Frecuencia Máxima de Adquisición: {sps/20:.1f} Hz")
                
        self.lector.resetear_buffers()
        if i == 1: self.curva_ch2.setData([], [])
        if i == 2: self.curva_ch1.setData([], [])

    def alternar_grabacion(self):
        if not self.lector.grabando:
            self.lector.datos_grabados = []
            self.lector.grabando = True
            self.p_herramientas.btn_grabar.setText("Detener Grabación")
            self.p_herramientas.btn_grabar.setIcon(qta.icon('fa5s.stop', color='white'))
            self.p_herramientas.btn_grabar.setStyleSheet("background-color: #8B0000; color: white;")
            self.status_bar.showMessage("Grabación iniciada. Recolectando datos...", 5000)
        else:
            self.lector.grabando = False
            self.p_herramientas.btn_grabar.setText("Iniciar Grabación")
            self.p_herramientas.btn_grabar.setIcon(qta.icon('fa5s.circle', color='#ff4d4d'))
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
        ct, mg = self.tiempo_pantalla_actual / 2.0, self.tiempo_pantalla_actual * 0.1
        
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
        
        # --- Obtención de las escalas V/div activas ---
        idx_v_ch1 = self.p_ajustes.combo_rango_ch1.currentIndex()
        idx_v_ch2 = self.p_ajustes.combo_rango_ch2.currentIndex()
        v_div_ch1 = ESCALAS_V_DIV[idx_v_ch1]
        v_div_ch2 = ESCALAS_V_DIV[idx_v_ch2]

        factor_ch2 = (v_div_ch2 / v_div_ch1) if v_div_ch1 > 0 else 1.0

        def leer_voltaje(curva, t_buscar):
            x, y = curva.getData()
            if x is None or len(x) == 0: return 0.0
            
            if t_buscar <= x[0]: 
                val_crudo = y[0]
            elif t_buscar >= x[-1]: 
                val_crudo = y[-1]
            else:
                idx_cer = np.searchsorted(x, t_buscar)
                val_crudo = y[idx_cer]
                
            return val_crudo

        # --- Lógica de renderizado en múltiples líneas ---
        if idx == 1: 
            t1 = self.cursor_t1.value()
            v_ch1 = leer_voltaje(self.curva_ch1, t1)
            v_ch2 = leer_voltaje(self.curva_ch2, t1)
            lbl.setText(
                f"T: {t1:.4f} s\n"
                f"CH1: {v_ch1:.2f} V  |  CH2: {v_ch2:.2f} V"
            )
            
        elif idx == 2:
            v1_ch1 = self.cursor_v1.value()
            v1_ch2 = v1_ch1 * factor_ch2
            lbl.setText(
                f"Voltaje (Línea 1):\n"
                f"CH1: {v1_ch1:.2f} V  |  CH2: {v1_ch2:.2f} V"
            )
            
        elif idx == 3:
            t1, t2 = self.cursor_t1.value(), self.cursor_t2.value()
            dt = abs(t2 - t1)
            freq = f"{1/dt:.3f} Hz" if dt > 0 else "—"
            
            v1_ch1 = leer_voltaje(self.curva_ch1, t1)
            v1_ch2 = leer_voltaje(self.curva_ch2, t1)
            v2_ch1 = leer_voltaje(self.curva_ch1, t2)
            v2_ch2 = leer_voltaje(self.curva_ch2, t2)
            
            dv_ch1 = abs(v2_ch1 - v1_ch1)
            dv_ch2 = abs(v2_ch2 - v1_ch2)
            lbl.setText(
                f"\u0394T: {dt:.4f} s ({freq})\n"
                f"\u0394V CH1: {dv_ch1:.2f} V\n"
                f"\u0394V CH2: {dv_ch2:.2f} V"
            )
            
        elif idx == 4:
            v1_ch1 = self.cursor_v1.value()
            v2_ch1 = self.cursor_v2.value()
            dv_ch1 = abs(v2_ch1 - v1_ch1)
            dv_ch2 = dv_ch1 * factor_ch2
            lbl.setText(
                f"\u0394V (Línea 2 - Línea 1):\n"
                f"CH1: {dv_ch1:.2f} V  |  CH2: {dv_ch2:.2f} V"
            )
            
        elif idx == 5:
            t1 = self.cursor_t1.value()
            v_ref_ch1 = self.cursor_v1.value()
            v_ref_ch2 = v_ref_ch1 * factor_ch2
            
            v_ch1 = leer_voltaje(self.curva_ch1, t1)
            v_ch2 = leer_voltaje(self.curva_ch2, t1)
            
            lbl.setText(
                f"T: {t1:.4f} s\n"
                f"Señal ► CH1: {v_ch1:.2f} V | CH2: {v_ch2:.2f} V\n"
                f"L1 ► CH1: {v_ref_ch1:.2f} V | CH2: {v_ref_ch2:.2f} V"
            )
            
        elif idx == 6:
            dt = abs(self.cursor_t2.value() - self.cursor_t1.value())
            freq = f"{1/dt:.3f} Hz" if dt > 0 else "—"
            
            dv_ch1 = abs(self.cursor_v2.value() - self.cursor_v1.value())
            dv_ch2 = dv_ch1 * factor_ch2
            
            lbl.setText(
                f"\u0394T: {dt:.4f} s ({freq})\n"
                f"\u0394V CH1: {dv_ch1:.2f} V\n"
                f"\u0394V CH2: {dv_ch2:.2f} V"
            )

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
        
        t_vis = self.tiempo_pantalla_actual + ((t_rec - t_rec[-1]) / 1_000_000.0)

        modo = self.lector.modo_canales
        v_div_ch1 = ESCALAS_V_DIV[self.p_ajustes.combo_rango_ch1.currentIndex()]
        v_div_ch2 = ESCALAS_V_DIV[self.p_ajustes.combo_rango_ch2.currentIndex()]
        
        def calcular_mediciones(y):
            if len(y) == 0: return 0, 0, 0, 0, 0
            vmax, vmin = np.max(y), np.min(y)
            return vmax, vmin, vmax - vmin, np.mean(y), np.sqrt(np.mean(y**2))

        # --- PROCESAMIENTO CH1 ---
        if modo in (0, 1):
            y1 = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, n_vis)
            if self.ch1_invertido: y1 = -y1
            t_ds, y_ds = self._sub(t_vis, y1)
            
            if self.p_ajustes.check_promedio_ch1.isChecked():
                y_ds_procesado = y_ds - np.mean(y_ds) 
            elif self.p_ajustes.check_offset_ch1.isChecked():
                offset_divs = self.p_ajustes.slider_offset_ch1.value() / 100.0
                y_ds_procesado = y_ds + (offset_divs * v_div_ch1) 
            else:
                y_ds_procesado = y_ds 
                
            self.curva_ch1.setData(t_ds, y_ds_procesado)
            
            vmax, vmin, vpp, vavg, vrms = calcular_mediciones(y_ds_procesado)
            self.lbl_med_ch1.setText(f"CH1 ► Vpp: {vpp:.2f}V | Vrms: {vrms:.2f}V | Vavg: {vavg:.2f}V | Max: {vmax:.2f}V | Min: {vmin:.2f}V")
        else:
            self.lbl_med_ch1.setText("CH1: Apagado")

        # --- PROCESAMIENTO CH2 ---
        if modo in (0, 2):
            y2 = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, n_vis)
            if self.ch2_invertido: y2 = -y2
            t_ds, y_ds = self._sub(t_vis, y2)
            
            if self.p_ajustes.check_promedio_ch2.isChecked():
                y_ds_procesado = y_ds - np.mean(y_ds) 
            elif self.p_ajustes.check_offset_ch2.isChecked():
                offset_divs = self.p_ajustes.slider_offset_ch2.value() / 100.0
                y_ds_procesado = y_ds + (offset_divs * v_div_ch2) 
            else:
                y_ds_procesado = y_ds 
                
            self.curva_ch2.setData(t_ds, y_ds_procesado)
            vmax, vmin, vpp, vavg, vrms = calcular_mediciones(y_ds_procesado)
            self.lbl_med_ch2.setText(f"CH2 ► Vpp: {vpp:.2f}V | Vrms: {vrms:.2f}V | Vavg: {vavg:.2f}V | Max: {vmax:.2f}V | Min: {vmin:.2f}V")
        else:
            self.lbl_med_ch2.setText("CH2: Apagado")
            
        # Refrescar la lectura de los cursores con cada nuevo cuadro de la onda
        if self.p_herramientas.combo_cursores.currentIndex() != 0:
            self.actualizar_text_cursores()

    def _actualizar_fft(self):
        modo = self.lector.modo_canales
        dt = self.lector.tiempo_muestreo
        texto_frec = ""

        if modo in (0, 1):
            y1 = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, MUESTRAS_FFT)
            f1, _ = calcular_fft(y1, dt)
            texto_frec += f"CH1: {f1:.3f} Hz"

        if modo in (0, 2):
            y2 = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, MUESTRAS_FFT)
            f2, _ = calcular_fft(y2, dt)
            if texto_frec:
                texto_frec += " | "
            texto_frec += f"CH2: {f2:.3f} Hz"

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