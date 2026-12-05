"""
Estrategia: tercer toque en soporte / resistencia (IQ Option)

- Los toques deben estar separados entre 20 y 60 minutos (velas de 1 min).
- Soporte: 2 toques previos en zona baja. Línea = parte inferior del CUERPO
  de la vela que llegó más abajo. Al tercer toque -> CALL en la vela siguiente.
- Resistencia: 2 toques previos en zona alta. Línea = parte superior del CUERPO
  de la vela que llegó más arriba. Al tercer toque -> PUT en la vela siguiente.

Requisitos:  pip install git+https://github.com/iqoptionapi/iqoptionapi.git
Uso:         IQ_EMAIL=... IQ_PASS=... python iq_tercer_toque.py

AVISO: librería no oficial, puede romperse o ir contra los términos de la
plataforma. Úsalo SOLO en cuenta PRACTICE hasta validar. Alto riesgo.
"""
import os
import time
from iqoptionapi.stable_api import IQ_Option

# ------------------ CONFIGURACIÓN ------------------
ACTIVOS = ["EURUSD"]         # añade más: ["EURUSD", "GBPUSD"]
TIMEFRAME = 60               # velas japonesas de 1 minuto (no cambiar: la separación se mide en velas = minutos)
EXPIRACION = 1               # minutos
MONTO = 1.0                  # monto por operación
STOP_LOSS = 10.0             # pérdida diaria máxima
TAKE_PROFIT = 10.0           # ganancia diaria objetivo
VELAS_HISTORIAL = 200        # velas de 1 min a analizar (cubre 2 separaciones de hasta 60 min)
VENTANA_PIVOTE = 3           # velas a cada lado para detectar un pivote
TOLERANCIA = 0.00015         # tolerancia de "toque" (precio; 1.5 pips en EURUSD)
MIN_SEPARACION = 20          # minutos (velas de 1 min) mínimos entre toques
MAX_SEPARACION = 60          # minutos (velas de 1 min) máximos entre toques
# ---------------------------------------------------


def pivotes(velas, tipo):
    """Índices de pivotes bajos ('min') o altos ('max') ya confirmados."""
    k = VENTANA_PIVOTE
    res = []
    for i in range(k, len(velas) - k):
        if tipo == "min":
            v = velas[i]["min"]
            if all(v <= velas[j]["min"] for j in range(i - k, i + k + 1)):
                res.append(i)
        else:
            v = velas[i]["max"]
            if all(v >= velas[j]["max"] for j in range(i - k, i + k + 1)):
                res.append(i)
    return res


def linea_valida(velas, desde, linea, tipo):
    """Ninguna vela entre el primer toque y ahora debe haber cerrado más allá de la línea."""
    for v in velas[desde:-1]:
        if tipo == "soporte" and v["close"] < linea - TOLERANCIA:
            return False
        if tipo == "resistencia" and v["close"] > linea + TOLERANCIA:
            return False
    return True


def buscar_senal(velas):
    """
    velas: lista de velas CERRADAS (la última es la candidata a 3er toque).
    Devuelve 'call', 'put' o None.
    """
    ultima = velas[-1]
    previas = velas[:-1]

    # ---- SOPORTE ----
    pv = pivotes(previas, "min")
    if len(pv) >= 2:
        for a in range(len(pv) - 1, 0, -1):
            i2 = pv[a]
            for b in range(a - 1, -1, -1):
                i1 = pv[b]
                if not (MIN_SEPARACION <= i2 - i1 <= MAX_SEPARACION):
                    continue
                if abs(previas[i1]["min"] - previas[i2]["min"]) > TOLERANCIA * 3:
                    continue
                # vela que llegó más abajo -> parte baja de su CUERPO
                v_bajo = min((previas[i1], previas[i2]), key=lambda v: v["min"])
                linea = min(v_bajo["open"], v_bajo["close"])
                if not linea_valida(velas, i1, linea, "soporte"):
                    continue
                toca = ultima["min"] <= linea + TOLERANCIA
                no_rompe = ultima["close"] >= linea - TOLERANCIA
                if toca and no_rompe and MIN_SEPARACION <= len(velas) - 1 - i2 <= MAX_SEPARACION:
                    return "call"

    # ---- RESISTENCIA ----
    pv = pivotes(previas, "max")
    if len(pv) >= 2:
        for a in range(len(pv) - 1, 0, -1):
            i2 = pv[a]
            for b in range(a - 1, -1, -1):
                i1 = pv[b]
                if not (MIN_SEPARACION <= i2 - i1 <= MAX_SEPARACION):
                    continue
                if abs(previas[i1]["max"] - previas[i2]["max"]) > TOLERANCIA * 3:
                    continue
                # vela que llegó más arriba -> parte alta de su CUERPO
                v_alto = max((previas[i1], previas[i2]), key=lambda v: v["max"])
                linea = max(v_alto["open"], v_alto["close"])
                if not linea_valida(velas, i1, linea, "resistencia"):
                    continue
                toca = ultima["max"] >= linea - TOLERANCIA
                no_rompe = ultima["close"] <= linea + TOLERANCIA
                if toca and no_rompe and MIN_SEPARACION <= len(velas) - 1 - i2 <= MAX_SEPARACION:
                    return "put"
    return None



_stop = False


def stop():
    global _stop
    _stop = True


def run_bot(email, password, cuenta, monto, stop_loss, take_profit, logger):
    """Llamado desde Android. logger es el servicio Kotlin (método log)."""
    global _stop, MONTO, STOP_LOSS, TAKE_PROFIT
    _stop = False
    MONTO, STOP_LOSS, TAKE_PROFIT = monto, stop_loss, take_profit
    log = logger.log

    api = IQ_Option(email, password)
    ok, motivo = api.connect()
    if not ok:
        log("No se pudo conectar: %s" % motivo)
        return
    api.change_balance(cuenta)
    saldo_inicial = api.get_balance()
    log("Conectado a %s. Saldo: %s" % (cuenta, saldo_inicial))

    procesada = {}
    while not _stop:
        beneficio = api.get_balance() - saldo_inicial
        if beneficio <= -STOP_LOSS or beneficio >= TAKE_PROFIT:
            log("Límite diario alcanzado (%+.2f). Fin." % beneficio)
            break

        espera = TIMEFRAME - (time.time() % TIMEFRAME) + 0.5
        t_fin = time.time() + espera
        while time.time() < t_fin and not _stop:
            time.sleep(0.5)
        if _stop:
            break

        for activo in ACTIVOS:
            try:
                velas = api.get_candles(activo, TIMEFRAME, VELAS_HISTORIAL + 1, time.time())
            except Exception as e:
                log("%s error velas: %s" % (activo, e))
                continue
            velas = sorted(velas, key=lambda v: v["from"])[:-1]
            if len(velas) < 30 or procesada.get(activo) == velas[-1]["from"]:
                continue
            procesada[activo] = velas[-1]["from"]

            senal = buscar_senal(velas)
            if not senal:
                continue
            log("[%s] %s: tercer toque -> %s" % (time.strftime("%H:%M:%S"), activo, senal.upper()))
            ok, id_op = api.buy(monto, activo, senal, EXPIRACION)
            if not ok:
                log("No se pudo abrir la operación: %s" % id_op)
                continue
            log("Resultado: %+.2f" % api.check_win_v3(id_op))
