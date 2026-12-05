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
import json
import os
import sys
import threading
import time
import traceback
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
_lock = threading.Lock()
_candles_lock = threading.Lock()
_buy_lock = threading.Lock()
TZ = 0
CABECERA = "fecha,activo,direccion,monto,resultado\n"


def stop():
    global _stop
    _stop = True


def _ahora():
    return time.gmtime(time.time() + TZ * 60)


def _hms():
    return time.strftime("%H:%M:%S", _ahora())


def _hhmm():
    return time.strftime("%H:%M", _ahora())


def _csv(files_dir):
    return os.path.join(files_dir, "historial.csv")


def _filas(files_dir):
    ruta = _csv(files_dir)
    if not os.path.exists(ruta):
        return []
    return open(ruta).read().splitlines()[1:]


def resumen(files_dir):
    g = p = 0
    total = 0.0
    for linea in _filas(files_dir):
        try:
            r = float(linea.split(",")[4])
        except Exception:
            continue
        total += r
        if r > 0:
            g += 1
        elif r < 0:
            p += 1
    n = g + p
    pct = (100.0 * g / n) if n else 0.0
    return "Ganadas %d | Perdidas %d | Acierto %.0f%% | Beneficio %+.2f" % (g, p, pct, total)


def curva(files_dir):
    """Beneficio acumulado, uno por operación (JSON)."""
    acum = 0.0
    out = []
    for linea in _filas(files_dir):
        try:
            acum += float(linea.split(",")[4])
        except Exception:
            continue
        out.append(round(acum, 2))
    return json.dumps(out)


def ultimas(files_dir, n=15):
    lineas = _filas(files_dir)
    return "\n".join(lineas[-n:][::-1]) or "Sin operaciones todavía."


def _guardar(files_dir, activo, senal, monto, res):
    ruta = _csv(files_dir)
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a") as f:
        if nuevo:
            f.write(CABECERA)
        f.write("%s,%s,%s,%.2f,%.2f\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S", _ahora()), activo, senal, monto, res))


def _ops_hoy(files_dir):
    hoy = time.strftime("%Y-%m-%d", _ahora())
    return sum(1 for l in _filas(files_dir) if l.startswith(hoy))


def _parse_hora(s):
    try:
        h, m = str(s).strip().split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return None


def _en_horario(hini, hfin):
    if hini is None or hfin is None or hini == hfin:
        return True
    t = _ahora()
    m = t.tm_hour * 60 + t.tm_min
    if hini < hfin:
        return hini <= m < hfin
    return m >= hini or m < hfin


def _cerrar(api):
    def _c():
        try:
            api.api.close()
        except Exception:
            pass
    threading.Thread(target=_c, daemon=True).start()


def _donde():
    try:
        fr = traceback.extract_tb(sys.exc_info()[2])[-1]
        return "%s:%d" % (os.path.basename(fr.filename), fr.lineno)
    except Exception:
        return "?"


def _conectar(email, password, cuenta):
    # La librería guarda la sesión anterior (SSID) a nivel de módulo y la reutiliza
    # aunque el usuario o la contraseña sean otros. Se borra antes de cada conexión.
    try:
        from iqoptionapi import global_value
        global_value.SSID = None
        for nombre in ("check_websocket_if_connect", "websocket_error_reason"):
            if hasattr(global_value, nombre):
                setattr(global_value, nombre, None)
    except Exception:
        pass
    api = IQ_Option(email, password)
    ok, motivo = api.connect()
    if not ok:
        return None, str(motivo)
    # Comprobación extra: la sesión debe pertenecer al email escrito
    try:
        perfil = _con_timeout(api.get_profile_ansyc, 10)
        mail = str((perfil or {}).get("email", "")).strip().lower()
        if mail and mail != str(email).strip().lower():
            _cerrar(api)
            return None, "invalid credentials (la sesión no corresponde a ese email)"
    except Exception:
        pass
    api.change_balance(cuenta)
    return api, ""


def _mensaje_error(motivo):
    m = str(motivo).lower()
    if "invalid" in m or "credential" in m or "password" in m:
        return "Email o contraseña incorrectos."
    if "2fa" in m or "verif" in m:
        return "IQ Option pide verificación en dos pasos; este bot no la soporta."
    return "No se pudo conectar: %s" % motivo


def probar_conexion(email, password, cuenta):
    try:
        api, motivo = _conectar(email, password, cuenta)
        if api is None:
            return "ERR|" + _mensaje_error(motivo)
        saldo = api.get_balance()
        try:
            moneda = api.get_currency()
        except Exception:
            moneda = ""
        _cerrar(api)
        return "OK|%s|%s" % (saldo, moneda)
    except Exception as e:
        return "ERR|%s" % e


def _con_timeout(fn, segundos):
    """Ejecuta fn() en un hilo y lanza TimeoutError si tarda demasiado."""
    caja = {}

    def _t():
        try:
            caja["v"] = fn()
        except Exception as e:
            caja["e"] = e

    h = threading.Thread(target=_t, daemon=True)
    h.start()
    h.join(segundos)
    if h.is_alive():
        raise TimeoutError("tiempo agotado")
    if "e" in caja:
        raise caja["e"]
    return caja.get("v")


def listar_activos(email, password, cuenta, instrumento, mercado):
    """Activos abiertos, de mayor a menor pago. JSON [{n, p}] o 'ERR|...'."""
    api = None
    try:
        api, motivo = _conectar(email, password, cuenta)
        if api is None:
            return "ERR|" + _mensaje_error(motivo)
        quiere_otc = (mercado == "otc")
        res = []
        if instrumento == "digitales":
            datos = _con_timeout(api.get_digital_underlying_list_data, 30)
            lista = (datos or {}).get("underlying", [])
            ahora = time.time()
            nombres = []
            for u in lista:
                n = str(u.get("underlying", ""))
                if not n or n.upper().endswith("-OTC") != quiere_otc:
                    continue
                abierto = False
                for h in u.get("schedule", []):
                    try:
                        if h["open"] <= ahora <= h["close"]:
                            abierto = True
                    except Exception:
                        pass
                if abierto and not u.get("is_suspended"):
                    nombres.append(n)
            for n in nombres[:15]:
                try:
                    pago = _con_timeout(lambda n=n: api.get_digital_current_profit(n, 1), 8)
                except Exception:
                    pago = False
                if pago:
                    pago = float(pago)
                    if pago <= 1:
                        pago *= 100
                    res.append({"n": n, "p": round(pago, 1)})
        else:
            datos = _con_timeout(api.get_all_init_v2, 45)
            if not datos:
                return "ERR|IQ Option no respondió con la lista de activos. Inténtalo de nuevo."
            # "turbo" = binarias de 1 a 5 min
            for aid, a in datos.get("turbo", {}).get("actives", {}).items():
                nombre = str(a.get("name", "")).split(".")[-1]
                if not nombre or not a.get("enabled") or a.get("is_suspended"):
                    continue
                if nombre.upper().endswith("-OTC") != quiere_otc:
                    continue
                try:
                    comision = a["option"]["profit"]["commission"]
                    res.append({"n": nombre, "p": round(100.0 - float(comision), 1)})
                except Exception:
                    continue
        res.sort(key=lambda x: x["p"], reverse=True)
        if not res:
            return "ERR|No hay activos disponibles ahora con esos filtros (mercado cerrado o sin lista OTC)."
        return json.dumps(res)
    except TimeoutError:
        return "ERR|IQ Option tardó demasiado en responder. Inténtalo de nuevo en un momento."
    except Exception as e:
        return "ERR|%s" % e
    finally:
        if api is not None:
            _cerrar(api)


def _calc(win, retorno, monto, amount=None):
    """Beneficio neto de una operación a partir de los datos de IQ Option."""
    try:
        base = float(amount) if amount else float(monto)
    except Exception:
        base = float(monto)
    w = str(win or "").lower()
    if w in ("loose", "loss", "lose"):
        return -base
    if w == "equal":
        return 0.0
    try:
        return float(retorno) - base
    except Exception:
        return None


def _res_async(api, id_op, monto):
    try:
        o = api.get_async_order(id_op)
    except Exception:
        return None
    if not isinstance(o, dict):
        return None
    cerrado = (o.get("option-closed") or {}).get("msg") or {}
    if not cerrado:
        return None
    abierto = (o.get("option-opened") or {}).get("msg") or {}
    retorno = cerrado.get("profit_amount", cerrado.get("win_amount"))
    return _calc(cerrado.get("win"), retorno, monto, abierto.get("amount") or cerrado.get("amount"))


def _cerradas(api):
    try:
        datos = _con_timeout(lambda: api.get_optioninfo_v2(30), 20)
    except Exception:
        return []
    if not isinstance(datos, dict):
        return []
    lista = datos.get("closed_options")
    if lista is None:
        lista = (datos.get("msg") or {}).get("closed_options")
    return lista or []


def _res_lista(lista, id_op, monto):
    for o in lista:
        ids = o.get("id") or []
        if any(str(i) == str(id_op) for i in ids):
            return _calc(o.get("win"), o.get("win_amount"), monto, o.get("amount"))
    return None


def run_bot(config_json, files_dir, logger):
    """Llamado desde Android. logger = servicio Kotlin (log, alerta, stats)."""
    global _stop, TZ, TOLERANCIA, MIN_SEPARACION, MAX_SEPARACION, VELAS_HISTORIAL
    _stop = False
    c = json.loads(config_json)
    log = logger.log

    TZ = int(c.get("tz", 0))
    TOLERANCIA = float(c["tol"])
    MIN_SEPARACION = int(c["minsep"])
    MAX_SEPARACION = int(c["maxsep"])
    VELAS_HISTORIAL = max(200, 2 * MAX_SEPARACION + 60)
    instrumento = c["instrumento"]
    cuenta = c["cuenta"]
    monto = float(c["monto"])
    stop_loss = float(c["sl"])
    take_profit = float(c["tp"])
    exp = int(c["exp"])
    if instrumento == "digitales":
        if exp not in (1, 5, 15):
            log("Digitales solo admiten 1, 5 o 15 min; uso 1 min.")
            exp = 1
    elif not 1 <= exp <= 3:
        log("Expiración fuera de 1-3 min; uso 1 min.")
        exp = 1
    activos = [a.strip().upper() for a in str(c["activos"]).split(",") if a.strip()][:6]
    max_simul = max(1, int(c["simul"]))
    max_perd = int(c["maxperd"])
    pausa_min = int(c["pausa"])
    max_ops = int(c["maxops"])
    reposo_min = max(0, int(c.get("reposo", 15)))
    hini = _parse_hora(c.get("hini", ""))
    hfin = _parse_hora(c.get("hfin", ""))

    api, motivo = _conectar(c["email"], c["password"], cuenta)
    if api is None:
        log(_mensaje_error(motivo))
        return
    log("Conectado a %s. Saldo: %s" % (cuenta, api.get_balance()))
    log("%s | %s | exp %d min | sep %d-%d min | simultáneas %d | reposo %d min" % (
        instrumento, ", ".join(activos), exp, MIN_SEPARACION, MAX_SEPARACION, max_simul, reposo_min))
    if hini is not None and hfin is not None:
        log("Horario: %s - %s" % (c["hini"], c["hfin"]))
    logger.stats(resumen(files_dir))

    est = {"abiertas": set(), "pl": 0.0, "seguidas": 0, "pausa_hasta": 0.0,
           "ops": _ops_hoy(files_dir)}
    pend = {}     # id de operación -> datos, esperando resultado
    reposo = {}   # activo -> hora hasta la que no se analiza
    hilos = []

    def abrir(activo, senal):
        ok = False
        id_op = None
        try:
            with _buy_lock:
                if instrumento == "digitales":
                    ok, id_op = api.buy_digital_spot_v2(activo, monto, senal, exp)
                else:
                    ok, id_op = api.buy(monto, activo, senal, exp)
        except Exception as e:
            log("Error abriendo %s: %s" % (activo, e))
        if ok and id_op:
            with _lock:
                pend[id_op] = {"activo": activo, "senal": senal, "t": time.time(), "exp": exp}
            log("[%s] %s %s abierta (id %s)." % (_hms(), activo, senal.upper(), id_op))
        else:
            log("No se pudo abrir la operación en %s: %s" % (activo, id_op))
            with _lock:
                est["abiertas"].discard(activo)
                reposo.pop(activo, None)

    def registrar(info, res):
        activo, senal = info["activo"], info["senal"]
        pausar = False
        with _lock:
            est["abiertas"].discard(activo)
            est["pl"] += res
            est["ops"] += 1
            if res < 0:
                est["seguidas"] += 1
            elif res > 0:
                est["seguidas"] = 0
            if max_perd > 0 and est["seguidas"] >= max_perd:
                pausar = True
                est["pausa_hasta"] = time.time() + pausa_min * 60
                est["seguidas"] = 0
        _guardar(files_dir, activo, senal, monto, res)
        estado = "GANADA" if res > 0 else ("PERDIDA" if res < 0 else "EMPATE")
        log("[%s] %s %s %s: %+.2f" % (_hms(), activo, senal.upper(), estado, res))
        logger.alerta("Operación %s" % estado, "%s %s: %+.2f" % (activo, senal.upper(), res))
        logger.stats(resumen(files_dir))
        if pausar:
            log("Pausa de %d min por %d pérdidas seguidas." % (pausa_min, max_perd))
            logger.alerta("Pausa activada", "%d pérdidas seguidas: pausa de %d min" % (max_perd, pausa_min))

    def resolver():
        """Busca el resultado de las operaciones abiertas (se llama desde el hilo principal)."""
        with _lock:
            ids = list(pend.keys())
        cache = None
        for id_op in ids:
            info = pend.get(id_op)
            if info is None:
                continue
            res = None
            try:
                if instrumento == "digitales":
                    ok, win = api.check_win_digital_v2(id_op)
                    if ok:
                        res = float(win) if win is not None else 0.0
                else:
                    res = _res_async(api, id_op, monto)
                    if res is None:
                        if cache is None:
                            cache = _cerradas(api)
                        res = _res_lista(cache, id_op, monto)
            except Exception:
                res = None
            edad = time.time() - info["t"]
            if res is None:
                if edad > info["exp"] * 60 + 600:
                    log("No pude leer el resultado de %s (id %s). Revísalo en IQ Option." % (info["activo"], id_op))
                    with _lock:
                        pend.pop(id_op, None)
                        est["abiertas"].discard(info["activo"])
                elif edad > info["exp"] * 60 + 90 and not info.get("avisado"):
                    info["avisado"] = True
                    vistos = [o.get("id") for o in (cache or [])[:3]]
                    log("Esperando resultado de %s (id %s). Cerradas vistas: %s" % (info["activo"], id_op, vistos))
                continue
            with _lock:
                pend.pop(id_op, None)
            registrar(info, res)

    procesada = {}
    avisados = set()
    ultimo_estado = 0.0
    ultimo_res = 0.0
    while not _stop:
        with _lock:
            pl = est["pl"]
        if pl <= -stop_loss or pl >= take_profit:
            log("Límite de sesión alcanzado (%+.2f). Fin." % pl)
            logger.alerta("Límite de sesión", "Resultado: %+.2f" % pl)
            break

        t_fin = time.time() + TIMEFRAME - (time.time() % TIMEFRAME) + 0.5
        while time.time() < t_fin and not _stop:
            time.sleep(0.5)
            if pend and time.time() - ultimo_res >= 10 and t_fin - time.time() > 8:
                ultimo_res = time.time()
                try:
                    resolver()
                except Exception as e:
                    log("Error leyendo resultados: %s (%s)" % (e, _donde()))
        if _stop:
            break

        try:
            if not api.check_connect():
                log("Reconectando...")
                api.connect()
                api.change_balance(cuenta)
        except Exception as e:
            log("Error de conexión: %s" % e)

        for activo in activos:
            if _stop:
                break
            if time.time() < reposo.get(activo, 0):
                continue  # activo en reposo tras operar
            try:
                def _velas(a=activo):
                    with _candles_lock:
                        return api.get_candles(a, TIMEFRAME, VELAS_HISTORIAL + 1, time.time())

                velas = _con_timeout(_velas, 30)
                if not velas:
                    if activo not in avisados:
                        avisados.add(activo)
                        log("%s: sin datos de velas (¿activo no soportado o cerrado?)." % activo)
                    continue
                velas = sorted(velas, key=lambda v: v["from"])[:-1]
                if len(velas) < 30 or procesada.get(activo) == velas[-1]["from"]:
                    continue
                procesada[activo] = velas[-1]["from"]

                senal = buscar_senal(velas)
                if not senal:
                    continue
                log("[%s] %s: tercer toque -> %s" % (_hms(), activo, senal.upper()))

                motivo_no = None
                with _lock:
                    if not _en_horario(hini, hfin):
                        motivo_no = "fuera de horario"
                    elif est["pl"] <= -stop_loss or est["pl"] >= take_profit:
                        motivo_no = "límite de sesión alcanzado"
                    elif time.time() < est["pausa_hasta"]:
                        motivo_no = "bot en pausa"
                    elif max_ops > 0 and est["ops"] + len(est["abiertas"]) >= max_ops:
                        motivo_no = "límite de operaciones del día"
                    elif len(est["abiertas"]) >= max_simul:
                        motivo_no = "máximo de operaciones simultáneas"
                    elif activo in est["abiertas"]:
                        motivo_no = "ya hay una operación abierta en este activo"
                    else:
                        est["abiertas"].add(activo)
                        reposo[activo] = time.time() + reposo_min * 60
                if motivo_no:
                    log("Señal ignorada: %s." % motivo_no)
                    continue

                logger.alerta("Señal %s" % senal.upper(), "%s: tercer toque, abriendo operación" % activo)
                h = threading.Thread(target=abrir, args=(activo, senal), daemon=True)
                h.start()
                hilos.append(h)
                if reposo_min > 0:
                    log("%s en reposo %d min." % (activo, reposo_min))
            except Exception as e:
                log("Error analizando %s: %s (%s)" % (activo, e, _donde()))
                continue

        if time.time() - ultimo_estado >= 300:
            ultimo_estado = time.time()
            with _lock:
                pl = est["pl"]
                ab = len(est["abiertas"])
            rep = [a for a in activos if reposo.get(a, 0) > time.time()]
            log("[%s] Analizando %s - abiertas %d - reposo: %s - sesión %+.2f" % (
                _hhmm(), ", ".join(activos), ab, ", ".join(rep) or "ninguno", pl))

    # Fin: esperar el resultado de las operaciones que sigan abiertas
    for h in hilos:
        h.join(timeout=60)
    with _lock:
        n = len(pend)
    if n:
        log("Esperando el resultado de %d operación(es) abierta(s)..." % n)
    while True:
        with _lock:
            vivos = list(pend.values())
        if not vivos:
            break
        if time.time() > max(i["t"] + i["exp"] * 60 + 150 for i in vivos):
            log("No esperé más: %d operación(es) sin resultado. Revísalas en IQ Option." % len(vivos))
            break
        try:
            resolver()
        except Exception as e:
            log("Error leyendo resultados: %s (%s)" % (e, _donde()))
        time.sleep(3)
    logger.stats(resumen(files_dir))
    _cerrar(api)
