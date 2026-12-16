# AuiPark · Barrera física con ESP32 + servo SG90 (MicroPython)
# Se suscribe a  auipark/barrera/<id>/cmd   y publica en  auipark/barrera/<id>/estado
# Conexión MQTT con usuario/contraseña y TLS verificando el certificado del broker.
import json
import time

import network
import ntptime
import ssl
from machine import Pin
from umqtt.simple import MQTTClient

import config
from servo import Servo

BARRERA_ID = config.MQTT_USER
T_CMD = ("auipark/barrera/%s/cmd" % BARRERA_ID).encode()
T_ESTADO = ("auipark/barrera/%s/estado" % BARRERA_ID).encode()

led = Pin(config.LED_PIN, Pin.OUT)
servo = Servo(config.SERVO_PIN)
servo.mover(config.ANGULO_CERRADA)


def conectar_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("WiFi: conectando a", config.WIFI_SSID)
        try:
            wlan.disconnect()  # cancela un intento anterior a medias ("sta is connecting")
        except OSError:
            pass
        time.sleep(0.5)
        wlan.connect(config.WIFI_SSID, config.WIFI_PASS)
        for _ in range(40):
            if wlan.isconnected():
                break
            led.value(not led.value())
            time.sleep(0.5)
    if not wlan.isconnected():
        raise OSError("No se pudo conectar al WiFi")
    led.off()
    print("WiFi OK:", wlan.ifconfig()[0])


def contexto_tls():
    # La hora correcta es obligatoria para validar las fechas del certificado
    for _ in range(5):
        try:
            ntptime.settime()
            break
        except OSError:
            time.sleep(1)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.verify_mode = ssl.CERT_REQUIRED
    with open(config.CA_FILE, "rb") as f:
        ctx.load_verify_locations(cadata=f.read())
    return ctx


def publicar_estado(cliente, estado, matricula=""):
    msg = {"barrera": BARRERA_ID, "estado": estado, "matricula": matricula, "t": time.time()}
    cliente.publish(T_ESTADO, json.dumps(msg).encode(), retain=True)


def abrir(cliente, matricula):
    print("ABRIR barrera para", matricula)
    led.on()
    servo.mover(config.ANGULO_ABIERTA)
    publicar_estado(cliente, "abierta", matricula)
    time.sleep(config.SEGUNDOS_ABIERTA)
    servo.mover(config.ANGULO_CERRADA)
    led.off()
    publicar_estado(cliente, "cerrada", matricula)
    print("Barrera cerrada")


def crear_cliente():
    cliente = MQTTClient(
        client_id=BARRERA_ID, server=config.MQTT_HOST, port=config.MQTT_PORT,
        user=config.MQTT_USER, password=config.MQTT_PASS,
        keepalive=60, ssl=contexto_tls(),
    )
    # Si el ESP32 se desconecta, el broker avisa solo (Last Will)
    cliente.set_last_will(T_ESTADO, json.dumps({"barrera": BARRERA_ID, "estado": "offline"}).encode(), retain=True)

    def al_recibir(topic, payload):
        try:
            orden = json.loads(payload)
        except ValueError:
            print("Mensaje no válido:", payload)
            return
        if orden.get("accion") == "abrir":
            abrir(cliente, orden.get("matricula", ""))
        elif orden.get("accion") == "ping":
            publicar_estado(cliente, "online")

    cliente.set_callback(al_recibir)
    cliente.connect()
    cliente.subscribe(T_CMD, qos=1)
    publicar_estado(cliente, "online")
    print("MQTT OK, escuchando", T_CMD)
    return cliente


def bucle():
    while True:
        try:
            conectar_wifi()
            cliente = crear_cliente()
            ultimo_ping = time.time()
            while True:
                cliente.check_msg()
                if time.time() - ultimo_ping > 30:
                    cliente.ping()
                    ultimo_ping = time.time()
                time.sleep_ms(50)
        except Exception as e:  # WiFi caído, broker reiniciado, etc.: reintentar
            print("Error:", e, "- reintento en 5 s")
            servo.mover(config.ANGULO_CERRADA)
            time.sleep(5)


bucle()
