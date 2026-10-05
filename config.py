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

# --- ESCALAS ESTÁNDAR DEL OSCILOSCOPIO ---
# 8 divisiones verticales (4 arriba, 4 abajo)
ESCALAS_V_DIV = [0.1, 0.2, 0.5, 1.0, 2.0, 5.0]

# 10 divisiones horizontales de extremo a extremo
ESCALAS_T_DIV = [1.0, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01]

# --- MAPEO DE PRECISIÓN PGA ---
# Asocia el índice de la escala V/div con el comando G: del ESP32
MAPA_PGA = {
    0: 2,  # 100 mV/div -> PGA 16 (±3.8V Físicos)
    1: 2,  # 200 mV/div -> PGA 16
    2: 2,  # 500 mV/div -> PGA 16
    3: 1,  # 1 V/div    -> PGA 8  (±7.6V Físicos)
    4: 0,  # 2 V/div    -> PGA 4  (±15.3V Físicos)
    5: 0   # 5 V/div    -> PGA 4
}