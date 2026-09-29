import serial
import serial.tools.list_ports
import numpy as np
import time
import struct
import json  
import os    
from config import MUESTRAS_MAXIMAS, BAUD_RATE, MUESTRAS_FFT

class LectorSerial:
    def __init__(self):
        self.ser = None
        self.modo_canales = 0
        self.grabando = False
        self.datos_grabados = []
        
        self.archivo_calibracion = "calibracion.json"
        
        # --- TIEMPOS DE MUESTREO ---
        self.tiempo_muestreo = 0.00116      
        self.tiempo_muestreo_ch1 = 0.00116  
        self.tiempo_muestreo_ch2 = 0.00116  
        
        self.cal_ch1 = 14.814
        self.cal_ch2 = 15.199
        self.factor_ch1 = 0.0004629375
        self.factor_ch2 = 0.00047496875
        
        self.offset_ch1_mv = 0.0
        self.offset_ch2_mv = 0.0
        
        self.cargar_calibracion()
        
        self.array_t_mcu = np.zeros(MUESTRAS_MAXIMAS, dtype=np.float32)
        self.array_ch1   = np.zeros(MUESTRAS_MAXIMAS, dtype=np.float32)
        self.array_ch2   = np.zeros(MUESTRAS_MAXIMAS, dtype=np.float32)
        self.array_fft_v = np.zeros(MUESTRAS_FFT, dtype=np.float32)

        self._ptr = 0
        self._ptr_fft = 0
        self._buf_lleno = False
        self._buf_fft_lleno = False
        
        self._buffer_binario = bytearray()
        self.TAMANO_TRAMA = 10 

    def cargar_calibracion(self):
        if os.path.exists(self.archivo_calibracion):
            try:
                with open(self.archivo_calibracion, 'r') as f:
                    datos = json.load(f)
                    self.cal_ch1 = datos.get("cal_ch1", self.cal_ch1)
                    self.cal_ch2 = datos.get("cal_ch2", self.cal_ch2)
                    self.offset_ch1_mv = datos.get("offset_ch1_mv", 0.0)
                    self.offset_ch2_mv = datos.get("offset_ch2_mv", 0.0)
            except Exception:
                pass 
        self.calcular_factores(0)

    def obtener_puertos(self):
        return [p.device for p in serial.tools.list_ports.comports()]

    def conectar(self, puerto):
        if not puerto or puerto == "Ningún puerto encontrado": return False
        try:
            self.ser = serial.Serial(puerto, BAUD_RATE, timeout=0.01)
            self.resetear_buffers()
            return True
        except Exception:
            return False

    def desconectar(self):
        if self.ser:
            self.ser.close()
            self.ser = None

    def calcular_factores(self, g):
        base_multiplier = 0.1875 
        if g == 0:
            base_multiplier = 0.03125
        elif g == 1:
            base_multiplier = 0.015625
        elif g == 2:
            base_multiplier = 0.0078125
            
        self.factor_ch1 = (base_multiplier / 1000.0) * self.cal_ch1
        self.factor_ch2 = (base_multiplier / 1000.0) * self.cal_ch2

    def enviar_comando(self, comando):
        if self.ser and self.ser.is_open:
            self.ser.write((comando + '\n').encode())
            if comando.startswith("G:"):
                try:
                    g = int(comando.split(":")[1])
                    self.calcular_factores(g)
                except ValueError:
                    pass

    def resetear_buffers(self):
        self.array_t_mcu.fill(0.0)
        self.array_ch1.fill(0.0)
        self.array_ch2.fill(0.0)
        self.array_fft_v.fill(0.0)
        self._ptr = self._ptr_fft = 0
        self._buf_lleno = self._buf_fft_lleno = False
        self._buffer_binario.clear()

    def _escribir(self, buf, datos, ptr, es_fft=False):
        n, cap = len(datos), len(buf)
        fin = ptr + n
        if fin <= cap:
            buf[ptr:fin] = datos
        else:
            p = cap - ptr
            buf[ptr:] = datos[:p]
            buf[:fin - cap] = datos[p:]
        nuevo = fin % cap
        if fin >= cap:
            if es_fft: self._buf_fft_lleno = True
            else:      self._buf_lleno = True
        return nuevo

    def extraer_ventana(self, buf, ptr, lleno, n):
        cap = len(buf)
        n = min(n, cap)
        if not lleno: return buf[:ptr][-n:]
        start = (ptr - n) % cap
        if start < ptr: return buf[start:ptr]
        return np.concatenate((buf[start:], buf[:ptr]))

    def leer_puerto(self):
        hay_nuevos = False
        if self.ser and self.ser.is_open:
            n_bytes = self.ser.in_waiting
            if n_bytes:
                datos_crudos = self.ser.read(n_bytes)
                self._buffer_binario.extend(datos_crudos)

                nuevos_t, nuevos_v1, nuevos_v2 = [], [], []
                
                while len(self._buffer_binario) >= self.TAMANO_TRAMA:
                    if self._buffer_binario[0] == 0xAA and self._buffer_binario[1] == 0x55:
                        paquete = self._buffer_binario[:self.TAMANO_TRAMA]
                        del self._buffer_binario[:self.TAMANO_TRAMA]
                        
                        try:
                            sync1, sync2, t_us, raw_ch1, raw_ch2 = struct.unpack('<BB L h h', paquete)
                            
                            # ==========================================
                            # PRINT DE DEPURACIÓN EN EL CMD
                            # ==========================================
                            # print(f"RAW -> CH1: {raw_ch1:6d} | CH2: {raw_ch2:6d}  (t: {t_us} us)")
                            # ==========================================
                            
                            v1 = v2 = 0.0
                            if self.modo_canales in (0, 1): 
                                v1 = (raw_ch1 * self.factor_ch1) - (self.offset_ch1_mv / 1000.0)
                            if self.modo_canales in (0, 2): 
                                v2 = (raw_ch2 * self.factor_ch2) - (self.offset_ch2_mv / 1000.0)

                            nuevos_t.append(t_us)
                            if self.modo_canales in (0, 1): nuevos_v1.append(v1)
                            if self.modo_canales in (0, 2): nuevos_v2.append(v2)
                            
                            if self.grabando:
                                self.datos_grabados.append([t_us / 1_000_000.0, v1, v2])
                        except struct.error:
                            pass
                    else:
                        del self._buffer_binario[:1]

                if nuevos_t:
                    hay_nuevos = True
                    arr_t  = np.asarray(nuevos_t,  dtype=np.float32)
                    arr_v1 = np.asarray(nuevos_v1, dtype=np.float32) if nuevos_v1 else None
                    arr_v2 = np.asarray(nuevos_v2, dtype=np.float32) if nuevos_v2 else None

                    ptr_inicio = self._ptr
                    self._ptr  = self._escribir(self.array_t_mcu, arr_t, ptr_inicio)

                    if arr_v1 is not None:
                        self._escribir(self.array_ch1, arr_v1, ptr_inicio)
                        self._ptr_fft = self._escribir(self.array_fft_v, arr_v1, self._ptr_fft, es_fft=True)

                    if arr_v2 is not None:
                        self._escribir(self.array_ch2, arr_v2, ptr_inicio)
                        if self.modo_canales == 2:
                            self._ptr_fft = self._escribir(self.array_fft_v, arr_v2, self._ptr_fft, es_fft=True)

        return hay_nuevos
    
    def medir_tiempo_muestreo(self):
        if not self.ser or not self.ser.is_open:
            return

        self.ser.reset_input_buffer()
        self._buffer_binario.clear()
        
        tiempos = []
        muestras_necesarias = 2000 
        tiempo_inicio = time.time()
        
        while len(tiempos) < muestras_necesarias:
            if time.time() - tiempo_inicio > 1.0: 
                break
            n_bytes = self.ser.in_waiting
            if n_bytes:
                datos_crudos = self.ser.read(n_bytes)
                self._buffer_binario.extend(datos_crudos)
                while len(self._buffer_binario) >= self.TAMANO_TRAMA:
                    if self._buffer_binario[0] == 0xAA and self._buffer_binario[1] == 0x55:
                        paquete = self._buffer_binario[:self.TAMANO_TRAMA]
                        del self._buffer_binario[:self.TAMANO_TRAMA]
                        try:
                            _, _, t_us, _, _ = struct.unpack('<BB L h h', paquete)
                            tiempos.append(t_us)
                        except struct.error:
                            pass
                    else:
                        del self._buffer_binario[:1]

        if len(tiempos) > 1:
            diferencias_us = np.diff(tiempos)
            promedio_us = np.mean(diferencias_us)
            if promedio_us > 0:
                self.tiempo_muestreo = promedio_us / 1_000_000.0
                if self.modo_canales == 0:
                    self.tiempo_muestreo_ch1 = self.tiempo_muestreo * 2.0
                    self.tiempo_muestreo_ch2 = self.tiempo_muestreo * 2.0
                elif self.modo_canales == 1:
                    self.tiempo_muestreo_ch1 = self.tiempo_muestreo
                    self.tiempo_muestreo_ch2 = 0.0
                elif self.modo_canales == 2:
                    self.tiempo_muestreo_ch1 = 0.0
                    self.tiempo_muestreo_ch2 = self.tiempo_muestreo

        self.resetear_buffers()