import ccxt
import requests
import time
import statistics
import math
import os
from dotenv import load_dotenv

# =========================
# CARGAR VARIABLES DE ENTORNO
# =========================
load_dotenv()

import os
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
    raise Exception("❌ TOKENS DE TELEGRAM NO CONFIGURADOS EN .env")

if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
    raise Exception("❌ TOKENS DE TELEGRAM NO CONFIGURADOS EN .env")

# =========================
# CONEXION BINANCE (MODO PUBLICO)
# =========================
exchange = ccxt.binance({
    "enableRateLimit": True,
})

SYMBOL = "BTC/USDT"
TIMEFRAME = "1m"

# =========================
# TELEGRAM
# =========================
def enviar(msg):
    """Enviar mensaje a Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "parse_mode": "HTML"
    }
    try:
        requests.post(url, data=data, timeout=10)
        print("✅ Mensaje enviado a Telegram")
    except Exception as e:
        print(f"❌ Error enviando a Telegram: {e}")

# =========================
# PRECIO ACTUAL
# =========================
def precio():
    """Obtener precio actual de BTC"""
    try:
        ticker = exchange.fetch_ticker(SYMBOL)
        return ticker["last"]
    except Exception as e:
        print(f"❌ Error obteniendo precio: {e}")
        return None

# =========================
# VELAS (OHLCV)
# =========================
def velas(n):
    """Obtener n velas históricas"""
    try:
        return exchange.fetch_ohlcv(SYMBOL, TIMEFRAME, limit=n)
    except Exception as e:
        print(f"❌ Error obteniendo velas: {e}")
        return None

# =========================
# CONTEXTO DE TENDENCIA (2 HORAS)
# =========================
def contexto():
    """Analizar tendencia de las últimas 2 horas"""
    v = velas(120)
    if not v:
        return None, "ERROR"
    
    closes = [x[4] for x in v]
    precio_actual = closes[-1]
    media = statistics.mean(closes)
    
    if precio_actual > media * 1.001:  # 0.1% por encima
        tendencia = "📈 ALCISTA"
    elif precio_actual < media * 0.999:  # 0.1% por debajo
        tendencia = "📉 BAJISTA"
    else:
        tendencia = "⚖️ NEUTRAL"
    
    return precio_actual, tendencia

# =========================
# MOMENTUM (6 velas)
# =========================
def modelo_momentum():
    """Analizar momentum de últimas 6 velas"""
    v = velas(6)
    if not v:
        return "NEUTRAL"
    
    c1 = v[-1][4] - v[-2][4]  # Cambio última vela
    c5 = v[-1][4] - v[0][4]    # Cambio últimas 5 velas
    
    if c1 > 0 and c5 > 0:
        return "LONG"
    if c1 < 0 and c5 < 0:
        return "SHORT"
    return "NEUTRAL"

# =========================
# ORDERBOOK (Libro de órdenes)
# =========================
def modelo_orderbook():
    """Analizar volumen en libro de órdenes"""
    try:
        book = exchange.fetch_order_book(SYMBOL, limit=100)
        bids = book["bids"]
        asks = book["asks"]
        
        vol_bids = sum([b[1] for b in bids[:20]])  # Top 20 órdenes
        vol_asks = sum([a[1] for a in asks[:20]])
        
        if vol_bids > vol_asks * 1.2:  # 20% más volumen compra
            return "LONG"
        if vol_asks > vol_bids * 1.2:  # 20% más volumen venta
            return "SHORT"
        return "NEUTRAL"
    except Exception as e:
        print(f"❌ Error en orderbook: {e}")
        return "NEUTRAL"

# =========================
# MICRO MOVIMIENTO (3 velas)
# =========================
def micro_movimiento():
    """Detectar micro movimientos bruscos"""
    v = velas(3)
    if not v:
        return "NONE"
    
    p1 = v[-2][4]
    p2 = v[-1][4]
    cambio = (p2 - p1) / p1 * 100  # Porcentaje
    
    if cambio > 0.15:  # 0.15% arriba
        return "UP"
    if cambio < -0.15:  # 0.15% abajo
        return "DOWN"
    return "NONE"

# =========================
# MODELO ESTADISTICO (300 velas)
# =========================
def modelo_estadistico():
    """Modelo probabilístico basado en cambios"""
    v = velas(300)
    if not v:
        return "NEUTRAL", 50
    
    closes = [x[4] for x in v]
    cambios = []
    
    for i in range(1, len(closes)):
        cambios.append(closes[i] - closes[i-1])
    
    media = statistics.mean(cambios)
    try:
        dev = statistics.stdev(cambios)
    except:
        dev = 1
    
    ultimo = cambios[-1]
    z = (ultimo - media) / dev if dev != 0 else 0
    
    # Función sigmoide para probabilidad
    prob_up = 1 / (1 + math.exp(-z))
    prob_down = 1 - prob_up
    
    if prob_up > 0.65:
        return "LONG", int(prob_up * 100)
    if prob_down > 0.65:
        return "SHORT", int(prob_down * 100)
    
    return "NEUTRAL", 50

# =========================
# ESTIMADOR DE MOVIMIENTO
# =========================
def estimar_movimiento():
    """Estimar movimiento esperado próximos minutos"""
    v = velas(120)
    if not v:
        return 0, "ERROR"
    
    highs = [x[2] for x in v]
    lows = [x[3] for x in v]
    closes = [x[4] for x in v]
    vols = [x[5] for x in v]
    
    precio_actual = closes[-1]
    
    # ATR (Average True Range)
    rangos = []
    for i in range(len(highs)):
        rangos.append(highs[i] - lows[i])
    atr = statistics.mean(rangos)
    volatilidad = (atr / precio_actual) * 100  # Porcentaje
    
    # Impulso últimas 10 velas
    impulso = (closes[-1] - closes[-10]) / closes[-10] * 100
    
    # Volumen relativo
    vol_actual = vols[-1]
    vol_prom = statistics.mean(vols[-20:])  # Promedio últimas 20
    factor_vol = vol_actual / vol_prom if vol_prom > 0 else 1
    
    # Movimiento estimado (fórmula empírica)
    movimiento = abs(volatilidad * 0.5 + impulso * 0.3 + (factor_vol - 1) * 0.2)
    
    if movimiento < 0.15:
        tipo = "⚪ SIN MOVIMIENTO"
    elif movimiento < 0.5:
        tipo = "🟡 MICRO SCALP"
    elif movimiento < 1:
        tipo = "🟢 SCALPING MEDIO"
    elif movimiento < 2:
        tipo = "🔵 MOVIMIENTO FUERTE"
    else:
        tipo = "🔴 MOVIMIENTO GRANDE"
    
    return round(movimiento, 2), tipo

# =========================
# MOTOR DE DECISION
# =========================
def decision():
    """Sistema de votación para señales"""
    votos_long = 0
    votos_short = 0
    
    m1 = modelo_momentum()
    m2 = modelo_orderbook()
    m3, prob = modelo_estadistico()
    micro = micro_movimiento()
    
    # Votación
    if m1 == "LONG": votos_long += 1
    if m1 == "SHORT": votos_short += 1
    
    if m2 == "LONG": votos_long += 1
    if m2 == "SHORT": votos_short += 1
    
    if m3 == "LONG": votos_long += 1
    if m3 == "SHORT": votos_short += 1
    
    if micro == "UP": votos_long += 0.5
    if micro == "DOWN": votos_short += 0.5
    
    # Decisión con consenso y probabilidad
    if votos_long >= 2 and prob > 60:
        return "📈 COMPRA"
    if votos_short >= 2 and prob > 60:
        return "📉 VENTA"
    
    return "⏸️ ESPERAR"

# =========================
# REPORTE COMPLETO
# =========================
def reporte():
    """Generar reporte completo del mercado"""
    precio_actual, tendencia = contexto()
    if not precio_actual:
        return "ERROR OBTENIENDO DATOS"
    
    señal = decision()
    mov, tipo = estimar_movimiento()
    
    # Obtener RSI aproximado (cálculo simple)
    v = velas(14)
    if v:
        closes = [x[4] for x in v]
        ganancias = []
        perdidas = []
        for i in range(1, len(closes)):
            cambio = closes[i] - closes[i-1]
            if cambio > 0:
                ganancias.append(cambio)
            else:
                perdidas.append(abs(cambio))
        
        avg_ganancia = statistics.mean(ganancias) if ganancias else 0
        avg_perdida = statistics.mean(perdidas) if perdidas else 1
        rs = avg_ganancia / avg_perdida if avg_perdida > 0 else 1
        rsi = 100 - (100 / (1 + rs))
    else:
        rsi = 50
    
    # Formatear mensaje para Telegram
    msg = f"""
<b>🤖 BTC QUANT ENGINE</b>

💰 <b>Precio:</b> ${precio_actual:,.2f}

📊 <b>Tendencia 2h:</b> {tendencia}
📈 <b>RSI (14):</b> {rsi:.1f}

🎯 <b>Movimiento esperado:</b> {mov}%
<b>Tipo:</b> {tipo}

⚡ <b>Señal:</b> <b>{señal}</b>

🕐 {time.strftime('%H:%M:%S')}
#BTC #Trading #Análisis
"""
    
    print(msg)
    return msg, señal

# =========================
# LOOP PRINCIPAL (MODO NOTIFICACIONES)
# =========================
print("="*50)
print("🤖 BOT DE ANÁLISIS BTC INICIADO")
print("📱 Modo: Solo notificaciones Telegram")
print("⏱️  Análisis cada 5 minutos")
print("="*50)

# Enviar mensaje de inicio
enviar("🚀 <b>BOT DE ANÁLISIS BTC INICIADO</b>\nMonitoreando mercado en tiempo real")

ultimo_reporte = time.time()
ultima_señal = ""
conteo_señal = 0

while True:
    try:
        # Generar reporte
        msg, señal = reporte()
        
        # Enviar siempre cada hora (resumen)
        if time.time() - ultimo_reporte > 3600:  # 1 hora
            enviar(msg)
            ultimo_reporte = time.time()
        
        # Enviar si hay señal NUEVA
        if señal != "⏸️ ESPERAR" and señal != ultima_señal:
            enviar(f"🔔 <b>¡NUEVA SEÑAL!</b>\n{msg}")
            ultima_señal = señal
            conteo_señal = 0
        elif señal != "⏸️ ESPERAR":
            conteo_señal += 1
            # Re-enviar cada 3 veces la misma señal si persiste
            if conteo_señal >= 3:
                enviar(f"🔄 <b>SEÑAL CONFIRMADA</b>\n{msg}")
                conteo_señal = 0
        
        # Esperar 5 minutos
        time.sleep(300)  # 300 segundos = 5 minutos
        
    except KeyboardInterrupt:
        print("\n👋 Bot detenido por usuario")
        enviar("🛑 <b>BOT DETENIDO</b>")
        break
        
    except Exception as e:
        error_msg = f"❌ Error en bot: {str(e)}"
        print(error_msg)
        enviar(error_msg)
        time.sleep(60)  # Esperar 1 minuto si hay error