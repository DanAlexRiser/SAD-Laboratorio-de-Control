# main.py
import sys
import random
import hashlib
import json
import os
import time
from PyQt6.QtWidgets import (QApplication, QMessageBox, QDialog, QVBoxLayout, 
                             QLabel, QLineEdit, QCheckBox, QPushButton, QHBoxLayout)

from gui.ventana_base import OsciloscopioBase
from gui.ventana_avanzada import OsciloscopioInvestigador

SEMILLA_SECRETA = "PROYECTO_SAD_2026"
ARCHIVO_SESION = ".sad_session"

# --- LÓGICA DE CRIPTOGRAFÍA Y SESIÓN ---

def validar_reto_respuesta(reto_generado, clave_ingresada):
    texto = f"{reto_generado}_{SEMILLA_SECRETA}"
    hash_result = hashlib.sha256(texto.encode()).hexdigest()
    numeros = [c for c in hash_result if c.isdigit()]
    clave_esperada = "".join(numeros[:6]).ljust(6, '0')
    return clave_ingresada == clave_esperada

def verificar_sesion_guardada():
    if not os.path.exists(ARCHIVO_SESION):
        return False
    try:
        with open(ARCHIVO_SESION, "r") as f:
            datos = json.load(f)
            
        # Verificar si la sesión ya expiró
        if time.time() > datos.get("expiracion", 0):
            os.remove(ARCHIVO_SESION)
            return False
            
        # Verificar que nadie manipuló el archivo (Firma digital)
        firma_esperada = hashlib.sha256(f"{datos['expiracion']}_{SEMILLA_SECRETA}".encode()).hexdigest()
        if datos.get("firma") == firma_esperada:
            return True
        else:
            return False
    except:
        return False

def guardar_sesion_local():
    # La sesión durará 30 días (30 días * 24 h * 3600 s)
    expiracion = time.time() + (30 * 24 * 3600)
    firma = hashlib.sha256(f"{expiracion}_{SEMILLA_SECRETA}".encode()).hexdigest()
    
    with open(ARCHIVO_SESION, "w") as f:
        json.dump({"expiracion": expiracion, "firma": firma}, f)

# --- VENTANA DE LOGIN PERSONALIZADA ---

class DialogoLogin(QDialog):
    def __init__(self, reto):
        super().__init__()
        self.setWindowTitle("Acceso Restringido")
        self.setFixedSize(350, 180)
        
        layout = QVBoxLayout()
        
        lbl_reto = QLabel(f"RETO DE SEGURIDAD: <b>{reto}</b>")
        lbl_reto.setStyleSheet("font-size: 14px;")
        layout.addWidget(lbl_reto)
        
        layout.addWidget(QLabel("Ingrese la clave generada para este reto:"))
        
        self.input_clave = QLineEdit()
        self.input_clave.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_clave.setStyleSheet("font-size: 14px; padding: 5px;")
        layout.addWidget(self.input_clave)
        
        self.check_recordar = QCheckBox("Recordar sesión en este equipo (30 días)")
        layout.addWidget(self.check_recordar)
        
        btn_layout = QHBoxLayout()
        btn_aceptar = QPushButton("Aceptar")
        btn_cancelar = QPushButton("Cancelar")
        
        btn_aceptar.clicked.connect(self.accept)
        btn_cancelar.clicked.connect(self.reject)
        
        btn_layout.addWidget(btn_aceptar)
        btn_layout.addWidget(btn_cancelar)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)

    def obtener_clave(self):
        return self.input_clave.text().strip()

    def quiere_recordar(self):
        return self.check_recordar.isChecked()

# --- FLUJO PRINCIPAL ---

def elegir_version():
    app = QApplication(sys.argv)
    
    msg = QMessageBox()
    msg.setWindowTitle("Selector de Perfil - SAD")
    msg.setText("¿Qué versión del osciloscopio desea iniciar?")
    btn_estudiante = msg.addButton("Estudiante", QMessageBox.ButtonRole.ActionRole)
    btn_investigador = msg.addButton("Profesor/Investigador", QMessageBox.ButtonRole.ActionRole)
    msg.exec()

    if msg.clickedButton() == btn_estudiante:
        main_window = OsciloscopioBase()
        main_window.show()
        sys.exit(app.exec())
        
    else:
        # 1. Comprobar si ya existe una sesión válida guardada
        if verificar_sesion_guardada():
            main_window = OsciloscopioInvestigador()
            main_window.show()
            sys.exit(app.exec())
            
        # 2. Si no hay sesión válida, pedir credenciales
        reto_actual = random.randint(10000, 99999)
        dialogo = DialogoLogin(reto_actual)
        
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            clave_ingresada = dialogo.obtener_clave()
            
            if validar_reto_respuesta(reto_actual, clave_ingresada):
                # Si el usuario marcó la casilla, guardamos el token local
                if dialogo.quiere_recordar():
                    guardar_sesion_local()
                    
                main_window = OsciloscopioInvestigador()
                main_window.show()
                sys.exit(app.exec())
            else:
                QMessageBox.warning(None, "Acceso Denegado", "Clave incorrecta. El sistema se cerrará.")
                sys.exit()
        else:
            sys.exit()

if __name__ == '__main__':
    elegir_version()