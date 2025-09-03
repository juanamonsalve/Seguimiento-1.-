from machine import Pin
import machine # Módulo necesario para el acceso a registros
import time, random

# Configuración de Hardware
PINES = {'salidas': [12, 13, 14, 15], 'j1': [25, 26, 27, 32], 'j2': [19, 21, 22, 23], 'inicio': 16, 'modo': 17}
# Configuración para registros
GPIO_OUT_W1TS_REG = 0x3FF44008 #para encender 
GPIO_OUT_W1TC_REG = 0x3FF4400C #para apagarD
MASCARAS_ESTIMULOS = [(1 << p) for p in PINES['salidas']]
for p in PINES['salidas']: Pin(p, Pin.OUT) # Inicializa los pines como salida

BOTONES = {
    "Jugador1": [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in PINES['j1']],
    "Jugador2": [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in PINES['j2']],
    "inicio": Pin(PINES['inicio'], Pin.IN, Pin.PULL_DOWN),
    "modo": Pin(PINES['modo'], Pin.IN, Pin.PULL_DOWN)
}

# Control de Juego y Estados Globales
simon_dice_modo = False
cambio_modo_pendiente = False
juego_detenido = False
ultimo_tiempo_interrupcion = 0

# Interrupciones
def isr_modo(pin):
    global simon_dice_modo, cambio_modo_pendiente, ultimo_tiempo_interrupcion
    tiempo_actual = time.ticks_ms()
    if tiempo_actual - ultimo_tiempo_interrupcion > 300:
        simon_dice_modo = not simon_dice_modo
        cambio_modo_pendiente = True
        ultimo_tiempo_interrupcion = tiempo_actual

def isr_inicio_parada(pin):
    global juego_detenido
    juego_detenido = True

BOTONES["modo"].irq(trigger=Pin.IRQ_RISING, handler=isr_modo)

# Funciones de Ayuda (con Registros)
def activar_estimulo(idx, estado):
    mascara = MASCARAS_ESTIMULOS[idx]
    machine.mem32[GPIO_OUT_W1TS_REG if estado else GPIO_OUT_W1TC_REG] = mascara

def apagar_estimulos():
    machine.mem32[GPIO_OUT_W1TC_REG] = sum(MASCARAS_ESTIMULOS)

def esperar_pulsacion(jugador):
    botones_jugador = BOTONES[f"Jugador{jugador}"]
    while any(b.value() for b in botones_jugador): time.sleep_ms(10)
    while True:
        if juego_detenido: return None
        for i, b in enumerate(botones_jugador):
            if b.value():
                time.sleep_ms(20)
                if b.value():
                    while b.value(): pass
                    return i

# Lógica de Juego
def juego_reflejos(jugadores):
    puntuaciones, ronda = {1: 0, 2: 0}, 1
    while not (simon_dice_modo or juego_detenido):
        apagar_estimulos()
        print(f"\n--- Ronda {ronda} ---")
        time.sleep(random.uniform(1, 4))
        if simon_dice_modo or juego_detenido: break
        
        estimulo_idx = random.randint(0, 3)
        activar_estimulo(estimulo_idx, 1)
        t0 = time.ticks_ms()
        time.sleep(0.2)
        activar_estimulo(estimulo_idx, 0)
        
        primer_jugador = None
        while primer_jugador is None:
            if simon_dice_modo or juego_detenido: break
            for p_num, p_key in enumerate(["Jugador1", "Jugador2"][:jugadores], 1):
                for i, btn in enumerate(BOTONES[p_key]):
                    if btn.value():
                        primer_jugador = {'jugador': p_num, 'boton': i, 'tiempo': time.ticks_diff(time.ticks_ms(), t0)}
                        break
                if primer_jugador: break
        
        if primer_jugador is None: continue
        
        acierto = primer_jugador['boton'] == estimulo_idx
        puntuaciones[primer_jugador['jugador']] += 1 if acierto else -1
        print(f"J{primer_jugador['jugador']} {'acertó' if acierto else 'erró'}! T: {primer_jugador['tiempo']}ms. Puntos: {puntuaciones[1]}" + (f"|J2:{puntuaciones[2]}" if jugadores == 2 else ""))
        while BOTONES[f"Jugador{primer_jugador['jugador']}"][primer_jugador['boton']].value(): pass
        ronda += 1
    print("\n--- Juego Terminado / Detenido ---")

def simon_dice(jugadores):
    secuencia, ronda = [], 1
    while not (not simon_dice_modo or juego_detenido):
        secuencia.append(random.randint(0,3))
        print(f"\nObserva (Ronda {ronda})...")
        time.sleep(1)
        if juego_detenido: break
        for s in secuencia:
            activar_estimulo(s, 1); time.sleep(0.4); activar_estimulo(s, 0); time.sleep(0.2)
        
        for j in (range(1, jugadores + 1)):
            print(f"\n👉 Turno J{j}")
            for paso_correcto in secuencia:
                boton_presionado = esperar_pulsacion(j)
                if boton_presionado is None: break
                if boton_presionado != paso_correcto:
                    print(f"❌ ¡Incorrecto! Puntuación: {len(secuencia)-1}")
                    return
            if juego_detenido: break
            print(f"✅ ¡Correcto!")
        if juego_detenido: break
        ronda += 1
    print("\n--- Juego Terminado / Detenido ---")

# Bucle Principal
while True:
    if cambio_modo_pendiente:
        print(f"\n--- Modo cambiado a: {'Simón Dice' if simon_dice_modo else 'Reflejos'} ---")
        cambio_modo_pendiente = False
        
    print(f"\nListo. Modo: {'Simón Dice' if simon_dice_modo else 'Reflejos'}. Presiona INICIO.")
    
    while not BOTONES["inicio"].value():
        if cambio_modo_pendiente: break
    if cambio_modo_pendiente: continue
        
    while BOTONES["inicio"].value(): pass
    
    try:
        jugadores = int(input("Jugadores (1 o 2)?: ") or "1")
        if jugadores not in [1, 2]: jugadores = 1
        
        juego_detenido = False
        BOTONES["inicio"].irq(trigger=Pin.IRQ_RISING, handler=isr_inicio_parada)
        
        (simon_dice if simon_dice_modo else juego_reflejos)(jugadores)
            
        BOTONES["inicio"].irq(handler=None)
        
    except (ValueError, EOFError):
        print("\nEntrada inválida.")
