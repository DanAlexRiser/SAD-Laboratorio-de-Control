# core/matematicas.py
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import math

def calcular_fft(y, dt):
    if len(y) < 64: return 0.0, []
    y_det = y - np.mean(y)
    n = len(y_det)
    mag = np.abs(np.fft.rfft(y_det))
    freqs = np.fft.rfftfreq(n, d=dt)
    mag = (mag * 2.0) / n
    mag[freqs < 0.1] = 0
    if np.max(mag) > 0.1:
        return freqs[np.argmax(mag)], mag
    return 0.0, mag

def calcular_desfase_exacto(t, v1, v2):
    t = t - t[0]
    v1_centrada = v1 - np.mean(v1)
    dt = np.mean(np.diff(t))
    Y = np.fft.fft(v1_centrada)
    f_vec = np.fft.fftfreq(len(t), d=dt)

    idx_max = np.argmax(np.abs(Y[:len(Y)//2]))
    f_guess = f_vec[idx_max] if f_vec[idx_max] != 0 else f_vec[1]

    def cost_f(f, t_val, v_val):
        w = 2 * np.pi * f
        X = np.column_stack((np.sin(w*t_val), np.cos(w*t_val), np.ones_like(t_val)))
        c, _, _, _ = np.linalg.lstsq(X, v_val, rcond=None)
        v_fit = np.dot(X, c)
        return np.sum((v_val - v_fit)**2)

    res = minimize(cost_f, x0=[f_guess], args=(t, v1), method='Nelder-Mead')
    f_exacta = np.abs(res.x[0])

    w = 2 * np.pi * f_exacta
    X = np.column_stack((np.sin(w*t), np.cos(w*t), np.ones_like(t)))
    c1, _, _, _ = np.linalg.lstsq(X, v1, rcond=None)
    c2, _, _, _ = np.linalg.lstsq(X, v2, rcond=None)

    phi1 = np.arctan2(c1[1], c1[0])
    phi2 = np.arctan2(c2[1], c2[0])
    desfase_rad = (phi1 - phi2 + np.pi) % (2 * np.pi) - np.pi
    
    return f_exacta, np.degrees(desfase_rad)

def analizar_subamortiguado(t, u, y, porcentaje_histeresis=0.02):
    diff_u = np.diff(u)
    threshold = np.max(np.abs(diff_u)) * 0.5
    steps = np.where(np.abs(diff_u) > threshold)[0]
    if len(steps) == 0: return None
    
    # Ignorar falsos escalones (debouncing)
    steps = steps[np.append(True, np.diff(steps) > 100)]
    
    step_idx = steps[0]
    end_idx = steps[1] if len(steps) > 1 else len(t) - 1

    t_win = t[step_idx:end_idx]
    y_win = y[step_idx:end_idx]
    t_win = t_win - t_win[0]

    y0 = np.mean(y[max(0, step_idx - 50):step_idx]) if step_idx > 50 else y[0]
    yss = np.mean(y_win[-100:]) if len(y_win) > 100 else np.mean(y_win[-10:])

    if abs(np.min(y_win) - y0) > abs(np.max(y_win) - y0):
        ymax = np.min(y_win)
        tp_idx = np.argmin(y_win)
    else:
        ymax = np.max(y_win)
        tp_idx = np.argmax(y_win)

    tp = t_win[tp_idx]
    step_amp = abs(yss - y0)
    if step_amp == 0: return None
    
    Mp = abs(ymax - yss) / step_amp
    if Mp <= 0 or Mp >= 1: return None 

    # Parámetros clásicos
    zeta = -math.log(Mp) / math.sqrt(math.pi**2 + math.log(Mp)**2)
    wd = math.pi / tp if tp > 0 else 0
    wn = wd / math.sqrt(1 - zeta**2) if zeta < 1 else 0
    
    # --- CÁLCULO DE TIEMPO DE ASENTAMIENTO (MÉTODO EMPÍRICO) ---
    histeresis = porcentaje_histeresis * step_amp
    fuera_de_banda = np.where(np.abs(y_win - yss) > histeresis)[0]
    
    if len(fuera_de_banda) > 0:
        ultimo_idx_fuera = fuera_de_banda[-1]
        periodo = t_win[-1]
        tiempo_desde_final = periodo - t_win[ultimo_idx_fuera]
        # ts = Periodo - Tiempo restado desde el final
        ts_calc = periodo - tiempo_desde_final
    else:
        ts_calc = 0
        
    # --- CÁLCULO DE TIEMPO DE SUBIDA ---
    beta = math.acos(zeta) if zeta < 1 else 0
    tr_calc = (math.pi - beta) / wd if wd > 0 else 0

    return {
        "Mp": Mp * 100, "tp": tp, "zeta": zeta, 
        "wd": wd, "wn": wn, "ts": ts_calc, "tr": tr_calc,
        "y0": y0, "yss": yss, "ymax": ymax, "t_step": t[step_idx]
    }

def analizar_sobreamortiguado(t, u, y):
    diff_u = np.diff(u)
    threshold = np.max(np.abs(diff_u)) * 0.5
    steps = np.where(np.abs(diff_u) > threshold)[0]
    if len(steps) == 0: return None
    
    # --- LA CORRECCIÓN MÁGICA AQUÍ TAMBIÉN ---
    steps = steps[np.append(True, np.diff(steps) > 100)]
    
    step_idx = steps[0]
    end_idx = steps[1] if len(steps) > 1 else len(t) - 1

    t_win = t[step_idx:end_idx]
    y_win = y[step_idx:end_idx]
    t_win = t_win - t_win[0]

    y0 = np.mean(y[max(0, step_idx - 50):step_idx]) if step_idx > 50 else y[0]
    yss = np.mean(y_win[-100:]) if len(y_win) > 100 else np.mean(y_win[-10:])

    delta_y = yss - y0
    if delta_y == 0: return None

    target_63 = y0 + 0.632 * delta_y
    tau = 0
    for i, val in enumerate(y_win):
        if (delta_y > 0 and val >= target_63) or (delta_y < 0 and val <= target_63):
            tau = t_win[i]
            break

    K = delta_y / (np.max(u) - np.min(u)) if (np.max(u) - np.min(u)) != 0 else 0
    ts = 4 * tau 

    return {
        "tau": tau, "K": K, "ts": ts, 
        "y0": y0, "yss": yss, "t_step": t[step_idx]
    }