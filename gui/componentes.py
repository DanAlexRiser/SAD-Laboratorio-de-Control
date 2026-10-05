# gui/componentes.py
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
        # [GEOMETRÍA] Elimina los márgenes del contenedor (izq, arriba, der, abajo)
        layout.setContentsMargins(0, 0, 0, 0) 
        # [GEOMETRÍA] Reduce la separación entre los botones y la etiqueta a 2 píxeles
        layout.setSpacing(0)
        
        self.btn_menos = QPushButton("◀")
        # [GEOMETRÍA] Reduce el ancho del botón para ceder espacio al texto central
        self.btn_menos.setFixedWidth(25)
        self.btn_menos.clicked.connect(self.disminuir)
        
        self.lbl_valor = QLabel(self.opciones[self.index])
        self.lbl_valor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_valor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        # [GEOMETRÍA] Aumenta el ancho mínimo a 100px para garantizar que todo el texto encaje sin cortarse
        self.lbl_valor.setMinimumWidth(50)
        # [GEOMETRÍA] Ajusta el relleno interno (padding) y elimina márgenes externos (margin) del CSS
        self.lbl_valor.setStyleSheet("background: #252526; border: 1px solid #4d4d4d; border-radius: 3px; font-weight: bold; padding: 2px 2px; margin: 0px 0px;")
        
        self.btn_mas = QPushButton("▶")
        # [GEOMETRÍA] Reduce el ancho del botón
        self.btn_mas.setFixedWidth(25) 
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
        # [GEOMETRÍA] Define la separación vertical entre cada fila del formulario a 12px
        layout.setSpacing(12) 
        # [GEOMETRÍA] Reduce la separación horizontal entre los nombres (ej. "Escala Vertical:") y los controles (columna derecha) a 5px
        layout.setHorizontalSpacing(5)
        # [GEOMETRÍA] Obliga a que todo el formulario se alinee firmemente hacia la izquierda
        layout.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        # --- SELECTORES DE ESCALA ---
        self.combo_rango = ControlPaso([
            "100 mV/div", "200 mV/div", "500 mV/div", 
            "1 V/div", "2 V/div", "5 V/div"
        ], cb_rango)
        self.combo_rango.index = 5  
        self.combo_rango.lbl_valor.setText(self.combo_rango.opciones[5]) 

        self.combo_tiempo = ControlPaso([
            "1 s/div", "500 ms/div", "200 ms/div", 
            "100 ms/div", "50 ms/div", "20 ms/div", "10 ms/div"
        ], cb_tiempo)

        self.combo_canales = QComboBox()
        self.combo_canales.addItems([
            "Dual", "CH1", "CH2"
        ])
        # [GEOMETRÍA] Limita el ancho máximo del selector de canales para hacerlo más estrecho
        self.combo_canales.setMaximumWidth(100) 
        self.combo_canales.currentIndexChanged.connect(cb_canales)

        # --- CONTROLES DE ZOOM Y PISTA ---
        
        # Bloque Zoom Horizontal unificado
        fila_zoom_x = QHBoxLayout()
        fila_zoom_x.setContentsMargins(0, 0, 0, 0)
        lbl_zoom_x = QLabel("Zoom Horizontal:")
        lbl_zoom_x.setMinimumWidth(100) # Fija el ancho de la etiqueta
        self.check_zoom_x = QCheckBox("Rueda Ratón")
        self.btn_reset_x = QPushButton("Reset X")
        self.btn_reset_x.setFixedWidth(55)
        
        fila_zoom_x.addWidget(lbl_zoom_x)
        fila_zoom_x.addWidget(self.check_zoom_x)
        fila_zoom_x.addStretch() # Empuja el reset a la derecha
        fila_zoom_x.addWidget(self.btn_reset_x)

        # Bloque Zoom Vertical unificado
        fila_zoom_y = QHBoxLayout()
        fila_zoom_y.setContentsMargins(0, 0, 0, 0)
        lbl_zoom_y = QLabel("Zoom Vertical:")
        lbl_zoom_y.setMinimumWidth(100) # Mismo ancho que el de arriba para alinear
        self.check_zoom_y = QCheckBox("Rueda Ratón")
        self.btn_reset_y = QPushButton("Reset Y")
        self.btn_reset_y.setFixedWidth(55)
        
        fila_zoom_y.addWidget(lbl_zoom_y)
        fila_zoom_y.addWidget(self.check_zoom_y)
        fila_zoom_y.addStretch() 
        fila_zoom_y.addWidget(self.btn_reset_y)

        # --- DESPLAZAMIENTO Y PROMEDIO (AC) CH1 ---
        self.check_promedio_ch1 = QCheckBox("AC (Restar Promedio) CH1")
        self.check_offset_ch1 = QCheckBox("Habilitar Offset CH1")
        self.check_offset_ch1.setStyleSheet("color: #4da6ff;")
        self.slider_offset_ch1 = QSlider(Qt.Orientation.Horizontal)
        self.slider_offset_ch1.setRange(-400, 400) # ±4 divisiones
        self.slider_offset_ch1.setValue(0)
        self.slider_offset_ch1.setEnabled(False) # Apagado por defecto
        
        # Exclusión mutua y reseteo automático CH1
        self.check_offset_ch1.toggled.connect(self.slider_offset_ch1.setEnabled)
        self.check_offset_ch1.toggled.connect(lambda checked: self.slider_offset_ch1.setValue(0) if not checked else None)
        
        self.check_promedio_ch1.toggled.connect(lambda c: self.check_offset_ch1.setChecked(False) if c else None)
        self.check_offset_ch1.toggled.connect(lambda c: self.check_promedio_ch1.setChecked(False) if c else None)

        # --- DESPLAZAMIENTO Y PROMEDIO (AC) CH2 ---
        self.check_promedio_ch2 = QCheckBox("AC (Restar Promedio) CH2")
        self.check_offset_ch2 = QCheckBox("Habilitar Offset CH2")
        self.check_offset_ch2.setStyleSheet("color: #4da6ff;")
        self.slider_offset_ch2 = QSlider(Qt.Orientation.Horizontal)
        self.slider_offset_ch2.setRange(-400, 400)
        self.slider_offset_ch2.setValue(0)
        self.slider_offset_ch2.setEnabled(False) # Apagado por defecto

        # Exclusión mutua y reseteo automático CH2
        self.check_offset_ch2.toggled.connect(self.slider_offset_ch2.setEnabled)
        self.check_offset_ch2.toggled.connect(lambda checked: self.slider_offset_ch2.setValue(0) if not checked else None)
        
        self.check_promedio_ch2.toggled.connect(lambda c: self.check_offset_ch2.setChecked(False) if c else None)
        self.check_offset_ch2.toggled.connect(lambda c: self.check_promedio_ch2.setChecked(False) if c else None)

        # --- INVERTIR SEÑAL (Unificado) ---
        fila_inv = QHBoxLayout()
        fila_inv.setContentsMargins(0, 0, 0, 0)
        
        lbl_inv = QLabel("Invertir Señal:")
        lbl_inv.setMinimumWidth(100) # El mismo ancho que las etiquetas de zoom para mantener alineación
        
        self.check_inv_ch1 = QCheckBox("Inv. CH1")
        self.check_inv_ch1.stateChanged.connect(cb_inv_ch1)
        
        self.check_inv_ch2 = QCheckBox("Inv. CH2")
        self.check_inv_ch2.stateChanged.connect(cb_inv_ch2)
        
        fila_inv.addWidget(lbl_inv)
        fila_inv.addWidget(self.check_inv_ch1)
        fila_inv.addWidget(self.check_inv_ch2)
        fila_inv.addStretch() # Empuja los checkboxes hacia la izquierda

        # --- ENSAMBLAJE DEL LAYOUT ---
        layout.addRow("Escala Vertical:", self.combo_rango)
        layout.addRow("Base de Tiempo:",  self.combo_tiempo)
        layout.addRow("Canales Activos:", self.combo_canales)

        layout.addRow(fila_inv)
        
        linea1 = QWidget(); linea1.setFixedHeight(1); linea1.setStyleSheet("background-color: #444;")
        layout.addRow(linea1)
        
        # NUEVA FORMA DE AGREGAR LAS FILAS DE ZOOM (sin etiqueta de columna)
        layout.addRow(fila_zoom_x)
        layout.addRow(fila_zoom_y)
        
        linea2 = QWidget(); linea2.setFixedHeight(1); linea2.setStyleSheet("background-color: #444;")
        layout.addRow(linea2)
        
        # Bloque CH1
        layout.addRow(self.check_promedio_ch1)
        layout.addRow(self.check_offset_ch1, self.slider_offset_ch1)
        
        linea3 = QWidget(); linea3.setFixedHeight(1); linea3.setStyleSheet("background-color: #444;")
        layout.addRow(linea3)
        
        # Bloque CH2
        layout.addRow(self.check_promedio_ch2)
        layout.addRow(self.check_offset_ch2, self.slider_offset_ch2)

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