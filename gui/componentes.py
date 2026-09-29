# gui/componentes.py
from PyQt6.QtWidgets import (QGroupBox, QFormLayout, QComboBox, QPushButton, 
                             QHBoxLayout, QLabel, QCheckBox)
from PyQt6.QtCore import Qt

class PanelConexion(QGroupBox):
    def __init__(self, cb_conectar, cb_refrescar):
        super().__init__("Conexión Serial")
        layout = QFormLayout()
        
        self.combo_puertos = QComboBox()
        
        caja_con = QHBoxLayout()
        self.btn_conectar = QPushButton("Conectar")
        self.btn_conectar.clicked.connect(cb_conectar)
        
        self.btn_refrescar = QPushButton("🔄")
        self.btn_refrescar.setFixedWidth(40)
        self.btn_refrescar.clicked.connect(cb_refrescar)
        
        caja_con.addWidget(self.btn_conectar)
        caja_con.addWidget(self.btn_refrescar)
        
        layout.addRow("Puerto COM:", self.combo_puertos)
        layout.addRow("", caja_con)
        self.setLayout(layout)

class PanelAjustes(QGroupBox):
    def __init__(self, cb_rango, cb_canales, cb_tiempo, cb_inv_ch1, cb_inv_ch2):
        super().__init__("Controles del Osciloscopio")
        layout = QFormLayout()
        
        self.combo_rango = QComboBox()
        self.combo_rango.addItems([
            "±15.3V Físicos (PGA 4)",
            "±7.6V Físicos (PGA 8)",    "±3.8V Físicos (PGA 16)"
        ])
        self.combo_rango.setCurrentIndex(0)
        self.combo_rango.currentIndexChanged.connect(cb_rango)

        self.combo_canales = QComboBox()
        self.combo_canales.addItems([
            "Simultáneo (Ambos ADS)", "Solo ADS Nro 1 (CH1)", "Solo ADS Nro 2 (CH2)"
        ])
        self.combo_canales.currentIndexChanged.connect(cb_canales)

        self.combo_tiempo = QComboBox()
        self.combo_tiempo.addItems([
            "10 ms / div (Pantalla: 0.1s)",  "20 ms / div (Pantalla: 0.2s)",
            "50 ms / div (Pantalla: 0.5s)",  "100 ms / div (Pantalla: 1.0s)",
            "200 ms / div (Pantalla: 2.0s)", "500 ms / div (Pantalla: 5.0s)",
            "1 s / div (Pantalla: 10.0s)"
        ])
        self.combo_tiempo.setCurrentIndex(0)
        self.combo_tiempo.currentIndexChanged.connect(cb_tiempo)

        self.check_inv_ch1 = QCheckBox("Inv. CH1")
        self.check_inv_ch1.stateChanged.connect(cb_inv_ch1)
        self.check_inv_ch2 = QCheckBox("Inv. CH2")
        self.check_inv_ch2.stateChanged.connect(cb_inv_ch2)
        
        caja_inv = QHBoxLayout()
        caja_inv.addWidget(self.check_inv_ch1)
        caja_inv.addWidget(self.check_inv_ch2)

        layout.addRow("Escala Vertical:", self.combo_rango)
        layout.addRow("Base de Tiempo:",  self.combo_tiempo)
        layout.addRow("Canales Activos:", self.combo_canales)
        layout.addRow("Invertir Señal:",  caja_inv)
        self.setLayout(layout)

class PanelHerramientas(QFormLayout):
    def __init__(self, cb_pausa, cb_cursores, cb_grabar, cb_calibrar):
        super().__init__()
        
        self.btn_pausa = QPushButton("⏸ Pausar Pantalla")
        self.btn_pausa.clicked.connect(cb_pausa)

        self.combo_cursores = QComboBox()
        self.combo_cursores.addItems([
            "Cursores: Apagados", "1 Cursor (Medir Tiempo)", "1 Cursor (Medir Voltaje)",
            "2 Cursores (\u0394T)", "2 Cursores (\u0394V)", "Cruz (1T + 1V)", "Cuadrícula (2T + 2V)"
        ])
        self.combo_cursores.currentIndexChanged.connect(cb_cursores)

        self.lbl_cursores = QLabel("Seleccione un modo de cursor")
        self.lbl_cursores.setStyleSheet("color: #00FF00; font-size: 14px; font-weight: bold;")
        self.lbl_cursores.hide()

        self.btn_grabar = QPushButton("⏺ Iniciar Grabación")
        self.btn_grabar.clicked.connect(cb_grabar)

        # ---> NUEVO BOTÓN DE CALIBRACIÓN <---
        self.btn_calibrar = QPushButton("⚖️ Calibrar Sensores")
        self.btn_calibrar.clicked.connect(cb_calibrar)

        self.lbl_frec = QLabel("CH1/CH2: 0.00 Hz")
        self.lbl_frec.setStyleSheet("color: #FFD700; font-size: 18px; font-weight: bold;")

        self.addRow(self.btn_pausa)
        self.addRow("Herramientas:", self.combo_cursores)
        self.addRow(self.lbl_cursores)
        self.addRow(self.btn_grabar)
        self.addRow(self.btn_calibrar)
        self.addRow(self.lbl_frec)