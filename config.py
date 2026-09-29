# config.py
import pyqtgraph as pg

# --- CONFIGURACIÓN DE GRÁFICOS ---
pg.setConfigOption('antialias', False)
pg.setConfigOption('useOpenGL', True)

# --- HARDWARE ---
BAUD_RATE = 921600

# --- SOFTWARE ---
TIEMPO_MAXIMO_MEMORIA = 10.0
MUESTRAS_MAXIMAS = 65000
MUESTRAS_FFT = 4096 
MAX_PUNTOS_DISPLAY = 1200 

LIMITES_ESCALA = [15.36, 7.68, 3.84]
TIEMPOS_PANTALLA = [0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]