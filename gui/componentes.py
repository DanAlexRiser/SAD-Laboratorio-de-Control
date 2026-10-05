from PyQt6.QtWidgets import (QGroupBox, QFormLayout, QComboBox, QPushButton, 
                             QHBoxLayout, QLabel, QCheckBox, QVBoxLayout, QWidget, 
                             QSizePolicy, QSlider)
from PyQt6.QtCore import Qt
import qtawesome as qta

class PanelConexion(QGroupBox):
    def __init__(self, cb_conectar, cb_refrescar):
        super().__init__("Conexión Serial")
        layout = QFormLayout()
        layout.setSpacing(10)
        
        self.combo_puertos = QComboBox()
        
        caja_con = QHBoxLayout()
        self.btn_conectar = QPushButton(" Conectar")
        self.btn_conectar.setIcon(qta.icon('fa5s.plug', color='white'))
        self.btn_conectar.setProperty("type", "primary")
        self.btn_conectar.clicked.connect(cb_conectar)
        
        self.btn_refrescar = QPushButton("")
        self.btn_refrescar.setIcon(qta.icon('fa5s.sync-alt', color='white'))
        self.btn_refrescar.setFixedWidth(40)
        self.btn_refrescar.setToolTip("Refrescar lista de puertos")
        self.btn_refrescar.clicked.connect(cb_refrescar)
        
        caja_con.addWidget(self.btn_conectar)
        caja_con.addWidget(self.btn_refrescar)
        
        layout.addRow("Puerto COM:", self.combo_puertos)
        layout.addRow("", caja_con)
        self.setLayout(layout)

class ControlPaso(QWidget):
    """Simula una perilla de osciloscopio con botones de paso ◀ y ▶"""
    def __init__(self, opciones, callback):
        super().__init__()
        self.opciones = opciones
        self.index = 0
        self.callback = callback
        
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        self.btn_menos = QPushButton("◀")
        self.btn_menos.setFixedWidth(22)
        self.btn_menos.clicked.connect(self.disminuir)
        
        self.lbl_valor = QLabel(self.opciones[self.index])
        self.lbl_valor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_valor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.lbl_valor.setStyleSheet("background: #252526; border: 1px solid #4d4d4d; border-radius: 3px; font-weight: bold; padding: 2px;")
        
        self.btn_mas = QPushButton("▶")
        self.btn_mas.setFixedWidth(22)
        self.btn_mas.clicked.connect(self.aumentar)
        
        layout.addWidget(self.btn_menos)
        layout.addWidget(self.lbl_valor)
        layout.addWidget(self.btn_mas)
        self.setLayout(layout)

    def disminuir(self):
        if self.index > 0:
            self.index -= 1
            self.actualizar_vista()

    def aumentar(self):
        if self.index < len(self.opciones) - 1:
            self.index += 1
            self.actualizar_vista()

    def actualizar_vista(self):
        self.lbl_valor.setText(self.opciones[self.index])
        self.callback(self.index)
        
    def currentIndex(self):
        return self.index

class PanelAjustes(QGroupBox):
    def __init__(self, cb_rango, cb_canales, cb_tiempo, cb_inv_ch1, cb_inv_ch2):
        super().__init__("Controles del Osciloscopio")
        layout = QFormLayout()
        layout.setSpacing(14)
        
       # --- SELECTORES DE ESCALA ---
        self.combo_rango = ControlPaso([
            "100 mV/div", "200 mV/div", "500 mV/div", 
            "1 V/div", "2 V/div", "5 V/div"
        ], cb_rango)
        self.combo_rango.index = 5  # Por defecto a 5 V/div
        self.combo_rango.lbl_valor.setText(self.combo_rango.opciones[5]) # Actualiza el texto sin disparar la gráfica

        self.combo_tiempo = ControlPaso([
            "10 ms/div", "20 ms/div", "50 ms/div", 
            "100 ms/div", "200 ms/div", "500 ms/div", "1 s/div"
        ], cb_tiempo)

        self.combo_canales = QComboBox()
        self.combo_canales.addItems([
            "Simultáneo (Ambos)", "Solo ADS Nro 1 (CH1)", "Solo ADS Nro 2 (CH2)"
        ])
        self.combo_canales.currentIndexChanged.connect(cb_canales)

        # --- CONTROLES DE ZOOM Y PISTA ---
        caja_zoom_x = QHBoxLayout()
        self.check_zoom_x = QCheckBox("Rueda Ratón (X)")
        self.btn_reset_x = QPushButton("Reset X")
        caja_zoom_x.addWidget(self.check_zoom_x)
        caja_zoom_x.addWidget(self.btn_reset_x)

        caja_zoom_y = QHBoxLayout()
        self.check_zoom_y = QCheckBox("Rueda Ratón (Y)")
        self.btn_reset_y = QPushButton("Reset Y")
        caja_zoom_y.addWidget(self.check_zoom_y)
        caja_zoom_y.addWidget(self.btn_reset_y)

        # --- DESPLAZAMIENTO Y PROMEDIO (AC) ---
        self.check_promedio_ch1 = QCheckBox("AC (Restar Promedio) CH1")
        self.slider_offset_ch1 = QSlider(Qt.Orientation.Horizontal)
        self.slider_offset_ch1.setRange(-400, 400) # ±4 divisiones
        self.slider_offset_ch1.setValue(0)
        self.check_promedio_ch1.toggled.connect(lambda c: self.slider_offset_ch1.setDisabled(c))

        self.check_promedio_ch2 = QCheckBox("AC (Restar Promedio) CH2")
        self.slider_offset_ch2 = QSlider(Qt.Orientation.Horizontal)
        self.slider_offset_ch2.setRange(-400, 400)
        self.slider_offset_ch2.setValue(0)
        self.check_promedio_ch2.toggled.connect(lambda c: self.slider_offset_ch2.setDisabled(c))

        caja_inv = QHBoxLayout()
        self.check_inv_ch1 = QCheckBox("Inv. CH1")
        self.check_inv_ch1.stateChanged.connect(cb_inv_ch1)
        self.check_inv_ch2 = QCheckBox("Inv. CH2")
        self.check_inv_ch2.stateChanged.connect(cb_inv_ch2)
        caja_inv.addWidget(self.check_inv_ch1)
        caja_inv.addWidget(self.check_inv_ch2)

        # --- ENSAMBLAJE DEL LAYOUT ---
        layout.addRow("Escala Vertical:", self.combo_rango)
        layout.addRow("Base de Tiempo:",  self.combo_tiempo)
        layout.addRow("Canales Activos:", self.combo_canales)
        layout.addRow("Invertir Señal:",  caja_inv)
        
        linea1 = QWidget(); linea1.setFixedHeight(1); linea1.setStyleSheet("background-color: #444;")
        layout.addRow(linea1)
        
        layout.addRow("Zoom Horizontal:", caja_zoom_x)
        layout.addRow("Zoom Vertical:", caja_zoom_y)
        
        linea2 = QWidget(); linea2.setFixedHeight(1); linea2.setStyleSheet("background-color: #444;")
        layout.addRow(linea2)
        
        layout.addRow(self.check_promedio_ch1, self.slider_offset_ch1)
        layout.addRow(self.check_promedio_ch2, self.slider_offset_ch2)

        self.setLayout(layout)

class PanelHerramientas(QFormLayout):
    def __init__(self, cb_pausa, cb_cursores, cb_grabar, cb_calibrar):
        super().__init__()
        self.setSpacing(12)
        
        self.btn_pausa = QPushButton(" Pausar Pantalla")
        self.btn_pausa.setIcon(qta.icon('fa5s.pause', color='white'))
        self.btn_pausa.clicked.connect(cb_pausa)

        self.combo_cursores = QComboBox()
        self.combo_cursores.addItems([
            "Apagados", "1 Cursor (Medir Tiempo)", "1 Cursor (Medir Voltaje)",
            "2 Cursores (\u0394T)", "2 Cursores (\u0394V)", "Cruz (1T + 1V)", "Cuadrícula (2T + 2V)"
        ])
        self.combo_cursores.currentIndexChanged.connect(cb_cursores)

        self.lbl_cursores = QLabel("Seleccione un modo de cursor")
        self.lbl_cursores.setStyleSheet("""
            color: #4da6ff; font-size: 13px; font-weight: bold; 
            background: #252526; padding: 6px; border-radius: 4px; border: 1px solid #333;
        """)
        self.lbl_cursores.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cursores.hide()

        self.btn_grabar = QPushButton(" Iniciar Grabación CSV")
        self.btn_grabar.setIcon(qta.icon('fa5s.circle', color='#ff4d4d'))
        self.btn_grabar.clicked.connect(cb_grabar)

        self.btn_calibrar = QPushButton(" Calibrar Sensores")
        self.btn_calibrar.setIcon(qta.icon('fa5s.balance-scale', color='white'))
        self.btn_calibrar.clicked.connect(cb_calibrar)

        self.lbl_frec = QLabel("CH1: 0.00 Hz | CH2: 0.00 Hz")
        self.lbl_frec.setStyleSheet("""
            color: #ffcc00; font-size: 13px; font-weight: bold; 
            background: #252526; padding: 8px; border-radius: 4px; border: 1px solid #333;
        """)
        self.lbl_frec.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.addRow(self.btn_pausa)
        self.addRow(self.separador_visual())
        self.addRow(QLabel("<b>Modo de Cursores:</b>"))
        self.addRow(self.combo_cursores)
        self.addRow(self.lbl_cursores)
        self.addRow(self.separador_visual())
        self.addRow(self.btn_grabar)
        self.addRow(self.btn_calibrar)
        self.addRow(self.separador_visual())
        self.addRow(QLabel("<b>Frecuencia Principal (FFT):</b>"))
        self.addRow(self.lbl_frec)

    def separador_visual(self):
        linea = QWidget()
        linea.setFixedHeight(1)
        linea.setStyleSheet("background-color: #444444; margin: 4px 0px;")
        return linea