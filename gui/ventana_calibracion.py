import numpy as np
import json
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, 
                             QDoubleSpinBox, QPushButton, QMessageBox, QComboBox)
from PyQt6.QtCore import Qt

class VentanaCalibracion(QDialog):
    def __init__(self, lector, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚖️ Calibración de Voltaje")
        self.resize(350, 300)
        self.setWindowModality(Qt.WindowModality.NonModal) 
        
        self.lector = lector

        layout = QVBoxLayout()
        form = QFormLayout()

        # Selección de Canal
        self.combo_canal = QComboBox()
        self.combo_canal.addItems(["CH1 (ADS N°1)", "CH2 (ADS N°2)"])
        
        # Ingreso del voltaje real (medido con multímetro)
        self.spin_vreal = QDoubleSpinBox()
        self.spin_vreal.setDecimals(4)
        self.spin_vreal.setRange(-50.0, 50.0)
        self.spin_vreal.setSuffix(" V")
        self.spin_vreal.setValue(5.0000) 
        self.spin_vreal.setToolTip("Introduce el voltaje exacto que estás inyectando, medido con un multímetro.")

        form.addRow("Canal a Calibrar:", self.combo_canal)
        form.addRow("Voltaje Real (Multímetro):", self.spin_vreal)
        
        layout.addLayout(form)

        # Información de estado
        self.lbl_info = QLabel("Asegúrese de estar midiendo una señal constante (DC) antes de calibrar la ganancia.")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet("color: #FFD700; font-style: italic;")
        layout.addWidget(self.lbl_info)

        # Botón de ejecución para ganancia
        self.btn_calibrar = QPushButton("⚡ Calcular y Aplicar Ganancia")
        self.btn_calibrar.setStyleSheet("background-color: #2b5797; color: white; font-weight: bold; padding: 8px;")
        self.btn_calibrar.clicked.connect(self.ejecutar_calibracion)
        layout.addWidget(self.btn_calibrar)
        
        # Botón para Calibración de Cero (Offset)
        self.btn_calibrar_offset = QPushButton("🎯 Calibrar Offset a 0V")
        self.btn_calibrar_offset.setStyleSheet("background-color: #DAA520; color: black; font-weight: bold; padding: 8px;")
        self.btn_calibrar_offset.clicked.connect(self.ejecutar_calibracion_offset)
        layout.addWidget(self.btn_calibrar_offset)
        
        # Resultados
        self.lbl_resultado = QLabel("")
        self.lbl_resultado.setStyleSheet("font-weight: bold; color: #00FF00;")
        layout.addWidget(self.lbl_resultado)

        self.setLayout(layout)

    def ejecutar_calibracion(self):
        if not self.lector.ser or not self.lector.ser.is_open:
            QMessageBox.warning(self, "Error", "El equipo no está conectado.")
            return

        v_real = self.spin_vreal.value()
        canal_idx = self.combo_canal.currentIndex()
        
        if v_real == 0.0:
            QMessageBox.warning(self, "Cuidado", "No se puede calibrar usando 0V. Usa un voltaje de prueba mayor a 0.")
            return

        N_MUESTRAS = 500 
        
        if canal_idx == 0:
            y_medido = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, N_MUESTRAS)
            cal_actual = self.lector.cal_ch1
        else:
            y_medido = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, N_MUESTRAS)
            cal_actual = self.lector.cal_ch2

        if len(y_medido) < 10:
            QMessageBox.warning(self, "Error", "No hay suficientes datos. Asegúrate de que el equipo está muestreando.")
            return

        v_promedio = np.mean(y_medido)

        if abs(v_promedio) < 0.01:
            QMessageBox.critical(self, "Error", "El voltaje medido por el ADS es casi 0. Revisa las conexiones físicas o aumenta la escala.")
            return

        nueva_cal = cal_actual * (v_real / v_promedio)

        if canal_idx == 0:
            self.lector.cal_ch1 = nueva_cal
            self.lector.factor_ch1 *= (v_real / v_promedio) 
        else:
            self.lector.cal_ch2 = nueva_cal
            self.lector.factor_ch2 *= (v_real / v_promedio)

        # Guardamos tanto las ganancias como los offsets para no perder datos
        datos_calibracion = {
            "cal_ch1": float(self.lector.cal_ch1),
            "cal_ch2": float(self.lector.cal_ch2),
            "offset_ch1_mv": float(getattr(self.lector, 'offset_ch1_mv', 0.0)),
            "offset_ch2_mv": float(getattr(self.lector, 'offset_ch2_mv', 0.0))
        }
        
        try:
            with open(self.lector.archivo_calibracion, 'w') as f:
                json.dump(datos_calibracion, f, indent=4)
        except Exception as e:
            QMessageBox.warning(self, "Aviso", f"Calibrado en memoria, pero no se pudo guardar el archivo: {e}")

        texto_exito = (f"✅ Ganancia aplicada con éxito.\n"
                       f"V Medido antes: {v_promedio:.4f} V\n"
                       f"Nuevo valor de 'cal_ch{canal_idx+1}': {nueva_cal:.4f}\n"
                       f"(Puedes anotar este valor para guardarlo en tu código)")
        
        self.lbl_resultado.setText(texto_exito)

    def ejecutar_calibracion_offset(self):
        if not self.lector.ser or not self.lector.ser.is_open:
            QMessageBox.warning(self, "Error", "El equipo no está conectado.")
            return

        canal_idx = self.combo_canal.currentIndex()
        N_MUESTRAS = 500 
        
        # 1. Extraer los datos ya procesados (en Voltios)
        if canal_idx == 0:
            y_medido = self.lector.extraer_ventana(self.lector.array_ch1, self.lector._ptr, self.lector._buf_lleno, N_MUESTRAS)
        else:
            y_medido = self.lector.extraer_ventana(self.lector.array_ch2, self.lector._ptr, self.lector._buf_lleno, N_MUESTRAS)

        if len(y_medido) < 10:
            QMessageBox.warning(self, "Error", "No hay suficientes datos.")
            return

        v_promedio = np.mean(y_medido)

        # 2. Acumular el error (convertido a mV) a la constante única del canal
        if canal_idx == 0:
            self.lector.offset_ch1_mv += (v_promedio * 1000.0)
            nuevo_offset = self.lector.offset_ch1_mv
        else:
            self.lector.offset_ch2_mv += (v_promedio * 1000.0)
            nuevo_offset = self.lector.offset_ch2_mv

        # 3. Guardar en JSON de forma plana
        datos_calibracion = {
            "cal_ch1": float(self.lector.cal_ch1),
            "cal_ch2": float(self.lector.cal_ch2),
            "offset_ch1_mv": float(self.lector.offset_ch1_mv),
            "offset_ch2_mv": float(self.lector.offset_ch2_mv)
        }
        
        try:
            with open(self.lector.archivo_calibracion, 'w') as f:
                json.dump(datos_calibracion, f, indent=4)
        except Exception as e:
            QMessageBox.warning(self, "Aviso", f"Error al guardar archivo: {e}")

        self.lbl_resultado.setText(
            f"✅ Offset de cero calibrado.\n"
            f"Error eliminado: {v_promedio*1000:.2f} mV\n"
            f"Offset total guardado para el canal: {nuevo_offset:.2f} mV"
        )